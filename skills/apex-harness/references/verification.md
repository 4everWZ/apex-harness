# Verification

Start with the affected claim and its authorized requirement or accepted deviation. Use existing evidence when it covers the affected behavior. Choose a check that can distinguish the plausible failures by reading a call chain, loading the real configuration or checkpoint, tracing a tensor boundary, or running a focused behavior check. Exercise the actual affected path when the claim concerns runtime behavior.

For a numerical contract, check the supported representation at the boundary relevant to the changed claim. Intermediate arithmetic can overflow or lose precision even when inputs and final results fit. When persistence is part of the guarantee, round-trip representative boundary values and distinct identities through the actual storage format. An encoding can merge inputs the domain keeps separate, such as identifiers with distinct code-point sequences. Probe that boundary when a change introduces serialization.

Use a broader suite, benchmark, or dedicated harness when it resolves material uncertainty or the repository requires it. Keep a regression test when the behavior is stable and the check earns its ongoing maintenance. Test-first helps when it isolates a reproducible defect or pins down a stable contract.

Use a checksum or revision identifier when byte identity, integrity, reproducibility, or auditability is part of the claim. Keep raw evidence in its existing system.

Change the input, environment, check, or hypothesis before repeating a stalled verification attempt. If the last check cannot distinguish the remaining explanations, return to the source of truth and choose a check that can.

Stop when credible evidence covers the changed claim. State the supported scope and any material evidence gap. Structural validation supports structural claims.
