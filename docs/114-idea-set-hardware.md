# #114: per-set idea results and run hardware

Issue: https://github.com/healthtransformationlab/gemma-developer-agent-private/issues/114

## Done when

- Patchsmith `devset-exp025-c2/-c3/-c4` traces are in warehouse `20e58799ac61f0da`.
- `analysis/run_hardware.csv` has one row per run label (task set, agent, hardware, budgets, solved, timings).
- `analysis/ideas.csv` has per-set result columns and `is_consistent_code`.
- Hard36 hardware comparison is recorded (finding 19).
- Ledger rebuilt; tests pass. CPU / SQL only.

## Rebuild

```bash
python analysis/run_hardware.py --ideas --comparison
python analysis/research_ledger.py
pytest tests/test_run_hardware.py -q
```

Hardware order: Colab `nvidia-smi` / known evidence map, then tags, then label conventions (`k-`, `colab-l4`,
`devset-m31b*`); else `unknown`.
