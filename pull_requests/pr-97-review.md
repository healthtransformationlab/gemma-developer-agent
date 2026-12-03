# PR 97 review: Databricks Issues Beta → quality-loop ideas design

Closes #96. Reviewed by the author's session; no second reviewer.

## Findings

Nothing blocking.

- **Scope:** one new file, `docs/superpowers/specs/2026-11-21-dbx-issues-to-ideas-design.md`. No code or ledger CSV changes.
- **Review notes encoded:** UC-only impact ranking (not Issues severity); `pattern_resolved` via post-fix UC checks (merged PR insufficient); tooling vs agent buckets; untested ideas that name the failure; no auto GPU/submit; untrusted LLM issue text; Nov 21 eight-issue fixture table.
- **Mirror:** same text under `researchforge-gemma/docs/superpowers/specs/` (not a git repo); this PR is the durable copy.
- **Not checked:** implementation (out of scope); live Issues API field names for evidence trace ids.
- **Numbers:** fixture rows cite prior measured outcomes (17→12, etc.) as design expectations for tests, not new run results.
