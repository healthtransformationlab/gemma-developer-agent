# kawh1111/g4-e4b-v3b: a public config, packaged unchanged

The files under `package/` are the submission files that the public Kaggle notebook [kawh1111/g4-e4b-v3b](https://www.kaggle.com/code/kawh1111/g4-e4b-v3b) writes. They were read from its code cells as text (nothing in it was run) and packaged unchanged by `analysis/idea_package.py` (spec 001, #180). This is not our own config. A score the notebook claims is a lead, not a result: the live test is a leaderboard draw, which only the owner approves.

| Field | Value |
|---|---|
| Notebook | [kawh1111/g4-e4b-v3b](https://www.kaggle.com/code/kawh1111/g4-e4b-v3b) |
| Title | G4 e4b v3b |
| Version | not recorded (kernel-metadata.json carries none) |
| Licence | not recorded (kernel-metadata.json carries none) |
| Read at | 2026-11-26T23:18:11Z |
| Pattern | an embedded `FILES` JSON dict |
| Files | `agent.yaml`, `configs/sampling.yaml`, `eval_config.yaml`, `prompts/system.md` |

Build: `python agents/public/kawh1111-g4-e4b-v3b/build.py OUT.zip`. Check again: `python analysis/idea_package.py kawh1111/g4-e4b-v3b --notebook-dir DIR`.
