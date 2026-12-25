"""Check labels and score forecasts.

evaluate.py merge CS                                     settle the passes, list what is split and what to audit
evaluate.py check CS                                     are all labels complete and correct?
evaluate.py backtest CS                                  score every practice year
evaluate.py try-idea CS NAME FAILED_YEAR "CAUSE"         test and log one new predictor
evaluate.py final-check CS                               score the locked years, once
evaluate.py score CS 2027                                score sealed forecasts against the real papers
"""
import json
import sys
from pathlib import Path

import numpy as np

from gate.data import DATA, agreement, audit_sample, check_folder, load_topics, load_years, merge_folder, read_labels
from gate.ideas import IDEAS
from gate.rules import ROOT, compete, current_predictors, judged_by, practice_verdict, run_final_check, try_idea
from gate.score import equal_marks, misplaced
from predict import CORE_MARKS, check_forecast, verify_seal


def check(exam: str) -> int:
    papers, topics = json.loads((DATA / exam / "papers.json").read_text()), load_topics(exam)
    count = 0
    for pid, meta in papers.items():
        problems = check_folder(DATA / exam / "labels" / pid, meta, topics)
        count += len(problems)
        for p in problems:
            print(f"{pid}: {p}")
    print(f"{len(papers)} papers, {count} problems")
    return 1 if count else 0


def merge(exam: str) -> int:
    split = 0
    for pid in json.loads((DATA / exam / "papers.json").read_text()):
        folder = DATA / exam / "labels" / pid
        if not ((folder / "pass1.csv").exists() and (folder / "pass2.csv").exists()):
            print(f"{pid}: waiting for both passes")
            split += 1
            continue
        first = read_labels(folder / "pass1.csv")
        subject, topic = agreement(first, read_labels(folder / "pass2.csv"))
        undecided = merge_folder(folder)
        split += bool(undecided)
        print(f"{pid}: agree on subject {subject:.1%}, topic {topic:.1%}; "
              + (f"split on {', '.join(undecided)}" if undecided else f"settled; audit {', '.join(audit_sample(pid, first))}"))
    return 1 if split else 0


def backtest(exam: str) -> int:
    predictors = current_predictors(exam)
    results = compete(exam, predictors)[2]
    print("Marks misplaced out of 100 (lower is better)" + (", by topic" if judged_by(exam) == "topic" else "") + "\n")
    print("year  blend  " + "  ".join(f"{n:>9}" for n in predictors) + "   influence")
    for r in results:
        print(f"{r.year}  {r.loss:5.1f}  " + "  ".join(f"{r.losses[n]:9.1f}" for n in predictors)
              + "   " + " ".join(f"{r.influence[n]:.2f}" for n in predictors))
    print()
    for key, value in practice_verdict(exam, predictors).items():
        print(f"{key}: {value:.3g}" if isinstance(value, float) else f"{key}: {value}")
    return 0


def idea(exam: str, name: str, failed_year: str, cause: str) -> int:
    if name not in IDEAS:
        sys.exit(f"{name} is not in gate/ideas.py")
    print("kept" if try_idea(exam, name, int(failed_year), cause) else "not kept")
    return 0


def final_check(exam: str) -> int:
    print(json.dumps(run_final_check(exam), indent=1))
    return 0


def score_forecast(forecast: dict, exam: str, year: int, root: Path = ROOT, level: str = "subject") -> float:
    names, papers = load_years(exam, level, year, year, root / "data")
    marks = {s["id"]: s["marks"] for s in forecast[f"{level}s"]}
    f = np.array([marks[n] for n in names])
    return float(np.mean([misplaced(100 * f / f.sum(), paper) for paper in papers[year]]))


def simple_forecasts(exam: str, year: int, root: Path = ROOT) -> dict:
    """What anyone could forecast without a method."""
    simple = {"copying last year": {}, "equal marks for all": {}}
    for level in ("subject", "topic"):
        names, last = load_years(exam, level, year - 1, year - 1, root / "data")
        for name, marks in zip(simple, (np.mean(last[year - 1], axis=0), equal_marks(names))):
            simple[name][f"{level}s"] = [{"id": n, "marks": m} for n, m in zip(names, marks)]
    return simple


def compare(forecast: dict, exam: str, year: int, root: Path = ROOT) -> dict:
    """The real paper's marks, averaged over its sets, next to how far off this and the simple forecasts were."""
    out = {}
    for level in ("subject", "topic"):
        names, papers = load_years(exam, level, year, year, root / "data")
        out[f"{level}s"] = {n: float(m) for n, m in zip(names, CORE_MARKS / 100 * np.mean(papers[year], axis=0))}
    rows = {"this forecast": forecast} | simple_forecasts(exam, year, root)
    return out | {"sets": len(papers[year]), "missed": [
        {"name": n, **{f"{level}s": score_forecast(f, exam, year, root, level) for level in ("subject", "topic")}} for n, f in rows.items()]}


def score(exam: str, year: str, root: Path = ROOT) -> int:
    if not any(pid.startswith(f"{year}-") for pid in json.loads((root / "data" / exam / "papers.json").read_text())):
        sys.exit(f"There are no labelled {year} papers yet.")
    print("Marks misplaced out of 100 (lower is better)")
    sealed = {}
    for path in sorted((root / "forecasts").glob(f"{exam}-{year}*.json")):
        if path.stem.endswith("-likely"):  # question types, scored by likely.py
            continue
        try:
            forecast = verify_seal(path)
            problems = check_forecast(forecast, load_topics(exam, root / "data"))
        except SystemExit as e:
            problems = [str(e)]
        if problems:
            print(f"{path.stem}: can't be scored: {'; '.join(problems)}")
        else:
            sealed[path.stem] = forecast
    for name, forecast in (sealed | simple_forecasts(exam, int(year), root)).items():
        by = [score_forecast(forecast, exam, int(year), root, level) for level in ("subject", "topic")]
        print(f"{name}: {by[0]:.1f} by subject, {by[1]:.1f} by topic")
    return 0


COMMANDS = {"merge": (merge, 1), "check": (check, 1), "backtest": (backtest, 1), "try-idea": (idea, 4), "final-check": (final_check, 1), "score": (score, 2)}

if __name__ == "__main__":
    name, args = sys.argv[1] if len(sys.argv) > 1 else "", sys.argv[2:]
    if name not in COMMANDS or len(args) != COMMANDS[name][1] or not (DATA / args[0]).is_dir():
        sys.exit(__doc__)
    sys.exit(COMMANDS[name][0](*args))
