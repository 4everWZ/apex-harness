# APEX guard

Run the directory with Python 3.11+ from the target Git checkout. The guard uses the standard library and Git. It does not implicitly install Hooks, select a model or grant permissions. The project’s own review process takes precedence. Use one confirmation flow.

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

## Optional local Codex lifecycle hook

Only opt in on a trusted APEX checkout; this is not needed for manual use. After updating the source repository, register the two user-level events using the same existing launcher or Python entry point:

```powershell
apex-guard install-hook
# Equivalent: & "$apex\.venv\Scripts\python.exe" -I -B "$apex\tools\guard" install-hook
```

The installer writes the standalone user `hooks.json` under `CODEX_HOME` (default `~/.codex`) with an explicit Windows command where appropriate. It preserves existing JSON handlers, refuses to mix actual inline hooks into a second source, and is idempotent. It does not alter trust records or enablement. In local Codex, review and trust the exact registered handlers via `/hooks` or the corresponding Hooks UI. Use the manual commands until trust is established. Remove or disable just the APEX handlers to stop automatic observation. See [official Codex Hooks](https://learn.chatgpt.com/docs/hooks). Personal Dot/cloud orchestration does not execute local command hooks even when another tool runs on the connected computer.

The adapter uses only `UserPromptSubmit` and `Stop`. It records a checkout-local baseline and supplies the task ID; all substantive work in the active milestone reuses it. Read-only turns reuse one unchanged baseline without a Stop notice or ticket. After an observed change, the default is a single advisory reminder for the unfinished milestone. Later turns keep the baseline without another automatic scan or reminder until a confirmation is observed. This is not an automatic semantic review or a requirement to complete a ticket for every small edit. At an actual delivery milestone the lead uses the existing review flow: inspect the real behavior, reconcile affected existing specifications, plans and acceptance evidence (use `managing-project-docs` if available), then confirm and verify that version. A confirmed current receipt closes the hook task at Stop; the next prompt starts the next milestone. A stale confirmed receipt needs review again.

A project can explicitly select its own canonical delivery workflow, even when that workflow is manual, by adding this data-only table to its existing `.apex-guard.toml`:

```toml
[codex_hook]
owner = "project"
```

For compatibility, the adapter also yields to a project with the existing `tools.ci.doc_guard hook` protocol when both prompt and stop invoke the same recognized handler and its module exists. Other unrelated hooks do not opt a project out. The declaration chooses a single workflow, not evidence that a project hook is trusted or enabled. If that hook is unavailable, run the project's own manual review. No project command or checker runs automatically.

If a project deliberately wants a stop-time continuation from the APEX fallback, set `[codex_hook] gate = "stop"` instead. A Git-observed task change with no current confirmation can then request **one** continuation for the active milestone. It preserves the baseline through steering and the continuation prompt. Unresolved coverage is reported, never an endless stop loop. Default `gate = "advisory"` does not block, and `owner = "project"` takes precedence over the gate. The adapter does not determine semantic risk or milestone completion from keywords, path counts or file extensions.

The automatic probe uses the same guard observation and verification contract, not a second checker. `verify --if-changed` reports unchanged when the observed task state still matches its initial state. The automatic probe is time-bounded (four seconds for a guard subprocess, eight seconds for the registered hook). If Git or the guard cannot observe the task, use manual review; no unavailable result counts as a pass. No per-shell or per-edit scan runs. The hook sends fixed short messages and an opaque task ID; it does not store or echo prompts, output, transcripts, or project policy text. Git observations disable external fsmonitor commands. Other checkouts and unfinished subagent work require explicitly integrated review; the lead waits for writers before confirming. Read-only and pending turns reuse their checkout-local task rather than creating one per turn. Confirmed receipts and unfinished task state remain recoverable; the existing task-specific cleanup rule below applies.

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

Git-visible changes include HEAD and its branch, staged entries, working copies and non-ignored untracked files. Track ignored artifacts separately if relevant. A nested linked worktree listed by Git with matching checkout and registration pointers has its own baseline. Review it in that checkout. Nearby untracked files still belong to the parent. Unrecognized nested repositories, dirty submodules, conflicts, missing tooling or missing history require manual coverage. Preserve uncertain edits. Without Git, record each affected file before touching it. To remove the CLI shortcut, remove its local launcher; disable the optional hook handlers separately. Retain the [manual workflow](../../skills/apex-harness/references/delivery.md).
