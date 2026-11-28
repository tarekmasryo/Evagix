"""Local process boundary for the PR summary evaluation; never contacts GitHub."""

from __future__ import annotations

import hashlib
import io
import json
import os
import re
import runpy
import socket
import sys
from collections import Counter
from email.message import Message
from pathlib import Path
from urllib.parse import urlsplit


def is_git_process(executable: object, command: object) -> bool:
    # Windows reports executable=None and a command-line string in Popen's audit event.
    if executable is None and isinstance(command, str):
        match = re.match(r'^(?:"([^"\r\n]+)"|([^\s"]+))(?:\s|$)', command)
        executable = (match.group(1) or match.group(2)) if match else None
    return isinstance(executable, str) and Path(executable).name.lower() in {"git", "git.exe"}


class FixtureResponse(io.BytesIO):
    def __init__(self, url: str, payload: dict) -> None:
        data = json.dumps(payload, ensure_ascii=True).encode("utf-8")
        super().__init__(data)
        self.status = 200
        self.url = url
        self.headers = Message()
        self.headers["Content-Type"] = "application/json"
        self.headers["Content-Length"] = str(len(data))

    def geturl(self) -> str:
        return self.url


class FixtureTransport:
    """Replace HTTP open, retaining the actual client's decoding and collectors."""

    def __init__(self, request: dict) -> None:
        self.request = request
        self.provider = request["provider"]
        self.calls: Counter[str] = Counter()
        self.unexpected_requests = 0

    def open(self, request, timeout=None) -> FixtureResponse:
        url = urlsplit(request.full_url)
        prefix = "/repos/tarekmasryo/Evagix"
        if (
            url.scheme != "https"
            or url.netloc != "api.github.com"
            or not url.path.startswith(prefix + "/")
            and url.path != prefix
            or request.get_method() != "GET"
            or request.get_header("Authorization") is not None
        ):
            self.unexpected_requests += 1
            raise RuntimeError("Unexpected fixture request")
        path = url.path[len(prefix) :]
        self.calls[path] += 1
        try:
            payload = self.payload(path)
        except ValueError:
            self.unexpected_requests += 1
            raise
        return FixtureResponse(request.full_url, payload)

    def payload(self, path: str) -> dict:
        provider = self.provider
        base, head = self.request["base"], self.request["head"]
        association = provider.get("association", "matching")
        settings = self.request.get("association", {"run_id": 456, "artifact_id": 789, "selected_attempt": 1})
        run_id, artifact_id, selected = (settings[key] for key in ("run_id", "artifact_id", "selected_attempt"))
        merge = "e" * 40
        if path == "":
            return {"id": 17, "full_name": "tarekmasryo/Evagix"}
        if path == "/pulls/9001":
            return {
                "id": 9001,
                "number": 9001,
                "state": "open",
                "merged": False,
                "mergeable": True if provider.get("test_merge") == "available" else None,
                "merge_commit_sha": merge if provider.get("test_merge") == "available" else None,
                "base": {"sha": base, "ref": "main", "repo": {"id": 17, "full_name": "tarekmasryo/Evagix"}},
                "head": {
                    "sha": head,
                    "ref": "evaluation",
                    "repo": None if association == "head_repository_unknown" else {"id": 17},
                },
            }
        for revision, sha in (("head", head), ("test_merge", merge)):
            if path == f"/commits/{sha}/check-runs":
                records = [
                    self.check(item, sha)
                    for item in provider.get("checks", [])
                    if item["revision"] == revision and item["kind"] == "check_run"
                ]
                missing = int(provider.get("collection") == "incomplete" and revision == "head")
                return {"total_count": len(records) + missing, "check_runs": records}
            if path == f"/commits/{sha}/status":
                records = [
                    self.status(item)
                    for item in provider.get("checks", [])
                    if item["revision"] == revision and item["kind"] == "commit_status"
                ]
                return {
                    "total_count": len(records),
                    "statuses": records,
                    "sha": sha,
                    "repository": {"id": 17},
                    "state": "pending" if any(item["state"] == "pending" for item in records) else "success",
                }
        run = {
            "id": run_id,
            "repository": {"id": 17},
            "head_repository": {"id": 17},
            "workflow_id": 200,
            "head_sha": base if association == "revision_mismatch" else head,
            "run_attempt": 2 if association == "stale_attempt" else 1,
            "event": "pull_request",
            "status": "completed",
            "conclusion": provider.get("run_conclusion", "success"),
        }
        if path == f"/actions/runs/{run_id}":
            return run
        if path == f"/actions/runs/{run_id}/attempts/{selected}":
            return {**run, "run_attempt": selected, "conclusion": provider.get("attempt_conclusion", "success")}
        if path == f"/actions/artifacts/{artifact_id}":
            contents = Path(self.request["archive"]).read_bytes()
            digest = "0" * 64 if association == "digest_mismatch" else hashlib.sha256(contents).hexdigest()
            return {
                "id": artifact_id,
                "size_in_bytes": len(contents),
                "digest": "sha256:" + digest,
                "expired": False,
                "workflow_run": {
                    "id": run_id,
                    "repository_id": 17,
                    "head_repository_id": 17,
                    "head_sha": run["head_sha"],
                },
            }
        raise ValueError("Unspecified fixture endpoint")

    @staticmethod
    def check(item: dict, sha: str) -> dict:
        pending = item["outcome"] == "pending"
        conclusion = {
            "passed": "success",
            "failed": "failure",
            "pending": None,
            "other": "skipped",
            "unknown": None,
        }[item["outcome"]]
        producer = item["producer_id"]
        return {
            "id": item["id"],
            "name": item["name"],
            "head_sha": sha,
            "status": "in_progress" if pending else "completed",
            "conclusion": conclusion,
            "app": None if producer is None else {"id": producer, "name": "Evaluation App"},
            "html_url": None,
        }

    @staticmethod
    def status(item: dict) -> dict:
        producer = item["producer_id"]
        return {
            "id": item["id"],
            "context": item["name"],
            "state": {"passed": "success", "failed": "failure", "pending": "pending", "unknown": "unrecognized"}[
                item["outcome"]
            ],
            "creator": None if producer is None else {"id": producer, "login": "evaluation"},
            "target_url": None,
        }


def main() -> int:
    request = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    root = Path(request["package_root"]).resolve()
    repository = Path(request["repository"]).resolve()
    sys.path.insert(0, str(root))
    from evagix.verification import github_collection

    transport = FixtureTransport(request)
    github_collection.build_opener = lambda *args, **kwargs: transport
    blocked = {"network": 0, "execution": 0, "writes": 0}
    git_processes = 0

    def no_network(*args, **kwargs):
        blocked["network"] += 1
        raise RuntimeError("Real network is disabled during local evaluation")

    socket.socket = no_network
    socket.create_connection = no_network
    socket.getaddrinfo = no_network
    os.environ.pop("EVAGIX_GITHUB_TOKEN", None)

    def audit(event: str, args: tuple) -> None:
        nonlocal git_processes
        if event == "subprocess.Popen":
            if not is_git_process(args[0], args[1]):
                blocked["execution"] += 1
                raise RuntimeError("Only repository inspection through Git is permitted")
            git_processes += 1
        if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
            flags = args[2]
            if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND) and Path(
                os.fsdecode(args[0])
            ).resolve().is_relative_to(repository):
                blocked["writes"] += 1
                raise RuntimeError("Inspected repository is read-only during evaluation")

    sys.addaudithook(audit)
    sys.argv = ["evagix.pr_summary", *request["arguments"]]
    status = 3
    try:
        try:
            runpy.run_module("evagix.pr_summary", run_name="__main__")
        except SystemExit as exc:
            status = exc.code if isinstance(exc.code, int) else 3
    finally:
        trace = {
            "blocked": blocked,
            "unexpected_requests": transport.unexpected_requests,
            "http_requests": sum(transport.calls.values()),
            "git_processes": git_processes,
            "module_digest": hashlib.sha256((root / "evagix/pr_summary.py").read_bytes()).hexdigest(),
            "transport": "synthetic_http_open",
        }
        Path(request["trace"]).write_text(json.dumps(trace, sort_keys=True), encoding="utf-8")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
