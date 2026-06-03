# Engineering Skills

Core engineering methodology skills for direct implementation work, debugging,
verification, planning, review handling, and agent-context repair.

## Disambiguation

- **Observed bug, failing test, regression, flaky behavior, or unexpected output?** -> `systematic-debugging`
- **Changing testable production behavior?** -> `test-driven-development`
- **About to claim work is complete / fixed / passing?** -> `verification-before-completion`
- **High-stakes or uncertain decision where a confident mistake is costly?** -> `doubt-driven-development`
- **Requirements are clear and user wants a detailed plan, not code?** -> `writing-plans`
- **Agent rules, handoff prompts, compact recovery, or context repair?** -> `context-engineering`

## Methodology

- **context-engineering** [289 lines] [AGENTS.md, rules, handoff, compact, context, recovery] — Agent-context curation and repair. Use when curating or repairing AGENTS.md/rules, handoff prompts, compact/clear recovery, large workstream switching, or diagnosing off-pattern agent behavior. Not for small code edits.
- **doubt-driven-development** [243 lines] [architecture, production, security, data, uncertainty, adversarial-review] — Bounded adversarial review. Use when a non-trivial decision is high-stakes or uncertain and a confident mistake would be costly, especially architecture, production/security/data changes, irreversible operations, cross-module invariants, or unfamiliar code. Not for routine edits.
- **systematic-debugging** [296 lines] [debugging, bug, test-failure, root-cause, regression, flaky, unexpected-output] — Evidence-first debugging. Use when there is an observed failure such as a bug, failing test/build, regression, production issue, flaky behavior, performance problem, or unexpected output. Not for planned feature work or final verification.
- **test-driven-development** [371 lines] [TDD, red-green-refactor, tests, regression-guard, production-behavior] — Test-first implementation workflow. Use when changing testable production behavior in direct work: features, bugfixes, refactors, or regression guards. Not for docs, config, generated files, prototypes, or bx pipelines where worker contracts already define testing.
- **verification-before-completion** [139 lines] [verification, tests, build, lint, smoke, completion-gate] — Final completion gate. Use when you are about to say work is complete, fixed, passing, ready for handoff, or ready for PR/commit. Requires fresh evidence from tests, build, lint, smoke checks, or an explicit unverified-risk note. Not for initial debugging.
- **writing-plans** [152 lines] [planning, implementation-plan, tasks, file-by-file, acceptance, tests] — Detailed implementation planning. Use when requirements/spec/design are already clear and the user wants a file-by-file, testable, bite-sized implementation plan rather than code. Not for quick edits or unclear brainstorming.
