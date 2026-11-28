from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path
from urllib.request import Request

import pytest

from scripts.evaluate_pr_summary import (
    EvaluationError,
    apply_changes,
    commit,
    contained,
    git,
    isolated_environment,
    load_corpus,
    run_sample,
)
from scripts.pr_summary_fixture import FixtureTransport, is_git_process


@pytest.mark.parametrize("path", ["../outside", "/absolute", "C:/outside", "a\\b", ".git/config", "a/../b"])
def test_fixture_paths_cannot_escape_or_modify_git_metadata(tmp_path: Path, path: str) -> None:
    with pytest.raises(EvaluationError):
        contained(tmp_path, path)


def test_fixture_symlink_escape_is_rejected(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    root = tmp_path / "root"
    root.mkdir()
    try:
        (root / "link").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("Symlink creation is unavailable")
    with pytest.raises(EvaluationError):
        apply_changes(root, {"write": {"link/private": "must not write"}})
    assert not (outside / "private").exists()


def test_frozen_corpus_cannot_be_relabelled_without_digest_change(tmp_path: Path) -> None:
    payload = {
        "baseline": {"source_commit": "a" * 40},
        "defaults": {"provider": {"test_merge": "unavailable", "checks": []}},
        "cases": [{"id": "one", "expected": {"exit_code": 0}}],
    }
    case_path = tmp_path / "cases-v1.json"
    data = json.dumps(payload).encode()
    case_path.write_bytes(data)
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "files": {case_path.name: {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}},
                "source_commit": "a" * 40,
                "case_count": 1,
            }
        ),
        encoding="utf-8",
    )
    assert load_corpus(manifest_path)[1] == payload
    payload["cases"][0]["expected"]["exit_code"] = 1
    case_path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(EvaluationError, match="digest"):
        load_corpus(manifest_path)


def test_fixture_environment_excludes_tokens_and_user_git_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EVAGIX_GITHUB_TOKEN", "synthetic")
    monkeypatch.setenv("GITHUB_TOKEN", "synthetic")
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "core.sshCommand")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "must not execute")
    environment = isolated_environment()
    assert not any("TOKEN" in name or name.startswith("GIT_CONFIG_KEY") for name in environment)
    assert "GIT_CONFIG_COUNT" not in environment
    assert environment["GIT_CONFIG_NOSYSTEM"] == "1"
    assert environment["GIT_TERMINAL_PROMPT"] == "0"


def test_http_fixture_has_no_fallback_for_unrecognised_requests() -> None:
    fixture = FixtureTransport({"provider": {}, "base": "a" * 40, "head": "b" * 40})
    for url in (
        "https://example.invalid/private",
        "https://api.github.com/repos/someone/another-project",
        "https://api.github.com/repos/tarekmasryo/Evagix/unlisted",
    ):
        with pytest.raises((RuntimeError, ValueError)):
            fixture.open(Request(url))
    assert fixture.unexpected_requests == 3


def test_fixtures_exercise_real_http_response_bytes_without_credentials() -> None:
    fixture = FixtureTransport({"provider": {}, "base": "a" * 40, "head": "b" * 40})
    with fixture.open(Request("https://api.github.com/repos/tarekmasryo/Evagix")) as response:
        body = response.read1(500)
        assert len(body) == int(response.headers["Content-Length"])
        assert json.loads(body) == {"id": 17, "full_name": "tarekmasryo/Evagix"}
    with pytest.raises(RuntimeError):
        fixture.open(
            Request("https://api.github.com/repos/tarekmasryo/Evagix", headers={"Authorization": "Bearer fake"})
        )


def test_local_fixture_commits_and_clones_are_isolated(tmp_path: Path) -> None:
    origin = tmp_path / "origin"
    origin.mkdir()
    git(origin, "init", "--quiet", "--initial-branch=main")
    apply_changes(origin, {"write": {"fixture.txt": "before\n"}})
    before = commit(origin, "Prepare fixture")
    copy = tmp_path / "copy"
    git(tmp_path, "clone", "--quiet", "--local", "--no-hardlinks", str(origin), str(copy))
    apply_changes(copy, {"write": {"fixture.txt": "after\n"}})
    after = commit(copy, "Change isolated fixture")
    assert before != after
    assert (origin / "fixture.txt").read_text(encoding="utf-8") == "before\n"
    assert git(origin, "status", "--porcelain") == ""
    assert git(copy, "show", before + ":fixture.txt") == "before"
    assert git(copy, "show", after + ":fixture.txt") == "after"


def test_timeout_preserves_partial_output_and_sample_metadata(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def time_out(*args, **kwargs):
        raise subprocess.TimeoutExpired("fixture", 90, output=b"partial report", stderr=b"diagnostic")

    monkeypatch.setattr(subprocess, "run", time_out)
    sample = run_sample(tmp_path, {}, 1)
    assert sample["harness_error"] == "worker_timeout"
    assert sample["exit_code"] == 3
    assert sample["trace"] is None
    assert (tmp_path / "stdout-1.md").read_text(encoding="utf-8") == "partial report"
    assert (tmp_path / "stderr-1.txt").read_text(encoding="utf-8") == "diagnostic"
    saved = json.loads((tmp_path / "sample-1.json").read_text(encoding="utf-8"))
    assert saved["exit_code"] == 3
    assert saved["seconds"] >= 0
    assert "stdout" not in saved


@pytest.mark.parametrize(
    ("executable", "command", "allowed"),
    [
        (None, "git --version", True),
        (None, '"git.exe" --version', True),
        ("git", ["git", "show", "HEAD:file"], True),
        (None, "python project.py", False),
        (None, "cmd /c git --version", False),
        (None, "powershell git --version", False),
        (None, "git-helper --version", False),
        (None, '"git.exe --version', False),
    ],
)
def test_git_process_audit_handles_windows_without_allowing_shells(executable, command, allowed: bool) -> None:
    assert is_git_process(executable, command) is allowed
