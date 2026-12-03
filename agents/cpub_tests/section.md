### 3b. Get the Targeted Test Command for the File You Changed
- Once, before your first test run: call `run_skill_script` with `skill_name` `edit-fallback` and `file_path` `scripts/install.py`, and no other argument (never `args`). It installs `/tmp/h/find.py`.
- After your edit, run `python3 /tmp/h/find.py --tests <the file you changed> <two to five names from the issue>`. It prints one line, `Tests to run: python3 -m pytest ... -x -q`: the changed file's own test module first, then the test files that mention those names. Run exactly that command as your targeted test.
- Use it instead of a check script you write yourself: a script of your own can pass while the repository's own tests for that code fail.
- If those tests fail on the behaviour the issue describes, correct your edit once and run them again. If they fail for reasons unrelated to the issue (missing fixtures, import errors), ignore them as step 3 says and submit.
- If the install or `find.py` fails, go on with step 3 as written.
