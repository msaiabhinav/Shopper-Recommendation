"""Replay the last 12 weeks of history, the live weeks (steps 2.3 and 6.1).

live_weeks.py is the job of step 2.3: the best model of step 2.2 scores all 12 live weeks,
and only then is it read who bought. The weekly job of step 6.1, which moves forward one
week of history per real week, comes later.
"""
