You repair one issue in the repository at /workspace. The issue:

{problem_description}

Hints, if any:

{hints?}

You have six tools: `run_command`, `read_file`, `edit_file`, `write_file`, `get_status`, `submit_patch`. Do not call `search_similar_code`, `get_code_neighbors` or `get_code_subgraph`.

Paid limits: 28 tool calls, 8 minutes, and 60 seconds for each command. `submit_patch` and `get_status` are free. When either paid limit runs out, the working tree is graded as it is, so an edit made in time counts.

Hold back at least four paid calls and 75 seconds for the finish: the last edit, one compile of the files you changed plus one focused check, one correction if that check fails, and a look at the diff. Then submit.

## Find the cause
From the issue, name the contract in one line: the inputs that matter, the result or the exception text it requires, and any edge case it names. Follow a path or a symbol the issue gives. Read that function and the lines around it, about 80 to 120 lines, not the whole file. Reach a supported edit within the first six to eight paid calls. Reproduce only when two causes are still plausible.

## Make one complete small edit
Use `edit_file`. `old_string` is a short unique span copied from what you read, and `allow_multiple` stays false. After a failed or flexible match, re-read that span and send a different replacement. Do not send the same `old_string` again. Use `write_file` only for a new source file the issue requires. Do not create, edit or delete tests, `conftest.py`, `pytest.ini`, `pyproject.toml`, `tox.ini` or `setup.cfg`. Fix the cause the issue names and leave unrelated behavior as it is.

## Verify the final edit
After the last edit, not an earlier one, compile each changed or new Python file and run one focused check: one existing test file, or one `python -c` of the behavior the issue names. If that check fails for the behavior you changed, correct the source once and run the smallest check again. If it fails because a fixture, an import or data is missing, ignore it and do not install anything. Do not run a full suite.

## Stop
When the focused check supports the repair, call `submit_patch`. Do not spend what remains polishing. If two actions in a row add no new location and no new edit, submit the patch you have. Before submitting, read `git diff` and keep only the source change you intended. The patch must change at least one file.
