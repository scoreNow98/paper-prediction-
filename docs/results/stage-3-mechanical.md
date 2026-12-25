# Stage 3: predicted questions, GATE Mechanical

26 December 2026. Rules, written before any score: [design](../superpowers/specs/2026-12-26-stage-3-predicted-questions-design.md).

## Result of the one-time test (2023-2026, four papers)

| | Came true | Fair random pick | Goal | Outcome |
|---|---|---|---|---|
| 15 strong bets: at least one question on any of four types | 77% (46 of 60) | 67% | 80% | **did not pass** |
| of which the 5 marked strongest | 85% (17 of 20) | 79% | none set | |
| 50 predicted questions that appear, per paper | 3.2 | 0.7 | beat random | passed, better in all four years |

| Year | Bets that came true | Predicted questions that appeared |
|---|---|---|
| 2023 | 12 of 15 | 2.8 |
| 2024 | 12 of 15 | 4.7 |
| 2025 | 12 of 15 | 4.0 |
| 2026 | 10 of 15 | 1.2 |

Fractions come from ties at the cut, which the test shares out. The page shows one definite list, so its count can differ slightly.

In practice (2014-2022, 22 papers) the figures were 83% of bets against 73%, and 3.5 questions against 0.9.

## What this means
- **Exact questions can't be predicted with high confidence.** About 7 in 100 of the listed questions appear. That is over four times better than chance, but most of the list will not come.
- **Two thirds of a paper is new.** Only 27% of practice questions and 34% of 2023-2026 questions repeat anything from earlier papers. No method built on past papers can name the rest.
- **High confidence is possible only for small areas,** and even there it is about 77-83%, not 100%. Random picks already do well there, so the real gain is about 1.5 bets in 15.
- Four papers are few. A method that is truly right 83% of the time would miss the 80% line about one time in five, so the failed goal is weak evidence, and a pass would have been too.

## What was tried
Four methods for the bets and four for the questions, then 39 more variants by an independent critic ([log](../../log/ME/stage3_ideas.csv)). Favouring recent years, common types, subjects that repeat, similar wording and learned chances did not beat counting how many papers had a pattern. The critic also showed that "36 of 50 on the right topic" is nearly automatic (random gets 34-35), so it is not claimed.

## How questions were matched
- 1,626 questions from 2007-2022 were grouped into 1,271 patterns twice, independently, without paper or year (pair agreement F1 0.86). With the second grouping the practice score is 3.9 instead of 3.5.
- The 207 questions from 2023-2026 with a type were matched by two readers who saw no forecast, paper or year. They agreed on 195. The other 12 count as new.
- Control: on 2022 questions with a known answer the readers found all 24 repeats and 6 extra, so they are slightly generous. The number of hits was the same (2.72).

## The 2027 list
- The same methods with all papers from 2007 to 2026. The list holds the 40 patterns seen in four or more papers. The last 10 places were tied; they went to the subjects with the fewest questions on the list, a choice that was not tested.
- Questions from 2023-2026 that were new were not grouped into patterns of their own.
- Each pattern has a newly written practice question. Code recalculated every numeric answer, and a separate solver who saw only the questions got the same answer to all 50. It found two unclear wordings, which were fixed.
- Patterns were described knowing 2007-2022, and all readers, critics and solvers were Claude models.
