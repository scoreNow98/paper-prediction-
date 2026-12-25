# Stage 1: decisions and open items

Copied from the work log on 25 December 2026. Each decision gives the reason and, where it matters, the cost if it's wrong.

## Decisions made along the way

- **Task 1:** papers.json has `pages` and `mark_ranges` instead of `key_file` — every paper prints its marks per question or per range, so key.csv can be built for all 30 papers with no extra download — if wrong, a paper whose printed ranges differ would be mis-marked; totals and embedded keys guard this.
- **Task 1:** 2013's four sessions count as one paper — they share ~50 of ~61 comparable questions in shuffled order — if wrong, three papers of evidence are lost.
- **Task 1:** question ids are "GA1".."GA10" where numbering restarts, plain numbers otherwise — cost if wrong: none, naming only.
- **Task 1:** topic list has 58 entries incl. cn.support, cn.mail, cn.security marked removed (not in the 2027 syllabus) — cn.security is in neither syllabus but gives old questions a home — if wrong, it stays empty.
- **Task 1:** added tools/render_papers.py (not in the plan) — image-only papers must become page images for labelling — cost: one small extra file.
- **Task 2:** agreement() leaves out General Aptitude — it always agrees and would inflate the rate — cost if wrong: none, it is stricter.
- **Task 2:** key.csv is written by tools/render_papers.py from each paper's printed mark ranges, then compared with embedded official keys — replaces copying keys by hand — if wrong, embedded-key comparison and audits catch it.
- **Task 4:** load_papers unlocked stops at 2026 (LAST_LOCKED_YEAR) — so 2027 papers added later for scoring can never feed the 2027 forecast — cost if wrong: none.
- **Task 5:** kept ideas are read from log/ideas.csv (current_predictors) instead of a hand-edited KEPT_IDEAS dict; functions live in gate/ideas.py — the log and the code can't disagree — cost: one small file not in the plan.
- **Task 5:** History also carries subject names — the plan's first candidate idea (fixed mathematics total) can't be written without them — cost: none.
- **Task 5:** try-idea refuses an idea whose yearly errors equal an existing predictor's — a copy only buys its twin more influence — near-copies can still pass; if one is kept, the blend really improved but the idea isn't new.
- **Task 5:** ideas are also refused once the locked years are opened — the spec forbids retuning afterwards — cost if wrong: none.
- **Task 6:** the tamper test checks verify_seal() directly, not a separate CLI run — `evaluate.py score` calls the same function — cost if wrong: none.
- **Task 6:** --seal also refuses while labels, logs or code are uncommitted — otherwise the stored commit wouldn't describe the forecast — cost: one extra step before sealing.
- **Task 7:** added em.numerical (removed) and coa.performance (kept) — the pilot found such questions and both labellers flagged them; leaving them in "other" would hide mathematics and architecture marks — cost if wrong: small shifts from "other".
- **Task 7:** added `evaluate.py merge` and a fixed random audit sample (not in the plan) — merging 30 papers by hand invites mistakes, and a fixed draw cannot be re-rolled — cost: ~25 lines.
- **Task 7:** kept those three labels — both labellers agreed independently and rule 1 says judge by the method — cost if wrong: at most 2 marks moved between two subjects in one paper.
- **Task 8:** skipped the plan's first candidate (fix maths at the official 13 marks = 15.3 of 100) — real maths was 15.3 or more in all 16 years, mean 18.8, because we label by method and some subject questions are maths — cost if wrong: one untested idea.
- **Task 8:** stopped tuning at 3 of 10 ideas, before the plan's limit — no subject is biased (all |t| <= 1.8), misses don't repeat beyond what shuffled years give (p 0.17), and shuffling the year order doesn't hurt the score, so more ideas would fit luck — cost if wrong: a small real pattern is missed (recent years are within about 1.4 marks of the best realistic score).
- **Task 8:** added an equal-marks baseline and topic scoring to the forecast, `evaluate.py score` and the results page (not in the plan) — the agreed baseline hid that subject forecasts have no skill beyond equal marks (12.0 vs 12.0), while topics do (35.2 vs 43.2) — cost: ~20 lines; nothing was tuned on it.
- **Task 8:** left `other` at its forecast 0.3 marks instead of forcing 0 — one 2026 paper had such a question — cost if wrong: 0.3 marks.
- **Task 9:** final review runs before sealing instead of after — a seal cannot be replaced, so a bug found later would be stuck in it — cost: none, the deadline is 5 February.
- **Final:** removed topics' marks are spread over all subjects, not only their own — the plan specifies it — cost if wrong: about 0.4 marks on Networks.
- **Final:** 2013's four sessions count as one paper — about 50 of 61 comparable questions are the same — cost if wrong: a little information from 2013 is lost.
- **Final:** topic labels, the audit, and the shuffled-year tests were not rechecked by the reviewer — two passes, a third reader and an audit cover the labels — cost if wrong: shared Claude mistakes stay hidden.
- **Final:** `score` accepts any subset of the 2027 sittings — useful if one paper is released late — cost if wrong: an early score could be taken as final.

## Small issues left for later

- sealing has no date limit; the sealed date and commit are recorded instead.
- `check` does not compare final.csv with the passes; today's files match, add before labelling 2027.
- `score` does not report how often the 80% ranges were right; the seal stores them, add before scoring 2027.
- if only the sealed JSON is deleted, plain `predict.py CS 2027` shows a fresh forecast without a warning.
