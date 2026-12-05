# Repository Coverage

[Full report](https://htmlpreview.github.io/?https://github.com/fayers-ai/memory/blob/python-coverage-comment-action-data/htmlcov/index.html)

| Name                                                 |    Stmts |     Miss |   Cover |   Missing |
|----------------------------------------------------- | -------: | -------: | ------: | --------: |
| conftest.py                                          |       12 |        1 |     92% |        15 |
| src/mcp\_memory/\_\_init\_\_.py                      |        0 |        0 |    100% |           |
| src/mcp\_memory/activity.py                          |      113 |        3 |     97% |153-154, 204 |
| src/mcp\_memory/api.py                               |      119 |        5 |     96% |78, 179, 210, 214-215 |
| src/mcp\_memory/api\_client.py                       |       21 |        3 |     86% | 28, 32-33 |
| src/mcp\_memory/atomic\_write.py                     |       31 |        3 |     90% |     34-36 |
| src/mcp\_memory/audit.py                             |      210 |        1 |     99% |       477 |
| src/mcp\_memory/backup.py                            |       99 |        4 |     96% |   130-133 |
| src/mcp\_memory/cli.py                               |      854 |       92 |     89% |202, 209-212, 231-236, 254-267, 272-281, 314, 326, 379-383, 623, 649, 656-657, 673-675, 689-690, 697-698, 702-704, 787-789, 875-876, 900, 1012-1013, 1018-1020, 1047-1048, 1112-1119, 1128-1130, 1182-1183, 1467, 1469, 1471, 1477-1479, 1503, 1505, 1511, 1513, 1515, 1518-1525 |
| src/mcp\_memory/config.py                            |      263 |        3 |     99% |386-387, 521 |
| src/mcp\_memory/dedupe.py                            |       35 |        1 |     97% |        45 |
| src/mcp\_memory/dream.py                             |      659 |       15 |     98% |318, 431-433, 443-445, 757, 762, 807, 899, 1039-1040, 1382-1383 |
| src/mcp\_memory/dream\_status.py                     |      151 |        2 |     99% |  300, 334 |
| src/mcp\_memory/eval.py                              |      135 |        0 |    100% |           |
| src/mcp\_memory/export\_import.py                    |       76 |        3 |     96% | 53-54, 89 |
| src/mcp\_memory/git\_read.py                         |       19 |        2 |     89% |    27, 42 |
| src/mcp\_memory/github\_issues.py                    |       36 |        5 |     86% |     45-56 |
| src/mcp\_memory/hooks/\_\_init\_\_.py                |        0 |        0 |    100% |           |
| src/mcp\_memory/hooks/plugin.py                      |      575 |       27 |     95% |191-192, 311, 313, 341, 492, 742-743, 748-756, 778, 822, 903, 906-908, 929, 936-940, 1004 |
| src/mcp\_memory/hooks/recall.py                      |      170 |        4 |     98% |105, 125, 130, 191 |
| src/mcp\_memory/hooks/review\_tracker.py             |       33 |        0 |    100% |           |
| src/mcp\_memory/hooks/tracker.py                     |      142 |        0 |    100% |           |
| src/mcp\_memory/jsonc.py                             |       74 |       11 |     85% |17, 19, 41-46, 62-64 |
| src/mcp\_memory/metrics.py                           |       86 |        0 |    100% |           |
| src/mcp\_memory/migrations/\_\_init\_\_.py           |        0 |        0 |    100% |           |
| src/mcp\_memory/migrations/runner.py                 |       32 |        4 |     88% |     24-27 |
| src/mcp\_memory/migrations/schema.py                 |       23 |        0 |    100% |           |
| src/mcp\_memory/models.py                            |       92 |        1 |     99% |        80 |
| src/mcp\_memory/nudge\_count.py                      |       32 |        0 |    100% |           |
| src/mcp\_memory/path\_resolver.py                    |       22 |        1 |     95% |        15 |
| src/mcp\_memory/payload.py                           |       12 |        0 |    100% |           |
| src/mcp\_memory/plan\_apply.py                       |      190 |        1 |     99% |        71 |
| src/mcp\_memory/provenance\_backfill.py              |       26 |        0 |    100% |           |
| src/mcp\_memory/relocate.py                          |       50 |        2 |     96% |     33-34 |
| src/mcp\_memory/semantic.py                          |       52 |        6 |     88% |     33-38 |
| src/mcp\_memory/server.py                            |      743 |       39 |     95% |100-101, 142, 173, 456-458, 469-470, 574, 584, 626, 639, 730-732, 736, 836-837, 867-868, 876, 884, 900-901, 969-970, 984-985, 1185-1186, 1333, 1744-1745, 1788-1792, 1796 |
| src/mcp\_memory/storage/\_\_init\_\_.py              |        5 |        0 |    100% |           |
| src/mcp\_memory/storage/bootstrap.py                 |       39 |        0 |    100% |           |
| src/mcp\_memory/storage/connection.py                |       69 |        0 |    100% |           |
| src/mcp\_memory/storage/operations/\_\_init\_\_.py   |        0 |        0 |    100% |           |
| src/mcp\_memory/storage/operations/maintenance.py    |       65 |        3 |     95% |251-252, 259 |
| src/mcp\_memory/storage/operations/reads.py          |      175 |        4 |     98% |232, 336, 353-354 |
| src/mcp\_memory/storage/operations/transfer.py       |      133 |        1 |     99% |       233 |
| src/mcp\_memory/storage/pure/\_\_init\_\_.py         |        0 |        0 |    100% |           |
| src/mcp\_memory/storage/pure/ranking.py              |       35 |        0 |    100% |           |
| src/mcp\_memory/storage/pure/rows.py                 |       71 |        4 |     94% |59, 67, 72, 82 |
| src/mcp\_memory/storage/pure/sql.py                  |       22 |        0 |    100% |           |
| src/mcp\_memory/storage/repositories/\_\_init\_\_.py |        0 |        0 |    100% |           |
| src/mcp\_memory/storage/repositories/capture.py      |       24 |        0 |    100% |           |
| src/mcp\_memory/storage/repositories/entities.py     |      197 |        7 |     96% |58, 63, 131-133, 135, 208 |
| src/mcp\_memory/storage/repositories/observations.py |      180 |        0 |    100% |           |
| src/mcp\_memory/storage/repositories/projects.py     |      125 |        1 |     99% |       157 |
| src/mcp\_memory/storage/repositories/relations.py    |       77 |        2 |     97% |   53, 134 |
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
| src/mcp\_memory/visualise.py                         |      236 |        7 |     97% |182, 261-262, 279-280, 371, 375 |
| tests/\_\_init\_\_.py                                |       43 |        1 |     98% |        85 |
| tests/conftest.py                                    |       71 |        0 |    100% |           |
| tests/eval/\_\_init\_\_.py                           |        0 |        0 |    100% |           |
| tests/eval/badge\_endpoints.py                       |       27 |        1 |     96% |        48 |
| tests/eval/beir\_bench.py                            |      168 |       29 |     83% |97, 240-243, 247-253, 257-283, 287 |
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
| tests/eval/test\_beir\_bench.py                      |       45 |        0 |    100% |           |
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
| tests/test\_cli.py                                   |     1205 |        1 |     99% |      1722 |
| tests/test\_config.py                                |      129 |        0 |    100% |           |
| tests/test\_database.py                              |     2211 |        1 |     99% |       665 |
| tests/test\_db\_access.py                            |       13 |        0 |    100% |           |
| tests/test\_docs\_parity.py                          |       21 |        0 |    100% |           |
| tests/test\_dream.py                                 |     1056 |        5 |     99% |561-562, 681, 1240, 1299 |
| tests/test\_dream\_status.py                         |      262 |        0 |    100% |           |
| tests/test\_export\_import.py                        |      369 |        0 |    100% |           |
| tests/test\_git\_read.py                             |       17 |        0 |    100% |           |
| tests/test\_hooks\_plugin.py                         |     1342 |       66 |     95% |1851-1856, 1861-1864, 1869-1877, 1888-1891, 1920-1923, 1965-1968, 1972-1975, 1979-1983, 1987-1989, 1994-1996, 2001-2006, 2010-2011, 2015-2017, 2022-2030 |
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
| tests/test\_semantic.py                              |       33 |        0 |    100% |           |
| tests/test\_server.py                                |     1218 |        1 |     99% |      2018 |
| tests/test\_server\_http.py                          |      121 |        0 |    100% |           |
| tests/test\_shared\_tool\_paths.py                   |       66 |        0 |    100% |           |
| tests/test\_telemetry.py                             |      467 |        1 |     99% |       807 |
| tests/test\_telemetry\_contract.py                   |       11 |        0 |    100% |           |
| tests/test\_tool\_annotations.py                     |       17 |        0 |    100% |           |
| tests/test\_tool\_schemas.py                         |       71 |        0 |    100% |           |
| tests/test\_tracker.py                               |       82 |        0 |    100% |           |
| tests/test\_usefulness.py                            |       86 |        0 |    100% |           |
| tests/test\_visualise.py                             |      754 |        2 |     99% |  198, 204 |
| **TOTAL**                                            | **20860** |  **501** | **98%** |           |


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