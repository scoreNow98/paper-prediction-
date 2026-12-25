---
name: predict-paper
description: Forecast an upcoming GATE paper (marks per subject and topic). Use when the user asks what a GATE paper will look like, which topics matter most, or how accurate the predictor is.
---

1. From the project root, run `.venv/bin/python predict.py <EXAM> <YEAR>`, for example `predict.py CS 2027`.
2. Show its output unchanged, in a code block. Never add, round or explain away a number, and never fill a gap from memory.
3. If it says "I can't forecast this yet", repeat that and its reason. Do not offer your own estimate instead.
4. For "how accurate is it?", run `.venv/bin/python evaluate.py backtest <EXAM>` and show the result.
