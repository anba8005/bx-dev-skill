from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).parents[3]
SKILL = ROOT / "skills" / "bx-dev"


class WorkflowContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.skill = (SKILL / "SKILL.md").read_text()
        cls.orchestration = (SKILL / "docs" / "CODEX-ORCHESTRATION.md").read_text()
        cls.protocol = (SKILL / "docs" / "EXTERNAL-REVIEW.md").read_text()
        cls.plan_protocol = (
            SKILL / "docs" / "EXTERNAL-PLAN-REVIEW.md"
        ).read_text()
        cls.worker = (
            SKILL / "templates" / "agents" / "bx-dev-external-reviewer.md"
        ).read_text()
        cls.plan_worker = (
            SKILL / "templates" / "agents" / "bx-dev-external-plan-reviewer.md"
        ).read_text()
        cls.merger = (
            SKILL / "templates" / "agents" / "bx-dev-merger.md"
        ).read_text()
        cls.session_defaults = json.loads(
            (SKILL / "config" / "session-defaults.json").read_text()
        )

    def test_required_project_owned_files_exist(self):
        for relative in (
            "scripts/external_review.py",
            "scripts/live_external_review_smoke.py",
            "scripts/external_review_digest.py",
            "config/external-review-defaults.json",
            "config/session-defaults.json",
            "config/kimi-review.md",
            "docs/EXTERNAL-REVIEW.md",
            "docs/EXTERNAL-PLAN-REVIEW.md",
            "templates/agents/bx-dev-external-reviewer.md",
            "templates/agents/bx-dev-external-plan-reviewer.md",
        ):
            with self.subTest(relative=relative):
                self.assertTrue((SKILL / relative).is_file())
        combined = self.skill + self.protocol + self.worker
        self.assertNotIn("/.codex/skills/external-review", combined)
        self.assertNotIn("import external_review", combined)

    def test_external_plan_review_is_exact_on_demand_approval_pause_command(self):
        combined = self.skill + self.plan_protocol
        for text in (
            "external plan review [--agent claude|codex|kimi|opencode]",
            "[--model MODEL] [--effort LEVEL] [--auto-approve]",
            'current_task.status == "awaiting_plan_approval"',
            "plan_approve == true",
            "before SCOUT",
            "after implementation",
            "one-shot",
            "never sets a session flag",
        ):
            with self.subTest(text=text):
                self.assertIn(text, combined)

    def test_plan_review_has_isolated_persistent_roles_and_no_commit_loop(self):
        combined = self.skill + self.plan_protocol + self.plan_worker
        for text in (
            "external_plan_reviewer",
            "external_plan_review_dev",
            "external_plan_review_run",
            'review_kind:"plan"',
            "MODE: SCOUT_ONLY",
            "complete replacement",
            "ordinary explicit plan-approval pause",
        ):
            with self.subTest(text=text):
                self.assertIn(text, combined)
        self.assertIn("no commit handshake", self.plan_protocol)
        self.assertIn("Never run QA", self.plan_worker)

    def test_plan_auto_mode_never_approves_implementation_and_caps_turns(self):
        combined = self.skill + self.plan_protocol + self.plan_worker
        self.assertIn("only independently verified `fix`", combined)
        self.assertIn("Before automatic provider turn 11", combined)
        self.assertIn("separate explicit `go`", combined)
        self.assertIn("never start implementation", combined)

    def test_plan_rejected_findings_are_carried_and_deduplicated_within_run(self):
        combined = self.plan_protocol + self.plan_worker
        for text in (
            "rejected_by_user",
            "rejected_by_verifier",
            "fingerprint",
            "supplies the minimized ledger",
            "materially new evidence",
            "scoped to the current run",
        ):
            with self.subTest(text=text):
                self.assertIn(text, combined)

    def test_plan_failure_preserves_latest_report_without_automatic_retry(self):
        combined = self.skill + self.plan_protocol + self.plan_worker
        for text in (
            "latest valid `brief.md`",
            "uncertain_external_turn",
            "may already have been billed",
            "no automatic retry",
            "new explicit command",
            "Consume a complete durable result once",
        ):
            with self.subTest(text=text):
                self.assertIn(text, combined)

    def test_revised_plan_digest_allows_second_independent_manual_review(self):
        for content in (self.skill, self.plan_protocol, self.plan_worker):
            with self.subTest(document=content[:40]):
                self.assertIn(
                    "external_plan_review_run.brief_digest", content
                )
                self.assertIn("current_task.brief_digest", content)

        self.assertIn(
            "together in one atomic state transition", self.skill
        )
        self.assertIn("must never be updated separately", self.plan_protocol)
        self.assertIn(
            "Do not update those digest fields separately", self.plan_worker
        )
        self.assertIn("second independent", self.skill)
        self.assertIn("manual `external plan review`", self.skill)
        self.assertIn("second independent", self.plan_protocol)
        self.assertIn("manual `external plan review`", self.plan_protocol)
        self.assertIn(
            '"revisions": 0, "brief_digest": .current_task.brief_digest',
            self.skill,
        )

    def test_recovery_reconciles_both_revised_plan_digests_atomically(self):
        recovery = self.skill[self.skill.index("## Recovery") :]
        for content in (recovery, self.plan_protocol, self.plan_worker):
            with self.subTest(document=content[:40]):
                self.assertIn(
                    "external_plan_review_run.brief_digest", content
                )
                self.assertIn("current_task.brief_digest", content)
                self.assertIn("atomic", content)

    def test_unavailable_plan_reviewer_recovers_saved_approval_pause_artifact_first(
        self,
    ):
        recovery = self.skill[self.skill.index("## Recovery") :]
        combined = recovery + self.plan_protocol + self.plan_worker
        for text in (
            "RECOVERY_MODE: ARTIFACT_FIRST",
            "saved `AWAITING_USER`",
            "saved `USER_RESPONSE`",
            "without a provider call",
            "external-plan-reviewer-recovery",
            ".teammates.external_plan_reviewer = $name",
            '"role": "external_plan_reviewer", "status": "running"',
            '.waiting_for = "external_plan_reviewer"',
            "before calling `wait_agent`",
        ):
            with self.subTest(text=text):
                self.assertIn(text, combined)

        self.assertIn("pending_user_response", self.skill)
        self.assertIn(
            "same run id, selectors, state path, and artifact directory",
            combined,
        )
        self.assertIn("not merely timed out", combined)

    def test_unavailable_plan_reviewer_consumes_complete_result_before_provider(
        self,
    ):
        recovery = self.skill[self.skill.index("## Recovery") :]
        combined = recovery + self.plan_protocol + self.plan_worker
        for text in (
            "complete unused result",
            "exact durable `intent.json.result_path`",
            "must not invoke the provider",
            "completed revision artifact",
            "future external turn is actually required",
            "same provider session metadata",
            "`in_progress` intent without a complete result",
            "`uncertain_external_turn`",
        ):
            with self.subTest(text=text):
                self.assertIn(text, combined)

    def test_active_plan_review_blocks_push_and_normal_exit(self):
        push = self.skill[self.skill.index("## Push Command") :]
        push = push[: push.index("## Exit Command")]
        normal_exit = self.skill[self.skill.index("## Exit Command") :]
        normal_exit = normal_exit[: normal_exit.index("### Force-exit escape hatch")]
        for section in (push, normal_exit):
            with self.subTest(section=section[:20]):
                self.assertIn("external_plan_review_run", section)
                self.assertIn("`running` or `awaiting_user`", section)
                self.assertIn("external_plan_reviewer", section)
                self.assertIn("external_plan_review_user", section)
                self.assertIn("block", section.lower())

    def test_new_task_gate_only_blocks_unresolved_plan_review_statuses(self):
        task_loop = self.skill[self.skill.index("## Task Loop") :]
        task_gate = task_loop[: task_loop.index("### Step 2: Spawn Dev")]
        for text in (
            "external_plan_review_run",
            "`running` or `awaiting_user`",
            "external_plan_reviewer",
            "external_plan_review_user",
            "terminal outcomes",
            "non-gating history",
        ):
            with self.subTest(text=text):
                self.assertIn(text, task_gate)
        self.assertIn(
            "failed, or uncertain states block a new task",
            task_gate,
        )
        self.assertNotIn(
            "no unresolved `external_review_run` or\n"
            "`external_plan_review_run`",
            task_gate,
        )

    def test_force_exit_closes_live_plan_reviewer_before_teardown(self):
        force_exit = self.skill[self.skill.index("### Force-exit escape hatch") :]
        force_exit = force_exit[: force_exit.index("---\n\n## Recovery")]
        close = force_exit.index("close_agent(target=<agent_id>)")
        teardown = force_exit.index("Run Steps 4-9 directly")
        self.assertLess(close, teardown)
        self.assertIn("codex_agents.external_plan_reviewer.agent_id", force_exit)
        self.assertIn("teammates.external_plan_reviewer", force_exit)
        self.assertIn("teammates.external_plan_review_dev", force_exit)
        self.assertIn("state deletion", force_exit)

    def test_base_branch_is_configurable_and_persisted_for_all_git_workflows(
        self,
    ):
        self.assertEqual({"base_branch": "main"}, self.session_defaults)

        for text in (
            "`--base-branch NAME`",
            "`skill_root` is the absolute directory containing this active bx-dev",
            "`SKILL.md`, obtained from the loaded skill's metadata at activation.",
            'session_defaults_path="${skill_root}/config/session-defaults.json"',
            '"$session_defaults_path"',
            '--arg base_branch "$base_branch"',
            'base_branch=$(jq -er \'.base_branch | strings | select(length > 0)\'',
            'git check-ref-format --branch "$base_branch"',
            'refs/remotes/origin/${base_branch}',
            'git checkout -b "$session_branch" "origin/${base_branch}"',
            '--base "${base_branch}"',
            'git pull origin "${base_branch}" --ff-only',
            'git checkout "${base_branch}" && git pull origin "${base_branch}"',
            'git reset --hard "origin/${base_branch}"',
            "Recovered session state is missing base_branch; cannot safely resume.",
        ):
            with self.subTest(text=text):
                self.assertIn(text, self.skill)

        self.assertNotIn(
            "  config/session-defaults.json) || {",
            self.skill,
        )
        self.assertNotIn("origin/dev", self.skill)
        self.assertNotIn("--base dev", self.skill)
        self.assertIn('"target_branch": "<configured-base-branch>"', self.merger)

    def test_initial_state_json_escapes_a_valid_base_branch_with_quotes(self):
        initialization = re.search(
            r'(?P<command>SESSION_ID="\$\{session_id:-\$\(date \+%Y%m%d-%H%M%S\)\}"\n'
            r'.*?^```)',
            self.skill,
            re.MULTILINE | re.DOTALL,
        )
        self.assertIsNotNone(initialization)
        command = initialization.group("command").removesuffix("```")

        with tempfile.TemporaryDirectory() as temporary:
            result = subprocess.run(
                ("bash", "-c", command),
                cwd=temporary,
                env={
                    "PATH": "/usr/bin:/bin",
                    "session_id": "test-session",
                    "session_branch": "adhoc/test",
                    "base_branch": 'release/"quoted"',
                    "topic": 'quoted "topic"',
                    "project": "project",
                    "mode": "team",
                    "solo": "false",
                    "careful": "false",
                    "no_review": "false",
                    "plan_approve": "true",
                    "squash_on_push": "true",
                    "external_review": "false",
                    "external_auto_approve": "false",
                    "external_agent": "codex",
                    "external_model": "gpt-5.6-sol",
                    "external_effort": "medium",
                    "dev_server_url": "",
                },
                text=True,
                capture_output=True,
            )
            self.assertEqual(result.stderr, "", result.stderr)
            self.assertEqual(result.returncode, 0, result.stdout)
            state = json.loads(
                (Path(temporary) / ".bx-dev" / "test-session" / "state.json").read_text()
            )

        self.assertEqual('release/"quoted"', state["base_branch"])
        self.assertEqual('quoted "topic"', state["topic"])

    def test_startup_and_command_grammar_and_solo_rejection_are_documented(self):
        for text in (
            "--external-review",
            "--agent",
            "--model",
            "--effort",
            "--auto-approve",
            "external review",
            "incompatible with `--solo`",
        ):
            self.assertIn(text, self.skill + self.protocol)

    def test_external_review_occurs_after_commit_and_initial_qa(self):
        order = self.protocol.index(
            "normal task\n+commit".replace("+", "")
        )
        qa = self.protocol.index("initial `--careful` QA")
        external = self.protocol.index("optional external review")
        self.assertLess(order, qa)
        self.assertLess(qa, external)

    def test_review_clean_gate_excludes_only_session_state_without_ignore_edits(self):
        combined = self.skill + self.protocol + self.worker
        for text in (
            ":(exclude).bx-dev",
            ":(exclude).bx-dev/**",
            "Do not modify `.gitignore`, `.git/info/exclude`, or tracked",
            "Any status outside `.bx-dev/` blocks entry.",
        ):
            with self.subTest(text=text):
                self.assertIn(text, combined)

    def test_no_external_review_completion_supports_on_demand_clean_head_gate(self):
        promotion = re.search(
            r"# NO_EXTERNAL_REVIEW_PROMOTION\n"
            r"jq '(?P<filter>.*?)' \\\n"
            r"  \.bx-dev/<session-id>/state\.json",
            self.skill,
            re.DOTALL,
        )
        self.assertIsNotNone(promotion)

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
            (root / "feature.py").write_text("enabled = True\n")
            subprocess.run(("git", "add", "feature.py"), cwd=root, check=True)
            subprocess.run(
                ("git", "commit", "-qm", "feat(dev): add feature"),
                cwd=root,
                check=True,
            )
            head = subprocess.run(
                ("git", "rev-parse", "HEAD"),
                cwd=root,
                text=True,
                capture_output=True,
                check=True,
            ).stdout.strip()
            state = {
                "current_task": {
                    "task_number": 1,
                    "request": "add feature",
                    "base_sha": "b" * 40,
                    "head_sha": head,
                    "changed_paths": ["feature.py"],
                    "qa": "not_run",
                },
                "last_task": None,
            }
            completed = subprocess.run(
                ("jq", promotion.group("filter")),
                input=json.dumps(state),
                text=True,
                capture_output=True,
                check=True,
            )
            promoted = json.loads(completed.stdout)

            self.assertIsNone(promoted["current_task"])
            self.assertEqual(head, promoted["last_task"]["head_sha"])
            self.assertEqual(head, promoted["last_task"]["normal_head_sha"])
            self.assertEqual(head, promoted["last_task"]["final_head_sha"])
            self.assertEqual(
                "not_run", promoted["last_task"]["external_review_outcome"]
            )
            self.assertEqual([], promoted["last_task"]["remediation_commits"])
            clean_status = subprocess.run(
                ("git", "status", "--porcelain"),
                cwd=root,
                text=True,
                capture_output=True,
                check=True,
            ).stdout
            self.assertEqual("", clean_status)
            # This is the exact between-task on-demand clean-HEAD gate.
            self.assertEqual(
                subprocess.run(
                    ("git", "rev-parse", "HEAD"),
                    cwd=root,
                    text=True,
                    capture_output=True,
                    check=True,
                ).stdout.strip(),
                promoted["last_task"]["final_head_sha"],
            )

        missing_head = subprocess.run(
            ("jq", promotion.group("filter")),
            input=json.dumps({"current_task": {"task_number": 1}, "last_task": None}),
            text=True,
            capture_output=True,
        )
        self.assertNotEqual(0, missing_head.returncode)

    def test_on_demand_review_after_remediation_uses_final_head_and_original_base(self):
        reconstruction = re.search(
            r"# ON_DEMAND_EXTERNAL_REVIEW_RECONSTRUCTION\n"
            r"jq '(?P<filter>.*?)' \\\n"
            r"  \.bx-dev/<session-id>/state\.json",
            self.skill,
            re.DOTALL,
        )
        self.assertIsNotNone(reconstruction)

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
            (root / "feature.py").write_text("value = 1\n")
            subprocess.run(("git", "add", "feature.py"), cwd=root, check=True)
            subprocess.run(("git", "commit", "-qm", "base"), cwd=root, check=True)
            base = subprocess.check_output(
                ("git", "rev-parse", "HEAD"), cwd=root, text=True
            ).strip()

            (root / "feature.py").write_text("value = 2\n")
            subprocess.run(
                ("git", "commit", "-qam", "feat(dev): update feature"),
                cwd=root,
                check=True,
            )
            normal = subprocess.check_output(
                ("git", "rev-parse", "HEAD"), cwd=root, text=True
            ).strip()

            (root / "review_fix.py").write_text("fixed = True\n")
            subprocess.run(("git", "add", "review_fix.py"), cwd=root, check=True)
            subprocess.run(
                ("git", "commit", "-qm", "fix(dev): address review"),
                cwd=root,
                check=True,
            )
            final = subprocess.check_output(
                ("git", "rev-parse", "HEAD"), cwd=root, text=True
            ).strip()

            state = {
                "current_task": None,
                "last_task": {
                    "task_number": 1,
                    "request": "update feature",
                    "base_sha": base,
                    "head_sha": normal,
                    "normal_head_sha": normal,
                    "final_head_sha": final,
                    "changed_paths": ["feature.py"],
                    "qa": "passed",
                    "external_review_outcome": "converged",
                    "remediation_commits": [final],
                },
            }
            completed = subprocess.run(
                ("jq", reconstruction.group("filter")),
                input=json.dumps(state),
                text=True,
                capture_output=True,
                check=True,
            )
            reconstructed = json.loads(completed.stdout)
            current = reconstructed["current_task"]

            self.assertEqual(final, current["head_sha"])
            self.assertEqual(normal, current["normal_head_sha"])
            self.assertEqual(base, current["base_sha"])
            self.assertEqual([final], current["remediation_commits"])
            self.assertNotIn("final_head_sha", current)
            self.assertNotIn("external_review_outcome", current)
            self.assertEqual(state["last_task"], reconstructed["last_task"])
            self.assertIn(
                '"remediation_commits": (.current_task.remediation_commits // [])',
                self.skill,
            )
            self.assertIn(
                "Both terminal promotions retain the\n"
                "immutable `normal_head_sha` and accumulated `remediation_commits`",
                self.protocol,
            )
            self.assertEqual(
                final,
                subprocess.check_output(
                    ("git", "rev-parse", "HEAD"), cwd=root, text=True
                ).strip(),
            )
            changed = subprocess.check_output(
                ("git", "diff", "--name-only", f"{base}..{current['head_sha']}"),
                cwd=root,
                text=True,
            ).splitlines()
            self.assertEqual(["feature.py", "review_fix.py"], sorted(changed))

    def test_terminal_paths_share_final_head_naming(self):
        combined = self.skill + self.protocol
        for mapping in (
            "`last_task.final_head_sha = current_task.head_sha`",
            "`last_task.final_head_sha = HEAD`",
            "`last_task.final_head_sha = resolved_head`",
        ):
            with self.subTest(mapping=mapping):
                self.assertIn(mapping, combined)

    def test_persistent_worker_and_fresh_dev_exception_are_explicit(self):
        combined = self.skill + self.orchestration + self.worker
        self.assertIn("persistent `external_reviewer`", combined)
        self.assertIn("explicit exception", combined)
        self.assertIn("fresh single-shot Dev", combined)
        self.assertIn("Never reuse a Dev", combined)

    def test_lead_receives_only_compact_protocol(self):
        for text in ("AWAITING_USER", "COMMIT_REQUEST", "COMMIT_RESULT", "COMPLETE"):
            self.assertIn(text, self.worker)
        self.assertIn("Lead must never run the adapter", self.worker)
        self.assertIn("Do not include raw Problem/Evidence/Recommendation", self.worker)

    def test_external_result_artifact_is_the_durable_turn_correlation_key(self):
        combined = self.protocol + self.worker
        for text in (
            "exact absolute `result_path`",
            "before interpreting the adapter process status",
            "result_consumed",
            "process result arrives late or is lost",
            "sandbox_permissions: require_escalated",
            "host permission prompt",
            "Live CLI smoke test (manual, billable)",
        ):
            with self.subTest(text=text):
                self.assertIn(text, combined)

    def test_manual_auto_cap_and_one_commit_per_batch(self):
        combined = self.skill + self.protocol + self.worker
        self.assertIn("Manual approval is default", combined)
        self.assertIn("independently verified `fix`", combined)
        self.assertIn("Before automatic turn 11", combined)
        self.assertIn("one new commit without `--amend`", combined)
        self.assertIn("re-reviews", combined)

    def test_agent_switch_resets_omitted_selectors_for_plain_and_retry(self):
        combined = self.skill + self.protocol
        for text in (
            "With no command `--agent`",
            "With command `--agent A` different from the inherited agent",
            "can never inherit a Codex model or effort",
            "changing `--agent` resets each omitted",
            "new CLI's bundled default",
        ):
            with self.subTest(text=text):
                self.assertIn(text, combined)

    def test_every_on_demand_command_is_manual_unless_explicit(self):
        combined = self.skill + self.protocol
        self.assertIn(
            "Every on-demand invocation is manual unless that exact command",
            combined,
        )
        self.assertIn(
            "including `external review retry`, is manual unless that exact",
            combined,
        )
        self.assertIn("retry never inherits auto", combined)
        self.assertIn("`auto_approve:false`", combined)
        self.assertIn("A retry state always records", combined)

    def test_pause_envelopes_use_live_message_channel_not_final_response(self):
        combined = self.skill + self.orchestration + self.protocol + self.worker
        for text in (
            "live Codex `send_message` channel",
            "`wait_agent` mailbox loop",
            "run id and request id",
            "Exact duplicate",
            "Only `COMPLETE`, `FAILED`, or `CANCELLED`",
            "canonical task name",
        ):
            with self.subTest(text=text):
                self.assertIn(text, combined)
        self.assertIn(
            '"type":"USER_RESPONSE","run_id":"<run-id>","request_id":1',
            self.worker,
        )
        self.assertIn('"type": "COMMIT_RESULT",\n  "run_id": "<run-id>"', self.worker)
        self.assertIn('send_message(target="{lead_task}"', self.worker)
        self.assertIn('"task_name": $task_name', self.skill)
        self.assertNotIn("For a user pause, return only:", self.worker)
        self.assertNotIn("After verified Dev changes, return only:", self.worker)

    def test_no_repeated_qa_inside_remediation_loop(self):
        self.assertIn(
            "Do not rerun built-in reviewers or QA inside this loop", self.worker
        )
        self.assertIn("There is no built-in reviewer or QA rerun", self.protocol)

    def test_state_waiting_recovery_and_cleanup_contracts_are_present(self):
        combined = self.skill + self.protocol
        for text in (
            "external_reviewer",
            "external_review_dev",
            "external_review_user",
            "external_review_commit",
            "uncertain_external_turn",
            "never automatically retried",
            "blocks a new task, push",
            "deletes private artifacts",
        ):
            self.assertIn(text, combined)

    def test_failed_run_resolution_commands_and_transitions_are_explicit(self):
        combined = self.skill + self.protocol + self.worker
        for text in (
            "external review retry",
            "external review skip",
            "external review cancel",
            '`status:"skipped"`',
            '`status:"cancelled"`',
            "supersedes_run_id",
            "provider_session_id` is reset to null",
            "retains `current_task`",
            '`waiting_for == ""` and `external_review_run.status`',
            "may create a second billable turn",
            "never reuses the failed worker or provider session",
        ):
            with self.subTest(text=text):
                self.assertIn(text, combined)

    def test_untracked_file_digest_detects_content_and_mode_races(self):
        script = SKILL / "scripts" / "external_review_digest.py"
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
            (root / "tracked.txt").write_text("base\n")
            subprocess.run(("git", "add", "tracked.txt"), cwd=root, check=True)
            subprocess.run(("git", "commit", "-qm", "base"), cwd=root, check=True)

            approved = root / "new-review-fix.sh"
            approved.write_text("#!/bin/sh\necho fixed\n")
            approved.chmod(0o644)

            def digest(source: str) -> str:
                completed = subprocess.run(
                    (
                        sys.executable,
                        str(script),
                        "--repo",
                        str(root),
                        "--source",
                        source,
                        "--path",
                        approved.name,
                    ),
                    text=True,
                    capture_output=True,
                    check=True,
                )
                return json.loads(completed.stdout)["digest"]

            verified = digest("worktree")
            approved.write_text("#!/bin/sh\necho changed-after-verification\n")
            self.assertNotEqual(verified, digest("worktree"))

            approved.write_text("#!/bin/sh\necho fixed\n")
            approved.chmod(0o755)
            self.assertNotEqual(verified, digest("worktree"))

            approved.chmod(0o644)
            self.assertEqual(verified, digest("worktree"))
            subprocess.run(("git", "add", approved.name), cwd=root, check=True)
            self.assertEqual(verified, digest("index"))

    def test_digest_matches_git_eol_and_file_mode_normalization(self):
        script = SKILL / "scripts" / "external_review_digest.py"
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
            (root / ".gitattributes").write_text("* text=auto\n")
            tracked = root / "tracked.sh"
            tracked.write_bytes(b"#!/bin/sh\necho base\n")
            tracked.chmod(0o755)
            subprocess.run(
                ("git", "add", ".gitattributes", tracked.name),
                cwd=root,
                check=True,
            )
            subprocess.run(("git", "commit", "-qm", "base"), cwd=root, check=True)
            subprocess.run(
                ("git", "config", "core.fileMode", "false"),
                cwd=root,
                check=True,
            )

            tracked.write_bytes(b"#!/bin/sh\r\necho fixed\r\n")
            tracked.chmod(0o644)

            def digest(source: str, path: str = tracked.name) -> str:
                completed = subprocess.run(
                    (
                        sys.executable,
                        str(script),
                        "--repo",
                        str(root),
                        "--source",
                        source,
                        "--path",
                        path,
                    ),
                    text=True,
                    capture_output=True,
                    check=True,
                )
                return json.loads(completed.stdout)["digest"]

            verified = digest("worktree")
            subprocess.run(("git", "add", tracked.name), cwd=root, check=True)
            self.assertEqual(verified, digest("worktree"))
            self.assertEqual(verified, digest("index"))

            new_file = root / "new.sh"
            new_file.write_bytes(b"#!/bin/sh\r\necho new\r\n")
            new_file.chmod(0o755)
            new_verified = digest("worktree", new_file.name)
            subprocess.run(("git", "add", new_file.name), cwd=root, check=True)
            staged = subprocess.run(
                ("git", "ls-files", "--stage", "--", new_file.name),
                cwd=root,
                text=True,
                capture_output=True,
                check=True,
            ).stdout
            self.assertTrue(staged.startswith("100644 "))
            self.assertEqual(new_verified, digest("worktree", new_file.name))
            self.assertEqual(new_verified, digest("index", new_file.name))

    def test_commit_result_advances_review_head_and_remediation_lists(self):
        for text in (
            "`external_review_run.reviewed_head` and `current_task.head_sha`",
            "`external_review_run.remediation_commits` and",
            "`current_task.remediation_commits`",
            "append that SHA exactly once",
        ):
            with self.subTest(text=text):
                self.assertIn(text, self.skill)

    def test_task_entry_records_the_consumed_base_sha_key(self):
        task_entry = self.skill[self.skill.index("## Task Loop") :]
        task_entry = task_entry[: task_entry.index("### Step 2: Spawn Dev")]
        self.assertIn("`base_sha=$(git rev-parse HEAD)`", task_entry)
        self.assertNotIn("`task_base_sha=$(git rev-parse HEAD)`", task_entry)

    def test_defaults_have_exact_supported_agents(self):
        defaults = json.loads(
            (SKILL / "config" / "external-review-defaults.json").read_text()
        )
        self.assertEqual("codex", defaults["default_agent"])
        self.assertEqual(
            {"claude", "codex", "kimi", "opencode"}, set(defaults["agents"])
        )

    def test_english_and_russian_readmes_cover_public_feature(self):
        english = (ROOT / "README.md").read_text()
        russian = (ROOT / "README.ru.md").read_text()
        for content in (english, russian):
            for text in (
                "--external-review",
                "external review",
                "--agent",
                "--model",
                "--effort",
                "--auto-approve",
            ):
                self.assertIn(text, content)
            self.assertIn("external plan review", content)


if __name__ == "__main__":
    unittest.main()
