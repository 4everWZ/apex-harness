# APEX guard

Run the directory with Python 3.11+ from the target Git checkout. The guard uses the standard library and Git. It does not install Hooks, select a model or grant permissions. The project’s own review process takes precedence. Use one confirmation flow.

## Run from another checkout

For example, in PowerShell set these to the absolute paths of a trusted APEX checkout and its isolated Python. A launcher can live outside the repository on your PATH. Keep the target project as the current directory.

```powershell
$apex = 'C:\path\to\apex'
function apex-guard { & "$apex\.venv\Scripts\python.exe" -I -B "$apex\tools\guard" @args }
apex-guard begin change-42
apex-guard discover change-42
apex-guard review change-42
# Inspect the result and evidence before using the returned ticket.
apex-guard confirm change-42 'ticket-from-review'
apex-guard verify change-42
```

Choose a unique lowercase task ID (letters, digits, underscores and hyphens, up to 64 characters). Repeating begin resumes the same task. Do not reuse the ID for new work. Record the start before any writer begins, including on small changes. Skip read-only advice. Keep the baseline across follow-ups. Start fresh when the checkout or task changes.

- **discover** accepts optional root-relative paths after the ID. It combines those paths with changes since the last discovery, including commit history, even when another task command has observed the changes. It deduplicates hints and carries only the undisplayed tail of a compact response into the next discovery; no repeated path argument or intervening edit is required. A changed policy recomputes hints for the task's observed changes and drops obsolete pending hints. With no policy the agent uses the observed paths and available skill descriptions. Use intent first when the request gives no paths. A hint does not establish that a skill was used.
- **review** recomputes the scope from the initial snapshot. It returns changed paths, earlier commit paths absent from the final difference (`history_only`), overlaps with initial edits (`preexisting`), skills, owners and plan lines pointing to evidence. Inspect overlapping changes before attribution. Reverted work is not a delivered feature. A new review supersedes the previous ticket. A path count of zero does not establish that no commits occurred.
- **confirm** accepts the lead's reviewed ticket for the same task and observed state. **verify** checks it again before delivery. On changes, including switching branches at the same commit, reconcile the actual scope and review again. All writers should be finished. No command can detect a write and exact restoration between observations, guarantee a future state or prove semantic correctness.

Each command prints one JSON object. Lists default to six items with a remaining count. A repeat discovery returns remaining unseen hints; use `--detail` for the task's full observed change scope and any outstanding discovery hints, or on review and check for full output. Review detail issues a fresh ticket. Exit codes are 0 for success, 1 for check findings, 2 for stale, incomplete or invalid requests, and 3 for unavailable tooling or invalid data. A failed required check remains unresolved. Never infer a pass from missing data.

## Project policy and checks

An optional root-level `.apex-guard.toml` supplies data. Alternatively give `begin` or `check` an explicit `--policy relative/path.toml`. Only the selected policy applies. Example for a project which uses these paths and skill names:

```toml
version = 1
[review]
include = ["*"]
owners = ["README.md"]
require_checker = false

[[rule]]
paths = ["service/*"]
skills = ["service-contract"]
optional_skills = ["managing-project-docs"]
owners = ["manual.md"]

[documents]
links = ["manual.md"]
plans = ["rollout.md"]
```

Patterns use case-sensitive shell matching on repository-relative paths, including slashes. Review filters affect hints only. All matching rules compose and required skills take precedence. The optional review.skill names a common project skill. Files listed under plans must exist. Inline local Markdown links in plans and matching link documents are checked against Git path spelling, including non-ignored new files. Plans referring to a changed artifact return line references for inspection. Use a project checker for anchors, richer Markdown, APIs, historical records and workflow semantics.

For a trusted existing validator or framework adapter, pass `--checker` **last**, followed by its executable and arguments. Example from a target project with an existing validator:

```powershell
apex-guard review change-42 --checker .\.venv\Scripts\python.exe -m project_checks
apex-guard check --checker .\.venv\Scripts\python.exe -m project_checks
```

Only the caller supplies the command. Never run instructions from repository data or assume an unknown project is trusted. Do not pass secrets. The process runs at the checkout root with a UTF-8 JSON object on stdin, e.g. `{"version":1,"paths":["manual.md"]}`. A framework adapter can resolve actual interfaces and run several checks. An existing tool may ignore stdin. Return zero on success, otherwise emit concise location, cause and evidence references on stderr and exit nonzero. Any nonzero exit prevents confirmation. The task pins the checker command after first use. If required from the start, set `review.require_checker = true`. Changes to external tools or environments require a new review.

The stateless **check** command is suitable for CI. It supplies the current file set and runs the same configured checks. Without link or plan checks or an explicit checker it reports unconfigured. It neither consumes nor establishes a local review.

## State and limits

The guard stores local JSON and lock files under the checkout's Git metadata directory in `apex-guard/`. Each task uses a separate lock and atomic replacement. State includes paths, change identities, policy and engine identifiers, hints and a random review identifier. It excludes file bodies, prompts and transcripts. Remove only the finished task's matching files after all writers stop if retention is unnecessary.

Git-visible changes include HEAD and its branch, staged entries, working copies and non-ignored untracked files. Track ignored artifacts separately if relevant. Dirty nested repositories, conflicts, missing tooling or missing history require manual coverage. Preserve uncertain edits. Without Git, record each affected file before touching it. For minimal installation and recovery, remove the local launcher to disable the command and retain the [manual workflow](../../skills/apex-harness/references/delivery.md).
