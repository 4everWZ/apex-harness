---
name: apex-harness
description: Implement, resume, review, or verify changes affecting compatibility, shared behavior, data semantics or research results. Use for cross-module work, migrations, ML changes and deliveries spanning multiple milestones, contributors or commits. Skip low-risk local edits.
---

# APEX Harness

Judge risk by what breaks if the change is wrong. Trace the affected contract, callers, stored data, or experimental meaning before settling on a fix. A small edit can change the meaning of every result.

- State the changed claim and choose the smallest check that can credibly test it at the affected boundary. Reuse valid evidence for unaffected scope. Stop when the claim is supported.
- Resolve choices from the accepted contract and task inputs. Ask when those sources leave a material choice about the delivered behavior, data or evaluation semantics, or the permissible conclusion.
- If repeated repairs mainly support an earlier workaround, revisit the assumption it protects. Test a simpler in-scope alternative before adding another layer.

When starting or resuming planned work, check the next outcome and its dependencies against the current implementation and applicable evidence. Pick up at the first real gap, which may be verification alone. Verify each milestone against its intended outcome.

Consult [workflow](references/workflow.md) when judging consequences, rethinking a failing approach, or deciding whether to ask. Use [verification](references/verification.md) when choosing evidence, regression coverage, or a stopping point. Read [research and ML](references/research-ml.md) when model, data, training, inference, evaluation, or checkpoint semantics change.

For shared contracts, new domains or work spanning multiple milestones, contributors or commits, consult [delivery review](references/delivery.md) before the first write or writable delegation. Reconcile and confirm the integrated result at delivery.

Use `managing-project-docs` when available to persist approved work that needs coordination or resumption and to synchronize maintained owners as the contract, evidence or remaining work changes. Report evidence and material gaps.
