# Repository rules

- This repository targets Codex only.
- Keep skills independently discoverable through their frontmatter. Add a skill only for a distinct responsibility.
- Execution and documentation responsibilities must not overlap.
- Preserve existing repository documentation conventions before applying fallback paths.
- Keep deterministic tooling independently runnable under `tools/`. Share its contracts across CLI, checks and optional integrations. Avoid duplicate routing, reminders and workflows.
- Keep project rules in project configuration. Hooks require explicit user enablement and trust.
- Keep fallback templates under `skills/managing-project-docs/assets/templates/`.
- Static validation must not be described as behavioral evaluation.
- Keep static validation structural; do not encode preferred wording, headings, metadata, or workflow behavior as validation rules.
