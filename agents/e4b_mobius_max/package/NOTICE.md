# Notice

This package is the "max" scaffold level of the Mobius AI Project study "Scaffolding Helps the Smallest Gemma 4 Agent,
Not the Larger Ones" (https://github.com/mobius-style/gemma4-scaffold-capacity, release 1.0.5, commit 7356b06), used
under the Apache License, Version 2.0. `prompts/system.md`, `configs/sampling.yaml`, `eval_config.yaml` and the tool list
in `agent.yaml` are the study's `prompts/system_full.md`, `configs/sampling.yaml`, `configs/eval_config.yaml` and
`configs/max/agent.yaml`, unchanged except that `MODEL_ALIAS` is set to `gemma-4-e4b-it-qat-w4a16-ct` and
`max_output_tokens` is 8192 instead of the study's 16384. On the competition's server (a 32,768-token context) the
study's value left a prompt only 16,384 tokens, and one task of our Kaggle safety run ended when a prompt passed it;
no answer in that run's 298 calls was longer than 5,124 tokens.

`prompts/analyzer.md` and `sub_agents/code_analyzer.yaml` come from the competition's sample submission
(`sample_submission/`), as the study's preregistration says, with the model set to `gemma-4-e4b-it-qat-w4a16-ct` and
the sample's 31B adapter (`tool_lora`) left out.
