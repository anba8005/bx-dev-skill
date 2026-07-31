from __future__ import annotations

import importlib.util
import hashlib
import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from unittest.mock import patch
from pathlib import Path


SKILL_ROOT = Path(__file__).parents[1]
SCRIPT = SKILL_ROOT / "scripts" / "external_review.py"
LIVE_SCRIPT = SKILL_ROOT / "scripts" / "live_external_review_smoke.py"
spec = importlib.util.spec_from_file_location("bx_dev_external_review", SCRIPT)
external_review = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = external_review
assert spec.loader is not None
spec.loader.exec_module(external_review)
live_spec = importlib.util.spec_from_file_location("bx_dev_live_external_review", LIVE_SCRIPT)
live_smoke = importlib.util.module_from_spec(live_spec)
sys.modules[live_spec.name] = live_smoke
assert live_spec.loader is not None
live_spec.loader.exec_module(live_smoke)


class ParsingTests(unittest.TestCase):
    def request(self, **updates):
        payload = {
            "version": 1,
            "base_sha": "a" * 40,
            "head_sha": "b" * 40,
            "task": "fix it",
            "result_path": "/tmp/result.json",
        }
        payload.update(updates)
        return payload

    def test_defaults_are_resolved_per_provider(self):
        expected = {
            "claude": ("opus", "medium"),
            "codex": ("gpt-5.6-sol", "medium"),
            "kimi": ("kimi-code/k3-256k", "high"),
            "opencode": ("opencode-go/glm-5.2", "max"),
        }
        for agent, values in expected.items():
            with self.subTest(agent=agent):
                request = external_review.parse_request(
                    json.dumps(self.request(agent=agent))
                )
                config = external_review.resolve_config(request)
                self.assertEqual(values, (config.model, config.effort))
        default = external_review.resolve_config(
            external_review.parse_request(json.dumps(self.request()))
        )
        self.assertEqual("codex", default.agent)

    def test_explicit_model_and_effort_override_defaults(self):
        request = external_review.parse_request(
            json.dumps(
                self.request(agent="opencode", model="vendor/model-1", effort="xhigh")
            )
        )
        self.assertEqual(
            ("opencode", "vendor/model-1", "xhigh"),
            tuple(external_review.resolve_config(request).__dict__.values()),
        )

    def test_unknown_fields_agents_and_unsafe_selectors_fail(self):
        cases = [
            self.request(extra=True),
            self.request(agent="other"),
            self.request(model="$(touch bad)"),
            self.request(effort="two words"),
            self.request(review_kind="architecture"),
        ]
        for payload in cases:
            with self.subTest(payload=payload), self.assertRaises(
                external_review.ReviewError
            ):
                external_review.parse_request(json.dumps(payload))

    def test_review_kind_defaults_to_code_and_accepts_plan(self):
        code = external_review.parse_request(json.dumps(self.request()))
        plan = external_review.parse_request(
            json.dumps(self.request(review_kind="plan", scout="## Scout Report"))
        )
        self.assertEqual("code", code.review_kind)
        self.assertEqual("plan", plan.review_kind)
        with self.assertRaisesRegex(external_review.ReviewError, "scout"):
            external_review.parse_request(
                json.dumps(self.request(review_kind="plan"))
            )

    def test_plan_disposition_statuses_are_bounded_and_distinct(self):
        dispositions = [
            {
                "id": f"I1/F{index}",
                "title": "Already decided",
                "status": status,
                "reason": "The task explicitly excludes this scope.",
            }
            for index, status in enumerate(
                ("rejected_by_user", "rejected_by_verifier"), start=1
            )
        ]
        request = external_review.parse_request(
            json.dumps(
                self.request(
                    review_kind="plan",
                    scout="## Scout Report",
                    finding_dispositions=dispositions,
                )
            )
        )
        self.assertEqual(
            ["rejected_by_user", "rejected_by_verifier"],
            [item["status"] for item in request.finding_dispositions],
        )

    def test_kimi_effort_is_bounded(self):
        for effort in ("low", "medium", "high", "xhigh", "max"):
            request = external_review.parse_request(
                json.dumps(self.request(agent="kimi", effort=effort))
            )
            self.assertEqual(effort, external_review.resolve_config(request).effort)
        request = external_review.parse_request(
            json.dumps(self.request(agent="kimi", effort="ultra"))
        )
        with self.assertRaisesRegex(external_review.ReviewError, "Kimi effort"):
            external_review.resolve_config(request)

    def test_strict_findings_parser_accepts_exact_contract(self):
        review = (
            "## F1 [major] Broken contract\n"
            "Location: src/a.py:12\n"
            "Problem: Wrong result.\n"
            "Evidence: input -> branch -> failure\n"
            "Recommendation: Change the condition.\n\n"
            "## F2 [minor] Missing boundary\n"
            "Location: src/b.py:8\n"
            "Problem: Empty input fails.\n"
            "Evidence: empty -> index -> exception\n"
            "Recommendation: Handle empty input."
        )
        findings = external_review.parse_findings(review)
        self.assertEqual(["F1", "F2"], [item["id"] for item in findings])
        self.assertEqual(["major", "minor"], [item["severity"] for item in findings])
        self.assertEqual([], external_review.parse_findings(" \nNo findings.\n"))

    def test_strict_findings_parser_rejects_malformed_or_narrative_output(self):
        cases = [
            "Looks good.",
            "## F2 [major] Gap\nLocation: x:1\nProblem: p\nEvidence: e\nRecommendation: r",
            "## F1 [Major] Gap\nLocation: x:1\nProblem: p\nEvidence: e\nRecommendation: r",
            "## F1 [major] Gap\nLocation: x:1\nProblem: p\nRecommendation: r\nEvidence: e",
            "## F1 [major] Gap\nLocation: x:1\nProblem: p\nEvidence: e\nRecommendation: r\nsummary",
        ]
        for review in cases:
            with self.subTest(review=review), self.assertRaises(
                external_review.ReviewError
            ):
                external_review.parse_findings(review)

    def test_provider_diagnostics_keep_failure_context_but_redact_credentials(self):
        diagnostic = external_review._redact_diagnostic(
            "OpenCode failed: Authorization: Bearer super-secret token=abc123"
        )
        self.assertIn("OpenCode failed", diagnostic)
        self.assertNotIn("super-secret", diagnostic)
        self.assertNotIn("abc123", diagnostic)


    def test_prompt_combines_bx_review_scopes_and_read_only_contract(self):
        request = external_review.parse_request(json.dumps(self.request()))
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            subprocess.run(("git", "init", "-q"), cwd=root, check=True)
            subprocess.run(
                ("git", "config", "user.email", "t@example.test"),
                cwd=root,
                check=True,
            )
            subprocess.run(
                ("git", "config", "user.name", "T"), cwd=root, check=True
            )
            (root / "a.txt").write_text("a\n")
            subprocess.run(("git", "add", "a.txt"), cwd=root, check=True)
            subprocess.run(("git", "commit", "-qm", "base"), cwd=root, check=True)
            base = subprocess.check_output(("git", "rev-parse", "HEAD"), cwd=root, text=True).strip()
            (root / "a.txt").write_text("b\n")
            subprocess.run(("git", "commit", "-qam", "head"), cwd=root, check=True)
            head = subprocess.check_output(
                ("git", "rev-parse", "HEAD"), cwd=root, text=True
            ).strip()
            prompt = external_review.build_prompt(request, root, base, head)
        for phrase in (
            "Correctness and task compliance",
            "Security:",
            "Project compliance:",
            "AGENTS.md",
            "Evidence must connect trigger",
            "Do not create, edit, move, delete, stage, commit",
            "## F1 [major]",
        ):
            self.assertIn(phrase, prompt)

    def test_plan_prompt_reviews_scout_not_committed_diff_and_carries_rejections(self):
        request = external_review.parse_request(
            json.dumps(
                self.request(
                    review_kind="plan",
                    scout="## Scout Report\n\n### Approach\nChange service.py.",
                    finding_dispositions=[
                        {
                            "id": "I1/F1",
                            "title": "Add unrelated migration",
                            "status": "rejected_by_user",
                            "reason": "Explicitly out of scope.",
                        },
                        {
                            "id": "I1/F2",
                            "title": "Missing helper",
                            "status": "rejected_by_verifier",
                            "reason": "Helper already exists.",
                        },
                    ],
                )
            )
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            subprocess.run(("git", "init", "-q"), cwd=root, check=True)
            subprocess.run(("git", "config", "user.email", "t@example.test"), cwd=root, check=True)
            subprocess.run(("git", "config", "user.name", "T"), cwd=root, check=True)
            (root / "service.py").write_text("VALUE = 1\n")
            subprocess.run(("git", "add", "service.py"), cwd=root, check=True)
            subprocess.run(("git", "commit", "-qm", "base"), cwd=root, check=True)
            head = subprocess.check_output(("git", "rev-parse", "HEAD"), cwd=root, text=True).strip()
            prompt = external_review.build_prompt(request, root, head, head)
        self.assertIn("# bx-dev external plan review", prompt)
        self.assertIn("Review the Scout Report, not a code diff", prompt)
        self.assertIn("rejected_by_user", prompt)
        self.assertIn("rejected_by_verifier", prompt)
        self.assertIn("Explicitly out of scope", prompt)
        self.assertNotIn("## Immutable change set", prompt)


class LiveSmokeHarnessTests(unittest.TestCase):
    def test_live_harness_requires_explicit_per_run_opt_in(self):
        with (
            patch.dict(os.environ, {}, clear=True),
            redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit),
        ):
            live_smoke._parse_options(["--agent", "codex"])

    def test_live_harness_accepts_one_selected_provider_only_after_opt_in(self):
        with patch.dict(
            os.environ, {"BX_DEV_LIVE_EXTERNAL_REVIEW": "1"}, clear=True
        ):
            options = live_smoke._parse_options(
                ["--agent", "codex", "--timeout-seconds", "30"]
            )
        self.assertEqual("codex", options.agent)
        self.assertEqual(30, options.timeout_seconds)


class AdapterIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.bin = self.root.parent / f"{self.root.name}-bin"
        self.bin.mkdir()
        subprocess.run(("git", "init", "-q"), cwd=self.root, check=True)
        subprocess.run(("git", "config", "user.email", "t@example.test"), cwd=self.root, check=True)
        subprocess.run(("git", "config", "user.name", "T"), cwd=self.root, check=True)
        (self.root / "app.py").write_text("VALUE = 1\n")
        subprocess.run(("git", "add", "app.py"), cwd=self.root, check=True)
        subprocess.run(("git", "commit", "-qm", "base"), cwd=self.root, check=True)
        self.base = self.git("rev-parse", "HEAD").strip()
        (self.root / "app.py").write_text("VALUE = 2\n")
        subprocess.run(("git", "commit", "-qam", "change"), cwd=self.root, check=True)
        self.head = self.git("rev-parse", "HEAD").strip()
        session = self.root / ".bx-dev" / "s"
        session.mkdir(parents=True)
        (session / "state.json").write_text('{"active":true}\n')
        (session / "brief.md").write_text("one-file change")
        artifacts = session / "external-review" / "previous-run"
        artifacts.mkdir(parents=True)
        (artifacts / "result.json").write_text('{"status":"ok"}\n')
        self.capture = self.root.parent / f"{self.root.name}-capture.json"
        self.fake = """#!/usr/bin/env python3
import json, os, pathlib, sys
name = pathlib.Path(sys.argv[0]).name
args = sys.argv[1:]
prompt = sys.stdin.read()
if name == "kimi":
    marker = "Read and follow the complete review request in this file: "
    arg = args[args.index("--prompt") + 1]
    prompt = pathlib.Path(arg[len(marker):]).read_text()
if os.environ.get("FAKE_MUTATE"):
    pathlib.Path("mutated.txt").write_text("bad")
if os.environ.get("FAKE_MUTATE_BRIEF"):
    pathlib.Path(".bx-dev/s/brief.md").write_text("corrupted plan")
if os.environ.get("FAKE_SYMLINK_BRIEF"):
    brief = pathlib.Path(".bx-dev/s/brief.md")
    target = brief.with_name("brief-provider-target.md")
    target.write_bytes(brief.read_bytes())
    brief.unlink()
    brief.symlink_to(target.name)
if os.environ.get("FAKE_CHMOD_BRIEF"):
    brief = pathlib.Path(".bx-dev/s/brief.md")
    brief.chmod(brief.stat().st_mode ^ 0o111)
pathlib.Path(os.environ["FAKE_CAPTURE"]).write_text(json.dumps({
    "name": name, "args": args, "prompt": prompt,
    "opencode": os.environ.get("OPENCODE_CONFIG_CONTENT"),
    "opencode_data_home": os.environ.get("XDG_DATA_HOME"),
    "kimi_effort": os.environ.get("KIMI_MODEL_THINKING_EFFORT")
}))
review = os.environ.get("FAKE_REVIEW", "No findings.")
if name == "claude":
    sid = args[args.index("--resume") + 1] if "--resume" in args else args[args.index("--session-id") + 1]
    print(json.dumps({"session_id": sid, "result": review}))
elif name == "codex":
    sid = os.environ.get("FAKE_SESSION", "codex-thread")
    if "resume" in args:
        sid = args[-2]
    print(json.dumps({"type": "thread.started", "thread_id": sid}))
    print(json.dumps({"type": "item.completed", "item": {"type": "agent_message", "text": review}}))
elif name == "kimi":
    sid = args[args.index("--session") + 1] if "--session" in args else os.environ.get("FAKE_SESSION", "kimi-session")
    print(json.dumps({"role": "meta", "type": "session.resume_hint", "session_id": sid}))
    print(json.dumps({"role": "assistant", "content": review}))
else:
    sid = args[args.index("--session") + 1] if "--session" in args else os.environ.get("FAKE_SESSION", "open-session")
    print(json.dumps({"sessionID": sid, "type": "text", "part": {"type": "text", "text": review}}))
"""
        for name in external_review.AGENTS:
            path = self.bin / name
            path.write_text(self.fake)
            path.chmod(0o755)

    def tearDown(self):
        self.temporary.cleanup()
        for path in (self.capture,):
            path.unlink(missing_ok=True)
        for path in self.bin.iterdir():
            path.unlink()
        self.bin.rmdir()

    def git(self, *args):
        return subprocess.check_output(("git", *args), cwd=self.root, text=True)

    def run_adapter(
        self, agent, *, session_id=None, mutate=False, mutate_brief=False,
        symlink_brief=False, chmod_brief=False, review=None, review_kind=None,
        finding_dispositions=None
    ):
        result_path = self.root / ".bx-dev" / "s" / "external-review" / "r" / "result.json"
        request = {
            "version": 1,
            "agent": agent,
            "base_sha": self.base,
            "head_sha": self.head,
            "task": "change the value",
            "scout": "one-file change",
            "dev_report": "done",
            "qa": "passed",
            "session_id": session_id,
            "result_path": str(result_path),
        }
        if review_kind is not None:
            request["review_kind"] = review_kind
        if finding_dispositions is not None:
            request["finding_dispositions"] = finding_dispositions
        request_dir = Path(tempfile.mkdtemp(prefix="bx-dev-request-"))
        request_dir.chmod(0o700)
        request_path = request_dir / "request.json"
        request_path.write_text(json.dumps(request))
        request_path.chmod(0o600)
        environment = dict(os.environ)
        environment.update(
            {
                "PATH": f"{self.bin}{os.pathsep}{environment['PATH']}",
                "FAKE_CAPTURE": str(self.capture),
                "FAKE_SESSION": session_id or f"{agent}-new",
            }
        )
        if mutate:
            environment["FAKE_MUTATE"] = "1"
        if mutate_brief:
            environment["FAKE_MUTATE_BRIEF"] = "1"
        if symlink_brief:
            environment["FAKE_SYMLINK_BRIEF"] = "1"
        if chmod_brief:
            environment["FAKE_CHMOD_BRIEF"] = "1"
        if review is not None:
            environment["FAKE_REVIEW"] = review
        completed = subprocess.run(
            (sys.executable, str(SCRIPT), "--request-file", str(request_path)),
            cwd=self.root,
            env=environment,
            text=True,
            capture_output=True,
        )
        return completed, result_path, request_path

    def test_all_four_fake_providers_support_fresh_and_resume_without_real_calls(self):
        for agent in external_review.AGENTS:
            with self.subTest(agent=agent):
                fresh, result_path, request_path = self.run_adapter(agent)
                self.assertEqual(0, fresh.returncode, fresh.stdout + fresh.stderr)
                envelope = json.loads(fresh.stdout)
                self.assertEqual("ok", envelope["status"])
                self.assertEqual(agent, envelope["agent"])
                self.assertFalse(envelope["session"]["resumed"])
                self.assertTrue(result_path.is_file())
                self.assertEqual(0o600, stat.S_IMODE(result_path.stat().st_mode))
                self.assertFalse(request_path.exists())
                session_id = envelope["session"]["id"]
                resumed, _, _ = self.run_adapter(agent, session_id=session_id)
                self.assertEqual(0, resumed.returncode, resumed.stdout + resumed.stderr)
                self.assertTrue(json.loads(resumed.stdout)["session"]["resumed"])

    def test_all_four_fake_providers_support_plan_fresh_and_resume(self):
        for agent in external_review.AGENTS:
            with self.subTest(agent=agent):
                fresh, result_path, _ = self.run_adapter(agent, review_kind="plan")
                self.assertEqual(0, fresh.returncode, fresh.stdout + fresh.stderr)
                envelope = json.loads(result_path.read_text())
                self.assertEqual("plan", envelope["review_kind"])
                capture = json.loads(self.capture.read_text())
                self.assertIn("# bx-dev external plan review", capture["prompt"])
                resumed, result_path, _ = self.run_adapter(
                    agent,
                    session_id=envelope["session"]["id"],
                    review_kind="plan",
                )
                self.assertEqual(0, resumed.returncode, resumed.stdout + resumed.stderr)
                self.assertTrue(json.loads(result_path.read_text())["session"]["resumed"])

    def test_second_plan_turn_carries_rejected_disposition_projection(self):
        fresh, result_path, _ = self.run_adapter("codex", review_kind="plan")
        self.assertEqual(0, fresh.returncode, fresh.stdout + fresh.stderr)
        first_result = json.loads(result_path.read_text())
        session_id = first_result["session"]["id"]
        self.assertEqual(
            hashlib.sha256(b"one-file change").hexdigest(),
            first_result["plan_sha256"],
        )
        disposition = {
            "id": "I1/F1",
            "title": "Unrelated migration",
            "status": "rejected_by_user",
            "reason": "The task explicitly excludes migrations.",
        }

        resumed, _, _ = self.run_adapter(
            "codex",
            session_id=session_id,
            review_kind="plan",
            finding_dispositions=[disposition],
        )

        self.assertEqual(0, resumed.returncode, resumed.stdout + resumed.stderr)
        prompt = json.loads(self.capture.read_text())["prompt"]
        self.assertIn(
            "- I1/F1 [rejected_by_user] Unrelated migration: "
            "The task explicitly excludes migrations.",
            prompt,
        )

    def test_plan_mode_retains_mutation_guard(self):
        completed, result_path, _ = self.run_adapter(
            "codex", review_kind="plan", mutate=True
        )
        self.assertNotEqual(0, completed.returncode)
        self.assertEqual(
            "WORKTREE_MUTATED",
            json.loads(result_path.read_text())["error"]["code"],
        )

    def test_plan_mode_restores_brief_mutated_by_provider_before_accepting_result(self):
        brief = self.root / ".bx-dev" / "s" / "brief.md"
        original = brief.read_bytes()

        completed, result_path, _ = self.run_adapter(
            "codex", review_kind="plan", mutate_brief=True
        )

        self.assertNotEqual(0, completed.returncode)
        artifact = json.loads(result_path.read_text())
        self.assertEqual("WORKTREE_MUTATED", artifact["error"]["code"])
        self.assertIn("brief.md", artifact["error"]["message"])
        self.assertEqual(original, brief.read_bytes())

    def test_plan_mode_restores_same_content_symlink_replacement(self):
        brief = self.root / ".bx-dev" / "s" / "brief.md"
        original = brief.read_bytes()
        original_mode = stat.S_IMODE(brief.stat().st_mode)

        completed, result_path, _ = self.run_adapter(
            "codex", review_kind="plan", symlink_brief=True
        )

        self.assertNotEqual(0, completed.returncode)
        self.assertEqual(
            "WORKTREE_MUTATED", json.loads(result_path.read_text())["error"]["code"]
        )
        self.assertFalse(brief.is_symlink())
        self.assertTrue(stat.S_ISREG(brief.stat(follow_symlinks=False).st_mode))
        self.assertEqual(original_mode, stat.S_IMODE(brief.stat().st_mode))
        self.assertEqual(original, brief.read_bytes())

    def test_plan_mode_restores_mode_only_mutation(self):
        brief = self.root / ".bx-dev" / "s" / "brief.md"
        original = brief.read_bytes()
        original_mode = stat.S_IMODE(brief.stat().st_mode)

        completed, result_path, _ = self.run_adapter(
            "codex", review_kind="plan", chmod_brief=True
        )

        self.assertNotEqual(0, completed.returncode)
        self.assertEqual(
            "WORKTREE_MUTATED", json.loads(result_path.read_text())["error"]["code"]
        )
        self.assertTrue(stat.S_ISREG(brief.stat(follow_symlinks=False).st_mode))
        self.assertEqual(original_mode, stat.S_IMODE(brief.stat().st_mode))
        self.assertEqual(original, brief.read_bytes())

    def test_omitted_review_kind_remains_code_mode(self):
        completed, result_path, _ = self.run_adapter("codex")
        self.assertEqual(0, completed.returncode)
        self.assertEqual("code", json.loads(result_path.read_text())["review_kind"])
        self.assertIn(
            "# bx-dev external code review",
            json.loads(self.capture.read_text())["prompt"],
        )

    def test_prompt_transport_and_provider_read_only_controls(self):
        expectations = {
            "claude": ("--disallowed-tools", "Edit,Write,NotebookEdit"),
            "codex": ("--sandbox", "read-only"),
            "kimi": ("--agent-file", str((SKILL_ROOT / "config" / "kimi-review.md").resolve())),
            "opencode": (None, None),
        }
        for agent, pair in expectations.items():
            with self.subTest(agent=agent):
                completed, _, _ = self.run_adapter(agent)
                self.assertEqual(0, completed.returncode)
                capture = json.loads(self.capture.read_text())
                self.assertIn("# bx-dev external code review", capture["prompt"])
                if pair[0] is not None:
                    index = capture["args"].index(pair[0])
                    self.assertEqual(pair[1], capture["args"][index + 1])
                if agent == "opencode":
                    self.assertEqual(
                        {"permission": {"edit": "deny", "write": "deny"}},
                        json.loads(capture["opencode"]),
                    )
                    self.assertIsNone(capture["opencode_data_home"])
                if agent == "kimi":
                    self.assertEqual("high", capture["kimi_effort"])
                    self.assertNotIn("# bx-dev external code review", " ".join(capture["args"]))

    def test_exact_findings_are_persisted_atomically(self):
        review = (
            "## F1 [minor] Boundary\n"
            "Location: app.py:1\n"
            "Problem: Value two is rejected.\n"
            "Evidence: two -> validator -> rejection\n"
            "Recommendation: Accept two."
        )
        completed, result_path, _ = self.run_adapter("codex", review=review)
        self.assertEqual(0, completed.returncode)
        result = json.loads(result_path.read_text())
        self.assertEqual("F1", result["findings"][0]["id"])
        self.assertFalse(list(result_path.parent.glob("*.tmp")))

    def test_all_fake_providers_accept_terminal_no_findings_marker_after_prose(self):
        review = (
            "I reviewed the committed change and found no realistic regression.\n\n"
            "No findings."
        )
        for agent in external_review.AGENTS:
            with self.subTest(agent=agent):
                completed, result_path, _ = self.run_adapter(agent, review=review)
                self.assertEqual(0, completed.returncode, completed.stdout + completed.stderr)
                self.assertEqual([], json.loads(result_path.read_text())["findings"])

    def test_all_fake_providers_accept_exact_no_findings_marker(self):
        for agent in external_review.AGENTS:
            with self.subTest(agent=agent):
                completed, result_path, _ = self.run_adapter(
                    agent, review=" \nNo findings.\n"
                )
                self.assertEqual(0, completed.returncode, completed.stdout + completed.stderr)
                self.assertEqual([], json.loads(result_path.read_text())["findings"])

    def test_all_fake_providers_reject_findings_followed_by_no_findings_marker(self):
        review = (
            "## F1 [minor] Boundary\n"
            "Location: app.py:1\n"
            "Problem: Value two is rejected.\n"
            "Evidence: two -> validator -> rejection\n"
            "Recommendation: Accept two.\n\n"
            "No findings."
        )
        for agent in external_review.AGENTS:
            with self.subTest(agent=agent):
                completed, result_path, _ = self.run_adapter(agent, review=review)
                self.assertNotEqual(0, completed.returncode)
                error = json.loads(result_path.read_text())["error"]
                self.assertEqual("MALFORMED_OUTPUT", error["code"])
                self.assertIn("contradictory", error["message"])

    def test_completed_artifact_remains_authoritative_after_process_status_is_lost(self):
        completed, result_path, _ = self.run_adapter("claude")
        self.assertEqual(0, completed.returncode, completed.stdout + completed.stderr)

        # The persistent reviewer must consume this durable artifact before it
        # interprets a lost/late process result as an uncertain billed turn.
        artifact = json.loads(result_path.read_text())
        self.assertEqual("ok", artifact["status"])
        self.assertEqual("claude", artifact["agent"])
        self.assertTrue(artifact["session"]["id"])
        self.assertEqual(self.head, artifact["head_sha"])

    def test_mutation_guard_fails_closed_and_writes_durable_error_artifact(self):
        completed, result_path, _ = self.run_adapter("codex", mutate=True)
        self.assertNotEqual(0, completed.returncode)
        error = json.loads(completed.stdout)["error"]
        self.assertEqual("WORKTREE_MUTATED", error["code"])
        self.assertEqual(
            "WORKTREE_MUTATED",
            json.loads(result_path.read_text())["error"]["code"],
        )

    def test_session_state_is_excluded_but_unrelated_dirt_and_mutation_are_not(self):
        self.assertFalse((self.root / ".gitignore").exists())
        self.assertTrue((self.root / ".bx-dev" / "s" / "state.json").is_file())

        clean, _, _ = self.run_adapter("codex")
        self.assertEqual(0, clean.returncode, clean.stdout + clean.stderr)
        self.assertTrue(self.capture.is_file(), "fake provider was not reached")

        self.capture.unlink()
        dirty_path = self.root / "unrelated.txt"
        dirty_path.write_text("dirty\n")
        dirty, _, _ = self.run_adapter("codex")
        self.assertNotEqual(0, dirty.returncode)
        self.assertEqual("DIRTY_WORKTREE", json.loads(dirty.stdout)["error"]["code"])
        self.assertFalse(self.capture.exists(), "dirty gate did not block provider")
        dirty_path.unlink()

        mutated, _, _ = self.run_adapter("codex", mutate=True)
        self.assertNotEqual(0, mutated.returncode)
        self.assertEqual(
            "WORKTREE_MUTATED", json.loads(mutated.stdout)["error"]["code"]
        )
        self.assertTrue(self.capture.is_file(), "mutation scenario never reached provider")

    def test_dirty_worktree_fails_before_provider(self):
        (self.root / "dirty.txt").write_text("dirty")
        completed, _, _ = self.run_adapter("codex")
        self.assertNotEqual(0, completed.returncode)
        self.assertEqual("DIRTY_WORKTREE", json.loads(completed.stdout)["error"]["code"])


if __name__ == "__main__":
    unittest.main()
