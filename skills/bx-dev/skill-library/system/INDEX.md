# System Skills

Codex/OpenAI support skills bundled for public use: official docs, image
generation, skill/plugin authoring, skill installation, migration, and routing.

## Disambiguation

- **OpenAI API, Codex, model, or official docs question?** -> `openai-docs`
- **Generate or edit bitmap images?** -> `imagegen`
- **Create or update a Codex skill?** -> `skill-creator`
- **Install skills into Codex?** -> `skill-installer`
- **Create or scaffold a Codex plugin?** -> `plugin-creator`
- **Migrate instruction files, skills, agents, or MCP config into Codex?** -> `migrate-to-codex`
- **Route tasks across the skill library?** -> `skill-finder`

## Available Skills

- **imagegen** [356 lines] [image, raster, illustration, texture, sprite, mockup, transparent-background] — Image generation and editing. Use when the task benefits from AI-created bitmap visuals, image edits, mockups, textures, sprites, transparent-background cutouts, or visual variants from references. Not for SVG/vector/code-native UI assets.
- **migrate-to-codex** [114 lines] [migration, instructions, skills, agents, MCP, Codex] — Codex migration workflow. Use when migrating supported instruction files, skills, agents, and MCP configuration into Codex project or global files.
- **openai-docs** [167 lines] [OpenAI, Codex, API, docs, models, official-documentation] — OpenAI documentation lookup. Use when the user asks how to build with OpenAI products/APIs, asks about Codex itself, needs current official docs, model choice, model upgrades, or prompt-upgrade guidance.
- **plugin-creator** [243 lines] [Codex-plugin, plugin.json, marketplace, scaffold, manifest] — Codex plugin scaffolding. Use when creating a new local plugin, adding plugin structure, generating `.codex-plugin/plugin.json`, or updating marketplace entries and plugin metadata.
- **skill-creator** [416 lines] [skill, SKILL.md, instructions, resources, scripts, trigger] — Skill authoring guidance. Use when creating or updating a skill that extends Codex with specialized instructions, workflows, scripts, references, assets, or tool integrations.
- **skill-finder** [95 lines] [skill-router, discovery, library, matching, load-on-demand] — Skill library router. Use when a task needs matching against bundled skills and loading the right skill on demand.
- **skill-installer** [58 lines] [install, Codex-home, skills, curated, GitHub-repo] — Skill installation workflow. Use when listing installable skills, installing curated skills, or installing skills from a GitHub repository path.
