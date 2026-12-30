"""The weekly brief of stage 6: code works out the figures, a model writes one paragraph,
and code checks that paragraph before it is shown.

- weeks.py: the 13 weeks of the replay, and where the replay stands in a real week.
- figures.py: the figures of one brief, worked out from the result tables.
- words.py: what the model is told, and the checks on what it wrote.
- write.py: the brief as a page, and the list of all briefs.
- state.py: the two small tables in BigQuery that remember where the replay stands.
- numbers.py, summary.py, publish.py: the three jobs of the weekly run.
- trial.py: all 13 weeks in one go, to see how often the model's paragraph passes.

The rules are on docs/decisions.md, "During stage 6".
"""
