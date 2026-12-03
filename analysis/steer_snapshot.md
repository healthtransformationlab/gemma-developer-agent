# Steer snapshot

## What we learned
- patch fails tests: 815 tasks in 56 runs (100.0% of runs), example c31be-nlp25 htlnlp_116
- edit failures: 324 tasks in 53 runs (94.6% of runs), example c31be-nlp25 htlnlp_191
- repeated reads: 984 tasks in 52 runs (92.9% of runs), example c31be-nlp25 htlnlp_116
- no patch call cap: 78 tasks in 29 runs (51.8% of runs), example devset-c31be8-c1 fastapi_14371
- no patch time: 58 tasks in 27 runs (48.2% of runs), example c31be-nlp25 htlnlp_226

## What failed and why
| Pattern | Runs | Tasks | Share | Example |
|---|---|---|---|---|
| no_patch_call_cap | 29 | 78 | 51.8% | devset-c31be8-c1 fastapi_14371 |
| no_patch_time | 27 | 58 | 48.2% | c31be-nlp25 htlnlp_226 |
| no_patch_gave_up | 10 | 17 | 17.9% | devset-c31be8fix-c2 requests_6757 |
| patch_fails_tests | 56 | 815 | 100.0% | c31be-nlp25 htlnlp_116 |
| patch_stripped | 0 | 0 | 0.0% |   |
| edit_failures | 53 | 324 | 94.6% | c31be-nlp25 htlnlp_191 |
| write_refused_outside_workspace | 27 | 334 | 48.2% | c31be-nlp25 htlnlp_170 |
| command_timeouts | 17 | 44 | 30.4% | c31be-nlp25 htlnlp_pr29 |
| repeated_reads | 52 | 984 | 92.9% | c31be-nlp25 htlnlp_116 |
| context_wipes | 3 | 4 | 5.4% | devset-c31be8-c3 rich_3471 |

## What runs next
| Order | Idea | Machine |
|---|---|---|
| 1 | Force a test before submit | Colab, GPU not recorded |
| 2 | Bound the searches, read a caller or a test, and recover a failed edit | Colab, GPU not recorded |
| 3 | Submit the E4B stack | Colab, GPU not recorded |
| 4 | Keep the Patchsmith-style repair policy | Colab, GPU not recorded |
| 5 | Use edit anchors of one to three plain lines | Colab, GPU not recorded |
