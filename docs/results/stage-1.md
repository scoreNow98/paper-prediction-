# Stage 1 results: topics and weightage, GATE CS

25 December 2026. All scores are marks misplaced out of 100, without General Aptitude. Lower is better.

## In short

- **Stage 1 passed the test we agreed.** On 2008–2022 the contest blend misplaced 12.5 marks against 15.1 for copying last year. It won 13 of 15 years (11 needed), and its 80% ranges were right 82% of the time (70–90% needed).
- **The blend did not beat a simple average on the locked years.** On 2023–2026 it scored 9.15 and the average that favours recent years scored 9.11. By the rule fixed beforehand, the 2027 forecast uses the simple average.
- **There is no skill by subject yet.** Giving all 11 subjects equal marks does just as well. Copying last year was too easy a test, and I only added the harder one after the final check.
- **There is real skill by topic.** The forecast beat equal marks in 18 of 19 years and copying last year in 15 of 19.

## Scores, 2008–2026

| | By subject | By topic | By subject, 2023–2026 | By topic, 2023–2026 |
|---|---|---|---|---|
| Forecast (recent years count more) | 12.0 | 35.2 | 9.1 | 33.9 |
| Equal marks for all | 12.0 | 43.2 | 8.8 | 41.9 |
| Copy last year | 14.1 | 40.3 | 10.7 | 40.0 |
| Best realistic score | 7.2 | 27.9 | | |

"Best realistic" is what a perfect forecast would still miss, estimated from papers set in the same year.

The 15 likeliest topics carried 44 of 100 marks on average, against 25 for 15 topics picked at random. On average, 87% of them appeared in a given paper, against 63% of all topics. These figures count every paper once, while the table counts every year once.

The topic scores were worked out after the final check and nothing was tuned on them.

## Locked years, opened once

| Year | Blend | Recent average | Average | `steady` | Copy last year |
|---|---|---|---|---|---|
| 2023 | 9.4 | 8.9 | 10.6 | 9.3 | 11.8 |
| 2024 | 9.7 | 9.7 | 10.5 | 9.6 | 10.0 |
| 2025 | 9.3 | 10.1 | 10.0 | 9.0 | 12.9 |
| 2026 | 8.2 | 7.7 | 8.8 | 8.4 | 7.9 |
| Mean | 9.15 | 9.11 | 9.96 | 9.06 | 10.66 |

The 80% ranges were right 93% of the time here, so they are a little too wide.

## Ideas tried: 3 of 10 allowed

Without any ideas the blend scored 12.89 on 2008–2022.

| Idea | Cause it addresses | Mean after | Years won | Kept |
|---|---|---|---|---|
| `equal_start`: add one imaginary year of equal marks | 2009: only two earlier papers, so the forecast copied their luck | 12.67 | 9 of 15 | no |
| `no_ghosts`: drop out-of-syllabus subjects after a year without them | 2016 on: marks kept going to software engineering and web topics | 12.72 | 9 of 15 | no |
| `steady`: both together | both | 12.49 | 13 of 15 | yes |

**Not tried:** fixing mathematics at the official 13 marks. Real maths averaged about 16 marks on 2007–2022 and never averaged less than 13 in any of those years, because questions are labelled by the method they need. (A single 2025 paper had 12.)

**Why tuning stopped early:** no subject was consistently over- or under-predicted, and scrambling the order of the years did not hurt the score. More ideas would have fitted luck.

## How far to trust this

- 30 papers, 1,985 questions, each labelled twice. The two labellers agreed on the subject at least 96% of the time in every paper. A third reader settled 22 splits, and an audit of 300 random questions found no errors.
- Every labeller and auditor was a Claude model, so a mistake they all share would not show up.
- A separate script that shares no code with the project reproduced every contest score.
- `steady` was designed after seeing the practice years, so its practice score is flattering.

## What this means for stage 2

Subjects are close to a dead end: the split is nearly equal and the rest is mostly luck. The gap worth closing is by topic, from 35.2 towards 27.9.
