# Stage 3: predicted questions, GATE Mechanical

Written on 26 December 2026, before any stage 3 score was calculated. The user left the approach to Claude ("decide on approach, eval it, then score it, try another eval, maybe get a critic") and wants the highest confidence that can be backed up.

## What it produces for a paper
1. **15 strong bets.** Each says "at least one question on any of these", naming at most four question types from one subject. No type is used twice. Goal: at least 80% come true.
2. **50 predicted questions.** Each is a *pattern*: what is asked, from what, by which method ("interface temperature of a two-layer wall"). A bet names a small area; a pattern names one question with the numbers left open.
3. **For 2027 only, a written question for each pattern,** with new numbers and an answer checked by code. These show what the pattern looks like. Their exact wording and numbers are not a prediction.

## No memory
Claude may have seen these papers in training. So no language model picks a prediction for a past year: code picks them, from earlier papers only. Claude writes example questions for 2027 only.

## Patterns
- Two questions share a pattern if someone who can solve one could solve the other just by changing numbers or names: same quantity asked, same method, same kind of given data.
- Patterns are grouped within each of the 215 types, from the neutral notes four labellers wrote in stages 1 and 2. The grouper sees neither paper nor year.
- Two independent groupings of the 2007-2022 questions. The first is used; the second checks that conclusions don't depend on who grouped.
- 2023-2026 questions are matched to the frozen patterns, or `new`, by two readers who can't see any forecast. A question counts as matched only if both agree.
- A pattern never seen in earlier papers can't be predicted. Such questions count as missed.

## Scores
- **Bets:** share that came true, per paper. Comparison: 15 bets of four random types from one subject.
- **Predicted questions:** hits = how many of the 50 patterns appear in the paper. Also coverage = share of the paper's core questions whose pattern was predicted. Comparisons: the 50 patterns seen most often before ("count"), and 50 random earlier patterns.
- **Stated chances** are checked: things given 80% should happen about 80% of the time.

## Choosing a method
- Stage 2's lesson: early years flatter clever methods. Ideas are judged on 2014-2022 only (9 years, 22 papers); 2018-2022 is shown separately.
- Bets and predicted questions are separate contests, at most 8 ideas each, all logged, kept or not. A new idea replaces the one in use only with a better mean and at least 6 of 9 years won, ties counting as half.
- After the contests an independent critic looks for leaks, luck and overclaiming. Its fixes come before the test.
- **Test:** 2023-2026 once, nothing tuned after. The chosen methods pass if they do at least as well as the comparison "count" (questions), and at least 80% of bets come true (bets). If the question method fails, "count" makes the 2027 list. If the bets fail, they are shown with the rate they really reached.

## Known limits
- 2023-2026 was already used once, for question types in stage 2. Patterns within types are new to it, but bets use the same types, so for bets it is only a partly fresh test.
- The patterns were written knowing 2007-2022, as the types were.
- All labellers and critics are Claude models.

## Changed after the critic, before the 2023-2026 test (26 December 2026)
- **Methods going into the test:** `strong_bets` (the counted fours, ordered by their stated chance) and `count` (the 50 patterns seen in the most earlier papers).
- **Tougher comparison for bets.** The old reference (69%) included types never seen before. The new one draws the same number of already seen types from the same subject. It comes true 73% in 2014-2022, against 83% for the bets.
- **The first five bets are marked "strongest".** In 2014-2022 they came true 86%, against 77% for the tougher comparison. The critic found this after scoring 39 variants, so expect less.
- **Questions pass if they beat 50 random earlier patterns.** The rule above compared `count` with itself, because `count` won.
- **The bets test is weak.** With four papers, a method that is really right 83% of the time still misses the 80% line about one time in five. The result is reported with that said.
- **Same-type and same-topic hits are not quoted as skill.** Random old patterns get almost the same (13 against 16 types, 34 against 36 topics).
- **Control for the matching.** The two readers also match the 2022 questions to patterns written from 2007-2021, without being told which set is which. The answer there is known, so it shows whether matching is more generous than the first grouping.
