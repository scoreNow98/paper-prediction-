# GATE Mechanical forecast and the pick-a-year interface

Written on 25 December 2026, before any Mechanical score was calculated. Approved in chat ("Yes, go ahead" to the five-step plan; the interface was asked for the same day).

## Why
The Computer Science forecast had real skill on topics but none on subjects, and a too-easy comparison hid that until the end. Mechanical (ME) uses a harder pass mark from the start. The interface lets anyone pick an exam and year and see the forecast without using commands.

## Rules for ME, fixed now
- **Papers:** 33 papers, 2007-2026. The four 2013 sessions are one paper reordered, so one is used.
- **Judged by topic.** The contest runs on topic marks. Subject marks are the sum of their topics.
- **To pass stage 1** on 2008-2022, the blend must beat **both** "copy last year" and "equal marks for every topic": a lower average miss and at least 11 of 15 years. The 80% ranges shown for subjects must be right 70-90% of the time.
- **Ideas:** at most 10, until 31 January 2027, each logged with the failure that prompted it. An idea stays only if it lowers the average topic miss and wins at least 11 of 15 years.
  - *Tightened 25 December 2026, after the second ME idea:* an idea must also win, by the same test, against the contest with any one existing predictor counted twice. `by_paper` had passed the first test (38.62 to 38.44, 11 of 15 years), but it equals `average` until 2014 and beats a doubled `average` in only 5 of 15 years, so its win was mostly extra influence for `average`. The three ideas were then logged again from the start under the stricter rule. The one idea kept for CS (`steady`) also passes it, with 12 of 15 in every test.
- **2023-2026** are scored once, after an independent review. Nothing changes afterwards. If the blend fails stage 1 or loses to the better plain average there, the plain average makes the 2027 forecast.
  - *Settled 25 December 2026, before the check:* "better there" means better on 2023-2026, as written. The code had used the average that did better on 2008-2022; it was changed to match. CS is unaffected: `recent` was better on both. Forecasts for past years still use only what 2008-2022 decided.
- **Known limits:** the topic list was written in 2026 from the 2026 and 2027 syllabuses, so past-year forecasts already know which topics exist. Auditors saw each label before the question, so the audit is not blind.
- **2027 syllabus:** topics new for 2027 get 1 mark in 100 each, whatever their history.
- ME has its own idea log and final check. CS rules, results and sealed files don't change.

## Interface
- One local page: choose exam and year, see marks per subject with ranges and the likeliest topics. A second button compares the forecast with the real paper.
- A forecast for a past year uses only papers from earlier years. It never reads that year's paper and never goes online. The comparison is a separate step that runs after the forecast is made.
- The method's settings were chosen on 2008-2022, so the page says those years are not a fair test. 2023 onwards are, because the method was fixed before they were opened.
- ME 2023-2026 stay locked in the interface until ME's final check.
- For 2027 it shows the sealed forecast.
- It runs only on this computer. Exam papers and questions are not shown.

## Approaches considered for the interface
- **Local page served by Python's own web server (chosen):** no new dependency, nothing leaves the computer.
- **Web app framework:** nicer building blocks, but a new dependency for one page.
- **Published page:** ruled out, because the project stays private.
