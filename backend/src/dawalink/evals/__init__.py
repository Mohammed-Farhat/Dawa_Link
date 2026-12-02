"""The evaluation: datasets, scorers, runners, statistics and reports (eval/history/README.md).

Nothing here runs in the app. The suites drive the same services and the same agent as
the app does, on a database of their own, and write their results under `eval/history/`.
No suite calls a paid model unless it is asked to with `--model`.
"""
