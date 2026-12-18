## Context

Trigger: a cross-cutting change. The same three rule texts sit in up to five shipped files across
six skills, and each touches a protected area (honesty claims; anything shipped to other repos).

## Decisions

- **INT-CAP and INT-SYC get one shared home**, `_shared/references/review-integrity.md`, because
  both the pre-implementation checklist and the code-review Revise apply them. Why: a rule two
  skills read as authority belongs in `_shared/` (its README's rule).
- **The checklist's INT-CAP wording wins** (owner decision): a finding closes on quoted evidence the
  defect is gone. Revise's wording carried three things the checklist's lacked: the excuse "the
  change needs to ship", the re-read of the corrected hunk, and "that's already handled" / "the
  delegate fixed it" needing that read. All three are kept, so no meaning is lost: the excuse joins
  INT-CAP's list, and the re-read becomes the shared file's code-review clause. INT-CAP also gains
  its reason ("because a finding closed without that evidence reads as reviewed and fixed").
- **INT-SYC keeps its check-range marker** in its new home, so the check-label sweep still pins it.
- **The protected list copies use the master's item phrases verbatim**: the default list
  `money, personal data, accessibility, the user's own files, and anything shipped to other repos`
  and the floor `security, safety of writes to a user's files, and honesty claims`. The master's
  glosses (the narrowing of "shipped", the definition of an honesty claim) stay where each copy
  already had them or not; adding the narrowing where it was absent would narrow a rule.
- **The old seeded rule line becomes an earlier wording** in the seed script, so `/cla:cla-setup`
  on an existing repo lists it out and the new line in.
- **lite-pr names all five roles per set**, as `model-routing.md` does; the sizing table and
  `review-dispatch.md` still pick which roles run, so the dispatch itself is unchanged.

## Rejected alternatives

- Keep INT-CAP in the checklist and point Revise at it: a pre-implementation checklist is the wrong
  home for a code-review rule, and callers already disagreed on where it lived.
- Revise's wording wins for INT-CAP: overruled by the owner; "re-read shows" is weaker than quoted
  evidence. Revise keeps the re-read only as the method of getting that evidence: its clause records
  a finding Applied on INT-CAP's quoted evidence, taken from the re-read, never on the re-read alone.
- Replace the inline protected-list copies with pointers: rejected by the owner; those copies are
  read in other repos where a pointer into the plugin does not resolve.
- Change `model-routing.md` to lite-pr's wording: the routing file is the source; copies follow it.
