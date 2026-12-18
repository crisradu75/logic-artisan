## Context

Trigger: security. The change moves a Copilot CLI permission decision for a guard hook (a protected
area), from ask to deny, on calls the guards did not fully check.

## Decisions

### The unread-parts ask raises the not-run flag

`run_dispatch()` already receives the reader's ask reason (`unread_parts`) and puts it first among
the asks. Its return becomes `bool(errored_enforcing or misdeclared or unread_parts)`. The block
path keeps returning `(2, False)`: a block is a deny on both hosts, and the flag means nothing
there. The Edit/Write dispatcher passes no reader, so its result cannot change.
- Rejected: naming the unread-parts ask beside the oversize ask as a second deliberate exception in
  `copilot-pretooluse.py`. It keeps a call whose wrapped body no guard read as an ask on Copilot,
  while a misdeclared guard's equally unchecked parts are denied: two answers for one situation.
- Rejected: setting the flag in the Bash dispatcher's `main()` from `_part_inputs` directly. The
  loop already holds the value, and one place computing the flag is what the one-dispatcher
  change set up.
- Rejected: also flagging the oversize-command ask. Not in this change's scope; that exception is
  named and tested in the adapter, and changing it is a separate decision.

### Proof that Claude Code decisions do not move

Every hook input the base hooks suite sends through a subprocess is recorded, then replayed through
the base commit's hooks (`git archive`) and the new ones, plus synthetic inputs for each unread
cause. Exit code, stdout, stderr and the flag are compared byte for byte, and the Copilot adapter
is replayed on the same inputs. The only allowed differences are the flag, and the adapter's
answer turning from ask to deny, on inputs whose dispatcher reason holds the unread-parts text.
Throwaway script in the session scratchpad.
