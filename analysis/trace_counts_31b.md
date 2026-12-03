# 31B trace counts

Written by `analysis/trace_counts_31b.py`; one section per run.

## c31be8: 129 task-runs, 31 solved, 19 with no patch

| How the run ended | Runs | Solved | No patch | Median seconds |
|---|---|---|---|---|
| calls_used_up | 55 | 10 | 15 | 277 |
| time_used_up | 7 | 0 | 3 | 481 |
| ended_itself | 67 | 21 | 1 | 181 |

| Compactions in the run | Runs | Solved |
|---|---|---|
| 0 | 12 | 7 |
| 1 | 34 | 11 |
| 2 | 52 | 13 |
| 3 or more | 31 | 0 |

First compaction at model call (median): 14. Mean share of a run's seconds in steps with a compaction: 18.1%.

| Solved runs, seconds | 50th | 75th | 90th |
|---|---|---|---|
| first edit | 50.0 | 115.0 | 154.0 |
| last edit | 140.0 | 189.0 | 285.0 |
| submit | 176.0 | 232.0 | 284.0 |
| end | 181.0 | 237.0 | 290.0 |

Solved runs that ended after 300 s: 3; after 360 s: 2. Solved runs whose last edit came after 285 s: 2.

| Warning replayed | Fires on solved | Fires on failed |
|---|---|---|
| no edit by 125 s | 6 of 31 | 57 of 98 |
| no edit by 160 s | 3 of 31 | 42 of 98 |

## m31be: 129 task-runs, 32 solved, 31 with no patch

| How the run ended | Runs | Solved | No patch | Median seconds |
|---|---|---|---|---|
| calls_used_up | 35 | 5 | 11 | 244 |
| time_used_up | 44 | 4 | 18 | 305 |
| ended_itself | 50 | 23 | 2 | 173 |

| Compactions in the run | Runs | Solved |
|---|---|---|
| 0 | 12 | 6 |
| 1 | 63 | 19 |
| 2 | 41 | 7 |
| 3 or more | 13 | 0 |

First compaction at model call (median): 16. Mean share of a run's seconds in steps with a compaction: 16.1%.

| Solved runs, seconds | 50th | 75th | 90th |
|---|---|---|---|
| first edit | 75.0 | 132.0 | 171.0 |
| last edit | 117.0 | 171.0 | 206.0 |
| submit | 170.0 | 207.0 | 251.0 |
| end | 184.0 | 227.0 | 303.0 |

Solved runs that ended after 300 s: 4; after 360 s: 0. Solved runs whose last edit came after 285 s: 0.

| Warning replayed | Fires on solved | Fires on failed |
|---|---|---|
| no edit by 125 s | 8 of 32 | 61 of 97 |
| no edit by 160 s | 5 of 32 | 52 of 97 |

## c31be8 against m31be

Solved by both: 24. Only c31be8: 7 (fastapi_11194, fastapi_14419, fastapi_14616, fastapi_5624, requests_6644, rich_2725, rich_4077). Only m31be: 8 (fastapi_14873, fastapi_15589, requests_7309, requests_7315, rich_3480, rich_3718, rich_3777, rich_4075). Either: 39.

