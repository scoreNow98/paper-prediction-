"""What counts as a real improvement, when tuning stops, and the single look at the locked years."""
import csv
import json
import sys
from datetime import date
from math import comb
from pathlib import Path

import numpy as np

from gate.contest import BASE, YearResult, roll_up, walk_forward
from gate.data import LAST_PRACTICE_YEAR, load_papers, load_topics, owners, read_rows
from gate.ideas import IDEAS
from gate.score import best_realistic, coverage, equal_marks, yearly

ROOT = Path(__file__).resolve().parent.parent
MAX_IDEAS, IDEA_DEADLINE, LUCK = 10, date(2027, 1, 31), 0.06
IDEA_COLUMNS = ("n", "date", "failed_year", "cause", "idea", "mean_before", "mean_after", "wins", "years", "kept")


def min_wins(n: int) -> int:
    """Smallest number of better years out of n that a coin flip reaches at most 6% of the time."""
    return next(k for k in range(n + 2) if sum(comb(n, i) for i in range(k, n + 1)) / 2**n <= LUCK)


def wins(new: list[float], old: list[float]) -> int:
    return sum(a < b - 1e-9 for a, b in zip(new, old, strict=True))


def beats(new: list[float], old: list[float]) -> bool:
    return bool(np.mean(new) < np.mean(old)) and wins(new, old) >= min_wins(len(new))


def covered(results: list[YearResult], papers: dict) -> float | None:
    pairs = [((r.low, r.high), paper) for r in results if r.low is not None for paper in papers[r.year]]
    return coverage([p[0] for p in pairs], [p[1] for p in pairs]) if pairs else None


def judged_by(exam: str, root: Path = ROOT) -> str:
    """The level the contest runs and is judged on: "subject" (CS, already sealed) or "topic"."""
    return load_topics(exam, root / "data").get("judged_by", "subject")


def compete(exam: str, predictors: dict, unlocked: bool = False, root: Path = ROOT) -> tuple:
    """Names, papers and results at the judged level, then the results and papers for subjects, which carry the shown ranges."""
    level = judged_by(exam, root)
    names, papers = load_papers(exam, level, unlocked, root / "data")
    results = walk_forward(papers, predictors, tuple(names))
    if level == "subject":
        return names, papers, results, results, papers
    subjects, subject_papers = load_papers(exam, "subject", unlocked, root / "data")
    return names, papers, results, roll_up(results, subject_papers, owners(subjects, names)), subject_papers


def practice_verdict(exam: str, predictors: dict, root: Path = ROOT) -> dict:
    names, papers, results, shown, shown_papers = compete(exam, predictors, root=root)
    equal = yearly(papers, {r.year: equal_marks(names) for r in results}) if judged_by(exam, root) == "topic" else None
    return stage1(results, papers, equal, covered(shown, shown_papers))


def stage1(results: list[YearResult], papers: dict, equal: list[float] | None = None, cov: float | None = None) -> dict:
    """Beat copying last year (and equal marks, if given) with honest ranges. `cov` is given when ranges are shown at another level."""
    blend, last = [r.loss for r in results], [r.losses["last_year"] for r in results]
    cov = covered(results, papers) if cov is None else cov
    out = {"passed": beats(blend, last) and (equal is None or beats(blend, equal)) and cov is not None and 0.7 <= cov <= 0.9,
            "wins": wins(blend, last), "needed": min_wins(len(results)), "blend_loss": float(np.mean(blend)),
            "last_year_loss": float(np.mean(last)), "coverage": cov, "best_realistic": best_realistic(papers)}
    return out if equal is None else out | {"equal_loss": float(np.mean(equal)), "equal_wins": wins(blend, equal)}


def simple_name(results: list[YearResult], locked: bool = False) -> str:
    """The plain average that did better on the practice years, or on the locked ones."""
    return min(("average", "recent"), key=lambda n: np.mean([r.losses[n] for r in results if (r.year > LAST_PRACTICE_YEAR) == locked]))


def choose_method(stage1_passed: bool, blend_locked: float, simple_locked: float) -> str:
    return "blend" if stage1_passed and blend_locked <= simple_locked else "simple"


def current_predictors(exam: str, root: Path = ROOT) -> dict:
    log = root / "log" / exam / "ideas.csv"
    kept = [r["idea"] for r in read_rows(log) if r["kept"] == "yes"] if log.exists() else []
    return BASE | {name: IDEAS[name] for name in kept}


def may_try_idea(rows: list[dict], today: date) -> str | None:
    if len(rows) >= MAX_IDEAS:
        return f"{MAX_IDEAS} ideas have been tried"
    if today > IDEA_DEADLINE:
        return f"tuning stopped on {IDEA_DEADLINE:%d %B %Y}"
    return None


def try_idea(exam: str, name: str, failed_year: int, cause: str, root: Path = ROOT, today: date | None = None) -> bool:
    today, log = today or date.today(), root / "log" / exam / "ideas.csv"
    rows = read_rows(log) if log.exists() else []
    refusal = may_try_idea(rows, today)
    if (log.parent / "final_check.json").exists():
        refusal = "the locked years have been opened"
    if refusal:
        sys.exit(f"No more ideas: {refusal}.")
    names, papers = load_papers(exam, judged_by(exam, root), root=root / "data")
    now = current_predictors(exam, root)
    before, after, *doubled = (walk_forward(papers, p, tuple(names)) for p in
                               (now, now | {name: IDEAS[name]}, *(now | {"twin": other} for other in now.values())))
    for other in now:  # a copy only buys its twin more influence
        if np.allclose([r.losses[name] for r in after], [r.losses[other] for r in after]):
            sys.exit(f"{name} makes the same forecasts as {other}.")
    old, new = [r.loss for r in before], [r.loss for r in after]
    # a near-copy can win just by giving its twin more say, so it must also beat counting any predictor twice
    kept = beats(new, old) and all(beats(new, [r.loss for r in d]) for d in doubled)
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", newline="") as f:
        out = csv.writer(f)
        if not rows:
            out.writerow(IDEA_COLUMNS)
        out.writerow([len(rows) + 1, today, failed_year, cause, name, f"{np.mean(old):.3f}", f"{np.mean(new):.3f}",
                      wins(new, old), len(new), "yes" if kept else "no"])
    return kept


def run_final_check(exam: str, root: Path = ROOT) -> dict:
    """Score the locked years once. The result stands, whatever it is."""
    path = root / "log" / exam / "final_check.json"
    if path.exists():
        sys.exit(f"The locked years were already scored; see {path}.")
    predictors = current_predictors(exam, root)
    practice_result = practice_verdict(exam, predictors, root)
    names, papers, results, shown, shown_papers = compete(exam, predictors, True, root)
    locked, simple = [r for r in results if r.year > LAST_PRACTICE_YEAR], simple_name(results, locked=True)
    blend_loss, simple_loss, last_loss = (float(np.mean(x)) for x in (
        [r.loss for r in locked], [r.losses[simple] for r in locked], [r.losses["last_year"] for r in locked]))
    out = {"exam": exam, "date": str(date.today()), "years": [r.year for r in locked], "stage1": practice_result,
           "blend_loss": blend_loss, "simple": simple, "simple_loss": simple_loss, "last_year_loss": last_loss,
           "coverage": covered([r for r in shown if r.year > LAST_PRACTICE_YEAR], shown_papers), "best_realistic": best_realistic(papers),
           "by_year": {r.year: {"blend": r.loss, **r.losses} for r in locked},
           "method": choose_method(practice_result["passed"], blend_loss, simple_loss)}
    if judged_by(exam, root) == "topic":
        out["equal_loss"] = float(np.mean(yearly(papers, {r.year: equal_marks(names) for r in locked})))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as f:
        json.dump(out, f, indent=1)
    return out
