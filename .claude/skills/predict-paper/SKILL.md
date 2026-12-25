---
name: predict-paper
description: Forecast a GATE paper (marks per subject and topic) for Computer Science or Mechanical, upcoming or past. Use when the user asks what a GATE paper will look like, asks to predict a paper for some year, wants to know which topics matter most or which questions are likely, wants to open the predictor page, or asks how accurate the predictor is.
---

1. From the project root, run `.venv/bin/python predict.py <EXAM> <YEAR>`. Computer Science is `CS` and Mechanical is `ME`, for example `predict.py ME 2024`.
   For likely question types (Mechanical only), run `.venv/bin/python likely.py ME <YEAR>`.
   For predicted questions and strong bets (Mechanical only), run `.venv/bin/python questions.py ME <YEAR>`.
2. For a past year the tool uses only earlier papers. Never open, search for or recall that year's paper, online or on disk, and never add what you remember about it.
3. Show the output unchanged, in a code block. Never add, round or explain away a number, and never fill a gap from memory.
4. If it says "I can't forecast this yet", repeat that and its reason. Do not offer your own estimate instead.
5. To compare with the real paper, or to browse, open the page: `.venv/bin/python app.py`.
6. For "how accurate is it?", run `.venv/bin/python evaluate.py backtest <EXAM>` and show the result. For question types, quote docs/results/stage-2-mechanical.md; that method did not pass its test. For predicted questions, quote docs/results/stage-3-mechanical.md: about 3 of 50 appear, and the strong bets missed their 80% goal.
