## Trigger

Cross-cutting: one script writes a new file into every set-up repo, and one rule is shared by two
skills and the chain merge gate.

## Decisions

**1. The orchestration rules go to `.claude/cla-orchestration.md`, outside `.claude/rules/`.**
Nothing loads it by itself; the short file points at it.
- Rejected: a second file under `.claude/rules/` with a path scope, because a path scope loads by the file being edited, not by whether the agent orchestrates.
- Rejected: a pointer into the plugin folder, because a rules file in a user's repo cannot resolve the plugin root.
- Rejected: a file under `cla.io/`, because setup promises never to overwrite anything there and this file is replaced on every run.

**2. Both files are checked before either is written, and the second file is written first.**
A fresh short file never points at a file that was refused.
- Rejected: writing the short file first, because a failure after it leaves a pointer to nothing.

**3. The stamp is written only when both files hold the running plugin's text.**
- Rejected: checking only the short file, because a deleted second file would then pass as set up.

**4. The shared definition takes the default path's rule whole.**
Any path not clearly docs, and a docs file the gate checks, plus the one case only the full path's rule caught: a docs file under a `src` folder, widened to any docs file the build or the product loads.
- Rejected: keeping the full path's suffix list as a fast first test, because a list is what let a Markdown-only change skip a gate that reads Markdown.

**5. The chain skills keep citing the default path's Test phase.**
That phase now reads the shared file, so the meaning is unchanged and their merge-gate wording, which tests pin, stays.

**6. A command-only skill lists no spoken trigger.**
Its description never reaches the model, so a quoted phrase there only misleads a reader.
- Rejected: enabling model invocation for the chain skills, because they merge pull requests unattended.

**7. The setup stamp script stays in its skill.**
- Rejected: moving it to the shared folder, because it loads the rules renderer from the folder it sits in and a move would make a shared script reach into one skill.
