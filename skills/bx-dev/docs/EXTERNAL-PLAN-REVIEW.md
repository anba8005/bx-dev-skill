# External plan review protocol

This document defines the one-shot, on-demand review of the current bx-dev
Scout Report by an external agent CLI. It reuses the read-only provider
transport from `EXTERNAL-REVIEW.md`, but it has a separate worker, state, and
revision protocol. It never enables plan review for later tasks.

## User grammar and placement

The exact command is:

```text
external plan review [--agent claude|codex|kimi|opencode] \
  [--model MODEL] [--effort LEVEL] [--auto-approve]
```

Unknown or duplicate options, missing values, and unsafe selectors are errors.
Kimi effort is only `low|medium|high|xhigh|max`. Omitted values start from the
session's resolved external-review tuple. If `--agent` changes the provider,
omitted model and effort reset to that provider's bundled defaults. The command
does not change session defaults; auto approval applies only when this exact
command includes `--auto-approve`.

The command is valid only in team mode at the ordinary plan-approval pause:
the SCOUT_ONLY Dev has returned, `brief.md` contains the complete Scout Report,
the Scout Dev is closed, `current_task.status` is `awaiting_plan_approval`, and
implementation has not started. Reject it in solo mode, with
`plan_approve=false`, before SCOUT, after implementation starts, or while a code
or plan external-review run is unresolved.

Completion always returns to the same ordinary approval pause. Even with
`--auto-approve`, implementation starts only after a separate explicit `go`.

## Ownership and state

Lead spawns one persistent `external_plan_reviewer` from
`../templates/agents/bx-dev-external-plan-reviewer.md`. It owns provider turns,
private findings, verification, the same-provider session, revisions, and
recovery. Lead sees compact pause and terminal envelopes only. The reviewer
spawns and closes a fresh `external_plan_review_dev` in SCOUT_ONLY semantics
for every approved batch. Neither role edits project source, the index, HEAD,
or Git configuration; there is no commit handshake, QA, or built-in code review
inside this loop.

Session state adds separate slots and a compact run:

```json
{
  "teammates": {
    "external_plan_reviewer": null,
    "external_plan_review_dev": null
  },
  "codex_agents": {
    "external_plan_reviewer": null,
    "external_plan_review_dev": null
  },
  "external_plan_review_run": null
}
```

The run stores the run id, status/phase, task number, selectors and their
sources, per-command auto flag, provider session id, active request id,
iteration/automatic-turn/revision counters, current brief digest, artifact
directory, the compact pending user response (when any), and a compact terminal
error/outcome. It never stores raw findings. Waiting values are
`external_plan_reviewer` and `external_plan_review_user`.

Artifacts live under:

```text
.bx-dev/<session-id>/external-plan-review/<run-id>/
  manifest.json
  ledger.json
  events.jsonl
  turns/<n>/{intent.json,result.json,assessment.json}
  pauses/<request-id>/envelope.json
  revisions/<id>/{approved.json,candidate.md,dev-report.md,verification.json}
```

Directories are 0700 and files 0600. The adapter request is a private one-use
file outside the repository. The request sets `review_kind:"plan"`, uses the
original task and current full Scout Report, supplies minimized dispositions,
and writes to the exact result path recorded in the turn intent.

## Provider and revision loop

The adapter's omitted `review_kind` remains code review for backward
compatibility. Plan mode uses the same provider commands, strict F1..Fn parser,
session validation, mutation snapshots, timeout, and no-fallback policy. Its
prompt reviews requirements alignment, completeness, feasibility, repository
facts, scope, risk, tests, acceptance criteria, and applicable project rules.
It reviews a Scout Report rather than a committed diff.

Exact `No findings.` converges. Otherwise the worker independently verifies
each finding and classifies it `fix`, `reject`, `optional`, or
`needs user decision`. Manual mode sends an `AWAITING_USER` envelope containing
only compact verified items and asks which to apply. Auto mode applies only
independently verified `fix` items; it never decides optional or ambiguous
items. A user pause uses correlated `run_id` and monotonic `request_id`, and an
exact duplicate reply is idempotent.

All approved findings from one turn form one revision batch. The worker spawns
a fresh nested Dev with the original task, current report, and approved compact
corrections. The Dev follows MODE: SCOUT_ONLY semantics and returns a complete
replacement `## Scout Report`; it does not edit files. The worker writes it to
a private candidate file, verifies required sections, task/scope preservation,
and digest, then atomically replaces `brief.md`. Once the installed bytes are
verified, one atomic state-file replacement advances both
`external_plan_review_run.brief_digest` and `current_task.brief_digest` to the
same installed digest; the fields must never be updated separately. Failure to
persist that transition restores the prior verified report. A partial patch,
source edit, invalid report, or failed verification is terminal and leaves the
last valid report installed. The same external provider session then reviews
the new full report.

Before automatic provider turn 11, send a user pause with
`kind:"max_iterations"`. Only an explicit affirmative response begins another
automatic sequence. A genuine user response resets the automatic counter.

## Rejected-finding ledger and deduplication

Within one run, every finding declined by the user or rejected by independent
verification is recorded in `ledger.json` as a minimized semantic disposition:

```json
{
  "id": "I2/F1",
  "title": "short semantic summary",
  "status": "rejected_by_user",
  "reason": "concise reason",
  "fingerprint": "sha256 of normalized title/location/problem meaning"
}
```

Verifier rejections use `rejected_by_verifier`. Before each later turn, the
worker deduplicates by fingerprint, then projects each applicable entry to
exactly `id`, `title`, `status`, and `reason` before supplying it to the adapter
as `finding_dispositions`. The private `fingerprint` is never part of the
adapter request. Thus the worker supplies the minimized ledger while retaining
its internal repeat-suppression metadata privately. Raw evidence never enters
Lead state or messages. The provider
is instructed not to rediscover a rejected issue unless
materially new evidence appears or a plan revision invalidates the reason. If
it repeats one without new evidence, the worker maps it to the existing ledger
entry and rejects it without another user prompt. This ledger is scoped to the current run
and provider session; every new manual invocation starts empty.

## Completion, failure, and recovery

`COMPLETE` records convergence, iterations, revision count, final brief digest,
and a compact message. Lead closes the reviewer, clears both plan-review role
slots and `waiting_for`, preserves the terminal compact run, displays the full
current Scout Report, and asks for the ordinary explicit implementation
approval.

Provider/adapter/mutation/malformed-output/revision-verification failures return
compact `FAILED`; an in-progress intent without a complete result becomes
`uncertain_external_turn`. Lead closes the reviewer, clears live slots, keeps
the latest valid `brief.md`, and returns to the plan-approval pause. There is no
retry/skip/cancel command family and no automatic retry or provider fallback.
A new explicit `external plan review ...` starts a new run and provider session;
after uncertainty Lead warns that the lost turn may already have been billed.
Because every accepted revision also advances `current_task.brief_digest`, a
second independent manual `external plan review` at the returned plan-approval
pause validates the revised report and seeds its fresh run from that revised
digest rather than the original Scout digest.

At an `AWAITING_USER` pause, the reviewer first persists the compact envelope.
Before Lead sends the user's correlated answer, Lead atomically stores the exact
compact `USER_RESPONSE` in
`external_plan_review_run.pending_user_response`. It is cleared only after the
reviewer durably acknowledges that request by advancing the run phase or
terminating. This gives an artifact-first recovery worker a replayable decision
without exposing raw findings or delegating semantic assessment to Lead.

For every plan-mode adapter invocation, the adapter binds the request Scout
Report to the authoritative session `brief.md`, saves its exact bytes, regular
file type, and mode, and verifies all three again immediately after the provider
returns using `lstat` semantics. Any content, type, mode, or deletion change is
a mutation failure: the saved valid regular file is atomically restored without
following a replacement symlink, and no provider findings are parsed or
accepted.

## Session command gates

The exact unresolved plan-review statuses are `running` and `awaiting_user`.
While `external_plan_review_run.status` has either value, or `waiting_for` is
`external_plan_reviewer` or `external_plan_review_user`, a normal `push` or
normal `exit` is blocked. This keeps HEAD and the session artifacts stable for
the persistent reviewer. Terminal `complete`, `failed`, `cancelled`, and
`uncertain_external_turn` outcomes are not plan-review command gates because
they have already returned control to the ordinary plan-approval pause.

`exit!` / `force exit` is the only destructive escape. Before any remaining
teardown, state deletion, or worktree reset, Lead explicitly closes a live
`external_plan_reviewer`, marks its Codex role closed, and clears both plan-role
slots and the plan-review waiting value.

Recovery first reconciles the recorded reviewer's correlated mailbox. A timeout
is not failure; the old worker is unavailable only when runtime inspection
reports its id missing, completed, or closed and no late terminal notification
exists. A live reviewer is resumed and is never respawned.

After the old worker is proven unavailable, Lead spawns exactly one fresh
`external_plan_reviewer` from the same template in
`RECOVERY_MODE: ARTIFACT_FIRST`, with the same run id, selectors, state path, and artifact directory,
the current brief/HEAD, the recorded provider-session metadata, and Lead's
canonical task name. Lead captures the new id, then atomically persists
`teammates.external_plan_reviewer="external-plan-reviewer-recovery"`, a running
`codex_agents.external_plan_reviewer` record, the old id as recovery metadata,
and `waiting_for="external_plan_reviewer"` before calling `wait_agent`. Lead
continues to receive only compact envelopes; it never reads raw findings or
performs semantic assessment.

The recovery worker's bootstrap is strictly artifact-first. It re-emits the
saved `AWAITING_USER` envelope when no response exists, or consumes the matching
saved `USER_RESPONSE`, without a provider call. It checks the exact durable
`intent.json.result_path` and consumes a complete unused result once without a
provider call. It verifies and reuses a completed revision artifact without
regenerating a Dev revision. It must not invoke the provider while any of these
artifacts can be consumed or reconciled. Only when artifact recovery naturally
reaches a point where a future external turn is actually required may it reuse
the same provider session metadata; it never creates a replacement provider
session for this run. An `in_progress` intent without a complete result is
`uncertain_external_turn`, with no retry or fallback.

If the verified revised candidate is already the authoritative `brief.md`, the
recovery worker advances `external_plan_review_run.brief_digest` and
`current_task.brief_digest` together in one atomic state-file replacement
before resuming. These rules prevent duplicate provider calls, duplicate plan
revisions, and a later manual run being gated by the original Scout digest.
