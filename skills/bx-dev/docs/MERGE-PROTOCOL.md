# Merge Protocol Reference

Shared conflict-resolution protocol for the `bx-dev` skill.

Architecture: `DETECT -> SETUP -> CLASSIFY -> RESOLVE -> SEMANTIC-CHECK -> SMOKE-TEST -> VERIFY -> (ROLLBACK if needed)`. Every branch uses `WHEN <verifiable probe> -> THEN <action>` so decisions rest on a concrete command, not prose.

## Merge Strategy Table (Git)

| Strategy | Heads | Rename detection | Criss-cross handling | On conflict | Notes |
|---|---|---|---|---|---|
| `ort` | 2 | Yes | Synthetic merged base | 3-way | Default since Git 2.33. Up to 500x–9000x faster on rename-heavy merges. |
| `recursive` | 2 | Yes | Synthetic merged base | 3-way | Alias of `ort` since Git 2.50.0. |
| `resolve` | 2 | Yes | Picks one ancestor | 3-way | Faster, but higher silent-mismerge risk on criss-cross. |
| `octopus` | 2+ | No | — | Aborts | Default for `git merge b1 b2 b3`. Refuses on any conflict. |
| `ours` | 2+ | No | — | Always keeps HEAD | Use to supersede a branch wholesale (history only). |
| `subtree` | 2 | Yes | Synthetic merged base | 3-way | `ort` with path prefix adjustment. |

**`ours` (strategy) ≠ `-Xours` (option).** Strategy `-s ours` discards all incoming changes. Option `-Xours` resolves conflicts in favor of our side while still applying non-conflicting theirs-changes.

## Workflow Strategy Table (bx repos)

| Source → Target | Strategy | Rationale |
|---|---|---|
| **story → feat** | `--rebase` | Linear history, short-lived branch, no re-merge risk |
| **feat → dev** | `--merge` | Preserves merge base, orphan recovery via conventional commits |
| **session → configured base branch (`bx-dev` default)** | `--squash` through PR when `flags.squash_on_push=true` | Public bx-dev sessions are short-lived ad-hoc integration branches. Default squash-on-push gives one clean integration-branch commit per push while preserving the session branch for continued work. |
| **session → configured base branch (`bx-dev --no-sop`)** | `--merge` through PR | Opt-out mode preserves all per-task commits in the configured base branch's log as a merge commit. |
| **session → configured base branch (long-lived/non-bx policy)** | `--merge` | Long-lived branches need merge-base preservation; do not squash them. |
| **dev → main** | `--merge` | Preserves merge base, production gate |
| **main → release/*** (hotfix) | `cherry-pick` or `--merge` per Step 3-HF | Newer-first backport (see Step 3-HF) |

**⛔ NEVER `--squash` between long-lived branches.** Squash merges do NOT update Git's merge base — subsequent merges use an outdated reference, causing phantom conflicts, silent commit loss, and files being "forgotten" as already integrated. Documented incidents: Linux kernel, Microsoft, Knight Capital. Mechanism: squash on `main` creates a new commit unrelated in the graph to `B1`; a later merge of `B2` (branched from `B1`) computes merge-base before squash, so all `B1` changes re-appear as "both sides edited the same lines" conflicts. See *Lessons* below.

`bx-dev` squash-on-push is the documented exception because the source is a
short-lived ad-hoc session branch and the workflow immediately syncs the
configured base branch back into that session branch for continued work. If the session branch becomes a
long-lived integration branch, use `--no-sop` / `--merge` instead.

## Conflict Taxonomy (10 Types)

| # | Short | Type | Git detects | Markers | Auto-resolvable | Resolution branch |
|---|---|---|---|---|---|---|
| 1 | **T** | Textual | Yes | Yes (`<<<<<<<`) | Sometimes | Step 3-T |
| 2 | **SEM** | Semantic | **No** | **No** | No | Step 3-SEM |
| 3 | **S** | Rename/Delete, Modify/Delete | Yes | No | No | Step 3-S |
| 4 | **DR** | Directory Rename | Yes (configurable) | No | Partially | Step 3-DR |
| 5 | **B** | Binary | Yes | No (one whole version) | Per policy | Step 3-B |
| 6 | **SM** | Submodule | Yes | No | Only if ancestor | Step 3-SM |
| 7 | **CC** | Criss-cross | Yes (`ort`) | Sometimes | Silent mismerge risk | Step 3-CC |
| 8 | **E** | CRLF / Encoding | Yes or No | Sometimes whole-file | With `renormalize=true` | Step 3-E |
| 9 | **L** | Lock-file | Yes | Yes (useless) | Regenerate | Step 3-L |
| 10 | **HF** | Hotfix (workflow, not a conflict) | N/A | N/A | Per policy | Step 3-HF |

## Three-Tier Routing Model

The resolution path is driven by the **type of information** needed, not by conflict size.

- **Tier 1 — FULL AUTO** (local info only): whitespace/formatting, independent additive edits in commutative contexts (imports/attribute lists), lock-files (regenerate), identical edits on both sides.
- **Tier 2 — CONDITIONAL AUTO** (auto-resolve + MANDATORY smoke test + diff review): textual with a known pattern, rename+edit, syntax-level conflicts with compile-time verification, binary with known policy (`merge=ours` via `.gitattributes`).
- **Tier 3 — HUMAN REVIEW** (escalate): order-dependent code (protobuf fields, DB migrations, Lombok), cross-file dependency conflicts, semantic conflicts without a failing test to anchor on, criss-cross with divergent `merge-tree` outputs, diverged submodule.

No numeric percentage thresholds — published benchmarks do not isolate "whitespace-only" or "import-only" buckets, so quantitative gates would be fabrications. The qualifier is *what information is required*, not *how similar the lines are*.

## NEVER + ESCAPE HATCH Rule

Rigid `NEVER` rules can force a model to fabricate a workaround instead of escalating. Each `NEVER` below carries an implicit escape hatch:

```
NEVER <action> UNLESS ALL of:
  [A] user explicitly acknowledged the risk: "I accept the risk of X, proceed anyway";
  [B] circumstances are documented in the merge commit body;
  [C] the type-specific VERIFY step still passes.
```

**One NEVER has NO escape hatch: `Type CC + -s resolve`.** The official Git test `t/t6401-merge-criss-cross.sh` encodes `test_must_fail` for this exact combination — it is a proven unsafe state, not a convention.

When none of the 10 types fits, fall through to a **catch-all branch: collect diagnostics (`git status --porcelain=v2 --branch`, `git diff --name-status HEAD MERGE_HEAD`, `git ls-files -u`) and escalate `[MANUAL REVIEW REQUIRED]`**.

---

## Step 0: DETECT Operation

**⛔ MANDATORY — before any Step 1 work.** Commands like `git merge --continue` / `git rebase --continue` dispatch on operation type; `--ours`/`--theirs` semantics are **inverted during rebase** (ours = the commit being replayed onto, theirs = HEAD-at-time-of-merge). Detect reliably via directory layout — not via `REBASE_HEAD`, which only exists *between* replayed commits.

```bash
# Priority-based detection.
#
# WHY priority instead of sequential assignment: during a rebase replay that
# hits a conflict, Git sets BOTH `.git/rebase-merge/` AND `.git/MERGE_HEAD`
# (and can additionally set `.git/CHERRY_PICK_HEAD` for nested cherry-pick-in-
# rebase). Sequential `[ -f ... ] && operation=...` lines would overwrite
# "rebase" with "merge" and the operator would run the WRONG continuation
# command (`git merge --continue` instead of `git rebase --continue`).
#
# Rule: outermost op wins for ABORT/CONTINUE; innermost op governs RESOLUTION.
#
# Bisect is orthogonal — it layers on top of any other op and is captured
# separately.
operation=""
if   [ -d .git/rebase-merge ] || [ -d .git/rebase-apply ]; then operation="rebase"
elif [ -f .git/CHERRY_PICK_HEAD ];                          then operation="cherry-pick"
elif [ -f .git/REVERT_HEAD ];                               then operation="revert"
elif [ -f .git/MERGE_HEAD ];                                then operation="merge"
fi
[ -f .git/BISECT_LOG ] && bisect_active=true

# Record INNER op for resolution guidance when rebase is outer:
inner_op=""
if [ "$operation" = "rebase" ]; then
  [ -f .git/MERGE_HEAD ]        && inner_op="merge"
  [ -f .git/CHERRY_PICK_HEAD ]  && inner_op="cherry-pick"
fi

# Secondary signal (matches --merge/--apply/interactive backends):
git status --short --branch | head -n 1
```

**Caveats**:
- `--merge` backend (default since Git 2.26) creates `.git/rebase-merge/`; legacy `--apply` backend creates `.git/rebase-apply/`. Check both.
- Reverting a merge commit requires `git revert -m 1 <sha>` — that is a different state machine; record the flag for Step 7.
- Nested cherry-pick inside rebase sets **both** flags: resolve per the inner op (cherry-pick), continue per the outer op (rebase).

Record `operation` as a variable; every `--abort` / `--continue` / `--ours` / `--theirs` invocation below branches on it.

## Step 1: Pre-merge Setup

```bash
git config merge.conflictstyle diff3   # BASE + ours + theirs in markers
git config rerere.enabled true         # remembers conflict resolutions across retries

# Verify:
git config merge.conflictstyle   # must print "diff3"
git config rerere.enabled        # must print "true"
```

Without `diff3`, you see only the result on each side, not what *changed* from the common ancestor. Without `rerere`, identical conflicts from a retry merge must be re-resolved manually.

## Step 2: Classify Each Conflicted File

For EVERY path from `git diff --name-only --diff-filter=U`, run the probes top-to-bottom and take the first match:

| WHEN (probe) | → Type | → Go to |
|---|---|---|
| `grep -l '^<<<<<<< ' <file>` non-empty | **T** (Textual) | Step 3-T |
| path matches `*.lock`, `package-lock.json`, `poetry.lock`, `Cargo.lock`, `yarn.lock`, `pnpm-lock.yaml` | **L** (Lock) | Step 3-L |
| `git status --porcelain <file>` shows `DU`, `UD`, `AD`, `DA` | **S** (Rename/Del or Modify/Del) | Step 3-S |
| `git diff --name-status HEAD MERGE_HEAD` shows many `R*` entries with a shared source dir | **DR** (Directory Rename) | Step 3-DR |
| `git check-attr -a <file>` marks it binary, or `file <file>` reports non-text, or extension ∈ {png,jpg,pdf,wasm,…} | **B** (Binary) | Step 3-B |
| `git ls-files -s <file>` reports mode `160000` | **SM** (Submodule) | Step 3-SM |
| `git merge-base --all <branch1> <branch2>` prints 2+ SHAs | **CC** (Criss-cross) | Step 3-CC |
| `git diff --ignore-cr-at-eol <file>` is empty but `git diff <file>` is not | **E** (Encoding/CRLF) | Step 3-E |
| no markers, file changed, build/typecheck/tests fail after merge | **SEM** (Semantic) | Step 3-SEM |
| workflow: applying a fix across release branches | **HF** (Hotfix) | Step 3-HF |
| none of the above | **[MANUAL REVIEW REQUIRED]** | catch-all (see NEVER rule) |

A file can match multiple types (e.g. a binary asset moved inside a renamed directory → **B + DR**). Apply the *most restrictive* protocol first: `B` before `DR`, `CC` before anything else, `SM` before `T`.

## Step 3: Resolve by Type

### Step 3-T — Textual

```
TRY 1 — Automatic UNION:
  WHEN both sides are additive relative to BASE (BASE→A added X; BASE→B added Y)
  THEN final = BASE + X + Y, ordered logically. Commit.

TRY 2 — Pattern from table:
  WHEN the situation matches a known pattern below
  THEN apply the prescribed resolution.

TRY 3 — Ask the user:
  WHEN TRY 1 and TRY 2 do not apply
  THEN escalate with structured question (see §Asking the User).

NEVER — `git checkout --ours/--theirs <file>` on entire files without explicit user confirmation.
  ESCAPE HATCH: allowed for generated artifacts declared via `.gitattributes merge=ours`.
```

**Read the three-way diff (diff3) before resolving:**

```
  <<<<<<< HEAD (ours)
STYLES = ("formal", "casual", "pirate")
  ||||||| common ancestor (BASE)
STYLES = ("formal", "casual")
  =======
STYLES = ("formal", "casual", "robot")
  >>>>>>> origin/main (theirs)
```

BASE is the pivot: ours added `pirate`, theirs added `robot` → UNION → `("formal", "casual", "pirate", "robot")`.

**Resolution patterns:**

| Pattern | Situation | Resolution |
|---|---|---|
| **Additive** | Both sides added different code near same location | Keep ALL additions, order logically |
| **Competing edit** | Both sides changed same line to different values | Read BASE for original intent. Preserve BOTH intents; if impossible → escalate |
| **Bug fix vs feature** | One side fixed a bug, the other modified the same area | Include the fix AND the feature; verify the fix still applies |
| **Adaptation merge** | One side refactored the architecture, the other added features on the old one | Accept the refactored architecture. Reimplement features within the new API |
| **Config files** | Different values in `pyproject.toml`, `package.json`, etc. | Union of keys. Shared keys → analyze per-key |
| **Version strings** | Different version numbers | Use a placeholder — version-bump step overwrites this |
| **Delete vs modify** | One side deleted, the other modified | Escalate via Step 3-S |

**Understand WHY before editing:**

```bash
git log --oneline origin/main -- <file>    # why theirs changed this
git log --oneline HEAD -- <file>           # why ours changed this
```

**After editing:**

```bash
grep -n "<<<<<<< \|>>>>>>> \|======= \||||||| " <file>   # must be empty
git add <file>
```

### Step 3-L — Lock-file

```
TRY 1 — Regenerate from manifest:
  WHEN lock-file conflict (package-lock.json, poetry.lock, Cargo.lock, yarn.lock, pnpm-lock.yaml)
  THEN:
    [1] git checkout --theirs <manifest>   # or --ours, per policy; manifest drives lock
    [2] rm <lock-file>
    [3] <package manager regenerate>:
          npm install           # package-lock.json
          poetry lock            # poetry.lock (no --no-update if manifest changed)
          cargo generate-lockfile
          yarn install --frozen-lockfile=false
          pnpm install
    [4] git add <lock-file>
  CHECK: git status shows <lock-file> in "Changes to be committed", NOT in "Unmerged paths"

TRY 2 — Ask the user:
  WHEN package manager unavailable in environment
  THEN escalate: "Lock conflict: regenerate requires <pkg-mgr>; or choose --ours/--theirs"

NEVER — hand-edit `<<<<<<<` markers inside a lock-file.
  ESCAPE HATCH: allowed with stale CI cache + non-matching hash AND a package-specific
  integrity check (`npm audit signatures` / `poetry check` / `cargo verify-project`).
```

### Step 3-S — Rename/Delete, Modify/Delete

```
DETECT:
  git status --porcelain <file>
    DU / UD     → Modify/Delete   (D + M)
    AD / DA     → Rename/Delete   (D + R)
    AU / UA     → Add on one side, edited on the other

TRY 1 — Automatic by operation kind:
  CASE Rename/Delete:  default → escalate (semantic decision)
  CASE Modify/Delete:  default → escalate (context-dependent)

TRY 2 — Ask the user:
  THEN: "File {path}: one side {deleted}, the other side {renamed→<new>|modified}.
         Keep, delete, or apply changes and rename?"
  Resolution commands:
    keep+apply modifications:  git add <path>
    delete:                     git rm <path>
    apply and rename:           git mv <path> <new-path>; git add <new-path>

NEVER — silently accept a delete without checking whether the modified content was meaningful.
  ESCAPE HATCH: allowed with an explicit policy list (e.g. `auto-delete-on-conflict: generated/`).
```

### Step 3-DR — Directory Rename

Directory rename detection is on by default since Git 2.18. `merge.directoryRenames = true|false|conflict` controls it.

```
TRY 1 — Accept Git's auto-move:
  WHEN git applied a directory rename under its 3 safety rules
  THEN git moved new files automatically. Verify: `git status` is clean; `git log --follow`
       shows continuous history; diff the new paths.

TRY 2 — Disable detection and resolve manually:
  WHEN auto-rename produced a wrong target
  THEN:
    [1] git merge --abort
    [2] git config merge.directoryRenames false
    [3] git merge <branch>
    [4] manually `git mv` the new files to the correct location

TRY 3 — Ask the user:
  THEN: "Directory rename detected: {old-dir} → {new-dir}; {N} new files re-homed. Accept or review?"

NEVER — ignore conflicts when `merge.directoryRenames = conflict` (they are the signal).
```

### Step 3-B — Binary

```
TRY 1 — Automatic resolution (policy known):
  CASE "always ours" (generated, compiled artifact):
    THEN: git checkout --ours <path>; git add <path>
  CASE "always theirs" (incoming is authoritative):
    THEN: git checkout --theirs <path>; git add <path>
  CAUTION: during rebase, --ours is the BASE commit and --theirs is the replayed commit.
           Re-read $operation from Step 0 before issuing.

TRY 2 — Identity check (one side unchanged):
  WHEN git diff --stat BASE..OURS -- <path> shows no change
  THEN accept THEIRS.
  WHEN git diff --stat BASE..THEIRS -- <path> shows no change
  THEN accept OURS.

TRY 3 — Visual comparison + manual pick:
  THEN[1]: git show HEAD:<path>        > /tmp/ours_<name>
  THEN[2]: git show MERGE_HEAD:<path>  > /tmp/theirs_<name>   # rebase: REBASE_HEAD
  THEN[3]: open both in the native viewer
  THEN[4]: cp /tmp/<chosen> <path>; git add <path>

TRY 4 — Custom merge driver:
  WHEN format has a meaningful merge (SQLite, structured data files, protobuf)
  THEN: configure a driver via `.gitattributes` + `.git/config`
         Tokens available: %O (base) %A (ours) %B (theirs) %L (marker size) %P (path)
         Driver exit code: 0 = success; non-zero = conflict; >128 = crash (never use)

TRY 5 — Preventive configuration:
  WHEN file is semantically "always ours" (generated)
  THEN: .gitattributes:  <pattern> merge=ours
        .git/config:     [merge "ours"]\n  driver = true

VERIFY:
  [1] git diff --staged -- <path>   # expect "Binary files differ" or empty
  [2] git ls-files -u <path>        # must be empty
  [3] git status                    # path NOT in "Unmerged paths"

ABORT: git merge --abort   /   git rebase --abort   /   git cherry-pick --abort

NEVER — open a binary file in a text editor to "fix markers".
```

### Step 3-SM — Submodule

```
DETECT:
  [1] git status                     → "CONFLICT (submodule): Merge conflict in <path>"
  [2] git ls-files --stage <path>    → three entries with mode 160000
                                        (stage 1 = BASE, 2 = OURS, 3 = THEIRS)
  [3] git submodule status           → line prefix 'U'
  [4] If `.gitmodules` is ALSO conflicted, resolve it FIRST (Step 3-T).

PREREQUISITE — commit availability:
  RUN: git -C <submodule-path> cat-file -t <sha-theirs>
  IF error → git -C <submodule-path> fetch
  IF still error → SUBMODULE-ABORT (commit unreachable in upstream)

TRY 1 — Fast-forward to theirs:
  WHEN git -C <sub> merge-base --is-ancestor <sha-ours> <sha-theirs>   # exit 0
  THEN[1]: cd <submodule-path>
  THEN[2]: git checkout <sha-theirs>
  THEN[3]: cd ..; git add <submodule-path>

TRY 2 — Git's suggested resolution:
  WHEN output contains "Found a possible merge resolution for the submodule: <sha>"
  THEN[1]: cd <sub>; git log --oneline <suggested-sha>   # verify it is sane
  THEN[2]: IF sane: git checkout <suggested-sha>; cd ..; git add <sub>
  NOTE: Pro Git: "You probably shouldn't do this though" — do not skip verification.

TRY 3 — Manual merge inside the submodule:
  WHEN neither side is an ancestor (true divergence)
  THEN[1]: cd <sub>
  THEN[2]: git branch try-merge <sha-theirs>
  THEN[3]: git merge try-merge
  THEN[4]: resolve inner conflicts per Step 3-T
  THEN[5]: git commit -am "Merge: resolve diverged submodule"
  THEN[6]: cd ..; git add <sub>

TRY 4 — Plumbing (target SHA known):
  THEN: git update-index --cacheinfo 160000,<target-sha>,<submodule-path>
  THEN: cd <sub>; git checkout <target-sha>

VERIFY:
  [1] git submodule status <sub>     # prefix = space / '+'  (NOT 'U')
  [2] git ls-files -u <sub>          # empty
  [3] git status                     # entry in "Changes to be committed"
  [4] cd <sub>; git log -1 --oneline # expected commit

ABORT:
  [1] git merge --abort  (or rebase/cherry-pick --abort)
  [2] git submodule update --init --recursive
  [3] If state broken: git submodule deinit -f <path> && git submodule update --init <path>

NEVER — accept Git's suggested SHA without verification.
  ESCAPE HATCH: allowed for read-only vendored submodules whose SHA matches
  <parent>/.submodule-pins.txt.
```

### Step 3-CC — Criss-cross

```
DETECT:
  RUN: git merge-base --all <branch1> <branch2>
  IF returns 2+ SHAs → criss-cross confirmed
  ELSE             → regular graph

TRY 1 — Use `ort` (default since Git 2.33):
  WHEN strategy is default (ort, or recursive ≥ v2.50.0)
  THEN: Git builds a virtual merged base and applies 3-way merge.
  CAVEAT: "usually provides the right answer" — not always.

TRY 2 — MANDATORY verification:
  MANDATORY[1]: inspect the merge diff with the RIGHT command for the state:
    # BEFORE commit, while resolving the merge:
    git diff --cc                            # combined diff: only hunks that had conflicts
    git diff HEAD -- <critical-paths>        # what the resolution differs from OUR side
    git diff MERGE_HEAD -- <critical-paths>  # what the resolution differs from THEIR side
    # AFTER commit (merge commit is HEAD):
    git show --cc HEAD                       # merge's combined diff
    git log -p --cc -1                       # same, with log metadata
    # WRONG in this context: `git diff HEAD^..HEAD` — during unmerged state there is
    # no merge commit yet; after commit HEAD^ is the FIRST parent only (ours), which
    # hides what theirs brought in. Always use --cc or compare vs MERGE_HEAD.
  MANDATORY[2]: full test suite (not only smoke)
  MANDATORY[3]: manual diff review of critical paths

TRY 3 — Isolate via explicit merge-tree:
  WHEN TRY 1 produced a suspicious result
  THEN: git merge --abort
  THEN: git merge-base --all <b1> <b2>        # list every base SHA
  THEN: for each base-sha: git merge-tree <base-sha> <b1> <b2>
  COMPARE: outputs across bases. Any divergence → escalate.

NEVER — `-s resolve` on a criss-cross topology.
  The official test t/t6401-merge-criss-cross.sh marks this `test_must_fail`.
  NO ESCAPE HATCH — this is the only unconditional NEVER.

MANDATORY tag: every criss-cross resolution is [MANUAL REVIEW REQUIRED].
```

### Step 3-E — CRLF / Encoding

```
DETECT:
  git diff --ignore-cr-at-eol <file>   # empty → differences are ONLY line-endings

TRY 1 — Normalize via .gitattributes:
  WHEN repo lacks `core.autocrlf=true` AND no `.gitattributes text=auto`
  THEN[1]: git config core.autocrlf input    # Unix
           git config core.autocrlf true     # Windows
  THEN[2]: echo "* text=auto" > .gitattributes
  THEN[3]: git add --renormalize .
  THEN[4]: git commit -m "Normalize line endings"
  THEN[5]: retry the merge

TRY 2 — Merge with renormalize:
  WHEN local merge with mixed line-endings
  THEN: git merge -Xrenormalize <branch>

TRY 3 — Manual via dos2unix / unix2dos:
  WHEN TRY 1–2 did not resolve
  THEN: dos2unix <file> (or unix2dos) then git add

NEVER — open the file in binary mode in a text editor to "convert endings".
```

### Step 3-SEM — Semantic

Semantic conflicts are invisible to Git: both sides merge cleanly at the text level, but the merged code breaks at compile or runtime.

```
SIGNALS (Git does NOT raise these):
  SIGNAL 1: merge succeeded (exit 0) but tests fail.
  SIGNAL 2: compile / typecheck error after merge.
  SIGNAL 3: import-chain broken (rename trap).

TRY 1 — Compile-time detection (by stack):
  CASE Go:      go build ./...
  CASE Rust:    cargo check
  CASE TS:      npx tsc --noEmit
  CASE Python:  for each touched module: python3 -c "import <module>"
                plus:  python3 -m py_compile <file>   +   pyflakes <file>
  CASE JS (no TS):  # no compile-time rename detection — fallback chain:
    [1] npx eslint --no-eslintrc --rule "no-undef:error" <changed-files>
    [2] node --check <file>               # syntax-only
    [3] npx depcheck                       # unused imports, missing deps
    [4] npx jest --findRelatedTests <changed-files>
    [5] npx madge --circular <entry>      # circular dependencies
    IF all clean      → accept merge but smoke test is MANDATORY
    IF any flags      → escalate with tool output
  CASE JVM:    ./gradlew compileJava    OR   mvn -q compile

TRY 2 — AI-assisted analysis:
  WHEN compile passes but tests fail
  THEN: assemble context (failing test output + merge diff + call-sites)
  THEN: ask an LLM a narrow question about the semantic conflict
  CAVEAT: ConGra (2024) — best LLMs 75–84% on textual, <65% on semantic (Microsoft, 2022).
  CAVEAT: complex (F+S+T) conflicts are often EASIER for LLMs than trivial ones
          (more context → better reasoning). Never skip human review.

TRY 3 — Manual review + bisect:
  WHEN AI cannot locate it and a test fails without a clear cause
  THEN: git bisect run -- <test-cmd>   # find the regressing commit

NEVER — commit a merge without running smoke tests. Semantic conflicts are invisible to Git.
  ESCAPE HATCH (non-production only): throwaway experimental branch may skip smoke with the
  literal tag "SKIP-SMOKE: experimental" in the merge commit body. Not valid for dev / main.
```

### Step 3-HF — Hotfix / Cherry-pick Workflow

```
WHEN: a fix must land in one or more release branches diverged from main.

[1] Identify all active release branches:
    git branch -r | grep -E '^origin/(release/|v[0-9]+-stable$)'

[2] Decide direction:
    SINGLE release branch   → cherry-pick from main to release, or merge main→release.
    MULTIPLE release branches (multi-branch backport) → "newer-first" (Chromium):
      — apply to the HIGHER-NUMBERED branch first (e.g. M122),
         THEN to the LOWER-NUMBERED branch (e.g. M121).
      — Numerical rule:  HIGHER number = NEWER = first.
      — Avoid the Russian word "старший" in instructions — it is directionally ambiguous.

[3] Apply:
    git checkout release/v2.12        # newer
    git cherry-pick -x <fix-sha>       # -x annotates "cherry picked from commit <sha>"
    # resolve conflicts via Step 3-T/SEM/etc.
    git push origin release/v2.12

    git checkout release/v2.11        # older
    git cherry-pick -x <fix-sha>
    git push origin release/v2.11

[4] Signed tag (kernel convention): each hotfix commit should carry a signed tag.

[5] Merge commit body: prefix "Hotfix:" + WHY the fix is needed and why it backports.

VERIFY:
  All target branches include the fix; `git log --oneline <branch> | grep <fix-summary>` finds it.

NEVER — skip the newer branch when backporting; a future merge of newer→older would
  re-introduce the bug because the fix is "missing upstream".
```

## Step 4: Cross-file Semantic Checks

After textual markers are gone, the code may still be broken. Run these BEFORE committing.

### a. Import-chain integrity

```bash
grep -rnE "^(from |import )" <merged-files>
```

Common breakage (*rename trap*): one side renames `sanitize_name → clean_user_input`; the other imports the old name in new code. No markers (the new file exists only on one side) — but `ImportError` at runtime. Grep ALL files for the old symbol and update every import site.

### b. API-shape consistency

If a function signature changed on one side (added required param, changed return type):
- Every caller on BOTH sides must adapt.
- Every test must expect the new return / error format.
- This is an **adaptation merge** — feature code must be rewritten on top of the new API.

### c. New files from one side

```bash
git diff --name-status HEAD MERGE_HEAD | grep "^A"
```

If a new module imports from files the other side changed, verify the imports still resolve.

### d. Test ↔ implementation alignment

After merging source files, verify tests match:
- Return type changed → assertions updated.
- Error messages changed → `pytest.raises(match=…)` / Jest `toThrow(/…/)` patterns updated.
- Imports moved → test imports updated.

### e. Cascading dependencies

Trace A→B→C chains. Common in modules like `combo → stats → shared`: a change in `shared` can silently break `combo` through `stats`.

## Step 5: Smoke Test Before Commit

**⛔ The merge commit must contain BOTH the textual and the semantic fixes.** Never split them into separate commits — that strands the repo at an intermediate broken state.

### a. Detect project stack

```bash
stacks=()
[ -f pyproject.toml ] || [ -f setup.py ]    && stacks+=("python")
[ -f package.json ]                          && stacks+=("node")
[ -f go.mod ]                                && stacks+=("go")
[ -f Cargo.toml ]                            && stacks+=("rust")
[ -f build.gradle ] || [ -f pom.xml ]        && stacks+=("jvm")
```

**Polyglot monorepo**: for each changed file, walk up from its directory until the first manifest appears — apply that manifest's stack. Do NOT run all stacks on every file.

### b. Run per-stack checks

| Stack | Compile check | Smoke test | Fallback for semantic |
|---|---|---|---|
| Python | `python3 -c "import <module>"` (per touched module) | `pytest <files> --tb=short -q` | `python3 -m py_compile`, `pyflakes` |
| Node (TS) | `npx tsc --noEmit` | `npx jest <files>` | — (TS already static-checks) |
| Go | `go build ./...` | `go test <packages> -v` | — |
| Rust | `cargo check` | `cargo test <targets>` | — |
| Node (JS, no TS) | *no compile check* ⚠ | `npm test -- <files>` | `eslint no-undef`, `node --check`, `depcheck`, `madge --circular` |
| JVM | `./gradlew build -x test`  /  `mvn -q compile` | `./gradlew test`  /  `mvn test` | — |

### c. On failure

1. Fix the issue NOW (update imports, adapt call sites, fix assertions).
2. `git add` the fixes — they become part of the merge commit.
3. Re-run smoke.
4. Only proceed when smoke is green.

## Step 6: Post-resolution Verification

```bash
git diff --name-only --diff-filter=U              # must be empty
grep -rn "<<<<<<< \|>>>>>>> " . --exclude-dir=.git # must be empty
git diff --staged --stat                          # review what you are about to commit
```

### Merge commit message conventions

```
Merge <type>: <one-line summary>

<WHY — business / technical rationale. not "what changed" — the diff already says that.>

Resolved conflicts in: <files>         # optional, only when conflicts occurred
Breaking changes: <list>                # optional, only when applicable
```

- `<type>` ∈ {`feature`, `fix`, `hotfix`, `release`}.
- Fast-forward merges and trivial `session → feat` / `story → feat` rebases may use a one-line message.
- Every non-trivial merge commit MUST have a non-empty body.
- For hotfixes, body MUST include the ticket / incident reference and backport target list.

Then:

```bash
git commit --no-edit    # keeps the merge message Git prepared; or pass -m with the template above
```

## Step 7: Emergency Rollback

A merged commit that is found to be broken after the fact. Operation type (`$operation` from Step 0) decides the path.

```
CASE A — merge NOT yet pushed:
  git reset --hard HEAD~1                         # last resort; prefer revert for traceability
  git reset --hard ORIG_HEAD                      # Git records pre-merge head here

CASE B — merge pushed, NO further commits on top:
  git revert -m 1 <merge-sha>                     # -m 1 MANDATORY for merge commits: selects mainline parent
  git push
  # A future re-merge of the same branch WILL appear empty to Git.
  # To re-introduce the changes later, run `git revert <revert-sha>` first.

CASE C — merge pushed, additional commits landed on top:
  git revert -m 1 <merge-sha>
  # CAUTION: future re-merge needs `git revert <revert-sha>` first, otherwise Git
  #          considers those changes "already in main".
  git push

CASE D — force-push a shared branch (EMERGENCY; not recommended):
  # Coordination notification (Slack/Teams) REQUIRED before execution.
  git push --force-with-lease origin <branch>
  # --force-with-lease is NOT full protection; other developers can still lose work.
  # Prefer `git revert`-then-fix-forward over force-push in all but catastrophic cases.
```

**Verification after rollback**: run the full test suite on the rolled-back tip; file an incident note; link the revert commit back to the original merge commit in the message body.

## Dead Code Rule

If a conflict region contains dead or deprecated code, do NOT keep it "just in case". Dead code can be activated by feature flags, deployment scripts, or config changes. When in doubt, delete and let tests verify.

## Asking the User

When escalating from any TRY step, use this structured template — it gives the user enough context to answer without opening the repo:

```
Conflict in {file}  ({Type})
  Side A (HEAD):       {description}  (commit: {short-sha}, msg: "{subject}")
  Side B (incoming):   {description}  (commit: {short-sha}, msg: "{subject}")
  BASE was:            {description}
  Options:
    1) Keep A's version
    2) Keep B's version
    3) Suggested merge: {suggestion}
    4) Abort merge
```

## Lessons from Real-World Merge Disasters

**Merge skew — CI lies after merge.** PR A passes CI, PR B passes CI, both merge → trunk breaks. Both PRs were tested against pre-merge trunk. Solution: merge queue runs speculative merge + batch CI; at minimum, run the Quality Gate AFTER the merge on the actual merged code.

**Rename trap (most dangerous — NO markers).** Branch A renames `calculate_bill() → compute_invoice()`. Branch B adds a new caller of `calculate_bill()`. Merge is clean (different lines). Runtime: `ImportError` / `NameError`. Step 4a catches this; `tsc --noEmit` / `go build` / `cargo check` catch it earlier where available.

**Dead-code activation (Knight Capital, $460M loss, 2012).** A repurposed flag reactivated dormant code during a partial deploy; eight servers ran new code, one ran old. This is NOT a merge conflict — it is governance failure (no peer review, no checksum verification, no rollback drill). Included because the Dead Code Rule and mandatory smoke tests exist to prevent the same pattern in merge workflows.

**Back-merge prohibition (Linux kernel).** Frequent `Merge branch 'linus' into my-branch` commits create criss-cross topologies and pollute bisect. Linus Torvalds (LWN): "if I see a lot of 'Merge branch linus' in your logs, I'm not going to pull from you". Upstream-first (Chromium) fixes this: code lands in trunk, then back-ports by cherry-pick or newer-first merge (Step 3-HF).

**Criss-cross silent corruption.** Real incident in jj VCS (#6369, 2024–2025, partially fixed in v0.34). Not Git-specific; `ort`/`recursive` mitigate it with a virtual merged base but cannot guarantee correctness when both bases yield different merge-tree outputs. Hence Step 3-CC TRY 2 is MANDATORY and `-s resolve` is a hard NEVER (Git's own `t6401` test proves it unsafe).

---

## References (primary)

- `git-scm.com/docs/merge-strategies`, `git-scm.com/docs/git-merge`, `git-scm.com/docs/git-merge-base` (`--all`)
- `git-scm.com/docs/git-submodule`, `git-scm.com/docs/directory-rename-detection`, `git-scm.com/docs/gitattributes`
- `git-scm.com/book/en/v2/Git-Tools-Advanced-Merging`, `git-scm.com/book/en/v2/Git-Tools-Submodules`
- `raw.githubusercontent.com/git/git/master/t/t6401-merge-criss-cross.sh` — `-s resolve` unsafe on criss-cross
- `docs.kernel.org/maintainer/rebasing-and-merging.html`, `docs.kernel.org/maintainer/pull-requests.html`
- `chromium.googlesource.com` — newer-first backport policy
- `github.blog/engineering` — merge queue + speculative merge
- `martinfowler.com/bliki/SemanticConflict.html` — canonical definition
