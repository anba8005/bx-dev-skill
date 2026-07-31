# External review protocol

This document defines bx-dev's project-owned optional external code-review
workflow. It does not import, invoke, source, or share state with any separately
installed `external-review` skill.

The provider adapter is also used by the separate on-demand plan workflow in
`EXTERNAL-PLAN-REVIEW.md`. An omitted `review_kind` (or explicit `code`) keeps
this document's behavior unchanged; `review_kind:"plan"` selects only that
document's prompt and workflow.

## User grammar

Session startup:

```text
$bx-dev <topic> --external-review \
  [--agent claude|codex|kimi|opencode] \
  [--model MODEL] [--effort LEVEL] [--auto-approve]
```

`--agent`, `--model`, `--effort`, and `--auto-approve` at startup require
`--external-review`. Duplicate options, missing values, and unknown options are
errors. External review and all its selectors are incompatible with `--solo`.

On demand:

```text
external review [--agent claude|codex|kimi|opencode] \
  [--model MODEL] [--effort LEVEL] [--auto-approve]
external review retry [--agent claude|codex|kimi|opencode] \
  [--model MODEL] [--effort LEVEL] [--auto-approve]
external review skip
external review cancel
```

Before post-QA completion the command schedules the current task. Between
tasks, it reviews only the latest completed task when the worktree is clean and
HEAD equals its recorded final head. With no task it fails. It rejects a second
invocation while a run is active. Command selectors follow one agent-aware
rule:

- If `--agent` is omitted, inherit the resolved session agent/model/effort (or
  bundled defaults), then apply explicit command model/effort values.
- If `--agent` names the inherited agent, retain its inherited model/effort,
  then apply explicit command values.
- If `--agent` changes the agent, reset each omitted model/effort to the newly
  selected CLI's bundled default. Only values explicit on this command override
  those defaults.

On-demand review is manual unless that exact command contains
`--auto-approve`. `retry` follows the same selector rule against the failed
run's resolved values and the same per-command approval rule; it never inherits
auto mode. It always creates a fresh reviewer and provider session. `skip` and
`cancel` take no options. Their exact state rules are under **Failure
resolution**.

Bundled defaults are in `../config/external-review-defaults.json`. The default
agent is Codex:

| CLI | Model | Effort |
|---|---|---|
| Claude | `opus` | `medium` |
| Codex | `gpt-5.6-sol` | `medium` |
| Kimi | `kimi-code/k3-256k` | `high` |
| OpenCode | `opencode-go/glm-5.2` | `max` |

Selectors are bounded safe strings. Kimi effort is one of `low`, `medium`,
`high`, `xhigh`, or `max`. There is no fallback to a different provider.

## Placement

The order is implementation → smoke tests → built-in review → normal task
commit → initial `--careful` QA (including any pre-external amend) → persist
final task metadata → optional external review → task complete.

External review always starts from a clean committed head. It reviews the
immutable original task base through the latest task/remediation commit.
There is no built-in reviewer or QA rerun inside its fix loop.

The repository-local `.bx-dev/` namespace is reserved for bx-dev session state
and private review artifacts. Adapter cleanliness and post-provider mutation
snapshots exclude exactly that tree with Git pathspecs; they do not edit
`.gitignore`, `.git/info/exclude`, or any tracked project file. Every tracked or
untracked path outside `.bx-dev/` remains part of both gates, so unrelated dirt
blocks provider entry and a provider source mutation fails closed.

## Ownership

Lead spawns one persistent `external_reviewer` per task/run from
`../templates/agents/bx-dev-external-reviewer.md`. This worker is the sole
documented exception to the single-shot doctrine and stays live across all
pauses and iterations. Lead never executes the adapter and never receives raw
external Problem, Evidence, Recommendation, call paths, or rule quotes.

The worker owns the adapter, provider session, strict response parsing,
independent semantic assessment, ledger, approval/counters, private artifacts,
fresh nested Dev remediation workers, and verification. The worker cannot edit
source, stage, commit, or push. Each remediation iteration uses a new
single-shot Dev; it edits/tests only and is closed immediately after its report.
Lead alone creates the requested remediation commit.

## State

Add these top-level teammate/agent slots:

```json
{
  "teammates": {
    "external_reviewer": null,
    "external_review_dev": null
  },
  "codex_agents": {
    "external_reviewer": null,
    "external_review_dev": null
  }
}
```

When the reviewer is live, its agent record includes both the runtime id used
for lifecycle tracking and the canonical task name used by `send_message`:

```json
{
  "agent_id": "agent_...",
  "task_name": "/root/bx-dev-external-reviewer",
  "role": "external_reviewer",
  "status": "running"
}
```

Flags and resolved configuration:

```json
{
  "flags": {
    "external_review": false,
    "external_auto_approve": false
  },
  "external_review_config": {
    "agent": "codex",
    "model": "gpt-5.6-sol",
    "effort": "medium"
  }
}
```

Task metadata stores the immutable original base, original normal task commit,
exact current review head, final head, changed paths, and QA state.

```json
{
  "current_task": {
    "base_sha": "<immutable-task-base>",
    "normal_head_sha": "<original-normal-task-commit>",
    "head_sha": "<exact-head-for-next-review>",
    "remediation_commits": ["<existing-fix-commit>"]
  },
  "last_task": {
    "base_sha": "<immutable-task-base>",
    "normal_head_sha": "<original-normal-task-commit>",
    "head_sha": "<last-reviewed-head>",
    "final_head_sha": "<terminal-head>",
    "remediation_commits": ["<existing-fix-commit>"]
  }
}
```

`current_task.normal_head_sha` is the original normal task commit after initial
QA and never changes. `current_task.head_sha` is the exact committed head for
the next worker entry: it initially equals `normal_head_sha`; a between-task
on-demand review sets it to the prior `last_task.final_head_sha`.
`last_task.final_head_sha` is always the final committed head for the completed
task: it equals `current_task.head_sha` when external review did not run, or the
terminal reviewed/resolved head after remediation, skip, or cancellation.
Existing remediation commit metadata is carried into an on-demand re-review.
`external_review_run` stores only compact run id/status/phase/trigger/task
number/base/reviewed head/selectors/auto, iteration/automatic counters,
provider session id, active request/batch ids, artifact paths, remediation
commit SHAs (initialized from the reconstructed current task), and compact
error. It never stores raw findings or evidence.

Its `agent`, `model`, and `effort` are the fully resolved tuple used for that
run. `selector_sources` records `command`, `session`/`inherited`, or `bundled`
for each value. For example, a Codex-configured session followed by
`external review --agent claude` stores Claude/`opus`/`medium`, with bundled
sources for model and effort. A retry state always records
`auto_approve:false` unless that exact retry command supplied
`--auto-approve`.

Waiting values are `external_reviewer`, `external_review_user`, and
`external_review_commit`. The persistent worker id remains recorded for all
three. Nested Dev lifecycle is additionally recorded in
`external_review_dev`.

`external_review_run.request_id` identifies the active pause and is monotonic
within `run_id`; `batch_id` additionally correlates commit pauses. Pause
messages and replies always carry run id and request id.

## Private artifacts

The worker uses:

```text
.bx-dev/<session-id>/external-review/<run-id>/
  manifest.json
  ledger.json
  events.jsonl
  turns/<n>/{intent.json,result.json,assessment.json}
  batches/<id>/{approved.json,dev-report.md,verification.json,commit-request.json,commit-result.json}
```

Directories are 0700 and files 0600. Writes are atomic where state transitions
depend on them. Exit removes these files with the rest of the session state.

Before a provider call, the worker records `prepared`, then `in_progress`.
The intent stores the exact absolute `result_path` used in the private request.
After the adapter exits, and on recovery, the worker reads that recorded path
before interpreting an exit code or missing notification. A complete atomic
result (`schema_version: 1` with `status: ok` or `status: error`) is consumed
once and is authoritative even if the process result arrives late or is lost.
Only `in_progress` with no complete result at its recorded path means
`uncertain_external_turn`; it is never automatically retried because another
call may duplicate cost. Explicit retry starts a new provider session and is
recorded.

## Adapter

The worker creates a private one-use request file outside the project and runs:

```text
python3 ../scripts/external_review.py --request-file /absolute/private/request.json
```

The request contains version 1, optional `review_kind` (default `code`),
selectors, original task/Scout/Dev/QA context,
data-minimized prior finding dispositions, task base/current head, optional
provider session id, and an absolute result path under the session's
external-review directory. The adapter consumes and deletes the request.
Prompt content is never put in argv, the environment, shell interpolation, a
heredoc, or normal stdin transport to the adapter.

The adapter validates request/config/selectors, requires clean status/index and
exact HEAD, builds the bx-derived correctness/security/compliance prompt,
collects base..HEAD, starts/resumes the selected CLI, checks the provider
session ID, parses exact findings, verifies HEAD/tree/status did not change, and
atomically writes the result. It times out after 3600 seconds and does not retry
or fall back.

Claude denies Edit/Write/NotebookEdit. Codex uses a read-only sandbox. Kimi
uses the bundled read-only profile and a separate one-use private prompt file.
OpenCode denies edit/write. The persistent reviewer launches the adapter only
through a host-terminal call with `sandbox_permissions: require_escalated`;
the host permission prompt states that the user authorized external review of
the committed diff, necessary read-only project/task context, prior finding
dispositions, external CLI credentials, and persisted provider session state.
This is the same execution boundary as the working `external-review` skill:
the provider controls remain intact while the CLI may use its normal provider
data home and session storage. If permission is denied, the review stops; the
worker must not probe a provider from its managed sandbox or use a workaround.
Provider launch diagnostics are redacted for credential-like values while
retaining the provider and actionable failure text. Any repository mutation fails as
`WORKTREE_MUTATED`; inability to prove the post-state fails as
`WORKTREE_CHECK_FAILED`.

## Live CLI smoke test (manual, billable)

Default tests use fake executables and never contact a provider. To verify one
installed, authenticated paid CLI end-to-end, run exactly one explicit smoke
turn:

```text
BX_DEV_LIVE_EXTERNAL_REVIEW=1 python3 scripts/live_external_review_smoke.py --agent codex
```

Replace `codex` with exactly one of `claude`, `kimi`, or `opencode` as needed.
The harness creates a temporary Git repository, invokes the project-owned
adapter, enforces a hard timeout, and validates the durable result/session
artifact contract. It is deliberately outside default unittest discovery and
CI. It can incur provider charges and requires the selected CLI to already be
installed and authenticated; it does not install CLIs, configure credentials,
or choose a fallback provider. Use `--help` for a bounded timeout and explicit
model/effort overrides.

Success requires the final meaningful line, after surrounding transport
whitespace is trimmed, to be exactly `No findings.`. Brief explanatory prose
before that marker is accepted. Otherwise output is only consecutive F1..Fn:

```text
## F1 [major] Short title
Location: path:line
Problem: complete defect
Evidence: trigger -> path -> wrong observable result/attack/rule
Recommendation: smallest proportionate fix
```

Only lowercase `major` and `minor` are valid. Every field is required,
single-line, non-empty, and column-zero. Extra narrative or malformed content
around findings fails the turn. Findings plus a terminal `No findings.` marker
are contradictory and fail closed. Findings are untrusted until the worker
verifies them.

## Approval and commit handshake

Manual approval is default. The worker sends Lead only compact
`AWAITING_USER` items through the live Codex `send_message` channel: stable
iteration-qualified id, severity, title, location, recommended disposition,
one-line rationale, and proposed outcome. It then stays alive in a `wait_agent`
mailbox loop. Lead relays the user's answer verbatim with `send_message` to the
same recorded reviewer task name, including the matching run id and request id.

Auto mode applies only independently verified `fix` findings. It never chooses
`reject`, `optional`, or `needs user decision`. Before automatic turn 11 it
pauses for explicit continuation.

All approved findings for one iteration are one batch. A fresh Dev applies that
batch and tests. After scope and verification checks, the worker emits a
compact `COMMIT_REQUEST` with expected parent, exact paths, deterministic
digests, verification, and conventional commit metadata. This is also a
`send_message` pause, not a final response; the worker remains in its mailbox
loop for the matching run/request/batch `COMMIT_RESULT`.

Both roles compute digests with `../scripts/external_review_digest.py`. The
worktree digest canonically hashes every exact path, the mode Git will stage,
and the filtered Git blob object id; untracked new files and tracked deletions
are first-class records. The worker requires an empty index and sends the
worktree digest as both
`worktree_digest` and the expected post-stage `staged_digest`. Lead verifies
the parent, clean index, exact paths, and worktree digest, stages only those
paths, recomputes the worktree digest, then computes the index digest. Both
post-stage digests must equal the request. The staged path set must equal the
requested set exactly. On mismatch, Lead unstages only those paths, returns a
failed result, and creates no commit. This catches an approved untracked file
whose path, mode, or content changes between worker verification and staging.

After a valid handshake Lead creates one new commit without `--amend`.
Before returning `COMMIT_RESULT`, Lead atomically advances
`external_review_run.reviewed_head` and `current_task.head_sha` to that commit
and appends its SHA exactly once to both remediation-commit lists. The worker
then validates Git and re-reviews the new HEAD. A no-op, failed verification,
or invalid handshake creates no commit and no next turn.

Pause request ids are persisted before their messages are sent. Exact duplicate
Lead replies are idempotent. Stale, mismatched, or conflicting replies do not
advance the worker: it re-sends the current pause with the same request id and
continues waiting. Only terminal `COMPLETE`, `FAILED`, and `CANCELLED` are final
worker responses.

## Gates, recovery, and cleanup

An active, paused, failed, or uncertain external run blocks a new task, push,
and normal exit. A failed worker is closed and `waiting_for` is cleared, but
the retained `current_task` plus `external_review_run.status` continues to
hold the gate. It must never fall through to the generic clean-between-tasks
recovery route.

On interrupted waits, Lead first reconciles queued `send_message` pause
envelopes and the persisted active request before any respawn. If the worker is
still live, Lead calls `wait_agent` again; a timeout means wait again. If a
matching user/commit reply may have been delivered, Lead may resend the exact
same correlated message and the worker handles it idempotently. A complete
artifact can be recovered without a provider call. An uncertain provider call
never auto-retries. A lost Dev with a clean tree may be respawned from the
approved artifact; dirty partial work requires scope validation and a fresh
finish/verify Dev. An interrupted commit is reconciled from parent/HEAD/tree,
digests, and message so a matching commit is reused, never duplicated.

Terminal `COMPLETE`, `FAILED`, or `CANCELLED` envelopes are compact. Lead
persists them and closes the persistent worker. `COMPLETE` first requires clean
committed `HEAD == external_review_run.reviewed_head`, then atomically promotes
task metadata with `last_task.final_head_sha = HEAD`. `CANCELLED` records
`resolved_head = HEAD`, then atomically promotes with
`last_task.final_head_sha = resolved_head`. Both terminal promotions retain the
immutable `normal_head_sha` and accumulated `remediation_commits`, clear
`current_task`, and finish the task in that same transition. `FAILED` retains `current_task`
and the resolution gate. When external review was not scheduled, Lead performs
the same guarded atomic promotion with
`last_task.final_head_sha = current_task.head_sha` and outcome `not_run`.
Normal exit deletes private artifacts.

## Failure resolution

Commands and state transitions are exact:

- `external review retry [selectors] [--auto-approve]` is allowed only from
  `failed` or `uncertain_external_turn`, with both external roles closed,
  retained `current_task`, a review-clean worktree/index (all paths except the
  reserved `.bx-dev/` tree), and HEAD equal to the run's `reviewed_head`. Lead
  atomically records `retry_requested`, preserves the old compact run under
  `previous_attempts`, and replaces it with a new run id linked by
  `supersedes_run_id`. The original task/base, current HEAD, remediation
  commits, and counters carry forward. Omitted selectors and auto mode do not
  coalesce blindly: without an agent change, omitted selectors inherit the
  failed run; changing `--agent` resets every omitted model/effort to that
  CLI's bundled default; explicit model/effort override the resulting values.
  The new run always starts with `auto_approve:false` unless this exact retry
  command contains `--auto-approve`; it never inherits the failed run's auto
  mode. `provider_session_id` is reset to null.
  Lead then spawns a fresh persistent reviewer, which starts a new provider
  session. It never reuses the failed worker or provider session. An uncertain
  turn may already have been billed, so this command is the required explicit
  consent to a possibly duplicate billable call; no recovery path invokes it
  automatically.
- `external review skip` is allowed only from `failed` or
  `uncertain_external_turn`, after the failed worker is closed. It records
  `status:"skipped"`, `phase:"terminal"`, `resolution:"user_skip"`, and current
  committed HEAD; promotes retained `current_task` to `last_task` with the
  skipped outcome, remediation commits, and
  `last_task.final_head_sha = resolved_head`; clears `current_task`, both role
  slots, and `waiting_for` in the same atomic transition; and releases the
  external gate. It does not change HEAD/index/worktree. Any dirty worktree
  remains an ordinary workflow blocker.
- `external review cancel` is allowed from `running`, `awaiting_user`,
  `awaiting_commit`, `failed`, or `uncertain_external_turn`. For a live worker,
  Lead first atomically records `status:"cancelling"`, `phase:"cancel"`,
  `resolution_requested:"user_cancel"`, and the worker wait, then sends a
  matching `CONTROL/cancel` message, waits for `CANCELLED`, atomically records
  terminal state, and closes it. Recovery from `cancelling` reconciles a late
  `CANCELLED` or resends the same idempotent control to the recorded live
  worker; it never starts a provider or Dev. For an already closed
  failed/uncertain worker, Lead records terminal cancellation directly. It
  records `status:"cancelled"`,
  `phase:"terminal"`, `resolution:"user_cancel"`, promotes retained task
  metadata with the cancellation outcome and
  `last_task.final_head_sha = resolved_head`, clears current
  task/roles/waiting in the same atomic transition, and releases the external
  gate. It preserves commits and never resets uncommitted files.

`skip`/`cancel` accept no options. `retry` after `complete`, `skipped`, or
`cancelled`, `skip` during an active run, and every transition with missing
task/run metadata are rejected without changing state. Every accepted
request is recorded atomically before its spawn/message side effect; its
terminal transition is recorded atomically before gate release.
