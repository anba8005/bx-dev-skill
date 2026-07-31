# Codex Orchestration Runtime

This document is the authoritative runtime contract for bx-codex. It has
precedence over any legacy Claude Agent Teams wording in copied bx files.

## Explicit Sub-Agent Consent

When a user invokes a bx-codex workflow that is described as multi-agent,
team-based, orchestrated, or role-based, that invocation is explicit consent to
use Codex sub-agents for the workflow.

Use solo execution only when the workflow has a documented solo flag and the
user requested it, for example `--solo`.

## Runtime Mapping

| Legacy Claude term | Codex runtime meaning |
|---|---|
| `TeamCreate` / team name | Logical session state only; no Codex tool. |
| `Task(... team_name=..., prompt=...)` | Natural-language spawn of a fresh Codex sub-agent with a role prompt and task brief. |
| `SendMessage(to=..., message=...)` | `send_message` only when that exact Codex agent is still live/running; completed, closed, missing, or stale agents require spawning a fresh role with the full relevant context. |
| `WaitNextSendMessage` / "wait for SendMessage" | `wait_agent`. |
| `TaskList` / `TaskUpdate` | Lead uses `update_plan`; workers include checklist/status in their final report. |
| `shutdown_request` | `close_agent` after the final response, plus state cleanup. |
| teammate name | Logical role label mapped to a Codex `agent_id`. |

Do not attempt to call Claude-only tools. They are prose artifacts from the
source plugin, not available tools in Codex. Public bx-codex instructions use
natural-language spawn requests, for example "Spawn the QA subagent with the
following input: ...". Lower-level names such as `spawn_agent`, `wait_agent`,
`send_message`, and `close_agent` are runtime concepts, not literal syntax the
public instructions require users or Lead to type.

## Lead Contract

Lead orchestrates and does not perform teammate work in team mode.

- Lead may inspect state, tracker payloads, git metadata, and role templates to
  route work.
- Lead may run deterministic orchestration commands and gates: `git status`,
  `git diff --stat`, branch/PR probes, configured test commands, lint/build
  commands, and smoke commands needed to decide the next workflow step.
- Lead does not implement code, perform semantic code review, or conduct
  acceptance QA in team mode.
- Lead uses natural-language spawn requests to create role workers.
- Lead uses `send_message` only for agents that are still live.
- Lead uses `wait_agent` as the only wait primitive.
- Lead uses `close_agent` after consuming every final response and then clears
  the logical role state.
- Lead uses `update_plan` for user-visible workflow progress.
- Lead records Codex agent ids in state whenever a role is spawned.

**Spawn lifecycle rule:** every spawn step for Dev, reviewers, QA, Merger, and
helper roles must persist the returned id before waiting:

```json
{
  "codex_agents": {
    "<role>": {
      "agent_id": "agent_...",
      "role": "<role>",
      "status": "running"
    }
  }
}
```

Only after this state write may Lead call `wait_agent` for that role. After the
final response is consumed, Lead must persist the report, call
`close_agent(target=<agent_id>)`, set `status` to `"closed"`, and clear the
matching `teammates.<role>` slot.

**Hard lifecycle rule:** every sub-agent must be closed after its terminal
final response. Dev, QA, reviewers, mergers, operators, and analysts all follow
the same sequence: `wait_agent` or consume a late final notification → persist
the report → `close_agent(target=<agent_id>)` → mark state closed → clear the
teammate slot. The optional task-scoped `external_reviewer` and
`external_plan_reviewer` are the persistent-turn exceptions. Their
`AWAITING_USER` (and code review's `COMMIT_REQUEST`) messages are pauses, not
terminal responses. Keep the exact id live across those pauses and close it
immediately after `COMPLETE`, `FAILED`, or `CANCELLED`. See
`EXTERNAL-REVIEW.md` and `EXTERNAL-PLAN-REVIEW.md`.

`FAILED` closes the persistent worker but does not complete the task: Lead
retains `current_task` and the failed/uncertain run gate even though
`waiting_for` is empty. Only the exact `external review retry|skip|cancel`
commands in `EXTERNAL-REVIEW.md` resolve that state. Retry always spawns a
fresh reviewer and starts a fresh provider session; it never resurrects the
closed worker or automatically repeats an uncertain/billable turn.

State files that already contain `teammates` remain valid, but bx-codex must add
or maintain a `codex_agents` object for actual Codex runtime ids:

```json
{
  "teammates": {
    "dev": "dev-1",
    "qa": "qa-1"
  },
  "codex_agents": {
    "dev": {
      "agent_id": "agent_123",
      "role": "dev",
      "status": "running",
      "feature_id": "BXP-3"
    },
    "qa": {
      "agent_id": "agent_456",
      "role": "qa",
      "status": "closed",
      "feature_id": "BXP-3"
    }
  }
}
```

If a completed, closed, missing, or stale agent needs more work, spawn a fresh
agent with the relevant state/context instead of pretending the old panel is
persistent. If a running live agent needs a correction before it has returned a
final response, Lead may use `send_message` and then continue waiting for that
same recorded `agent_id`.

The explicit `external_reviewer` exception is genuinely persistent while its
task workflow is active. Its `AWAITING_USER` and `COMMIT_REQUEST` pause
envelopes travel through the live `send_message` channel; they are not final
responses. The reviewer sends the compact envelope to Lead and stays alive in a
`wait_agent` mailbox loop. Lead consumes the queued message, persists its
run-scoped request id, and sends a matching `USER_RESPONSE` or `COMMIT_RESULT`
back to that same live worker's recorded canonical task name with
`send_message`. The reviewer receives Lead's canonical task name in its spawn
brief and uses it as the target for worker-to-Lead messages; neither side
guesses a target from a display label. Both sides wait again after timeouts.
Only `COMPLETE`, `FAILED`, and `CANCELLED` are terminal final
responses. The reviewer, not Lead, spawns and closes a fresh nested Dev for
each approved batch. Lead never runs the external adapter, reads its raw
finding artifacts, or performs their semantic assessment.

If Lead is interrupted at a pause, it reconciles queued messages and the
persisted `run_id`/`request_id` before waiting or replying. Exact duplicate
correlated replies are idempotent; stale or mismatched replies leave the same
pause active. Lead never respawns a still-live persistent reviewer.

The plan reviewer uses the same live correlated mailbox but has no commit
handshake. It owns an isolated `external_plan_review_run`, launches the adapter
with `review_kind:"plan"`, and spawns a fresh SCOUT_ONLY Dev for each approved
revision batch. It may atomically replace only the current Scout Report after
structure/digest verification; it cannot edit source or approve implementation.
Completion returns Lead to the ordinary explicit plan-approval pause.

If runtime inspection proves that the persistent plan reviewer is unavailable — not
merely timed out — Lead must not take over raw-artifact interpretation. Lead
spawns one fresh worker from the same plan-review template with
`RECOVERY_MODE: ARTIFACT_FIRST`, the same run id, selectors, state path, and artifact directory,
and the recorded provider-session metadata. After spawn returns, Lead records
the replacement id, running role, logical recovery name, prior id, and
`waiting_for="external_plan_reviewer"` atomically before calling `wait_agent`.
The recovery worker first replays a saved `AWAITING_USER` pause or consumes its
saved `USER_RESPONSE`, consumes a complete unused result, and reconciles any
completed revision artifact, all without a provider call. It must not invoke
the provider until a future external turn is actually required; only then may
it reuse the same provider session metadata. An `in_progress` intent without a
complete result is uncertain and is never retried automatically.

## Spawn Policy

Use the Codex agent type that matches the role:

| bx role | Codex agent type | Write scope |
|---|---|---|
| Dev | `worker` | Owns implementation files for the assigned story/task. |
| QA | `worker` | Read-only by default; may write report artifacts only if asked. |
| Bug Reviewer | `worker` | Read-only. |
| Security Reviewer | `worker` | Read-only. |
| Compliance Reviewer | `worker` | Read-only. |
| Validator | `worker` or `explorer` | Read-only. |
| Test Failure Analyst | `worker` or `explorer` | Read-only. |
| Merger | `worker` | Owns merge/rebase/PR operations only. |
| Operator | `worker` | Communication only unless explicitly delegated. |
| External Reviewer | `worker` | Persistent for one task; external-review artifacts only, project source read-only. |
| External Review Dev | `worker` | Fresh per remediation batch; source edits/tests only, never Git commits. |
| External Plan Reviewer | `worker` | Persistent for one command; private plan-review artifacts and verified Scout replacement only. |
| External Plan Review Dev | `worker` | Fresh per revision batch; returns a full Scout Report and edits no files. |

Every spawned worker prompt must include:

- The substituted role template.
- The concrete task brief.
- The role's write ownership or read-only constraint.
- A warning that other agents may be working in parallel and the worker must not
  revert unrelated changes.

## Report Contract

Legacy role templates often say "report via SendMessage". In Codex this means:
return the same structured payload in the agent final response.

Every role final response should include:

```text
Status: DONE | BLOCKED | NEEDS_LEAD_INPUT | FAILED
Summary:
Files changed:
Files read:
Verification:
Findings:
Blockers:
Next input needed:
```

Keep the existing bx-specific verdict fields inside `Findings` or `Summary`
when a template requires them, for example `ALL_PASS`, `PARTIAL`, `BLOCKER`,
`MAJOR`, `MINOR`, `CONFIRMED`, or `REJECTED`.

## Waiting And Liveness

`waiting_for` remains useful as state and recovery metadata. Before waiting for
agents, set it to the logical role name, then call `wait_agent` with the actual
Codex agent ids from `codex_agents`. Clear `waiting_for` after receiving final
responses.

Codex does **not** guarantee that a completed sub-agent panel disappears on its
own. Treat final-response handling as a three-step transaction:

1. Persist the report and any derived state.
2. Call `close_agent(target=<agent_id>)`.
3. Mark `codex_agents.<role>.status = "closed"` and clear
   `teammates.<role>`.

This applies even when the final response arrived through a late notification
after the main thread was interrupted. Do not re-spawn a role until this
reconciliation has been attempted.

If the main thread is interrupted while `wait_agent` is in progress, do NOT
assume the worker failed. First inspect the thread for a completed
`subagent_notification` or equivalent final worker report that may have landed
after the interrupt. If that final report exists, treat it as the authoritative
completion event: persist the report, call `close_agent(target=<agent_id>)`,
mark `codex_agents.<role>.status = "closed"`, clear `waiting_for`, and continue
the workflow from the next step.
Only re-spawn the role when there is no final report and the worker still needs
to run.

Close is fire-and-forget from the workflow perspective after a terminal role
response:

1. If useful, send a short final instruction to the live agent with `send_message`.
2. Call `close_agent`.
3. Mark the role closed in `codex_agents`.
4. Clear the logical teammate entry.
5. Do not wait for shutdown acknowledgements.

## QA Browser Caveat

When a QA role needs browser acceptance testing, the QA worker may use a
registered browser or Playwright MCP if one is available. If no browser tool is
available, or the tool cannot open the provided dev-server URL, QA must report
the browser portion as `BLOCKED` or `UNVERIFIED` with the exact missing tool or
runtime reason. QA must not infer browser results from code inspection or
invent a pass.

## Legacy Text Rule

Any copied bx file that says Agent Teams, TeamCreate, Task with team_name,
SendMessage, WaitNextSendMessage, TaskList, or shutdown_request must be read
through this document. If there is a conflict, this document wins.
