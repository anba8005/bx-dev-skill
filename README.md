# bx-dev Skill for Codex

`bx-dev` is a self-contained Codex skill for ad-hoc development sessions on a
session branch. It coordinates single-shot Codex subagents for implementation,
review, optional QA, git commits, PR creation, merge, and cleanup.

## What This Is

`bx-dev` is a workflow skill for working on a normal git repository with Codex.
It starts a temporary development session, keeps the work isolated on a session
branch, delegates implementation and review to Codex subagents, and helps you
push the result back into a configurable integration branch through a PR.

Use it when you want a structured coding session instead of one direct Codex
edit. The skill is especially useful for feature work, bug fixes, refactors, or
multi-step changes where you want implementation, review, commits, and optional
QA handled in one workflow.

This repository is not an app template and does not modify your project by
itself. Installing it only adds the `$bx-dev` skill to Codex.

## How You Use It

After installing and restarting Codex, open Codex in the repository you want to
work on and start a session with a message like:

```text
$bx-dev auth-cleanup
```

Then give tasks in the same Codex chat:

```text
fix password reset validation
add tests for the reset token edge cases
push
exit
```

Common session commands:

- `push` — run detected checks, push the session branch, create a PR to the
  configured integration branch,
  and merge it when the push and merge gates pass.
- `exit` — finish the session: commit leftover work when appropriate, push and
  merge unpushed commits, switch back to the configured integration branch,
  clean session state, and delete
  the session branch when it is safe. If tests, PR creation, or merge gates
  fail, `exit` aborts and leaves the session intact.
- `set dev-server <url>` — record a running browser URL for QA when using
  `--careful`. It does not start the server.
- `external plan review [--agent ...] [--model ...] [--effort ...]
  [--auto-approve]` — at the Scout Report approval pause, run one external
  review/fix loop for that plan. Auto approval applies only verified plan
  corrections; a separate `go` is still required before implementation.
- `external review [--agent ...] [--model ...] [--effort ...]
  [--auto-approve]` — run the optional external review for the current or most
  recently completed task, even when the session was not started with the
  feature flag.
- `external review retry [--agent ...] [--model ...] [--effort ...]
  [--auto-approve]` — explicitly retry a failed/uncertain run using a fresh
  reviewer and provider session. An uncertain prior turn may already be billed.
- `external review skip` — release a failed/uncertain external-review gate
  without claiming convergence; `external review cancel` stops an active or
  failed run. Both preserve existing commits and never reset working files.

Supported flags:

- `$bx-dev <topic> --careful` — add a QA phase after implementation and review.
  For web UI work, start your dev server yourself and provide its URL when the
  skill asks, or later with `set dev-server <url>`.
- `$bx-dev <topic> --solo --no-plan-approve` — run without subagents; useful
  for small changes. Solo mode skips SCOUT, so it requires `--no-plan-approve`;
  it still uses the session branch and creates its commit on `push`.
- `$bx-dev <topic> --no-review` — skip review in team mode.
- `$bx-dev <topic>` — asks for your approval after the scout plan before
  implementation starts (the default team workflow).
- `$bx-dev <topic> --no-plan-approve` — skip the approval pause and immediately
  implement after scouting (the former default behavior).
- `$bx-dev <topic> --plan-approve` — accepted as a deprecated no-op for backward
  compatibility; plan approval is already the default.
- `$bx-dev <topic> --no-sop` — use a regular PR merge instead of the default
  squash merge on `push`.
- `$bx-dev <topic> --base-branch NAME` — use `NAME` as this session's
  integration branch. The bundled default is `main`; the branch must already
  exist as `origin/NAME`.
- `$bx-dev <topic> --sop` — accepted for backward compatibility only; squash is
  already the default.
- `$bx-dev <topic> --external-review` — after each normal task commit and
  initial QA, run a read-only review through an external agent CLI. External
  review is team-mode only and is incompatible with `--solo`.
- Add `--agent claude|codex|kimi|opencode`, `--model MODEL`, or
  `--effort LEVEL` to select the external reviewer. These startup selectors
  require `--external-review`; omitted values use bundled per-CLI defaults.
- Add `--auto-approve` with `--external-review` to automatically apply only
  independently confirmed fixes. Manual finding approval is the default, and
  unattended review pauses before turn 11.

`$bx-dev` messages are Codex prompts, not terminal commands. Run terminal
commands only where the README explicitly shows shell snippets.

## What Happens In A Session

At a high level, `bx-dev`:

1. Checks that the current repo is clean enough to start.
2. Resolves the integration branch (`main` by default), verifies it exists on
   `origin`, then creates a session branch from it.
3. Stores session state under `.bx-dev/<session-id>/` in the target repo.
4. For each task, asks implementation/review subagents to work on the branch
   unless `--solo` is used.
5. Creates conventional commits for completed work. In team mode this happens
   per completed task; in `--solo` mode dirty work is committed when you `push`.
   When external review is enabled, each approved remediation iteration gets
   one additional conventional commit and the new head is reviewed again.
6. On `push`, runs available checks, pushes the session branch, opens a PR to
   the configured integration branch, and merges according to the skill
   workflow if the gates pass.
7. On `exit`, tries to finish any pending work, push it through the same gates,
   switch to the configured integration branch, and clean up session state. If
   a gate fails, the session is preserved so you can fix the issue and try
   again.

The session writes normal git commits and `.bx-dev/` session state in the
repository where you run it.

## When Not To Use It

Use regular Codex editing instead when the change is tiny, purely local, or does
not need a branch/review workflow. Do not use `bx-dev` in a repository that does
not have `git`, `origin`, and `main` available unless you are prepared to set
those up first.

## Contents

```text
skills/bx-dev/                         Installable Codex skill folder
skills/bx-dev/SKILL.md                 Main skill entrypoint
skills/bx-dev/docs/                    Internal docs used by the skill
skills/bx-dev/templates/               Internal subagent prompt templates
skills/bx-dev/skill-library/           Internal reusable support skills
```

## Requirements

- Codex runtime with subagent tools available for team mode. `--solo
  --no-plan-approve` can be used without subagents.
- `git`
- `jq`
- A git repository with `origin` and `main`
- A clean worktree when starting a session. If the target repo already has
  uncommitted changes, the skill stops instead of guessing what belongs to the
  session.
- An integration branch on `origin`. It defaults to `main` through
  `skills/bx-dev/config/session-defaults.json`, or you can choose one per
  session with `--base-branch NAME`. bx-dev does not create a missing base
  branch.
- An authenticated GitHub CLI `gh` for `push`, PR creation, and PR merge flows.
  You can install and start local work without `gh`, but `push` needs it, and
  `exit` needs it when there are unpushed commits.

Optional QA and browser automation paths, such as `--careful`, may require
additional local tooling in the target repository. For web UI QA, you start the
dev server yourself; `bx-dev` only stores the URL for the QA phase.

Optional external review requires at least one selected CLI (`claude`, `codex`,
`kimi`, or `opencode`) to be installed and authenticated. The bundled default
is Codex with model `gpt-5.6-sol` and effort `medium`; Claude, Kimi, and
OpenCode have their own defaults in
`skills/bx-dev/config/external-review-defaults.json`. Provider calls are
read-only and run only inside a persistent reviewer subagent. Raw findings stay
there; the main bx-dev Lead receives compact approval and commit requests.
There is no provider fallback or automatic retry after an uncertain turn.
Use `external review retry` explicitly, or resolve the gate with
`external review skip` / `external review cancel`. A retry always starts a new
provider session; skip and cancel take no options. On-demand commands are
manual unless that exact command includes `--auto-approve`. If a command
changes `--agent`, omitted model/effort values come from the newly selected
CLI's bundled defaults instead of the previous CLI's configuration.

The same installed CLIs support one-shot `external plan review` at the normal
team-mode Scout approval pause. It has no startup flag and does not enable
future reviews. Approved findings produce a complete revised Scout Report and
are re-reviewed in the same provider session; rejected-by-user and
rejected-by-verifier dispositions are carried into later turns of that run to
prevent unsupported repeats. The latest valid plan is preserved on failure,
and implementation always waits for an explicit `go`.

Default tests never call a provider. For an explicit, potentially billable
end-to-end smoke test of one installed and authenticated CLI, run:

```text
BX_DEV_LIVE_EXTERNAL_REVIEW=1 python3 skills/bx-dev/scripts/live_external_review_smoke.py --agent codex
```

Replace `codex` with one selected provider as needed. The harness uses a
temporary Git repository, has a bounded timeout, and is excluded from default
test discovery and CI. See `skills/bx-dev/docs/EXTERNAL-REVIEW.md` for details.

No external issue tracker, external memory service, messaging bridge, or
non-bundled agent template pack is required.

## Install

Install `bx-dev` as one Codex skill. The install target is the whole
`skills/bx-dev/` folder, not just `SKILL.md` and not the repository root.

The folder is intentionally self-contained:

```text
bx-dev/
  SKILL.md
  config/
  docs/
  templates/
  skill-library/
```

Those internal folders are part of the skill. `SKILL.md` reads them through
relative paths such as `docs/...`, `templates/...`, and `skill-library/...`.
You install this as one skill folder; you do not install the bundled support
skills separately.

### 1. Clone the repository

Pick a stable location for the checkout. These examples use `$CODEX_HOME`, which
defaults to `~/.codex`:

```bash
export CODEX_HOME="${CODEX_HOME:-$HOME/.codex}"
git clone https://github.com/bish-x/bx-dev-skill.git "$CODEX_HOME/bx-dev-skill"
export BX_DEV_BUNDLE="$CODEX_HOME/bx-dev-skill"
```

If you cloned the repository somewhere else, set `BX_DEV_BUNDLE` to that path:

```bash
export BX_DEV_BUNDLE="/path/to/bx-dev-skill"
```

### 2. Install the skill folder

Create the Codex skills directory and link the whole installable skill folder:

```bash
mkdir -p "$CODEX_HOME/skills"
ln -sfn "$BX_DEV_BUNDLE/skills/bx-dev" "$CODEX_HOME/skills/bx-dev"
```

This single link is the install. The `docs/`, `templates/`, and
`skill-library/` folders stay inside `$CODEX_HOME/skills/bx-dev/`.

If you do not want symlinks, copy the whole folder instead:

```bash
mkdir -p "$CODEX_HOME/skills"
cp -R "$BX_DEV_BUNDLE/skills/bx-dev" "$CODEX_HOME/skills/"
```

### 3. Verify the install

Run these checks before starting Codex:

```bash
test -f "$CODEX_HOME/skills/bx-dev/SKILL.md"
test -f "$CODEX_HOME/skills/bx-dev/docs/CODEX-ORCHESTRATION.md"
test -f "$CODEX_HOME/skills/bx-dev/docs/MERGE-PROTOCOL.md"
test -f "$CODEX_HOME/skills/bx-dev/docs/EXTERNAL-REVIEW.md"
test -f "$CODEX_HOME/skills/bx-dev/docs/EXTERNAL-PLAN-REVIEW.md"
test -f "$CODEX_HOME/skills/bx-dev/templates/agents/bx-dev-merger.md"
test -f "$CODEX_HOME/skills/bx-dev/templates/agents/bx-dev-external-reviewer.md"
test -f "$CODEX_HOME/skills/bx-dev/templates/agents/bx-dev-external-plan-reviewer.md"
test -f "$CODEX_HOME/skills/bx-dev/scripts/external_review.py"
test -f "$CODEX_HOME/skills/bx-dev/config/external-review-defaults.json"
test -f "$CODEX_HOME/skills/bx-dev/config/session-defaults.json"
test -f "$CODEX_HOME/skills/bx-dev/skill-library/INDEX.md"
test -f "$CODEX_HOME/skills/bx-dev/skill-library/architecture/ddd/SKILL.md"
```

If every command exits successfully, restart Codex. The skill should then be
available as `$bx-dev`.

Run `$bx-dev` from the repository you want it to work on, not from the
`bx-dev-skill` checkout.

### Updating

If you installed with symlinks, update the checkout and restart Codex:

```bash
cd "$BX_DEV_BUNDLE"
git pull
```

If you copied the folder instead of symlinking it, copy the folder contents
again after `git pull`:

```bash
rsync -a "$BX_DEV_BUNDLE/skills/bx-dev/" "$CODEX_HOME/skills/bx-dev/"
```

### What not to do

Do not copy only `SKILL.md`. Do not split `docs/`, `templates/`, or
`skill-library/` into top-level `$CODEX_HOME` folders. They are internal
resources of the `bx-dev` skill and must stay inside the installed
`bx-dev/` folder.

Support skills under `bx-dev/skill-library/` are bundled references. They are
included so `bx-dev` can point agents at reusable workflows without relying on
private local files. They are internal to this public `bx-dev` bundle unless
you intentionally reuse them elsewhere.

Most `bx-dev` role prompts are inline in `skills/bx-dev/SKILL.md`. Bundled
templates cover the Merger, external code reviewer, and external plan reviewer
under `skills/bx-dev/templates/agents/`.

## Skill Library

The repository includes 105 unique support skills grouped by purpose:

- `skills/bx-dev/skill-library/architecture/` — 1 skill
- `skills/bx-dev/skill-library/backend/` — 12 skills
- `skills/bx-dev/skill-library/documents/` — 1 skill
- `skills/bx-dev/skill-library/engineering/` — 6 skills
- `skills/bx-dev/skill-library/frontend/` — 13 skills
- `skills/bx-dev/skill-library/general/` — 16 skills
- `skills/bx-dev/skill-library/marketing/` — 37 skills
- `skills/bx-dev/skill-library/review-qa/` — 12 skills
- `skills/bx-dev/skill-library/system/` — 7 skills

`skills/bx-dev/skill-library/references/` contains shared public reference docs
used by copied skills. It is not a skill category.

See `skills/bx-dev/skill-library/INDEX.md` for the category router, each
category `INDEX.md` for per-skill descriptions, and
`skills/bx-dev/skill-library/MANIFEST.md` for the flat inventory.
