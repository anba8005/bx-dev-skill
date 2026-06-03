# Orchestration Patterns

Use this reference when a skill relies on agent orchestration.

## Core Roles

- **Lead/orchestrator** owns routing, state, verification, and final decisions.
- **Worker/reviewer agents** perform one bounded task from the Lead's brief and return a report.
- **Persona prompts** define behavior for one agent. They are not orchestration controllers.

## Anti-Patterns

### A. Delegating ownership without verification

The Lead may delegate implementation, review, or QA, but must still inspect the result, run deterministic checks, and make the final call.

### B. Personas invoking other personas

A persona prompt must not instruct its agent to spawn another persona or subagent. Nested persona invocation makes ownership unclear, hides state from the Lead, and can create unbounded recursion. If a worker discovers work that needs another role, it should report that need to the Lead.

### C. Long-lived implicit context

Workers should receive the full task context needed for their bounded job. Do not rely on unstated memory from prior worker runs.

## Safe Pattern

Lead -> bounded worker/reviewer -> report -> Lead verifies, records state, and decides the next step.
