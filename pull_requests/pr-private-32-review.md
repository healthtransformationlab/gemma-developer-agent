# Private PR 32 review: 31B-e8 writes its scratch scripts with run_command, not write_file

Refs #31 (private; the Colab result closes it). Files: `agents/e8_scratch/build.py`, `tests/test_e8_scratch_build.py`.

## Findings (verified)

- ✅ The built prompt differs from `af1e006`'s in exactly the scratch-script sentence (`diff -r` against
  `git archive af1e006`); every other file is identical.
- 🟡 Should fix (not blocking): with `write_file` closed off, the agent may write scratch files in `/workspace`
  instead and leave them in the patch. The sentence says to delete them; the paired run will show whether
  scratch-only patches (7 of 65 failed patches before) go up.
- 🔵 Nit: the evidence (86 of 129 runs, 113 calls) is from the spans in `/Shared/coding-agent-runs`, grouped by tool
  and status; the query is in the session record.

## Compliance

| Rule | Result |
|---|---|
| Test first | ✅ the build test failed (no module) before `build.py` existed |
| One change | ✅ one sentence |
| The owner's choice | ✅ tested before it is entered (November 17) |

## Checks

- `pytest -q tests`: all pass. Five bundles uploaded: `e8fix-nlp25` and `devset-c31be8fix-c1` to `-c4`, queued after
  the combined agent.

## Verdict

Ready to merge once CI is green; #31 stays open until the paired result.
