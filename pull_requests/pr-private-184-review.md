---
pr: 184
branch: feat/180-001-idea-package
title: "001 US2: a scouted public config becomes a tested package in one command"
author: jcbowyer
reviewed_at: 2026-11-26
reviewer: in-session checklist (the Superpowers review skills are not installed in this session, so the session agent ran the rubric itself; safety points read in the code)
verdict: approve
---

# PR Review: a scouted public config becomes a tested package in one command

## Summary

Closes #180 (spec 001, US2). `analysis/idea_package.py` turns a public notebook into `agents/public/<slug>/`: a
package, a deterministic build and `SOURCE.md`. It checks the package on CPU with a byte-identical build, allowed
files only, and the competition's compiler. Its first real use shows that `kawh1111/g4-e4b-v3b` is byte-identical to
our E4B-pub, which is useful to know: that notebook is no new config. Approve.

## Checks

- **Downloaded code is never executed.** Code cells are parsed with `ast`. The `FILES` literal is read with
  `ast.literal_eval` on the string token only, and `write_text` targets are read from string parts. The one
  `subprocess` call runs the package's own generated `build.py`, written from our template, never a downloaded file.
- **Paths are refused when unsafe:** absolute paths, drive letters, empty, `.` or `..` parts
  (`_check_path`), and extensions outside the rulebook's list.
- **Test first:** 33 tests on both notebook patterns, written before the module, plus an unsupported notebook, both
  refusals, a byte-identical build and the compiler. Both interpreters pass, as the PR says.
- **Nothing is submitted;** the command prints a proposal only.
- **Data names:** `is_compiled` goes on the latest row by `notebook_ref`, as the plan's names say.
- **The merge:** main was merged in, and only `tasks.md` conflicted, between the ticked and unticked T5 and T6.
  The ticked one is kept.

## Findings

- 🔵 `SOURCE.md` says "not recorded" for version and licence until the scout's CSV exists. That is stated in the PR.

## Verdict

approve
