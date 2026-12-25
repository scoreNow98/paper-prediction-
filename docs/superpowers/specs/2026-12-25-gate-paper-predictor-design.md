# GATE paper predictor: design

Date: 25 December 2026. Status: approved 25 December 2026.

## What this is for

An agent you can ask "what will the next GATE paper look like?" and get a forecast with a proven track record. It is also a test of how far AI can go on a hard problem, so an honest score matters more than an impressive one.

**What you decided**
- GATE only for now. PSU, medical and other engineering exams come later.
- Old papers stay hidden: predict 2008 from 2007, read the real 2008 paper, score, learn, move on.
- Three stages, in order: (1) topics and their marks, (2) which questions are more likely, (3) predicted questions.
- The "contest" approach, described below.

**What would make this a failure even if it runs**
- A wrong past fact: a mislabelled question, or marks that don't add up.
- A good score that came from memory, luck, or repeated tuning on the same years.
- A forecast stated with more certainty than its record supports.

**Not included:** other exams, a website or app, difficulty forecasts, question-type (MCQ/MSQ/NAT) forecasts, and study plans.

## Facts this rests on

| Fact | Status |
|---|---|
| IIT Madras links a "QPs 2007-2026" folder with one zip per subject; `CS.zip` is 62.6 MB | Seen; zip not opened |
| GATE 2027 Computer Science sittings: CS1 and CS2 on 6 February, CS3 on 7 February | Official, marked tentative |
| 2027 paper: General Aptitude 15 marks, Engineering Mathematics 13, subject 72 | Official pattern page |
| The 2027 syllabus was revised | Official; the changes to CS have not been read yet |
| 2024 and 2025 each had two CS papers | File names on the official page |
| Which other years had several CS papers, and older mark totals | Unknown until the zip is opened |
| Older PDFs contain readable text | Unknown until the zip is opened |

## Approaches considered

| Approach | Trade-off | Outcome |
|---|---|---|
| **Counting only:** one formula over past topic marks | Simple and honest, but cannot learn which method works | Not picked |
| **Claude predicts** from earlier papers | Fastest route to questions, but Claude has probably seen the old papers, so past scores can't be trusted | Not picked alone |
| **Contest:** several predictors compete yearly, and the better ones gain influence | More work, and one can win by luck | **Picked** |

## How it works

### 1. Collect the papers

Download `CS.zip`, the 2027 CS syllabus and the previous CS syllabus after you say yes. Keep the originals unchanged and record each file's source and SHA-256 fingerprint. If a year is missing or unreadable, report it and leave it out. Never fill it in from an unofficial site without asking.

**Scanned papers count as readable** if Claude can read the page images. They go through the same checks as every other paper. A year is left out only if its questions or marks can't be read with confidence.

### 2. Label every question

One row per question: year, paper, question number, PDF page, marks, topic. Marks come from the paper, never from memory.

- **Topic list:** two levels, about 11 subjects (such as Operating Systems) and about 50 topics (such as page replacement). It combines the previous and the 2027 official syllabuses, with each topic marked as kept, removed or new, and is **frozen before any scoring**. General Aptitude is labelled, but reported separately because its total is fixed.
- **Questions that fit two topics** go to the one needed for the final step of the solution.
- **Questions outside the list** go to "other" and are counted, never forced into a topic.
- **Two independent passes:** Claude labels each question twice, in fresh contexts that cannot see each other or any forecast. Disagreements go to a third pass. If all three differ, you decide.

**A paper cannot be scored until:**
- its question count and total marks match what the paper itself states;
- every question links to a page;
- the two passes agree on the subject for at least 95% of questions and on the topic for at least 85%. Below that, fix the topic definitions and relabel every paper;
- you, or a fresh check against the PDF, have confirmed a random 10 questions.

### 3. Walk forward one year at a time

For each year from 2008: give the predictors only earlier papers, save the forecast, open the real paper, score, update, move on. The code enforces this: a predictor receives only the earlier rows, and a test fails if a later year ever reaches it.

If a year had several papers, all stay hidden together. One forecast is scored against each and averaged, so every year counts once. Marks are converted to a share of the paper, so papers with different totals compare fairly.

**Known imperfection:** the topic list comes from recent syllabuses, so it carries a little hindsight about what matters. It affects all predictors equally.

### 4. Score

**Main score: marks misplaced.** Out of 100, how many marks did the forecast put on the wrong topic? It is half the sum of the absolute differences; lower is better. It excludes General Aptitude.

**Subjects decide, topics inform.** The subject-level score drives influence, the acceptance rule, the stage 1 pass and the locked-year check. With about 55 questions spread over 50 topics, topic scores are too noisy to decide anything. Topic forecasts are still made, always add up to their subject's marks, and carry their own track record.

**Honest ranges:** every forecast has a low–high range meant to be right 80% of the time. We report how often it was.

Every score is shown beside two reference points:
- **Floor to beat:** copying last year's paper.
- **Best realistic score:** estimated from years with two papers, as the gap between them divided by 1.41. The gap alone overstates the limit, because both papers vary randomly. *This corrects my earlier message, which treated the gap itself as the limit.*

### 5. The contest

Three predictors to start, all plain code:
1. Copy last year.
2. Average of all earlier years.
3. Average that favours recent years.

They start with equal influence. After each real paper, influence shifts toward those with the lowest total error so far. The agent's forecast is the influence-weighted blend.

**Adding a predictor:** when a year goes badly, find the cause, write it down, and propose one predictor that addresses it. Candidates include topics that skipped a year, shifts tied to the organising IIT, and trends in related GATE subjects. It stays only if the blend's average error falls **and** the blend improves in at least 11 of the 15 practice years (2008–2022). A useless idea passes that test about 6% of the time. Every attempt is logged, kept or not, so lucky wins stay visible.

If fewer than 15 practice years are usable, set the bar at the smallest number of wins a useless idea would reach no more than 6% of the time.

**When to stop:** after 10 new ideas or on 31 January 2027, whichever comes first. With 10 useless ideas there is still about a 46% chance that at least one gets through, which is why the locked years exist.

### 6. The locked years

2023–2026 are never used for tuning. When the stopping rule is reached they are scored **once**, and the run is logged. The result is reported whatever it is, with no retuning afterwards. If the blend loses to the best simple average there, the simple average makes the 2027 forecast.

Four years is weak evidence, so it is a check, not proof.

### 7. The real test: GATE 2027

Before 6 February 2027, produce a forecast using all papers to 2026, adjusted for the revised syllabus: removed topics get zero, and new topics get a small share marked "no history". If stage 1 did not pass, a forecast is still sealed, using the best simple average and labelled **"did not pass"**. Seal it with a dated SHA-256 fingerprint.

Claude also makes its own forecast. It is sealed separately, marked **unproven**, and never mixed into the main one. Both are scored when the official papers are released.

## Later stages

Each starts only after the previous one passes, and gets its own short design first.

- **Stage 2, likely questions:** group past questions into recurring patterns ("count page faults for a given sequence") and forecast the chance each appears. Pass: more accurate than each pattern's plain historical rate.
- **Stage 3, predicted questions:** write questions from the likeliest patterns. A judge that doesn't know which are predictions compares them with the real paper. Pass: more matches than questions taken from a random earlier paper.

**Stage 1 passes if**, on the practice years, the blend beats copying last year by the 11-of-15 rule and the 80% ranges are right 70–90% of the time.

## What to expect

I simulated 55-question papers with 11 subjects. These are **not GATE results**.

| Predictor | Marks misplaced, stable topic mix |
|---|---|
| Copy last year | 24.6 |
| Average of all years | 19.3 |
| Perfect knowledge of the true mix | 17.6 |

- Beating "copy last year" is realistic. Beating a plain average may be only slightly possible.
- Even perfect knowledge misplaces marks, because each paper is partly chance.
- The 11-of-15 rule is strict: perfect knowledge beat the average by that margin only about half the time. A rejected idea is therefore "unproven", not "wrong".

## What you'd see

Ask "predict GATE CS 2027" in Claude Code, or run `python3 predict.py CS 2027`:

```
GATE CS 2027 forecast          sealed <date>, fingerprint <hash>
Subject              Marks   80% range   Past error
Operating Systems      _       _ to _        _
Databases              _       _ to _        _
...
Track record: <n> years, <x> marks misplaced
  copy last year: <y>    best realistic: <z>
Topics with no history: ...
```

A question about a subject or exam without labelled, checked data gets "I can't forecast this yet", never a guess.

## Constraints and what's left to the builder

- Python 3.13, standard library plus NumPy, and one PDF reader if needed. No server or database.
- Data in plain CSV and JSON files that you can open and check.
- Tests cover the hiding rule, the marks totals, the score and the acceptance rule.
- The builder chooses the file layout, the influence formula, the recency rate and how ranges are calculated, using practice years only.
- The project becomes a git repository so every change and sealed forecast has a history.

## Calls I made for you to check

1. Computer Science first.
2. Practise on 2008–2022, lock 2023–2026.
3. A new idea must win 11 of 15 years.
4. Label agreement of 95% for subjects and 85% for topics.
5. Claude's own forecast stays separate until 2027 scores it.
6. No question-type or difficulty forecasts yet.
7. The 11 subjects decide pass or fail; the 50 topics are reported with their own record.
8. Stop tuning after 10 ideas or on 31 January. Seal a 2027 forecast even if stage 1 fails, labelled as failed.
9. The topic list combines the previous and 2027 syllabuses.
10. Scanned papers may be used if Claude can read them and they pass the same checks.
