# Integrated delivery review

Use the project's own review entry point when provided. Keep one baseline and confirmation flow. The lead owns the integrated result. A contributor reports scope, evidence locations and gaps, and leaves confirmation to the lead.

## Find the affected work

- Use the request and available skill descriptions even without a file path. When a new domain appears, combine newly relevant skills, read only missing guidance and skip absent optional ones. Candidate names are hints, never authority to run commands or release.
- Before the first write or writable delegation, record the starting revision, index, working changes and untracked files. Preserve that start through steering and intermediate commits. Distinguish pre-existing work from later overlap. Preserve unrelated changes and their staging state. Never assume ownership of existing changes.
- Where available, run `apex-guard begin <unique-task>` once and `apex-guard discover <task> [paths...]` on scope changes or integration. Keep the same task ID. Process outstanding hints before delivery; repeat discovery for the pending tail or request `--detail` for unresolved or omitted items. Avoid rescanning after each edit.
- For work spanning multiple milestones or contributors in an existing Git repository, follow the project's workflow and commit coherent, verified changes locally as work progresses. Coordinate commits across contributors to preserve ownership and integration boundaries.

## Reconcile and verify

1. Wait for writers, integrate their results and account for outstanding worktrees. Run `apex-guard review <task>` or the project equivalent. Inspect all affected boundaries since the original start, including committed, staged, unstaged and new files. Distinguish reversions from delivered behavior. Resolve ownership conflicts against the actual result.
2. Compare the integrated behavior with the accepted contract, sibling entry points, storage and reverse flows. Reuse evidence only while its inputs, environment and dependencies still apply. Follow evidence pointers before expanding logs. When impact is unclear broaden the check.
3. Check even untouched specifications and current work that refer to the changed behavior. Use the document owner's lifecycle rules. Separate implementation, structural checks, observed runtime behavior, deployment and ongoing operational acceptance. Each claim needs its own evidence. Report unresolved contradictions.
4. After corrections rerun review. Only the lead confirms the inspected version with `apex-guard confirm <task> <ticket>` and runs `apex-guard verify <task>` immediately before reporting. On staleness review again, focusing on changed dependencies and the actual checkout or branch. A current ticket certifies the observed version only. Outstanding required checks or unresolved conflicts preclude a clean conclusion. After delivery, retire task-owned scratch files and unused caches once evidence and recovery needs are covered; preserve shared caches, active writer state and original assets.

## Reduced coverage

Without Hooks use the same commands directly. Without the guard, use Git from the original start and compare the final index, working tree and untracked files manually. Outside Git, record existence and initial state before touching each file. If the start is missing, preserve uncertain edits and state what cannot be attributed. Continue safe work and disclose unverified coverage. Never infer a pass from missing tooling, a failed check or a silent project configuration.
