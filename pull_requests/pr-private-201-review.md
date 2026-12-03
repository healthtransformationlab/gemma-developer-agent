---
pr: 201
branch: fix/194-001-scout-cited-scores
title: "001 BUG2: ignore leaderboard scores in cited titles"
author: jcbowyer
reviewed_at: 2026-11-28
reviewer: Codex
verdict: approve
---

# PR review

The scout skips leaderboard score cues in cited titles and still accepts an adjacent first-person score. The historical CSV preserves the quotation from the source so reflagging clears the false claim. The required review skills were unavailable, so Codex applied the rubric directly.

Reviewed `841dfcb..8e24be5` across the parser, stored row and tests. The five regression cases failed before the fix and all 59 scout tests passed afterward. Reflagging changed the single reported notebook. Diff and content scans found no credentials, unsupported results or organization claims. The change affects scout reporting and requires no new settings, model runs or submissions. GitHub checks are pending on the review commit.
