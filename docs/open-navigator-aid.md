# Open-navigator: an aid, not evidence

The owner's rule (November 17, 2026): open-navigator matters "as what it is", a lead-out rider. It can help us try an
agent change on code no model has seen, but its results are never findings, never cross-referenced with the contest
findings in [findings.md](findings.md), and never a reason to enter or hold an entry.

## Where it stands

A free check of the 11 small-fix candidates from open-navigator's history (commits that change source and tests
together, fixes of 15 lines or fewer): does each commit's test fail before the fix and pass after it, in a plain
local Python environment?

| Commit | What it changes | Result |
|---|---|---|
| bdfbcea4, f8575152 | date parsing in `packages/llm` | cannot run yet: the tests import the whole package and its dependencies |
| 5254c1c2 | `packages/ingestion` finance types | cannot run yet: dependencies |
| 80e6b93a | `packages/llm` network retries | cannot run yet: package import |
| 866d540c | `packages/core-lib` HTTP retries | cannot run yet: dependencies |
| f147b9ad | `packages/core-lib` pipeline schemas | runs; one test fails both before and after |
| 157562a8 | a Colab script | tests pass before the fix: not a fail-to-pass task |
| b699ac41 | `packages/ingestion` shapefiles | test skipped: needs the optional geopandas |
| e026a5cc, f08a81fa | contact scrapers | cannot pass: the tests read crawl data under `data/cache/` |
| 4a263d0d | a project-name rename across many files | not a bug fix |

So none passes yet. Six could still qualify once the repository's own environment is installed (its uv workspace;
installing `requirements.txt` by pip did not finish), which also decides the wheels a task set would need. Next, if
it is wanted: build that environment once, re-run the six, and only then a task set.
