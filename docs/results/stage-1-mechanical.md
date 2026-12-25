# Stage 1 results: topics and weightage, GATE Mechanical

25 December 2026. All scores are marks misplaced out of 100, without General Aptitude. Lower is better. Mechanical is judged by topic (72 topics), a harder test than the one used for Computer Science.

## In short

- **Stage 1 passed.** On 2008–2022 the contest blend misplaced 38.6 marks, against 42.6 for copying last year (12 of 15 years won) and 44.2 for equal marks (13 of 15). Its 80% subject ranges were right 86% of the time.
- **It held up on hidden years.** On 2023–2026, opened once, the blend misplaced 37.0, against 45.4 for copying last year and 40.9 for equal marks.
- **A plain average did slightly better there** (36.5). By the rule fixed beforehand, the plain average makes the 2027 forecast.
- **The likely ranges are too narrow.** On the hidden years the 80% ranges were right only 71% of the time.
- **No tuning idea helped.** Five were tried and none was kept.

## Scores of the forecast now in use (plain average), 2008–2026

| | By topic | By subject | By topic, 2023–2026 | By subject, 2023–2026 |
|---|---|---|---|---|
| Forecast | 38.0 | 14.3 | 36.5 | 15.7 |
| Copy last year | 43.2 | 16.5 | 45.4 | 21.9 |
| Equal marks for all | 43.5 | 23.9 | 40.9 | 25.3 |
| Best realistic score | 34.2 | 10.4 | | |

"Best realistic" is what a perfect forecast would still miss, estimated from papers set in the same year. By topic, the forecast beat equal marks in 17 of 19 years and copying last year in 15 of 19. Unlike Computer Science, it also beats equal marks by subject, in all 19 years.

The 15 likeliest topics carried 34 of 100 marks on average, against 21 for 15 topics picked at random. On average, 83% of them appeared in a given paper, against 59% of all topics.

## Hidden years, opened once (by topic)

| Year | Blend | Average | Recent average | Copy last year |
|---|---|---|---|---|
| 2023 | 39.2 | 39.7 | 38.9 | 44.1 |
| 2024 | 37.4 | 36.0 | 38.9 | 48.2 |
| 2025 | 34.7 | 33.6 | 36.2 | 42.4 |
| 2026 | 36.8 | 36.8 | 37.2 | 47.1 |
| Mean | 37.0 | 36.5 | 37.8 | 45.4 |

The average was picked as the better of two on these same years, so its 36.5 is slightly flattering. In 2023, equal marks for all (38.9) beat the blend.

## Ideas tried: 5 of 10 allowed, none kept

Without ideas the blend scored 38.62 on 2008–2022.

| Idea | Cause it addresses | Mean after | Years won |
|---|---|---|---|
| `equal_start`: one imaginary year of equal marks | 2012: single-paper years are luck | 38.51 | 8 of 15 |
| `by_paper`: count papers, not years | 2018: one-paper years counted as much as 2014's four papers | 38.44 | 11 of 15 |
| `subject_start`: one imaginary year with each subject's marks spread over its topics | 2011: topics swap places while subjects hold steady | 38.51 | 9 of 15 |
| `typical`: near the middle value instead of the average | 2012: averages smear marks over rare topics | 38.47 | 9 of 15 |
| `pooled`: `by_paper`, `subject_start` and dropping old out-of-syllabus topics together | 2018: each fix alone was too small | 38.42 | 12 of 15 |

**A false win, caught.** `by_paper` first passed the test. Until 2014 it is the same as the plain average, so adding it mostly gave the average a bigger say. Against a contest where the average is counted twice, it won only 5 of 15 years. The rule now demands that every idea also wins that comparison, and all ideas were logged under it.

**Why tuning stopped early:** every idea moved the score by 0.1 to 0.2 marks. More tries would have fitted luck.

## How far to trust this

- 33 papers, 2,180 questions, each labelled twice. The two labellers agreed on the subject at least 96% of the time and on the topic at least 92%. A third reader settled 29 splits.
- The 2016 Set 2 paper first fell short on agreement (94.5%). The cause was undefined close calls. After rules were added, two fresh labellers agreed on every question.
- An audit of 330 random questions found two errors: one wrong topic (2007, developing channel flow) and one wrong page number (2008). Both were traced, fixed with their neighbours, and audited again. Auditors could see each label before the question, so the audit is not blind.
- Every labeller and auditor was a Claude model, so a mistake they all share would not show up.
- The topic list was written in 2026 from the 2026 and 2027 syllabuses, so past-year forecasts already know which topics exist.
- A separate script that shares no code with the project reproduced every practice score. An independent reviewer found no leaks.

## Decisions made along the way

- **Better average "there" means on 2023–2026.** The rule said so, the code did not, and it was fixed before the check. If the other reading were used, the average would still have been chosen.
- **2013's four sessions count as one paper**, because they are the same questions reordered. Cost if wrong: a little information from 2013.
- **The ranges were not widened** after the hidden years showed them too narrow, because nothing may be tuned on those years. The forecast says so instead.
- **`new` topics get 1 mark in 100 each**, with no history to go on. Cost if wrong: a few marks.

## What this means for stage 2

The forecast is about 4 marks from the best realistic topic score, so better averages have little left to give. The next gain has to come from which kinds of question are asked inside the likeliest topics.
