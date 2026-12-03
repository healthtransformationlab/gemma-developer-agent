# #116: cross-set ideas view with hardware

Issue: https://github.com/healthtransformationlab/gemma-developer-agent-private/issues/116

## Done when

- README Ideas, `analysis/ideas.xlsx` (Cross-set sheet), `analysis/ideas.html`, and the ResearchForge ideas page show Practice 129 | Our 25 | Hard 36 | Leaderboard with direction arrows, hardware badges, and Repeats?.
- Filters: task set, hardware, 2+ sets. Sorted by sets filled then queue priority.
- Hardware panel with A100 vs 4xL4 hard36 note. Legend for level / one-set.
- Uses existing CSV cells and `run_hardware.csv` only (no recompute).
- Tests pass; review file; screenshot.

## Rebuild

```bash
python analysis/research_ledger.py
pytest tests/test_ideas_view.py tests/test_research_ledger.py -q
```

ResearchForge reads the same CSVs via `ledger_steer.measured_cards` / `hardware_summary` (local tree, not a git repo).
