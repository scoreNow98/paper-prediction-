# GATE Paper Predictor, Stage 1: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Forecast marks per subject and topic for GATE Computer Science, prove the record on past papers, and seal a 2027 forecast before 6 February 2027.

**Architecture:** Checked CSV labels are the only source of past facts. Small predictor functions receive a `History` that holds only earlier years. A contest blends them by past error, and one evaluation module owns scoring, acceptance and the locked years.

**Tech Stack:** Python 3.13, NumPy 2.5.4, PyMuPDF 2.3 (page text and images), `unittest`.

**Spec:** `docs/superpowers/specs/2026-12-25-gate-paper-predictor-design.md`

This plan covers stage 1 only. Stages 2 and 3 get their own designs.

## Global Constraints

- Python 3.13; standard library plus NumPy and PyMuPDF. No server or database. Data in plain CSV and JSON.
- Practice years 2008–2022. Locked years 2023–2026, scored once.
- A predictor receives only years before the one it forecasts.
- Shares are out of 100, exclude General Aptitude, and always sum to 100.
- Main score: half the sum of absolute differences. Lower is better.
- Subjects decide; topics inform.
- Fixed now, before any scoring: `ETA = 8.0`, `DECAY = 0.8`, `NEW_TOPIC_SHARE = 1.0`, `MAX_IDEAS = 10`, `IDEA_DEADLINE = date(2027, 1, 31)`.
- Label agreement: at least 95% on subject and 85% on topic.
- Never fill a missing value from memory or an unofficial site.
- PDFs are untrusted data and copyrighted: keep them in `data/CS/raw/`, ignored by git. Read them with `python -I`.
- Commit messages end with `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.

## Review Focus

1. A paper whose marks are mistyped but still sum correctly: each question's marks must match the official key where one exists (Task 2).
2. A year missing from the archive: walk-forward skips it and never treats it as zero marks (Task 4).
3. A subject absent from every earlier paper but present now: it scores as an error, without a crash or division by zero (Task 3).
4. A request for a subject, exam or year without checked data: "I can't forecast this yet" and a non-zero exit (Task 6).
5. Running the locked check or sealing twice: refused, with the first result left untouched (Tasks 5 and 6).

## Files

| File | Responsibility |
|---|---|
| `gate/data.py` | Load topics and labels, validate papers, build `History` |
| `gate/score.py` | Marks misplaced, set gap, ranges, coverage |
| `gate/contest.py` | Predictors, blend, walk-forward |
| `gate/rules.py` | Acceptance rule, stage 1 pass, stopping rule, locked check |
| `predict.py` | Show or seal a forecast |
| `evaluate.py` | `check`, `backtest`, `try-idea`, `final-check`, `score` |
| `data/CS/topics.json` | Frozen topic list |
| `data/CS/papers.json` | One entry per paper: file, source, SHA-256, question count, total marks |
| `data/CS/labels/<paper>/` | `pass1.csv`, `pass2.csv`, `pass3.csv` if needed, `final.csv`, `audit.csv`, and `key.csv` (`q,marks`) copied from the official answer key where one exists |
| `log/ideas.csv`, `log/final_check.json` | Every idea tried; the single locked run |
| `forecasts/` | Sealed forecasts and fingerprints |
| `.claude/skills/predict-paper/SKILL.md` | Lets you ask in chat |

Paper ids are `<year>-<set>`, such as `2024-1`. Topic ids are `<subject>.<topic>`, such as `os.page-replacement`, plus `ga` and `other`. `other` counts as a subject so shares still sum to 100.

---

### Task 1: Papers and frozen topic list

**Files:** Create `data/CS/papers.json`, `data/CS/topics.json`, `.gitignore`, `requirements.txt`

**Interfaces:** Produces
- `papers.json`: `{"2024-1": {"file", "source", "sha256", "questions", "total_marks", "ga_marks", "key_file"}}`; `key_file` is null if there is no official key
- `topics.json`: `{"subjects": {"os": "Operating Systems"}, "topics": [{"id", "name", "definition", "status"}]}`; `status` is `kept`, `removed` or `new`

- [ ] **Step 1:** With the user's yes, create `.venv` with `--system-site-packages` (NumPy 2.5.4 is already installed), install `pymupdf==2.3`, and download to `data/CS/raw/`: `CS.zip` from the folder linked on `gate2027.iitm.ac.in/download`, `CS_GATE2027_Syllabus.pdf` from `gate2027.iitm.ac.in`, and `CS_2026_Syllabus.pdf` from `gate2026.iitg.ac.in`.
- [ ] **Step 2:** Unzip into its own folder and list the files. Record which years and sets exist, which PDFs have text and which are scans. Report missing years to the user before continuing.
- [ ] **Step 3:** Fill `papers.json`. Take `questions`, `total_marks` and `ga_marks` from each paper's own instructions page.
- [ ] **Step 4:** Build `topics.json` from both syllabuses: about 11 subjects and 50 topics, each with a one-line definition saying what belongs and what doesn't.
- [ ] **Step 5:** Commit the JSON files, `.gitignore` (`.venv/`, `data/*/raw/`, `__pycache__/`) and `requirements.txt`.

### Task 2: Label checks

**Files:** Create `gate/data.py`, `evaluate.py`; Test `tests/test_data.py`

**Interfaces:** Produces
- `Question(q: str, page: int, marks: float, topic: str)`: frozen dataclass; CSV columns use the same names
- `load_topics(exam: str) -> dict`
- `read_labels(path: Path) -> list[Question]`
- `agreement(a: list[Question], b: list[Question]) -> tuple[float, float]`: subject, then topic, as fractions
- `merge(p1, p2, p3=None) -> tuple[list[Question], list[str]]`: final rows, plus question numbers the user must decide
- `check_paper(meta: dict, rows: list[Question], topics: dict, key_marks: dict[str, float] | None) -> list[str]`: problems; empty means usable
- `python evaluate.py check CS`: prints problems per paper; exits 1 if there are any

- [ ] **Step 1: Write failing tests** using a three-question fixture (marks 1, 2, 2; stated total 5):

```python
def test_valid_paper_has_no_problems(self):
    self.assertEqual(check_paper(META, ROWS, TOPICS, None), [])
def test_reports_wrong_total(self):
    self.assertIn("marks add up to 4, paper states 5", check_paper(META, WRONG_TOTAL, TOPICS, None))
def test_reports_missing_question(self):
    self.assertIn("2 questions, paper states 3", check_paper(META, ROWS[:2], TOPICS, None))
def test_marks_must_match_official_key_even_if_total_is_right(self):
    self.assertIn("Q1 marked 1, official key says 2", check_paper(META, ROWS, TOPICS, {"1": 2, "2": 1, "3": 2}))
def test_unknown_topic_missing_page_and_duplicate_question_are_reported(self):
    self.assertEqual(len(check_paper(META, THREE_FAULTS, TOPICS, None)), 3)
def test_agreement_separates_subject_from_topic(self):
    self.assertEqual(agreement(A, B), (1.0, 2 / 3))   # same subjects, one topic differs
def test_merge_uses_third_pass_then_asks_user(self):
    self.assertEqual(merge(P1, P2, P3_AGREES_WITH_P2)[1], [])
    self.assertEqual(merge(P1, P2, P3_ALL_DIFFER)[1], ["2"])
```

- [ ] **Step 2:** Run `.venv/bin/python -m unittest tests.test_data -v`. Expected: import error.
- [ ] **Step 3:** Implement the functions and the `check` command. `check` also requires 10 confirmed rows in `audit.csv` (`q,confirmed_by,ok`).
- [ ] **Step 4:** Run the tests again. Expected: all pass.
- [ ] **Step 5:** Commit.

### Task 3: Scoring

**Files:** Create `gate/score.py`; Test `tests/test_score.py`

**Interfaces:** Produces
- `misplaced(forecast: np.ndarray, actual: np.ndarray) -> float`
- `best_realistic(papers_by_year: dict[int, list[np.ndarray]]) -> float | None`: mean gap between same-year papers, divided by √2
- `range_width(forecasts: list[np.ndarray], actuals: list[np.ndarray]) -> float | None`: 80th percentile of `|a − f| / sqrt(f + 1)`; `None` with fewer than 3 past forecasts
- `make_range(f: np.ndarray, width: float) -> tuple[np.ndarray, np.ndarray]`: `f ± width * sqrt(f + 1)`, clipped to 0–100
- `coverage(ranges: list[tuple], actuals: list[np.ndarray]) -> float`

- [ ] **Step 1: Write failing tests:**

```python
def test_misplaced_counts_each_moved_mark_once(self):
    self.assertEqual(misplaced(np.array([50., 50.]), np.array([40., 60.])), 10)
def test_subject_never_seen_before_scores_without_crashing(self):
    self.assertEqual(misplaced(np.array([100., 0.]), np.array([90., 10.])), 10)
def test_best_realistic_divides_gap_by_root_two(self):
    self.assertAlmostEqual(best_realistic({2024: [np.array([50., 50.]), np.array([40., 60.])]}), 10 / 2**.5)
def test_best_realistic_needs_a_year_with_two_papers(self):
    self.assertIsNone(best_realistic({2010: [np.array([50., 50.])]}))
def test_no_range_before_three_scored_forecasts(self):
    self.assertIsNone(range_width([F, F], [A, A]))
def test_range_stays_within_0_and_100(self):
    low, high = make_range(np.array([1., 99.]), 5.0)
    self.assertGreaterEqual(low.min(), 0); self.assertLessEqual(high.max(), 100)
```

- [ ] **Step 2:** Run `.venv/bin/python -m unittest tests.test_score -v`. Expected: import error.
- [ ] **Step 3:** Implement, then rerun. Expected: all pass.
- [ ] **Step 4:** Commit.

### Task 4: Contest and walk-forward

**Files:** Modify `gate/data.py`; Create `gate/contest.py`; Test `tests/test_contest.py`

**Interfaces:**
- Consumes: `misplaced`, `range_width`, `make_range`
- Produces in `gate/data.py`:
  - `History(years: tuple[int, ...], shares: np.ndarray)`: one row per year, the mean of that year's papers
  - `load_papers(exam: str, level: str, unlocked: bool = False, root: Path = Path("data")) -> tuple[list[str], dict[int, list[np.ndarray]]]`: `level` is `subject` or `topic`; leaves out 2023–2026 unless `unlocked`; raises `ValueError` if any included paper fails `check_paper`
- Produces in `gate/contest.py`:
  - `last_year(h: History) -> np.ndarray`, `average(h)`, `recent(h)`: `recent` weights by `DECAY ** (years ago)`
  - `BASE = {"last_year": last_year, "average": average, "recent": recent}`; `KEPT_IDEAS: dict`, initially empty
  - `YearResult(year, forecast, loss, losses: dict[str, float], low, high, influence: dict[str, float])`: `losses` are per predictor; `low` and `high` may be `None`
  - `walk_forward(papers: dict[int, list[np.ndarray]], predictors: dict) -> list[YearResult]`
  - `next_forecast(papers, predictors) -> YearResult`: the same blend for the year after the last one, with `loss=None`

Influence is `exp(-ETA * total past loss / 100)`, normalised to sum to 1. The loss for a year is the mean over that year's papers.

- [ ] **Step 1: Write failing tests:**

```python
def test_predictors_only_ever_see_earlier_years(self):
    seen = []
    def spy(h): seen.append(h.years); return h.shares[-1]
    results = walk_forward(PAPERS_2007_TO_2012, {"spy": spy})
    for r, years in zip(results, seen): self.assertLess(max(years), r.year)
def test_changing_the_future_does_not_change_a_forecast(self):
    before = walk_forward(PAPERS, BASE)[2].forecast
    after = walk_forward(WITH_LATER_YEARS_CHANGED, BASE)[2].forecast
    np.testing.assert_array_equal(before, after)
def test_2008_is_forecast_from_2007_alone(self):
    first = walk_forward(PAPERS, BASE)[0]
    self.assertEqual(first.year, 2008); np.testing.assert_allclose(first.forecast, PAPERS[2007][0])
def test_missing_year_is_skipped_not_zero(self):
    self.assertEqual([r.year for r in walk_forward(WITHOUT_2010, BASE)], [2008, 2009, 2011, 2012])
def test_same_year_papers_count_as_one_year(self):
    self.assertEqual(len(walk_forward(TWO_PAPERS_IN_2009, BASE)), 5)
def test_better_predictor_gains_influence(self):
    last = walk_forward(STABLE_MIX_WITH_NOISE, BASE)[-1]
    self.assertGreater(last.influence["average"], last.influence["last_year"])
def test_every_forecast_sums_to_100(self):
    for r in walk_forward(PAPERS, BASE): self.assertAlmostEqual(r.forecast.sum(), 100)
def test_locked_years_are_left_out_by_default(self):
    self.assertLessEqual(max(load_papers("FIXTURE", "subject")[1]), 2022)
```

- [ ] **Step 2:** Run `.venv/bin/python -m unittest tests.test_contest -v`. Expected: import error.
- [ ] **Step 3:** Implement, then rerun. Expected: all pass.
- [ ] **Step 4:** Commit.

### Task 5: Acceptance, stopping and locked years

**Files:** Create `gate/rules.py`; Modify `evaluate.py`; Test `tests/test_rules.py`

**Interfaces:**
- Consumes: `walk_forward`, `load_papers`, `coverage`, `best_realistic`
- Produces:
  - `min_wins(n: int) -> int`: smallest k where a fair coin gives k or more wins in n at most 6% of the time
  - `beats(new: list[float], old: list[float]) -> bool`: lower mean **and** at least `min_wins(len(new))` strictly better years; ties are not wins
  - `stage1(results: list[YearResult], papers) -> dict`: keys `passed`, `wins`, `needed`, `blend_loss`, `last_year_loss`, `coverage`, `best_realistic`
  - `may_try_idea(rows: list[dict], today: date) -> str | None`: reason for refusal, or `None`
  - `choose_method(stage1_passed: bool, blend_locked: float, simple_locked: float) -> str`: `"blend"` or `"simple"`
  - `python evaluate.py backtest CS`, `try-idea CS <name>`, `final-check CS`

"Simple" is whichever of `average` and `recent` had the lower mean loss on the practice years.

- [ ] **Step 1: Write failing tests:**

```python
def test_min_wins(self):
    self.assertEqual(min_wins(15), 11)
def test_fewer_years_keep_the_six_percent_limit(self):
    self.assertEqual(min_wins(12), 10)
def test_lower_average_is_not_enough(self):
    self.assertFalse(beats([0.] + [20.1] * 14, [20.] * 15))
def test_eleven_of_fifteen_is_enough(self):
    self.assertTrue(beats([19.] * 11 + [20.] * 4, [20.] * 15))
def test_ideas_stop_after_ten_or_after_31_january(self):
    self.assertIsNone(may_try_idea([{}] * 9, date(2027, 1, 31)))
    self.assertIsNotNone(may_try_idea([{}] * 10, date(2027, 1, 1)))
    self.assertIsNotNone(may_try_idea([], date(2027, 2, 1)))
def test_simple_average_used_if_stage1_failed_or_blend_lost(self):
    self.assertEqual(choose_method(False, 10, 20), "simple")
    self.assertEqual(choose_method(True, 21, 20), "simple")
    self.assertEqual(choose_method(True, 20, 20), "blend")
def test_final_check_runs_once(self):
    first = run_final_check(TMP); saved = (TMP / "log/final_check.json").read_text()
    with self.assertRaises(SystemExit): run_final_check(TMP)
    self.assertEqual((TMP / "log/final_check.json").read_text(), saved)
```

- [ ] **Step 2:** Run `.venv/bin/python -m unittest tests.test_rules -v`. Expected: import error.
- [ ] **Step 3:** Implement `gate/rules.py`, including `run_final_check(root: Path) -> dict`, and the commands. The final check continues the walk-forward through 2023–2026 and compares the mean loss of the blend and of "simple" over those years only. `try-idea` compares the blend with and without the idea and appends to `log/ideas.csv`: `n,date,failed_year,cause,idea,mean_before,mean_after,wins,years,kept`. It logs the row whatever the outcome.
- [ ] **Step 4:** Rerun. Expected: all pass.
- [ ] **Step 5:** Commit.

### Task 6: Forecast, seal and ask in chat

**Files:** Create `predict.py`, `.claude/skills/predict-paper/SKILL.md`; Modify `evaluate.py`; Test `tests/test_predict.py`

**Interfaces:**
- Consumes: `next_forecast`, `choose_method`, `stage1`, `log/final_check.json`
- Produces:
  - `apply_syllabus(topic_forecast: np.ndarray, topics: list[dict]) -> np.ndarray`: removed topics become 0, each new topic gets `NEW_TOPIC_SHARE`, the rest scale to fill 100
  - `split_topics(subject_forecast: np.ndarray, topic_forecast: np.ndarray, subject_of: list[int]) -> np.ndarray`: topics add up to their subject; a subject with no topic history splits evenly
  - `seal(forecast: dict, path: Path) -> str`: writes the JSON and `<path>.sha256`, returns the fingerprint; raises `FileExistsError` if already sealed
  - `python predict.py CS 2027 [--seal]`, `python evaluate.py score CS 2027`

- [ ] **Step 1: Write failing tests:**

```python
def test_removed_topic_gets_zero_new_topic_gets_one(self):
    out = apply_syllabus(np.array([40., 60., 0.]), [KEPT, REMOVED, NEW])
    np.testing.assert_allclose(out, [99, 0, 1])
def test_topics_add_up_to_their_subject(self):
    np.testing.assert_allclose(split_topics(np.array([30., 70.]), np.array([10., 10., 0.]), [0, 0, 1]), [15, 15, 70])
def test_sealed_forecast_cannot_be_replaced(self):
    seal({"a": 1}, PATH)
    with self.assertRaises(FileExistsError): seal({"a": 2}, PATH)
def test_unknown_exam_or_year_is_refused(self):
    for args in (["EC", "2027"], ["NEET", "2027"], ["CS", "2031"]):
        run = cli(args); self.assertNotEqual(run.returncode, 0); self.assertIn("I can't forecast this yet", run.stdout)
def test_score_refuses_a_forecast_changed_after_sealing(self):
    self.assertNotEqual(cli_score_with_tampered_file().returncode, 0)
```

- [ ] **Step 2:** Run `.venv/bin/python -m unittest tests.test_predict -v`. Expected: import error.
- [ ] **Step 3:** Implement. Only `("CS", 2027)` can be forecast. Order: run the contest at both levels, `split_topics`, `apply_syllabus`, then add topics up to get the final subject marks. Before the final check exists, use practice years only and say so in the output. Print the layout from the spec's "What you'd see", with marks scaled to 85 (100 minus 15 for General Aptitude). Add the stage 1 status, `did not pass` if so, and a note if the mathematics total differs from the official 13. `--seal` refuses until `log/final_check.json` exists, and stores the date and the labels' git commit.
- [ ] **Step 4:** Write `SKILL.md`: run `predict.py`, show its output unchanged, never add numbers of its own, and repeat the refusal when there is one.
- [ ] **Step 5:** Run all tests with `.venv/bin/python -m unittest discover -s tests -v`. Expected: all pass. Commit.

### Task 7: Label the papers

**Files:** Create `data/CS/labels/<paper>/*.csv`; Modify `data/CS/topics.json` only before the freeze

**Interfaces:** Consumes `python evaluate.py check CS`

Each pass runs in a fresh context that gets only the PDF and `topics.json`. One context handles at most 3 papers and never sees the other pass or any forecast.

- [ ] **Step 1: Pilot.** Label the first available paper from 2008, 2014 and 2020 twice each. If agreement is below 95% on subject or 85% on topic, fix the definitions, delete the pilot labels and repeat.
- [ ] **Step 2: Freeze.** Commit `topics.json` with the message `Freeze CS topic list`. Any later change means relabelling every paper.
- [ ] **Step 3:** Label all remaining papers twice, including 2023–2026. Run a third pass on disagreements, then ask the user about any that are still split.
- [ ] **Step 4:** Write `key.csv` for every paper with an official key, in a context that hasn't seen the labels. Then, for each paper, a fresh context checks 10 random questions against the PDF and writes `audit.csv`. Any error means checking that whole paper.
- [ ] **Step 5:** Run `.venv/bin/python evaluate.py check CS`. Expected: `0 problems`. Commit.

### Task 8: Run the contest and learn

**Files:** Modify `gate/contest.py` (`KEPT_IDEAS`), `log/ideas.csv`; Create `docs/results/stage-1.md`

- [ ] **Step 1:** Run `evaluate.py backtest CS`. Record each year's loss, influence, range coverage, the "copy last year" score and the best realistic score.
- [ ] **Step 2:** For the worst year, find the cause by comparing forecast and real marks per subject, and write it down. Then add one predictor for that cause, with a unit test, and run `try-idea`. Repeat until the stopping rule applies. First candidate: fix the mathematics total at the official 13 marks.
- [ ] **Step 3:** Run `evaluate.py final-check CS` once. Record the result, whatever it is.
- [ ] **Step 4:** Write `docs/results/stage-1.md`: scores, every idea tried, what failed and why. Commit.

### Task 9: Seal the 2027 forecasts

**Files:** Create `forecasts/CS-2027.json`, `forecasts/CS-2027-claude.json` and their `.sha256` files

- [ ] **Step 1:** In a fresh context that hasn't seen the main forecast, Claude writes its own using the past papers and the 2027 syllabus. Use the same format, `"status": "unproven"`, and seal it.
- [ ] **Step 2:** Run `predict.py CS 2027 --seal`. Commit both by 5 February 2027.
- [ ] **Step 3:** Give the user both fingerprints and ask whether to post them somewhere public, since a local commit date alone doesn't prove when they were made.
- [ ] **Step 4:** After the official 2027 papers are released, label them as in Task 7 and run `evaluate.py score CS 2027`.
