# Test-quality rules for gates

The second half of `test-quality.md`, which holds the rules for any test and says
when to read this file: the test being authored is a **gate** — a check whose
feature is detecting something, where a green run is the evidence everyone
downstream relies on. Every rule here guards one failure: the suite goes green and
the coverage is imaginary.

## A non-vacuity floor must track its population

A guard that scans a set of files often carries a floor — `assert len(files) >= N` —
so that a discovery collapse fails loudly instead of passing over nothing. The floor
only does that job while `N` sits *near* the real count. Left far below it, the floor
becomes decorative: it still passes, so it still reads as protection, while a large
collapse sails through.

So: **whenever the population changes, re-derive the floor from the new real count in
the same edit** — a move, a rename, a scope split, a deletion. And **never lower a
floor to survive a change**, because a floor relaxed to go green certifies exactly
what it stopped checking.

Illustration: a floor of `>= 55` over 83 real files lets a 34% collapse pass, while a
floor of `>= 95` over 96 is the shape working as intended. Never quote a repo's current
floor from memory, because it moves; read it from the assertion.

State what you derived the number from, in the assertion's own comment, so the next
person moving the tree can re-derive it rather than guess whether the margin is
deliberate.

## An alarm must be able to fire at the volume it will really see

The floor above has a population you can count in the tree. An alarm over **runtime
traffic** — a nightly batch, a live rate, an incoming corpus — does not, and it fails
in a different way: its number sits **above** the volume it meets on an ordinary day,
so the enforcement path never runs at all. A rate floor that required 200 samples, in
a job seeing 113–190 a night, never fired.

So any new alarm, threshold or minimum-sample precondition carries, in a comment
beside itself:

1. **The steady-state volume it will see, and where that figure came from** — the
   query, log window or run, named so the next person can re-run it. The usual cause
   is a number chosen while holding a backfill-sized or full-corpus sample.
2. **The guard's outcome at both ends of that range**, which separates "cannot fire"
   from "fires constantly".
3. **Confirmation that the calibration sample sits inside that range** — and if it
   does not, which run it came from.

An alarm over an **aggregate** (a combined counter) also names the sub-population it
can no longer see, since one category can stop entirely while the total stays high.

When you prove such an alarm by handing it bad state (below), size the bad state to
the real operating point: a batch of 150 against a 200-sample precondition goes red,
a comfortable 500 passes and proves nothing about the volume it will meet. Do not rely
on planting against the live tree to find a precondition set too high: the guard's
comparison is correct, so mutating the precondition shows only as a *surviving* mutant,
not a red run, and a survivor is the signal most easily read as noise.

## Which gates are worth planting against

**Plant when a passing assertion is uninformative on its own** — the test asserts
*absence*: "no violations", "nothing found", "exit 0", an empty list. A broken
implementation produces the identical green.

**Skip it when the assertion pins a specific positive value** — a count, a string, a
returned shape. Break the code and the value changes, so the test already goes red
unaided. A fix for a review finding still earns its evidence; this only says which
technique supplies it.

## Prove a gate by planting what it is supposed to catch

Reading a gate does not establish that it works. Planting the thing it exists to catch
does: break it deliberately, watch it go red, restore exactly, watch it go green, and
report both halves, because a gate nobody watched fail is indistinguishable from a gate
that never looked.

## How planting goes wrong

**The plant must land on the tested value, not merely change the file.** A plant that
is a *superstring* of the asserted value still satisfies a containment check; a plant
in a comment beside the data changes nothing the test reads; a plant that leaves the
file malformed makes the guard reject a broken file, not detect the change. Before you
read the result: diff the planted file and confirm the change sits in the data;
re-parse it and confirm it is well-formed; and read the failure message — it must name
the value you planted. A non-zero exit that names nothing means the plant did not land:
restore and re-plant rather than recording a kill.

**A landed plant that dies is still not a pass — read the test that killed it.** A kill
proves the suite reacts to that edit, not that the assertion which tripped encodes the
behaviour wanted; a test written from a wrong belief kills mutants as reliably as a
right one. State what the killing assertion encodes and confirm that is the wanted
behaviour. Highest risk where the mutant is the **simpler** form of the code (a
conditional replaced by a constant): if the simpler form is correct, the test is
defending the bug.

**A plant reported by someone else is a claim, not a result.** When a delegate says it
mutation-tested its own guard, re-run one of its plants yourself before trusting the
guard, because the cost is one command and the failure is a guard everyone believes in.

**A mirror that greps the guard's own source proves only that a word was written.** A
test asserting the guard's source text contains certain strings cannot tell a guard
sound in both directions from one sound in one. Extract the comparison as a pure
function and feed it synthetic inputs in every direction the guard claims to check,
including volumes below any precondition.

**A guard scoped to more than one tree needs a plant in each tree.** A pattern copied
from a sibling guard carries the sibling's path assumptions, and its failure mode is
"matches nothing, exits 0". "I modelled this on guard X" is the trigger to plant in
every tree.

**A check planting cannot reach still has to be proven, structurally.** A minimum-count
floor, or a cap that only bites on malformed input, has nothing to change when you
plant against a correct tree. Mutate the *check* rather than the asset, or better,
write a test that hands the check bad state and asserts it notices: that test keeps
holding after a later refactor turns the check into a no-op.

**Planting is blind to an input space you never enumerated.** It exercises the
implementation you wrote, not the cases you failed to think of. For anything parsing an
external contract — command-line flags, a file format, an API shape — **enumerate from
the primary source first, then plant**; a plant set derived from the existing regex
only confirms the half you already had right. Name what you did not plant rather than
letting an all-green report imply coverage it does not have.

## N rules × M constructs is a cross product, not a list of cases

When a file carries several rules that must each handle the same set of constructs (a
guard matching several commands, a parser over several node types), every construct is
carried to every rule by hand and one gets missed. The signature: a construct is fixed
for one rule, review finds it missing on a second, then on a third.

**Test the cross product.** Enumerate the rules and the constructs, and generate a case
per cell, so a new rule must handle every construct and a new construct must reach
every rule. A cell that does not apply carries a written reason, because an unexplained
exemption is how a matrix quietly stops covering what it was built for. A length floor
over that reason ("longer than 30 characters") is decorative: any "n/a" padded to 31
characters passes it, so it reads as a guard while checking nothing. A per-bug test pins
the instance; a matrix cell pins the class. Prove the matrix by planting the
displacement and **running the whole file**, and claim only what that run showed: that
the matrix catches the plant, not that it was the only test that did.
