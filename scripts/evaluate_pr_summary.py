"""Evaluate the full advisory summary locally against frozen synthetic cases."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import os
import platform
import re
import stat
import statistics
import subprocess
import sys
import time
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "tests/fixtures/pr-summary-evaluation/manifest.json"
PR_URL = "https://github.com/tarekmasryo/Evagix/pull/9001"


class EvaluationError(ValueError):
    """Invalid evaluation setup, not an observed product result."""


def isolated_environment() -> dict[str, str]:
    allowed = {"PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "TEMP", "TMP"}
    env = {key: value for key, value in os.environ.items() if key.upper() in allowed}
    env.update(
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_NOSYSTEM="1",
        GIT_TERMINAL_PROMPT="0",
        GIT_OPTIONAL_LOCKS="0",
        GIT_AUTHOR_DATE="2026-11-28T00:00:00+00:00",
        GIT_COMMITTER_DATE="2026-11-28T00:00:00+00:00",
        LC_ALL="C",
    )
    return env


def git(root: Path, *args: str, binary: bool = False) -> str | bytes:
    result = subprocess.run(
        [
            "git",
            "-c",
            "user.name=Evaluation Fixture",
            "-c",
            "user.email=fixture@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "-c",
            "core.autocrlf=false",
            "-c",
            "core.hooksPath=" + os.devnull,
            "-c",
            "safe.directory=" + root.resolve().as_posix(),
            *args,
        ],
        cwd=root,
        env=isolated_environment(),
        capture_output=True,
        timeout=90,
        check=False,
    )
    if result.returncode:
        raise EvaluationError("Git fixture operation failed")
    return result.stdout if binary else result.stdout.decode("utf-8").strip()


def contained(root: Path, name: str) -> Path:
    path = PurePosixPath(name)
    if (
        not name
        or path.is_absolute()
        or "\\" in name
        or ":" in name
        or "\0" in name
        or any(part in {"", ".", "..", ".git"} for part in name.split("/"))
    ):
        raise EvaluationError("Unsafe fixture path")
    target = (root / name).resolve()
    if not target.is_relative_to(root.resolve()):
        raise EvaluationError("Fixture path escapes repository")
    return target


def apply_changes(root: Path, changes: dict) -> None:
    for name in changes.get("delete", []):
        target = contained(root, name)
        if not target.is_file() or target.is_symlink():
            raise EvaluationError("Fixture deletion must select an existing regular file")
        target.unlink()
    for name, text in changes.get("write", {}).items():
        if not isinstance(text, str) or len(text.encode("utf-8")) > 1_000_000:
            raise EvaluationError("Invalid fixture text")
        target = contained(root, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")


def commit(root: Path, message: str) -> str:
    git(root, "add", "--all", "--")
    git(root, "commit", "--quiet", "--allow-empty", "-m", message)
    return str(git(root, "rev-parse", "HEAD"))


def load_corpus(manifest_path: Path) -> tuple[dict, dict]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    for name, expected in manifest["files"].items():
        contents = contained(manifest_path.parent, name).read_bytes()
        if len(contents) != expected["bytes"] or hashlib.sha256(contents).hexdigest() != expected["sha256"]:
            raise EvaluationError("Frozen evaluation file digest mismatch")
    corpus_path = contained(manifest_path.parent, "cases-v1.json")
    data = corpus_path.read_bytes()
    if len(data) > 2_000_000:
        raise EvaluationError("Frozen corpus digest mismatch")
    corpus = json.loads(data)
    cases = corpus["cases"]
    if not isinstance(cases, list) or not 1 <= len(cases) <= 100 or len(cases) != manifest["case_count"]:
        raise EvaluationError("Invalid frozen corpus inventory")
    identifiers = [case["id"] for case in cases]
    if len(set(identifiers)) != len(identifiers) or any(
        not isinstance(value, str) or re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,99}", value) is None
        for value in identifiers
    ):
        raise EvaluationError("Invalid evaluation case identifiers")
    source = corpus["baseline"]["source_commit"]
    if re.fullmatch(r"[a-f0-9]{40}", source) is None or manifest["source_commit"] != source:
        raise EvaluationError("Fixture requires a full immutable source revision")
    for case in cases:
        provider = {**corpus["defaults"]["provider"], **case.get("provider", {})}
        if provider.get("test_merge") != "unavailable" or any(
            item["kind"] != "check_run" or item["revision"] != "head" for item in provider.get("checks", [])
        ):
            raise EvaluationError("Provider recipe is outside this evaluator's supported scope")
    for name, expected in manifest.get("specification_files", {}).items():
        contents = contained(ROOT, name).read_bytes()
        if len(contents) != expected["bytes"] or hashlib.sha256(contents).hexdigest() != expected["sha256"]:
            raise EvaluationError("Specification changed since corpus authoring")
    return manifest, corpus


def prepare_source(output: Path, corpus: dict) -> Path:
    """Copy only Git-tracked bytes, never local credentials or ignored artifacts."""
    destination = output / "fixture-origin"
    destination.mkdir()
    source = corpus["baseline"]["source_commit"]
    contents = git(ROOT, "archive", "--format=zip", source, binary=True)
    with zipfile.ZipFile(io.BytesIO(contents)) as archive:
        for member in archive.infolist():
            if member.is_dir():
                continue
            if stat.S_ISLNK(member.external_attr >> 16):
                raise EvaluationError("Source fixture contains an unsupported symlink")
            target = contained(destination, member.filename)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(member))
    apply_changes(destination, corpus["defaults"]["setup"]["base"])
    git(destination, "init", "--quiet", "--initial-branch=main")
    commit(destination, "Prepare isolated Evagix evaluation fixture")
    return destination


def prepare_case(output: Path, origin: Path, defaults: dict, case: dict) -> tuple[Path, dict]:
    folder = output / "cases" / case["id"]
    folder.mkdir(parents=True)
    repository = folder / "repository"
    git(output, "clone", "--quiet", "--local", "--no-hardlinks", str(origin), str(repository))
    setup = case.get("setup", {})
    apply_changes(repository, setup.get("base", {}))
    base = commit(repository, "Prepare base for " + case["id"])
    apply_changes(repository, setup.get("head", {}))
    head = commit(repository, "Prepare head for " + case["id"])
    apply_changes(repository, setup.get("worktree", {}))
    arguments = [PR_URL, "--repo", str(repository), "--base", base, "--head", head]
    if case.get("invocation", {}).get("expectations") is not None:
        arguments.extend(("--expectations", case["invocation"]["expectations"]))
    junit = {**defaults.get("junit", {"mode": "none"}), **case.get("junit", {})}
    association = defaults["association"]
    archive_path = folder / "junit.zip"
    if junit["mode"] != "none":
        path = folder / "junit.xml" if junit["mode"] == "local" else archive_path
        if not junit.get("missing", False):
            xml = junit["xml"].encode("utf-8")
            if junit["mode"] == "local":
                path.write_bytes(xml)
            elif junit["mode"] == "archive":
                with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_STORED) as archive:
                    entry = zipfile.ZipInfo(association["member"], date_time=(2026, 11, 28, 0, 0, 0))
                    archive.writestr(entry, xml)
            else:
                raise EvaluationError("Unknown JUnit fixture mode")
        if junit["mode"] == "local":
            arguments.extend(("--junit-report", str(path)))
        else:
            arguments.extend(
                (
                    "--junit-archive",
                    str(path),
                    "--junit-run-id",
                    str(association["run_id"]),
                    "--junit-attempt",
                    str(association["selected_attempt"]),
                    "--junit-artifact-id",
                    str(association["artifact_id"]),
                )
            )
    request = {
        "provider": {**defaults["provider"], **case.get("provider", {})},
        "association": association,
        "base": base,
        "head": head,
        "repository": str(repository),
        "archive": str(archive_path),
        "arguments": arguments,
        "package_root": str(ROOT),
    }
    return folder, request


def fingerprint() -> str:
    paths = [
        *sorted((ROOT / "evagix").rglob("*.py")),
        *sorted((ROOT / "evagix/schemas").glob("*.json")),
        ROOT / "scripts/evaluate_pr_summary.py",
        ROOT / "scripts/pr_summary_fixture.py",
        ROOT / "scripts/pr_summary_metrics.py",
    ]
    hashes = {path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}
    return hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()


def repository_state(root: Path) -> str:
    snapshot = (
        str(git(root, "rev-parse", "HEAD"))
        + str(git(root, "status", "--porcelain", "--untracked-files=all"))
        + str(git(root, "diff", "--no-ext-diff", "--binary", "HEAD", "--"))
    )
    return hashlib.sha256(snapshot.encode()).hexdigest()


def run_sample(folder: Path, request: dict, index: int) -> dict:
    trace_path = folder / f"trace-{index}.json"
    request_path = folder / f"request-{index}.json"
    request_path.write_text(json.dumps({**request, "trace": str(trace_path)}), encoding="utf-8")
    started = time.perf_counter()
    harness_error = None
    try:
        process = subprocess.run(
            [sys.executable, "-I", "-B", "-X", "utf8", str(ROOT / "scripts/pr_summary_fixture.py"), str(request_path)],
            cwd=folder,
            env=isolated_environment(),
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=90,
            check=False,
        )
        stdout, stderr, exit_code = process.stdout, process.stderr, process.returncode
    except subprocess.TimeoutExpired as exc:
        stdout = exc.stdout or ""
        stderr = exc.stderr or ""
        if isinstance(stdout, bytes):
            stdout = stdout.decode("utf-8", errors="replace")
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", errors="replace")
        exit_code, harness_error = 3, "worker_timeout"
    elapsed = time.perf_counter() - started
    (folder / f"stdout-{index}.md").write_text(stdout, encoding="utf-8", newline="\n")
    (folder / f"stderr-{index}.txt").write_text(stderr, encoding="utf-8", newline="\n")
    trace = json.loads(trace_path.read_text(encoding="utf-8")) if trace_path.exists() else None
    sample = {
        "exit_code": exit_code,
        "seconds": elapsed,
        "stdout": stdout,
        "stderr": stderr,
        "trace": trace,
        "harness_error": harness_error,
        "stdout_bytes": len(stdout.encode("utf-8")),
        "stdout_lines": len(stdout.splitlines()),
    }
    metadata = {key: value for key, value in sample.items() if key not in {"stdout", "stderr"}}
    (folder / f"sample-{index}.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return sample


def distribution(values: list[float]) -> dict:
    ordered = sorted(values)
    return {
        "samples": len(ordered),
        "median": statistics.median(ordered) if ordered else None,
        "p95_nearest_rank": ordered[math.ceil(len(ordered) * 0.95) - 1] if ordered else None,
        "max": max(ordered) if ordered else None,
    }


def evaluate(manifest_path: Path, output: Path, repeats: int) -> dict:
    from scripts.pr_summary_metrics import aggregate, assess, observe

    manifest, corpus = load_corpus(manifest_path)
    if not 1 <= repeats <= 5:
        raise EvaluationError("Use between one and five bounded repetitions")
    if output.exists():
        raise EvaluationError("Output directory already exists; preserve prior evaluation results")
    # Freeze setup identity before the first product invocation.
    implementation = fingerprint()
    output.mkdir(parents=True)
    (output / "frozen-manifest.json").write_bytes(manifest_path.read_bytes())
    origin = prepare_source(output, corpus)
    rows = []
    for case in corpus["cases"]:
        folder, request = prepare_case(output, origin, corpus["defaults"], case)
        repository = Path(request["repository"])
        before = repository_state(repository)
        first = run_sample(folder, request, 0)
        actual = observe(first["stdout"], first["stderr"], first["exit_code"])
        assessment = assess(case, actual)
        (folder / "first-observation.json").write_text(
            json.dumps({"actual": actual, "assessment": assessment}, indent=2, ensure_ascii=True) + "\n",
            encoding="utf-8",
        )
        samples = [first, *(run_sample(folder, request, index) for index in range(1, repeats))]
        safety = all(
            item["trace"] is not None
            and item["harness_error"] is None
            and not any(item["trace"]["blocked"].values())
            and item["trace"]["unexpected_requests"] == 0
            for item in samples
        )
        deterministic = all(
            (item["exit_code"], item["stdout"], item["stderr"])
            == (first["exit_code"], first["stdout"], first["stderr"])
            for item in samples
        )
        unchanged = before == repository_state(repository)
        for name, good in (
            ("fixture_safety", safety),
            ("repeat_determinism", deterministic),
            ("repository_unchanged", unchanged),
        ):
            if not good:
                assessment["ok"] = False
                assessment["disagreements"].append({"field": name, "expected": True, "actual": False})
        row = {
            "id": case["id"],
            "category": case["category"],
            "expected": case["expected"],
            "actual": actual,
            "assessment": assessment,
            "samples": [
                {key: value for key, value in item.items() if key not in {"stdout", "stderr"}} for item in samples
            ],
        }
        rows.append(row)
        # Save every first observation, including a disagreement, before proceeding.
        (folder / "result.json").write_text(json.dumps(row, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
        print(f"{case['id']}: {'matched' if assessment['ok'] else 'DISAGREEMENT'}", flush=True)
    if fingerprint() != implementation:
        raise EvaluationError("Implementation changed during evaluation; results are not a single-version measurement")
    corpus_digest = manifest["files"]["cases-v1.json"]["sha256"]
    if hashlib.sha256((manifest_path.parent / "cases-v1.json").read_bytes()).hexdigest() != corpus_digest:
        raise EvaluationError("Corpus changed during evaluation")
    metrics = aggregate(rows)
    samples = [sample for row in rows for sample in row["samples"]]
    report = {
        "schema_version": "1.0",
        "dataset_sha256": corpus_digest,
        "implementation_sha256": implementation,
        "source_revision": corpus["baseline"]["source_commit"],
        "environment": {"os": platform.system(), "python": platform.python_version(), "git": git(ROOT, "--version")},
        "scope": "Synthetic local integration over Evagix snapshots; GitHub HTTP transport is simulated.",
        "limitations": [
            "No live GitHub authentication, hosted runner, browser rendering, or execution provenance is validated.",
            "Synthetic cases are not representative field precision, recall, user value, or comparative CI effectiveness.",
            "Fixture construction is excluded from timing; subprocess startup, CLI processing and captured output are included.",
            "Repeated fresh processes share OS filesystem caches; no cold-cache or cross-platform performance claim is made.",
            "Noise measures unexpected finding instances and report size, not human-perceived review burden.",
            "Process audit hooks are instrumentation, not an operating-system sandbox.",
        ],
        "metrics": metrics,
        "performance_seconds": {
            "all_invocations": distribution([item["seconds"] for item in samples]),
            "first_observations": distribution([row["samples"][0]["seconds"] for row in rows]),
            "repeats_after_first": distribution([item["seconds"] for row in rows for item in row["samples"][1:]]),
            "complete_expected_reports": distribution(
                [item["seconds"] for row in rows if row["expected"]["exit_code"] == 0 for item in row["samples"]]
            ),
        },
        "report_size": {
            "bytes": distribution([row["samples"][0]["stdout_bytes"] for row in rows]),
            "lines": distribution([row["samples"][0]["stdout_lines"] for row in rows]),
        },
        "cases": rows,
    }
    (output / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--output", type=Path, required=True, help="New local output directory; never overwritten.")
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args(argv)
    try:
        report = evaluate(args.manifest.resolve(), args.output.resolve(), args.repeats)
    except (EvaluationError, OSError, ValueError, KeyError, subprocess.SubprocessError):
        print("Evaluation setup or runner failed; preserve the output directory for investigation.", file=sys.stderr)
        return 2
    metrics = report["metrics"]
    print(json.dumps({"metrics": metrics, "performance_seconds": report["performance_seconds"]}, ensure_ascii=True))
    return 0 if all(row["assessment"]["ok"] for row in report["cases"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
