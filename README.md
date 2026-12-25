# Paper Predictor

Forecasts how many marks each subject and topic will carry in a GATE paper: Computer Science (`CS`) and Mechanical (`ME`), 2008 to 2027. For Mechanical it also lists the likeliest types of question.

**To use it:** double-click `Paper Predictor.command`. Your browser opens a page where you pick an exam and a year. Or run `.venv/bin/python predict.py ME 2024`.

A forecast for a past year uses only papers from earlier years. It never opens that year's paper and never goes online. "Compare with the real paper" is a separate step afterwards.

How well it does: [Computer Science](docs/results/stage-1.md), [Mechanical](docs/results/stage-1-mechanical.md), [Mechanical question types](docs/results/stage-2-mechanical.md). The question-type method did not beat simply counting past papers, so the 2027 list is that count.
