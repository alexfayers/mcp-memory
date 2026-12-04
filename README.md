# Repository Coverage

[Full report](https://htmlpreview.github.io/?https://github.com/fayers-ai/memory/blob/python-coverage-comment-action-data/htmlcov/index.html)

| Name                                                 |    Stmts |     Miss |   Cover |   Missing |
|----------------------------------------------------- | -------: | -------: | ------: | --------: |
| conftest.py                                          |       12 |        1 |     92% |        15 |
| src/mcp\_memory/\_\_init\_\_.py                      |        0 |        0 |    100% |           |
| src/mcp\_memory/activity.py                          |      113 |        3 |     97% |152-153, 203 |
| src/mcp\_memory/api.py                               |      109 |        8 |     93% |66, 75, 102-103, 162, 192, 196-197 |
| src/mcp\_memory/api\_client.py                       |       21 |        3 |     86% | 28, 32-33 |
| src/mcp\_memory/atomic\_write.py                     |       31 |        3 |     90% |     34-36 |
| src/mcp\_memory/audit.py                             |      192 |        1 |     99% |       437 |
| src/mcp\_memory/backup.py                            |       99 |        4 |     96% |   130-133 |
| src/mcp\_memory/cli.py                               |      823 |       87 |     89% |199, 206-209, 228-233, 251-264, 269-278, 311, 323, 377, 379, 599, 621-622, 639-641, 655-656, 663-664, 668-670, 745-747, 833-834, 858, 970-971, 976-978, 1005-1006, 1070-1077, 1086-1088, 1140-1141, 1419, 1421, 1423, 1429-1431, 1455, 1457, 1463, 1465, 1468-1475 |
| src/mcp\_memory/config.py                            |      271 |        3 |     99% |410-411, 545 |
| src/mcp\_memory/dedupe.py                            |       35 |        1 |     97% |        45 |
| src/mcp\_memory/dream.py                             |      584 |       13 |     98% |281, 369-371, 381-383, 694, 699, 744, 836, 976-977 |
| src/mcp\_memory/dream\_status.py                     |      151 |        2 |     99% |  300, 334 |
| src/mcp\_memory/eval.py                              |      135 |        0 |    100% |           |
| src/mcp\_memory/export\_import.py                    |       74 |        4 |     95% |52-53, 88, 90 |
| src/mcp\_memory/git\_read.py                         |       19 |        2 |     89% |    27, 42 |
| src/mcp\_memory/hooks/\_\_init\_\_.py                |        0 |        0 |    100% |           |
| src/mcp\_memory/hooks/plugin.py                      |      548 |       27 |     95% |176-177, 296, 298, 326, 477, 710-711, 716-724, 746, 790, 847, 850-852, 871, 878-882, 944 |
| src/mcp\_memory/hooks/recall.py                      |      170 |        4 |     98% |105, 125, 130, 191 |
| src/mcp\_memory/hooks/review\_tracker.py             |       33 |        0 |    100% |           |
| src/mcp\_memory/hooks/tracker.py                     |      132 |        0 |    100% |           |
| src/mcp\_memory/jsonc.py                             |       74 |       11 |     85% |17, 19, 41-46, 62-64 |
| src/mcp\_memory/metrics.py                           |       86 |        0 |    100% |           |
| src/mcp\_memory/migrations/\_\_init\_\_.py           |        0 |        0 |    100% |           |
| src/mcp\_memory/migrations/runner.py                 |       32 |        4 |     88% |     24-27 |
| src/mcp\_memory/migrations/schema.py                 |       23 |        0 |    100% |           |
| src/mcp\_memory/models.py                            |       82 |        1 |     99% |        70 |
| src/mcp\_memory/nudge\_count.py                      |       32 |        0 |    100% |           |
| src/mcp\_memory/path\_migration.py                   |      122 |        5 |     96% |63, 65, 91, 112-113 |
| src/mcp\_memory/path\_resolver.py                    |       22 |        1 |     95% |        15 |
| src/mcp\_memory/payload.py                           |       12 |        0 |    100% |           |
| src/mcp\_memory/plan\_apply.py                       |      170 |        1 |     99% |        74 |
| src/mcp\_memory/provenance\_backfill.py              |       26 |        0 |    100% |           |
| src/mcp\_memory/relocate.py                          |       50 |        2 |     96% |     33-34 |
| src/mcp\_memory/server.py                            |      714 |       36 |     95% |100-101, 142, 173, 543, 553, 589, 602, 693-695, 699, 793-794, 824-825, 833, 841, 857-858, 926-927, 941-942, 1141-1142, 1287, 1682-1683, 1689, 1728-1732, 1736 |
| src/mcp\_memory/storage/\_\_init\_\_.py              |        5 |        0 |    100% |           |
| src/mcp\_memory/storage/bootstrap.py                 |       37 |        0 |    100% |           |
| src/mcp\_memory/storage/connection.py                |       69 |        0 |    100% |           |
| src/mcp\_memory/storage/operations/\_\_init\_\_.py   |        0 |        0 |    100% |           |
| src/mcp\_memory/storage/operations/maintenance.py    |       56 |        3 |     95% |193-194, 201 |
| src/mcp\_memory/storage/operations/reads.py          |      162 |        3 |     98% |303, 320-321 |
| src/mcp\_memory/storage/operations/transfer.py       |      126 |        2 |     98% |  224, 253 |
| src/mcp\_memory/storage/pure/\_\_init\_\_.py         |        0 |        0 |    100% |           |
| src/mcp\_memory/storage/pure/ranking.py              |       27 |        0 |    100% |           |
| src/mcp\_memory/storage/pure/rows.py                 |       66 |        4 |     94% |59, 67, 72, 82 |
| src/mcp\_memory/storage/pure/sql.py                  |       22 |        0 |    100% |           |
| src/mcp\_memory/storage/repositories/\_\_init\_\_.py |        0 |        0 |    100% |           |
| src/mcp\_memory/storage/repositories/entities.py     |      185 |        6 |     97% |55, 60, 124-126, 128 |
| src/mcp\_memory/storage/repositories/observations.py |      179 |        0 |    100% |           |
| src/mcp\_memory/storage/repositories/projects.py     |      125 |        1 |     99% |       157 |
| src/mcp\_memory/storage/repositories/relations.py    |       88 |        4 |     95% |101, 104, 130, 142 |
| src/mcp\_memory/storage/repositories/telemetry.py    |       49 |        1 |     98% |        75 |
| src/mcp\_memory/storage/services/\_\_init\_\_.py     |        0 |        0 |    100% |           |
| src/mcp\_memory/storage/services/fts.py              |       11 |        0 |    100% |           |
| src/mcp\_memory/storage/services/ids.py              |       42 |        0 |    100% |           |
| src/mcp\_memory/storage/services/integrity.py        |       24 |        0 |    100% |           |
| src/mcp\_memory/storage/services/provenance.py       |        9 |        0 |    100% |           |
| src/mcp\_memory/storage/services/triggers.py         |        9 |        0 |    100% |           |
| src/mcp\_memory/telemetry.py                         |      191 |        6 |     97% |65-66, 146-147, 173-174 |
| src/mcp\_memory/tool\_names.py                       |        4 |        0 |    100% |           |
| src/mcp\_memory/tool\_paths.py                       |       26 |        0 |    100% |           |
| src/mcp\_memory/usefulness.py                        |       73 |        2 |     97% |     51-52 |
| src/mcp\_memory/visualise.py                         |      195 |        5 |     97% |173, 250-251, 324, 328 |
| tests/\_\_init\_\_.py                                |       43 |        1 |     98% |        85 |
| tests/conftest.py                                    |       68 |        0 |    100% |           |
| tests/eval/\_\_init\_\_.py                           |        0 |        0 |    100% |           |
| tests/eval/badge\_endpoints.py                       |       27 |        1 |     96% |        48 |
| tests/eval/compare\_baseline.py                      |      206 |        3 |     99% |123, 135, 349 |
| tests/eval/eval\_baseline.py                         |       21 |        0 |    100% |           |
| tests/eval/eval\_fixture.py                          |      255 |        3 |     99% |590-591, 609 |
| tests/eval/eval\_harness.py                          |       72 |        0 |    100% |           |
| tests/eval/latency\_baseline.py                      |       24 |        0 |    100% |           |
| tests/eval/link\_scenarios.py                        |       79 |        0 |    100% |           |
| tests/eval/ranking\_replay.py                        |       24 |        0 |    100% |           |
| tests/eval/regen\_baseline.py                        |       28 |        1 |     96% |        71 |
| tests/eval/size\_baseline.py                         |       45 |        0 |    100% |           |
| tests/eval/test\_badge\_endpoints.py                 |       23 |        0 |    100% |           |
| tests/eval/test\_benchmark\_scenarios.py             |       58 |        0 |    100% |           |
| tests/eval/test\_compare\_baseline.py                |      258 |        0 |    100% |           |
| tests/eval/test\_eval\_baseline.py                   |       26 |        0 |    100% |           |
| tests/eval/test\_eval\_fixture.py                    |      172 |        1 |     99% |       151 |
| tests/eval/test\_eval\_harness.py                    |       96 |        0 |    100% |           |
| tests/eval/test\_latency\_baseline.py                |       18 |        0 |    100% |           |
| tests/eval/test\_link\_scenarios.py                  |       14 |        0 |    100% |           |
| tests/eval/test\_ranking\_eval.py                    |      376 |        0 |    100% |           |
| tests/eval/test\_ranking\_replay.py                  |       50 |        0 |    100% |           |
| tests/eval/test\_regen\_baseline.py                  |       56 |        0 |    100% |           |
| tests/eval/test\_size\_baseline.py                   |       42 |        0 |    100% |           |
| tests/naming\_check.py                               |      105 |      105 |      0% |    12-162 |
| tests/test\_activity.py                              |      153 |        0 |    100% |           |
| tests/test\_api\_client.py                           |       69 |        0 |    100% |           |
| tests/test\_atomic\_write.py                         |       14 |        1 |     93% |        21 |
| tests/test\_audit.py                                 |      353 |        0 |    100% |           |
| tests/test\_backup.py                                |      141 |        0 |    100% |           |
| tests/test\_cli.py                                   |     1105 |        1 |     99% |      1552 |
| tests/test\_config.py                                |      142 |        0 |    100% |           |
| tests/test\_database.py                              |     2145 |        1 |     99% |       630 |
| tests/test\_db\_access.py                            |       13 |        0 |    100% |           |
| tests/test\_docs\_parity.py                          |       21 |        0 |    100% |           |
| tests/test\_dream.py                                 |      930 |        5 |     99% |515-516, 613, 1109, 1168 |
| tests/test\_dream\_status.py                         |      262 |        0 |    100% |           |
| tests/test\_export\_import.py                        |      335 |        0 |    100% |           |
| tests/test\_git\_read.py                             |       17 |        0 |    100% |           |
| tests/test\_hooks\_plugin.py                         |     1271 |       66 |     95% |1788-1793, 1798-1801, 1806-1814, 1825-1828, 1857-1860, 1902-1905, 1909-1912, 1916-1920, 1924-1926, 1931-1933, 1938-1943, 1947-1948, 1952-1954, 1959-1967 |
| tests/test\_metrics.py                               |      183 |        0 |    100% |           |
| tests/test\_models.py                                |       13 |        0 |    100% |           |
| tests/test\_nudge\_count.py                          |       12 |        0 |    100% |           |
| tests/test\_path\_migration.py                       |      270 |        0 |    100% |           |
| tests/test\_path\_resolver.py                        |       41 |        2 |     95% |     56-57 |
| tests/test\_payload.py                               |       68 |        0 |    100% |           |
| tests/test\_plan\_apply.py                           |      301 |        0 |    100% |           |
| tests/test\_provenance\_backfill.py                  |       39 |        0 |    100% |           |
| tests/test\_recall.py                                |       52 |        0 |    100% |           |
| tests/test\_relocate.py                              |      175 |        0 |    100% |           |
| tests/test\_review\_tracker.py                       |       46 |        0 |    100% |           |
| tests/test\_server.py                                |     1173 |        1 |     99% |      1941 |
| tests/test\_server\_http.py                          |      121 |        0 |    100% |           |
| tests/test\_telemetry.py                             |      467 |        1 |     99% |       807 |
| tests/test\_telemetry\_contract.py                   |       11 |        0 |    100% |           |
| tests/test\_tool\_annotations.py                     |       17 |        0 |    100% |           |
| tests/test\_tool\_schemas.py                         |       71 |        0 |    100% |           |
| tests/test\_tracker.py                               |       82 |        0 |    100% |           |
| tests/test\_usefulness.py                            |       84 |        0 |    100% |           |
| tests/test\_visualise.py                             |      653 |        0 |    100% |           |
| **TOTAL**                                            | **19813** |  **457** | **98%** |           |


## Setup coverage badge

Below are examples of the badges you can use in your main branch `README` file.

### Direct image

[![Coverage badge](https://raw.githubusercontent.com/fayers-ai/memory/python-coverage-comment-action-data/badge.svg)](https://htmlpreview.github.io/?https://github.com/fayers-ai/memory/blob/python-coverage-comment-action-data/htmlcov/index.html)

This is the one to use if your repository is private or if you don't want to customize anything.

### [Shields.io](https://shields.io) Json Endpoint

[![Coverage badge](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/fayers-ai/memory/python-coverage-comment-action-data/endpoint.json)](https://htmlpreview.github.io/?https://github.com/fayers-ai/memory/blob/python-coverage-comment-action-data/htmlcov/index.html)

Using this one will allow you to [customize](https://shields.io/endpoint) the look of your badge.
It won't work with private repositories. It won't be refreshed more than once per five minutes.

### [Shields.io](https://shields.io) Dynamic Badge

[![Coverage badge](https://img.shields.io/badge/dynamic/json?color=brightgreen&label=coverage&query=%24.message&url=https%3A%2F%2Fraw.githubusercontent.com%2Ffayers-ai%2Fmemory%2Fpython-coverage-comment-action-data%2Fendpoint.json)](https://htmlpreview.github.io/?https://github.com/fayers-ai/memory/blob/python-coverage-comment-action-data/htmlcov/index.html)

This one will always be the same color. It won't work for private repos. I'm not even sure why we included it.

## What is that?

This branch is part of the
[python-coverage-comment-action](https://github.com/marketplace/actions/python-coverage-comment)
GitHub Action. All the files in this branch are automatically generated and may be
overwritten at any moment.