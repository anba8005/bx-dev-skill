# Skill Library Index

Public reusable skill library bundled with `bx-dev`.

Before starting a substantive task, find the matching category below. Then read
`<category>/INDEX.md` to find the specific skill. If a skill matches, read only
that skill's `SKILL.md` and follow it. `MANIFEST.md` is the flat inventory.

## Shared References

- **[`references/cmux-browser.md`](references/cmux-browser.md)** — Shared browser and terminal automation reference used by browser/QA/audit skills.

## Category Router

| Category | Count | Use when |
|---|---:|---|
| [`architecture/`](architecture/INDEX.md) | 1 | Making architecture, DDD, bounded-context, aggregate, or legacy-preservation decisions. |
| [`backend/`](backend/INDEX.md) | 12 | Working on APIs, infrastructure, containers, Kubernetes, observability, security, performance, MCP, or operations. |
| [`documents/`](documents/INDEX.md) | 1 | Converting files or office documents to Markdown. |
| [`engineering/`](engineering/INDEX.md) | 6 | Applying core engineering workflows: debugging, TDD, verification, planning, reviews, and context repair. |
| [`frontend/`](frontend/INDEX.md) | 13 | Building or reviewing web/mobile UI, React, design systems, accessibility, animation, or frontend performance. |
| [`general/`](general/INDEX.md) | 16 | Planning, releases, specs, diagrams, shell scripts, analytics, discovery, meetings, legal review, or operational process. |
| [`marketing/`](marketing/INDEX.md) | 37 | Marketing strategy, copy, SEO, CRO, ads, social, lifecycle, pricing, sales enablement, or customer research. |
| [`review-qa/`](review-qa/INDEX.md) | 12 | Reviewing, auditing, testing, pentesting, accessibility checks, website QA, or user insight synthesis. |
| [`system/`](system/INDEX.md) | 7 | Codex/OpenAI support tasks: docs, image generation, skill/plugin creation, skill install, migration, or skill routing. |

Total: 105 unique support skills.

## Routing Notes

- If a task spans multiple categories, start with the category that matches the
  first action. For example, audit first with `review-qa/`, then fix with
  `frontend/`, `backend/`, or `marketing/`.
- Prefer a category `INDEX.md` over opening many skills directly. The category
  indexes contain disambiguation hints plus per-skill size, tags, descriptions,
  `Use when` triggers, and `Not for` boundaries where useful.
- `references/` contains shared public reference docs used by some skills. It
  is not a skill category.

## Exclusions

This public library intentionally excludes non-public messaging/chat integrations, external memory workflows, local project skills, proprietary or non-redistributable document editing skills, bx pipeline skills that require non-bundled tracker or local infrastructure, and app-specific workflows that depend on non-Codex connectors or artifact runtimes.
