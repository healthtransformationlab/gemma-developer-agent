# Review: private PR 45, find.py names the functions to read first (#44)

Reviewed 2026-11-19 against `.conventions/AGENTS-common.md` and `AGENTS.md`.

## Rules
- Branch `feat/44-find-functions`, `Closes #44`: pass.
- Test first: 5 new find.py tests and 2 build tests; 158 passed, 4 skipped.
- Competition rules: only allowed extensions (.py, .md, .yaml); no .pyc (`sys.dont_write_bytecode`); 13 files in the zip; the scorer's stripped files are untouched.
- Numbers: the CPU check is reported as a top-3 or top-5 hit count with a sign test (p = 0.21 and 0.17), not as a resolve rate. No leaderboard claim is made.

## Code
- `rank_functions` parses with `ast` per file and skips files that fail to parse, so a syntax error in a task repo can't stop find.py. The block is left out when nothing matches, and the existing file list is unchanged below it.
- Output stays within `MAX_CHARS` (tested).
- Risk: three more lines in each find.py call, and the agent may read a function it ranked too highly. The Colab run (e8fn-nlp25) is what tests this.

## Blocking
None. This PR changes no rule, publishes nothing and starts no run itself. The Colab run is on the owner's subscription; the Kaggle submission waits for the owner's go.
