# Workflow

## Judge the consequence

- **Tier A — material consequence.** Protect existing consumers, data meaning and integrity, security or payment guarantees, critical availability or recovery, and conclusions that depend on an experimental method. State the affected guarantee and check it directly. Examples include removing a field used by existing consumers, changing shared units or identity, weakening cache consistency, migrating stored data, and redefining a metric.
- **Tier B — controlled behavior change.** Use a focused check for ordinary feature work, compatible additions, or internal refactors with preserved guarantees. An optional response field, cache replacement with equivalent guarantees, and a dataloader concurrency fix that preserves data identity and order normally land here.
- **Tier C — local low-risk edit.** Inspect the change or use a quick check that can catch a mistake in copy, styling, logs, comments, or simple plumbing. Check the actual affected behavior if one of these edits changes what a consumer relies on.

Use the lowest tier the consequence supports. These tiers guide the evidence and user decisions that warrant attention. Explain the practical consequence when it matters to the user.

## Revisit a failing approach

When a series of fixes adds state, compatibility work, or lifecycle obligations mainly to sustain an earlier workaround, trace the failures back to the earliest decision that can still change. Test the key assumption of a simpler approach if it preserves the authorized behavior. Continue local repairs while evidence supports the underlying approach.

## Resolve material choices

Use the accepted contract, actual implementation, call sites, and task inputs to distinguish a defect from a different requested outcome. If they leave a material tradeoff unresolved, explain the failed assumption or competing requirements, the evidence, and the smallest viable options. Pause the dependent work while that choice is open. Higher consequence warrants better evidence and leaves the user's decision authority intact.

Synchronize accepted changes with the maintained contract. When implementation and contract disagree, surface the mismatch and support any conformance conclusion with evidence for the affected behavior.
