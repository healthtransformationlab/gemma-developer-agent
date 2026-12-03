---
pr: 159
branch: chore/158-e4b-pub-package
title: "000 CHORE: package E4B-pub, the published 0.08 E4B config, as slot A's fallback"
author: jcbowyer
reviewed_at: 2026-11-25
reviewer: in-session checklist (files compared with the published notebook and our Budget-Fit bundles; validator and tests run)
verdict: approve
---

# PR Review: package E4B-pub as slot A's fallback

## Summary

Closes #158. It adds the package that slot A falls back to if E4B-all scores 0.05 or less (#156): the published E4B
config that scored 0.08, rebuilt byte for byte, with a reproducible zip and a test.

## Checks

- **Source.** The four files come from `kawh1111/g4-e4b-v10`'s embedded `FILES`. Temperature is set to 0.2: the author
  says v10 differs from the 0.08 config only in temperature (0.0). The check below corroborates that.
- **Budget-Fit match.** At 0.2, `configs/sampling.yaml` has sha256 `571a934e89911734`, the same as Budget-Fit's file in
  our `devset-cpub-*` bundles. `eval_config.yaml` (`916cf6cb34a6…`) is also Budget-Fit's. `agent.yaml` differs from
  Budget-Fit's only in the model line. So the reconstruction is the public bundle on E4B with the author's prompt.
- **Package.** The competition's `adk_submission.validate_directory` accepts it. It has one declared model, no adapter
  and allowed extensions only.
- **Reproducible.** Two builds give zip sha256 `5de17be106d03d0e…`, which the test pins.
- `pytest -q tests`: 379 passed, 3 skipped.

## Findings

- Blocking: none.
- Nit: the 0.08 is the author's own draw. The same author's other E4B variants drew 0.01 to 0.06. The plan treats it as
  a candidate with one draw, and slots B to D give the candidate with the higher mean more draws.
- The prompt is used as published from a public Kaggle notebook. It is credited in `build.py`.

## Verdict

**approve**
