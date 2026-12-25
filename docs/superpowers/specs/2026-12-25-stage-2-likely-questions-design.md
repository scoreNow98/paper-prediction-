# Stage 2: likely question types, GATE Mechanical

Written on 25 December 2026, before any stage 2 score was calculated. Approved in chat ("Yes, go ahead").

## What it does
For any year, list the likeliest question types ("tool life from Taylor's equation") with the chance that a paper contains each. Exact questions are stage 3.

## Question types
- Each type belongs to one of the 72 topics and is defined by what the solver must find or do, not by wording or numbers.
- The list is written only from the 2007-2022 questions, then frozen. A question that fits no type is `none`. 2023-2026 questions are first read, for this stage, after the list is frozen.
- Topics keep their settled stage 1 labels, so a labeller only chooses among that topic's types.

## Labels
- Two independent labellers per paper, a third for splits, majority wins. A referee, who isn't told who chose what, settles three-way ties and audit differences. They must agree on at least 85% of a paper's questions.
- An audit of 10 random questions per paper. The auditor chooses a type before seeing the label. A wrong label is fixed at its cause. Where the auditor's type differs but the settled one also follows the rules, the audit row is marked accepted with the reason; the share of first-time matches is reported.

## Forecast
- For each type: the chance that one paper contains it at least once. Every paper counts, and a year with several papers is averaged.
- A year's forecast uses only papers from earlier years.
- **Baseline, "how often before":** (papers that had it + 0.5) / (earlier papers + 1).
- **Score:** mean squared gap between chance and outcome (0 or 1) over all types and that year's papers (Brier score), shown times 1,000. Lower is better.

## Rules, fixed now
- **To pass** on 2008-2022: a lower mean score than the baseline and at least 11 of 15 years won. Types never seen in earlier papers count too.
- **Also reported, not part of passing:** the same comparison with "topic only" (each type gets its topic's average frequency); whether a stated 50% happens about half the time; how many of the 30 likeliest types appear.
- **Added after the first scores (26 December):** a third comparison, "same chance for every type". The baseline turned out so overconfident that beating it alone would prove little. This doesn't change the pass test.
- **Easy early years:** with one or two earlier papers the baseline is crude, so almost any smoothing beats it. The results therefore also show 2018-2022 alone, where 19 or more papers came before.
- **Ideas:** at most 10, until 31 January 2027. Each is one replacement method, logged with the failure that prompted it, and kept only if it beats the method in use by the pass test. Settings are chosen before the idea is scored. The baseline is the first method in use.
- **2023-2026** are scored once, after an independent review. Nothing is tuned afterwards. If the method in use fails to pass, or has a worse mean score than the baseline on 2023-2026, the baseline makes the 2027 list, marked "did not pass".
- The 2027 list gives removed topics' types no chance. It also names the new 2027 topics, which have no history and so no types.
- Sealed files and stage 1 results don't change.

## Known limits
- The types were written from 2007-2022, so practice years already know which types will exist. This flatters every method there, including the baseline. 2023-2026 is the fair test.
- All labellers and auditors are Claude models.

## Approaches considered
- **Types within topics (chosen):** labels are easier to agree on, and results link to stage 1.
- **Automatic grouping by wording:** groups by phrasing, not by method of solution.
- **Asking Claude for likely questions:** can't be tested on past years, because Claude may remember those papers.
