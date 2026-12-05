# Repository Coverage

[Full report](https://htmlpreview.github.io/?https://github.com/fayers-ai/memory/blob/python-coverage-comment-action-data/htmlcov/index.html)

| Name                                                 |    Stmts |     Miss |   Cover |   Missing |
|----------------------------------------------------- | -------: | -------: | ------: | --------: |
| conftest.py                                          |       12 |        1 |     92% |        15 |
| src/mcp\_memory/\_\_init\_\_.py                      |        0 |        0 |    100% |           |
| src/mcp\_memory/activity.py                          |      113 |        3 |     97% |153-154, 204 |
| src/mcp\_memory/api.py                               |      119 |        7 |     94% |78, 105-106, 178, 209, 213-214 |
| src/mcp\_memory/api\_client.py                       |       21 |        3 |     86% | 28, 32-33 |
| src/mcp\_memory/atomic\_write.py                     |       31 |        3 |     90% |     34-36 |
| src/mcp\_memory/audit.py                             |      210 |        1 |     99% |       477 |
| src/mcp\_memory/backup.py                            |       99 |        4 |     96% |   130-133 |
| src/mcp\_memory/cli.py                               |      846 |       91 |     89% |202, 209-212, 231-236, 254-267, 272-281, 314, 326, 379-383, 623, 649, 656-657, 673-675, 689-690, 697-698, 702-704, 779-781, 867-868, 892, 1004-1005, 1010-1012, 1039-1040, 1104-1111, 1120-1122, 1174-1175, 1456, 1458, 1460, 1466-1468, 1492, 1494, 1500, 1502, 1505-1512 |
| src/mcp\_memory/config.py                            |      259 |        3 |     99% |381-382, 516 |
| src/mcp\_memory/dedupe.py                            |       35 |        1 |     97% |        45 |
| src/mcp\_memory/dream.py                             |      624 |       15 |     98% |294, 407-409, 419-421, 732, 737, 782, 874, 1014-1015, 1306-1307 |
| src/mcp\_memory/dream\_status.py                     |      151 |        2 |     99% |  300, 334 |
| src/mcp\_memory/eval.py                              |      135 |        0 |    100% |           |
| src/mcp\_memory/export\_import.py                    |       74 |        4 |     95% |52-53, 88, 90 |
| src/mcp\_memory/git\_read.py                         |       19 |        2 |     89% |    27, 42 |
| src/mcp\_memory/github\_issues.py                    |       36 |        5 |     86% |     45-56 |
| src/mcp\_memory/hooks/\_\_init\_\_.py                |        0 |        0 |    100% |           |
| src/mcp\_memory/hooks/plugin.py                      |      560 |       27 |     95% |182-183, 302, 304, 332, 483, 733-734, 739-747, 769, 813, 870, 873-875, 894, 901-905, 969 |
| src/mcp\_memory/hooks/recall.py                      |      170 |        4 |     98% |105, 125, 130, 191 |
| src/mcp\_memory/hooks/review\_tracker.py             |       33 |        0 |    100% |           |
| src/mcp\_memory/hooks/tracker.py                     |      132 |        0 |    100% |           |
| src/mcp\_memory/jsonc.py                             |       74 |       11 |     85% |17, 19, 41-46, 62-64 |
| src/mcp\_memory/metrics.py                           |       86 |        0 |    100% |           |
| src/mcp\_memory/migrations/\_\_init\_\_.py           |        0 |        0 |    100% |           |
| src/mcp\_memory/migrations/runner.py                 |       32 |        4 |     88% |     24-27 |
| src/mcp\_memory/migrations/schema.py                 |       23 |        0 |    100% |           |
| src/mcp\_memory/models.py                            |       88 |        1 |     99% |        80 |
| src/mcp\_memory/nudge\_count.py                      |       32 |        0 |    100% |           |
| src/mcp\_memory/path\_resolver.py                    |       22 |        1 |     95% |        15 |
| src/mcp\_memory/payload.py                           |       12 |        0 |    100% |           |
| src/mcp\_memory/plan\_apply.py                       |      190 |        1 |     99% |        71 |
| src/mcp\_memory/provenance\_backfill.py              |       26 |        0 |    100% |           |
| src/mcp\_memory/relocate.py                          |       50 |        2 |     96% |     33-34 |
| src/mcp\_memory/server.py                            |      724 |       35 |     95% |99-100, 141, 172, 552, 562, 598, 611, 702-704, 708, 802-803, 833-834, 842, 850, 866-867, 935-936, 950-951, 1150-1151, 1296, 1712-1713, 1756-1760, 1764 |
| src/mcp\_memory/storage/\_\_init\_\_.py              |        5 |        0 |    100% |           |
| src/mcp\_memory/storage/bootstrap.py                 |       39 |        0 |    100% |           |
| src/mcp\_memory/storage/connection.py                |       69 |        0 |    100% |           |
| src/mcp\_memory/storage/operations/\_\_init\_\_.py   |        0 |        0 |    100% |           |
| src/mcp\_memory/storage/operations/maintenance.py    |       65 |        3 |     95% |251-252, 259 |
| src/mcp\_memory/storage/operations/reads.py          |      167 |        3 |     98% |311, 328-329 |
| src/mcp\_memory/storage/operations/transfer.py       |      130 |        2 |     98% |  232, 262 |
| src/mcp\_memory/storage/pure/\_\_init\_\_.py         |        0 |        0 |    100% |           |
| src/mcp\_memory/storage/pure/ranking.py              |       35 |        0 |    100% |           |
| src/mcp\_memory/storage/pure/rows.py                 |       66 |        4 |     94% |59, 67, 72, 82 |
| src/mcp\_memory/storage/pure/sql.py                  |       22 |        0 |    100% |           |
| src/mcp\_memory/storage/repositories/\_\_init\_\_.py |        0 |        0 |    100% |           |
| src/mcp\_memory/storage/repositories/capture.py      |       10 |        0 |    100% |           |
| src/mcp\_memory/storage/repositories/entities.py     |      201 |        7 |     97% |58, 63, 131-133, 135, 224 |
| src/mcp\_memory/storage/repositories/observations.py |      180 |        0 |    100% |           |
| src/mcp\_memory/storage/repositories/projects.py     |      125 |        1 |     99% |       157 |
| src/mcp\_memory/storage/repositories/relations.py    |       88 |        4 |     95% |101, 104, 130, 142 |
| src/mcp\_memory/storage/repositories/telemetry.py    |       49 |        1 |     98% |        75 |
| src/mcp\_memory/storage/services/\_\_init\_\_.py     |        0 |        0 |    100% |           |
| src/mcp\_memory/storage/services/fts.py              |       11 |        0 |    100% |           |
| src/mcp\_memory/storage/services/ids.py              |       42 |        0 |    100% |           |
| src/mcp\_memory/storage/services/integrity.py        |       24 |        0 |    100% |           |
| src/mcp\_memory/storage/services/links.py            |        9 |        0 |    100% |           |
| src/mcp\_memory/storage/services/provenance.py       |        9 |        0 |    100% |           |
| src/mcp\_memory/storage/services/triggers.py         |        9 |        0 |    100% |           |
| src/mcp\_memory/telemetry.py                         |      191 |        6 |     97% |65-66, 146-147, 173-174 |
| src/mcp\_memory/tool\_names.py                       |        4 |        0 |    100% |           |
| src/mcp\_memory/tool\_paths.py                       |       26 |        0 |    100% |           |
| src/mcp\_memory/usefulness.py                        |       73 |        2 |     97% |     52-53 |
| src/mcp\_memory/visualise.py                         |      232 |        7 |     97% |178, 257-258, 275-276, 367, 371 |
| tests/\_\_init\_\_.py                                |       43 |        1 |     98% |        85 |
| tests/conftest.py                                    |       71 |        0 |    100% |           |
| tests/eval/\_\_init\_\_.py                           |        0 |        0 |    100% |           |
| tests/eval/badge\_endpoints.py                       |       27 |        1 |     96% |        48 |
| tests/eval/beir\_bench.py                            |      147 |       29 |     80% |80, 190-193, 197-203, 207-231, 235 |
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
| tests/eval/test\_beir\_bench.py                      |       28 |        0 |    100% |           |
| tests/eval/test\_benchmark\_scenarios.py             |       58 |        0 |    100% |           |
| tests/eval/test\_compare\_baseline.py                |      258 |        0 |    100% |           |
| tests/eval/test\_eval\_baseline.py                   |       26 |        0 |    100% |           |
| tests/eval/test\_eval\_fixture.py                    |      172 |        1 |     99% |       151 |
| tests/eval/test\_eval\_harness.py                    |       96 |        0 |    100% |           |
| tests/eval/test\_latency\_baseline.py                |       18 |        0 |    100% |           |
| tests/eval/test\_link\_scenarios.py                  |       14 |        0 |    100% |           |
| tests/eval/test\_ranking\_eval.py                    |      402 |        0 |    100% |           |
| tests/eval/test\_ranking\_replay.py                  |       50 |        0 |    100% |           |
| tests/eval/test\_regen\_baseline.py                  |       56 |        0 |    100% |           |
| tests/eval/test\_size\_baseline.py                   |       42 |        0 |    100% |           |
| tests/naming\_check.py                               |      105 |      105 |      0% |    12-162 |
| tests/test\_activity.py                              |      153 |        0 |    100% |           |
| tests/test\_api\_client.py                           |       69 |        0 |    100% |           |
| tests/test\_atomic\_write.py                         |       14 |        1 |     93% |        21 |
| tests/test\_audit.py                                 |      401 |        0 |    100% |           |
| tests/test\_backup.py                                |      141 |        0 |    100% |           |
| tests/test\_capture.py                               |       32 |        0 |    100% |           |
| tests/test\_cli.py                                   |     1193 |        1 |     99% |      1703 |
| tests/test\_config.py                                |      129 |        0 |    100% |           |
| tests/test\_database.py                              |     2179 |        1 |     99% |       665 |
| tests/test\_db\_access.py                            |       13 |        0 |    100% |           |
| tests/test\_docs\_parity.py                          |       21 |        0 |    100% |           |
| tests/test\_dream.py                                 |     1018 |        5 |     99% |561-562, 681, 1234, 1293 |
| tests/test\_dream\_status.py                         |      262 |        0 |    100% |           |
| tests/test\_export\_import.py                        |      348 |        0 |    100% |           |
| tests/test\_git\_read.py                             |       17 |        0 |    100% |           |
| tests/test\_hooks\_plugin.py                         |     1306 |       66 |     95% |1844-1849, 1854-1857, 1862-1870, 1881-1884, 1913-1916, 1958-1961, 1965-1968, 1972-1976, 1980-1982, 1987-1989, 1994-1999, 2003-2004, 2008-2010, 2015-2023 |
| tests/test\_metrics.py                               |      183 |        0 |    100% |           |
| tests/test\_models.py                                |       13 |        0 |    100% |           |
| tests/test\_nudge\_count.py                          |       12 |        0 |    100% |           |
| tests/test\_path\_resolver.py                        |       41 |        2 |     95% |     56-57 |
| tests/test\_payload.py                               |       68 |        0 |    100% |           |
| tests/test\_plan\_apply.py                           |      360 |        0 |    100% |           |
| tests/test\_provenance\_backfill.py                  |       39 |        0 |    100% |           |
| tests/test\_recall.py                                |       52 |        0 |    100% |           |
| tests/test\_relocate.py                              |      172 |        0 |    100% |           |
| tests/test\_review\_tracker.py                       |       44 |        0 |    100% |           |
| tests/test\_server.py                                |     1195 |        1 |     99% |      1977 |
| tests/test\_server\_http.py                          |      121 |        0 |    100% |           |
| tests/test\_shared\_tool\_paths.py                   |       66 |        0 |    100% |           |
| tests/test\_telemetry.py                             |      467 |        1 |     99% |       807 |
| tests/test\_telemetry\_contract.py                   |       11 |        0 |    100% |           |
| tests/test\_tool\_annotations.py                     |       17 |        0 |    100% |           |
| tests/test\_tool\_schemas.py                         |       71 |        0 |    100% |           |
| tests/test\_tracker.py                               |       82 |        0 |    100% |           |
| tests/test\_usefulness.py                            |       86 |        0 |    100% |           |
| tests/test\_visualise.py                             |      744 |        2 |     99% |  190, 196 |
| **TOTAL**                                            | **20449** |  **495** | **98%** |           |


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