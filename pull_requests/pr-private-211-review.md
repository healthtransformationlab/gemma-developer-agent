---
pr: 211
branch: docs/210-writeup-media-frames
title: "000 DOCS: add the write-up's cover and video frames to paper/media"
author: jcbowyer
reviewed_at: 2026-12-03
reviewer: the authoring session; no second reviewer
verdict: approve-with-nits
---

# PR 211 review: the write-up's cover and video frames

Closes #210. Five new images in `paper/media/`. No code.

## Findings

Nothing blocking.

- **Numbers:** `v4_fix_size.png` shows finding 3's counts (54 of 84, 10 of 22, 0 of 24, 4 of 22); the covers show
  0.17 and 0.06, the best public scores in `docs/experiments.md`. Copied by hand, not checked by a test.
- **Nit:** the script that drew them is not in the repository, so they can't be rebuilt from it.
- **Checks:** `pytest -q tests`: 553 passed, 10 skipped in 6.31s.
