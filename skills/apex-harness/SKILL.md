---
name: apex-harness
description: Implement, review, or verify substantial engineering changes and small edits that can affect compatibility, shared behavior, data semantics, or research results. Use for architecture changes, cross-module refactors, migrations, and changes to ML training or evaluation. Skip low-risk local edits.
---

# APEX Harness

Judge risk by what breaks if the change is wrong. Trace the affected contract, callers, stored data, or experimental meaning before settling on a fix. A small edit can change the meaning of every result.

- State the changed claim and choose the smallest check that can credibly test it at the affected boundary. Reuse valid evidence for unaffected scope. Stop when the claim is supported.
- Resolve choices from the accepted contract and task inputs. Ask when those sources leave a material choice about the delivered behavior, data or evaluation semantics, or the permissible conclusion.
- If repeated repairs mainly support an earlier workaround, revisit the assumption it protects. Test a simpler in-scope alternative before adding another layer.

Consult [workflow](references/workflow.md) when judging consequences, rethinking a failing approach, or deciding whether to ask. Use [verification](references/verification.md) when choosing evidence, regression coverage, or a stopping point. Read [research and ML](references/research-ml.md) when model, data, training, inference, evaluation, or checkpoint semantics change.

When a durable contract changes, keep the accepted change and current verification conclusion with their maintained owners. Consult `managing-project-docs` when an owner is missing or changes. Report the evidence behind the result and any gap that limits the claim.
