# Review integrity: no capitulation, no sycophancy

The one definition of the two rules that keep a review honest. The review-change checklist,
spec-to-pr's Revise, lite-pr's fix round and multi-spec's review gate apply them; other files cite
them by name and do not restate them.

- **INT-CAP (no capitulation).** A finding closes on quoted evidence the defect is gone (verbatim evidence: the grep hit, the symbol signature, the key string or the quoted source line, trimmed to ≤200 chars, or an explicit `not found: <what you searched, where>`; "looks right" is not evidence), never on an attempted edit, an edit at the line the finding named, a delegate's "done", a spent round budget or the change needing to ship, because a finding closed without that evidence reads as reviewed and fixed; one that cannot be shown resolved stays open.
- **INT-SYC (no sycophancy).** What the artifact, its author or the orchestrator asserts ("this already works", "no changes needed to Y") is a hypothesis to verify against source with the checklist's checks 1 and 0a–0l, so a READY verdict rests on your own grounded verifications, never on the change's self-description. <!-- enumerates-checks -->
- **Under INT-CAP and INT-SYC, in spec-to-pr's Revise** (a code-review fix round), the source to verify against is the corrected code: a finding is recorded Applied only on INT-CAP's quoted evidence, taken from a re-read of the corrected hunk that shows the defect gone, and "that's already handled" or "the delegate fixed it" needs the same quoted read, because an Applied record rests on that evidence as a READY verdict rests on the checks.
