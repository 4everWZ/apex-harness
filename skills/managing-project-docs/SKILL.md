---
name: managing-project-docs
description: Create, update, consolidate, or retire maintained project specifications, acceptance results and feedback, decisions, work plans, or handoffs. Use to find where accepted requirements from an SRS belong, or to synchronize a spec with accepted changes and verification results. Skip routine prose edits and one-off writing.
---

# Managing Project Docs

Choose the maintained owner and lifecycle for the information first. Reuse a suitable README, API reference, issue system, or existing section. Follow the user's paths and repository conventions.

A specification owns the accepted behavior, interfaces, invariants, and acceptance criteria. Keep one brief current conclusion about implementation and verification alongside the contract. Link to the existing owner of remaining work or current acceptance. Establish an acceptance owner when actual results or valid feedback need continuing maintenance, or when the task explicitly assigns that role. Keep raw runs in their evidence system.

An SRS, issue, brief, or benchmark definition can supply requirements for the task. Preserve any maintained role assigned by the user or repository. Carry unchanged guarantees into a discussion draft or maintained specification. Trace affected operations through success, failure, retry, and persisted effects. Preserve the stated operand, units, grouping, and operation order of source constraints. When validation transforms a value for one check, keep other checks on the inputs the source specifies. Put accepted requirements into their specification owner and keep proposals identifiable. Retain a separate copy of an input only for a distinct reference purpose. Edit the source when the task or its established maintenance role calls for it. When separately checkable requirements make partial delivery easy to miss, map them to implementation and evidence in the existing spec, work plan, or working context.

Create an artifact when its information needs an owner of its own. Use a decision record for independently useful rationale, a work plan for execution that must remain coordinated or resumable, and a handoff when responsibility actually transfers. An ordinary single-session edit may need only a small update to the existing owner, if any.

Start with the reference that governs the requested change. A specification-only task starts with specifications. Open another reference when the work actually involves its artifact or leaves a path or lifecycle decision unresolved.

- [Specifications](references/specifications.md) covers SRS absorption, missing contracts, technical layers, and synchronization of a contract and its conformance conclusion.
- Read [acceptance and feedback](references/acceptance.md) when maintaining ongoing results or deciding how feedback changes the current records.
- Use [topology](references/topology.md) to resolve canonical paths or defaults, consolidate, or retire artifacts. It links to fallback templates.
- Read [decisions](references/decisions.md) when establishing or maintaining an independent decision record. Read [work plans and handoffs](references/working-docs.md) when the task needs a maintained work plan or transfers responsibility.

When carrying out a saved plan, apply its [retirement rules](references/working-docs.md#retire-working-documents) before reporting completion, including work finished in the same session.
