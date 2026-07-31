#!/usr/bin/env python3
"""Explicit, billable end-to-end smoke test for one external-review CLI.

This is intentionally not named ``test_*.py``: normal unittest discovery and
CI must never make a provider call. The caller must opt in for every run.
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import stat
import subprocess
import sys
import tempfile
from pathlib import Path


SKILL_ROOT = Path(__file__).parents[1]
ADAPTER = SKILL_ROOT / "scripts" / "external_review.py"
AGENTS = ("claude", "codex", "kimi", "opencode")
MIN_TIMEOUT_SECONDS = 30
MAX_TIMEOUT_SECONDS = 900


def _git(root: Path, *arguments: str) -> str:
    completed = subprocess.run(
        ("git", *arguments), cwd=root, text=True, capture_output=True, check=True
    )
    return completed.stdout.strip()


def _private_request(payload: dict[str, object]) -> Path:
    directory = Path(tempfile.mkdtemp(prefix="bx-dev-live-review-"))
    directory.chmod(0o700)
    path = directory / "request.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    path.chmod(0o600)
    return path


def _run_with_hard_timeout(command: tuple[str, ...], cwd: Path, timeout: int) -> subprocess.CompletedProcess[str]:
    process = subprocess.Popen(
        command,
        cwd=cwd,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    )
    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        stdout, stderr = process.communicate()
        raise RuntimeError(f"adapter exceeded hard timeout of {timeout} seconds")
    return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)


def _parse_options(arguments: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run one explicit, potentially billable external-review CLI smoke test."
    )
    parser.add_argument("--agent", required=True, choices=AGENTS)
    parser.add_argument("--model")
    parser.add_argument("--effort")
    parser.add_argument("--timeout-seconds", type=int, default=300)
    options = parser.parse_args(arguments)
    if not MIN_TIMEOUT_SECONDS <= options.timeout_seconds <= MAX_TIMEOUT_SECONDS:
        parser.error(
            f"--timeout-seconds must be {MIN_TIMEOUT_SECONDS}..{MAX_TIMEOUT_SECONDS}"
        )
    if os.environ.get("BX_DEV_LIVE_EXTERNAL_REVIEW") != "1":
        parser.error(
            "refusing billable provider call; set BX_DEV_LIVE_EXTERNAL_REVIEW=1 explicitly"
        )
    return options


def main(arguments: list[str] | None = None) -> int:
    options = _parse_options(arguments)
    with tempfile.TemporaryDirectory(prefix="bx-dev-live-review-repo-") as temporary:
        root = Path(temporary)
        _git(root, "init", "-q")
        _git(root, "config", "user.email", "bx-dev-smoke@example.invalid")
        _git(root, "config", "user.name", "bx-dev live smoke")
        source = root / "sample.py"
        source.write_text("VALUE = 1\n", encoding="utf-8")
        _git(root, "add", "sample.py")
        _git(root, "commit", "-qm", "test: create smoke fixture")
        base_sha = _git(root, "rev-parse", "HEAD")
        source.write_text("VALUE = 2\n", encoding="utf-8")
        _git(root, "commit", "-am", "test: change smoke fixture")
        head_sha = _git(root, "rev-parse", "HEAD")
        result_path = root / ".bx-dev" / "live" / "external-review" / "smoke" / "turns" / "1" / "result.json"
        request: dict[str, object] = {
            "version": 1,
            "agent": options.agent,
            "base_sha": base_sha,
            "head_sha": head_sha,
            "task": "Review the deliberate one-line fixture change for real defects.",
            "scout": "Temporary isolated smoke-test repository.",
            "dev_report": "Changed VALUE from 1 to 2.",
            "qa": "not run",
            "result_path": str(result_path),
        }
        if options.model:
            request["model"] = options.model
        if options.effort:
            request["effort"] = options.effort
        request_path = _private_request(request)
        try:
            completed = _run_with_hard_timeout(
                (sys.executable, str(ADAPTER), "--request-file", str(request_path)),
                root,
                options.timeout_seconds,
            )
        finally:
            request_path.unlink(missing_ok=True)
            if request_path.parent.exists():
                request_path.parent.rmdir()

        if completed.returncode:
            detail = completed.stdout.strip() or completed.stderr.strip()
            raise RuntimeError(f"adapter failed for {options.agent}: {detail}")
        artifact = json.loads(result_path.read_text(encoding="utf-8"))
        if (
            artifact.get("schema_version") != 1
            or artifact.get("status") != "ok"
            or artifact.get("agent") != options.agent
            or artifact.get("base_sha") != base_sha
            or artifact.get("head_sha") != head_sha
            or not artifact.get("prompt_sha256")
            or not isinstance(artifact.get("session", {}).get("id"), str)
            or not artifact["session"]["id"]
        ):
            raise RuntimeError("adapter returned an invalid result/session artifact")
        if stat.S_IMODE(result_path.stat().st_mode) != 0o600:
            raise RuntimeError("result artifact is not private (expected mode 0600)")
        print(
            f"PASS: {options.agent} completed live external-review smoke "
            f"(session {artifact['session']['id']}, timeout {options.timeout_seconds}s)."
        )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as error:
        print(f"FAIL: {error}", file=sys.stderr)
        raise SystemExit(1)
