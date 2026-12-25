# Stage 2: likely question types, GATE Mechanical

**The method did not pass.** On the hidden 2023-2026 papers, simply counting how often each question type appeared before was slightly more accurate. So the sealed 2027 list uses that count and is marked "did not pass".

The count is still useful: on those papers, 11.8 of its 30 likeliest types appeared per paper. Picking 30 at random would give 7.0.

## The one-time test (26 December 2026)
Error is the squared gap between chance and outcome, times 1,000. Lower is better.

| | 2008-2022, used to choose the method | 2023-2026, hidden until the end |
|---|---|---|
| Chosen method ("learned") | **183.5** | 176.2 |
| How often each type appeared before | 202.6 | **174.3** |
| Knowing only the topic | 189.4 | 178.9 |
| Same chance for every type | 188.7 | 180.0 |
| 30 likeliest that appeared: chosen method | 9.9 | 11.0 |
| 30 likeliest that appeared: plain count | 10.1 | 11.8 |

The chosen method was better than the count in 14 of the 15 practice years, but in only one of the four hidden ones (2026).

## Why it failed
- Most of the practice win came from the early years, when the count rested on a handful of papers and was far too confident. By 2023 it rested on 29 papers and that weakness had mostly gone. In 2018-2022 the lead was only 5 points (179.5 against 184.6).
- The method pulled common types back too hard. It gave eigenvalues 39% for 2022, though they had appeared in 19 of 27 papers.
- **Lesson for the next attempt:** judge ideas on years with plenty of earlier papers. The pass test counted 2008 as much as 2022.
- Four hidden years are few. A gap of 2 points could be partly luck.

## How to read the 2027 list
- Types given 40% or more appeared 35% of the time in 2023-2026, so high numbers are somewhat too high.
- It is a guide to what to revise first. Even the likeliest type, eigenvalues (63%), can be missing.
- Five new 2027 topics have no past questions, so they have no types.
- It predicts types of question, not wording or numbers.

## Ideas tried (4 of 10 allowed)
| Idea | Error before | Error after | Years won | Kept |
|---|---|---|---|---|
| Pull each type towards its topic's average | 202.6 | 189.1 | 14 of 15 | yes |
| Allow for longer papers in 2007 and 2008 | 189.1 | 184.5 | 15 of 15 | yes |
| Learn from past misses how far to trust history | 184.5 | 183.5 | 11 of 15 | yes |
| Let a few types be truly common | 183.5 | 182.8 | 10 of 15 | no, needs 11 |

## Labels
- 215 question types, written from the 2007-2022 papers and then frozen.
- 1,880 questions in 33 papers, each labelled twice. The two labellers agreed on 98%, and at least 92% in every paper. 47 questions fit no type.
- In a blind audit of 330 questions, the auditor chose the same type as the settled label for 325. The other five went to a referee or were relabelled.
- That audit showed that three trial papers had been labelled before some definitions were sharpened. Their 39 affected questions were labelled again and 3 changed.

## Limits and slips
- A referee named the types of two hidden questions in its report, which it had been told not to do. No idea used them.
- Topic results for 2023-2026 were already known from stage 1 when stage 2 began.
- The fourth idea was logged while one of its tests was failing. The test was at fault, not the idea's code.
- The "same chance for every type" comparison was added after the first practice scores. The wording about how well the plain counts held up was added after the one-time test. Neither changed a score.
- All labellers, auditors and the reviewer are Claude models.

## Sealed for 13 February 2027
`forecasts/ME-2027-likely.json`, fingerprint `a854127e09932359bb9386f6a2af3bdcb1a5694c3641e3f9b04564edb0b95a0e`.

After the exam, label the paper and run `.venv/bin/python likely.py score ME 2027`.
