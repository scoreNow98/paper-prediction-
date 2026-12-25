"""Stage 2: the chance that each question type appears in a paper. Rules: docs/superpowers/specs/2026-12-25-stage-2-likely-questions-design.md"""
import csv
import json
import random
import subprocess
import sys
from datetime import date
from math import lgamma
from pathlib import Path

import numpy as np

from gate.data import DATA, LAST_LOCKED_YEAR, LAST_PRACTICE_YEAR, load_topics, read_rows
from gate.rules import IDEA_COLUMNS, ROOT, beats, may_try_idea, wins

MIN_AGREEMENT, AUDITED = 0.85, 10


def load_types(exam: str, root: Path = DATA) -> list[dict]:
    return json.loads((root / exam / "types.json").read_text())["types"]


def topic_of(kind: str) -> str:
    return kind.rsplit(".", 1)[0]


def _labels(path: Path) -> dict[str, str]:
    return {r["q"]: r["type"] for r in read_rows(path)} if path.exists() else {}


def majority(folder: Path) -> tuple[dict[str, str], list[str]]:
    """Settled type per question, and the questions still split."""
    first, second, third = (_labels(folder / f"pass{n}.csv") for n in (1, 2, 3))
    referee = _labels(folder / "referee.csv")  # decides three-way ties and audit corrections
    settled, split = {}, []
    for q, kind in first.items():
        votes = [v for v in (kind, second.get(q), third.get(q)) if v]
        best = max(votes, key=votes.count)
        if q in referee or votes.count(best) >= 2:
            settled[q] = referee.get(q, best)
        else:
            split.append(q)
    return settled, split


def overruled(folder: Path) -> list[str]:
    """Questions where the referee went against two readers who agreed."""
    first, second, referee = (_labels(folder / f"{n}.csv") for n in ("pass1", "pass2", "referee"))
    return [q for q, kind in referee.items() if first[q] == second[q] != kind]


def merge_types(folder: Path) -> list[str]:
    settled, split = majority(folder)
    if not split:
        with (folder / "final.csv").open("w", newline="") as f:
            csv.writer(f).writerows([("q", "type"), *settled.items()])
    return split


def agreement(folder: Path) -> float:
    first, second = _labels(folder / "pass1.csv"), _labels(folder / "pass2.csv")
    return sum(second.get(q) == kind for q, kind in first.items()) / len(first)


def audit_questions(folder: Path) -> list[str]:
    """The same random questions every time, so a bad draw can't be swapped."""
    qs = [r["q"] for r in read_rows(folder / "sheet.csv")]
    return random.Random(folder.name + "-types").sample(qs, min(AUDITED, len(qs)))


def check_types_folder(folder: Path, known: set[str]) -> list[str]:
    missing = [n for n in ("sheet.csv", "pass1.csv", "pass2.csv", "final.csv", "audit.csv") if not (folder / n).exists()]
    if missing:
        return [f"missing {', '.join(missing)}"]
    sheet = {r["q"]: r["topic"] for r in read_rows(folder / "sheet.csv")}
    core = {r["q"]: r["topic"] for r in read_rows(folder.parent.parent / "labels" / folder.name / "final.csv") if r["topic"] != "ga"}
    final, problems = _labels(folder / "final.csv"), []
    for name in ("sheet", "pass1", "pass2", "final", "audit"):
        if len(rows := read_rows(folder / f"{name}.csv")) != len({r["q"] for r in rows}):
            problems.append(f"{name}.csv repeats a question")
    if sheet != core:
        problems.append("the sheet differs from the settled topics")
    if not final.keys() == sheet.keys() == _labels(folder / "pass1.csv").keys() == _labels(folder / "pass2.csv").keys():
        problems.append("the files list different questions")
    for q, kind in final.items():
        if kind != "none" and kind not in known:
            problems.append(f"Q{q} has unknown type {kind}")
        elif kind != "none" and topic_of(kind) != sheet.get(q):
            problems.append(f"Q{q} has a type from another topic")
    if majority(folder) != (final, []):
        problems.append("final.csv differs from the passes")
    if agreement(folder) < MIN_AGREEMENT:
        problems.append(f"passes agree on {agreement(folder):.1%}, need {MIN_AGREEMENT:.0%}")
    audit = {r["q"]: r for r in read_rows(folder / "audit.csv")}
    for q in audit_questions(folder):
        if q not in audit or (audit[q]["type"] != final.get(q) and not (audit[q].get("accepted") or "").startswith("referee: ")):
            problems.append(f"Q{q} failed its audit or was not audited")
    return problems


def _papers(exam: str, root: Path) -> list[str]:
    return list(json.loads((root / exam / "papers.json").read_text()))


def check_types(exam: str, root: Path = DATA) -> list[str]:
    known = {t["id"] for t in load_types(exam, root)}
    return [f"{pid}: {p}" for pid in _papers(exam, root) for p in check_types_folder(root / exam / "types" / pid, known)]


def load_seen(exam: str, last: int = LAST_PRACTICE_YEAR, root: Path = DATA, first: int = 0) -> tuple[list[str], dict[int, np.ndarray]]:
    """For each year, one row per paper: 1 where the paper has the type."""
    ids, seen = [t["id"] for t in load_types(exam, root)], {}
    for pid in _papers(exam, root):
        year = int(pid.split("-")[0])
        if first <= year <= last:
            folder = root / exam / "types" / pid
            if problems := check_types_folder(folder, set(ids)):
                raise ValueError(f"{pid}: {'; '.join(problems)}")
            asked = set(_labels(folder / "final.csv").values())
            seen.setdefault(year, []).append([int(t in asked) for t in ids])
    return ids, {y: np.array(seen[y]) for y in sorted(seen)}


def how_often(past: dict, ids: list[str]) -> np.ndarray:
    """The baseline: how often the type appeared in earlier papers."""
    papers = np.vstack(list(past.values()))
    return (papers.sum(axis=0) + 0.5) / (len(papers) + 1)


def topic_only(past: dict, ids: list[str]) -> np.ndarray:
    """What knowing just the topic gives: its types share one average chance."""
    p, topics = how_often(past, ids), np.array([topic_of(t) for t in ids])
    return np.array([p[topics == t].mean() for t in topics])


def same_for_all(past: dict, ids: list[str]) -> np.ndarray:
    """What knowing nothing gives: every type has the average chance."""
    return np.full(len(ids), how_often(past, ids).mean())


STRENGTHS = 2.0 ** np.arange(-1, 11)  # how many imagined papers the wider average counts for


def _strength(hits: np.ndarray, papers: float, centre: np.ndarray) -> float:
    """The strength that best explains how much past counts differ (beta-binomial likelihood)."""
    def fit(s):
        a, b = s * centre, s * (1 - centre)
        return sum(lgamma(h + x) + lgamma(papers - h + y) - lgamma(x) - lgamma(y) for h, x, y in zip(hits, a, b)) + \
            len(hits) * (lgamma(s) - lgamma(papers + s))
    return max(STRENGTHS, key=fit)


def shrunk(past: dict, ids: list[str]) -> np.ndarray:
    """Pull each type's past rate towards its topic's average, as far as past counts look like luck."""
    papers, centre = np.vstack(list(past.values())), topic_only(past, ids)
    s = _strength(papers.sum(axis=0), len(papers), centre)
    return (papers.sum(axis=0) + s * centre) / (len(papers) + s)


def _sizes(past: dict) -> np.ndarray:
    """How many different types each paper asked, against the latest year's papers."""
    counts = [papers.sum(axis=1) for papers in past.values()]
    return np.concatenate(counts) / counts[-1].mean()


def _rates(past: dict, ids: list[str]) -> tuple[np.ndarray, float, np.ndarray, np.ndarray]:
    """Hits, papers after allowing for their length, each type's rate and its topic's average rate."""
    hits, topics = np.vstack(list(past.values())).sum(axis=0), np.array([topic_of(t) for t in ids])
    papers = max(_sizes(past).sum(), hits.max() + 0.5)
    rate = (hits + 0.5) / (papers + 1)
    return hits, papers, rate, np.array([rate[topics == t].mean() for t in topics])


def sized(past: dict, ids: list[str]) -> np.ndarray:
    """Like shrunk, but a paper with more questions counts as more than one paper."""
    hits, papers, _, centre = _rates(past, ids)
    s = _strength(hits, papers, centre)
    return (hits + s * centre) / (papers + s)


def _learn(past: dict, ids: list[str], parts) -> np.ndarray:
    """Average rate plus each part, trusted as far as it helped in earlier years' forecasts."""
    years, xs, ys = list(past), [], []
    for i in range(1, len(years)):
        average, x = parts({y: past[y] for y in years[:i]}, ids)
        xs.append(x)
        ys.append(past[years[i]].mean(axis=0) - average)
    if not xs:
        return sized(past, ids)
    trust = np.clip(np.linalg.lstsq(np.vstack(xs), np.concatenate(ys), rcond=None)[0], 0, 1)
    average, x = parts(past, ids)
    return np.clip(average + x @ trust, 0, 1)


def learned(past: dict, ids: list[str]) -> np.ndarray:
    """Learn from earlier years' forecasts how far to trust topic history and type history."""
    def parts(p, ids):
        _, _, rate, topic = _rates(p, ids)
        return rate.mean(), np.column_stack([topic - rate.mean(), rate - topic])
    return _learn(past, ids, parts)


GRID = np.linspace(0.01, 0.99, 50)


def _likely_rates(hits: np.ndarray, papers: float) -> np.ndarray:
    """Each type's expected rate, once the spread of true rates is itself estimated from all types."""
    fit = GRID ** hits[:, None] * (1 - GRID) ** (papers - hits[:, None])
    share = np.full(len(GRID), 1 / len(GRID))
    for _ in range(200):
        belong = fit * share
        belong /= belong.sum(axis=1, keepdims=True)
        share = belong.mean(axis=0)
    return belong @ GRID


def standouts(past: dict, ids: list[str]) -> np.ndarray:
    """Like learned, but lets a few types be truly common instead of pulling all back equally."""
    def parts(p, ids):
        hits, papers, rate, topic = _rates(p, ids)
        return rate.mean(), np.column_stack([topic - rate.mean(), _likely_rates(hits, papers) - rate.mean()])
    return _learn(past, ids, parts)


IDEAS = {"shrunk": shrunk, "sized": sized, "learned": learned, "standouts": standouts}


def method(name: str):
    return how_often if name == "how_often" else IDEAS[name]


def brier(p: np.ndarray, papers: np.ndarray) -> float:
    return 1000 * float(np.mean((papers - p) ** 2))


def _chances(predict, past: dict, ids: list[str]) -> np.ndarray:
    p = predict(past, ids)
    if not ((p >= 0) & (p <= 1)).all():
        raise ValueError("chances must lie between 0 and 1")
    return p


def walk(seen: dict, ids: list[str], predict) -> list[tuple[int, np.ndarray, float]]:
    """Year, chances and score, each made only from the years before it."""
    years = sorted(seen)
    out = []
    for i, year in enumerate(years[1:], 1):
        p = _chances(predict, {y: seen[y] for y in years[:i]}, ids)
        out.append((year, p, brier(p, seen[year])))
    return out


def track_record(run: list, seen: dict, shown: int = 30) -> dict:
    """How many of the likeliest types appeared per paper, and whether stated chances held (in steps of 10%)."""
    hits, expected, chance, said, happened = [], [], [], [], []
    for year, p, _ in run:
        top = np.argsort(-p, kind="stable")[:shown]
        hits.append(seen[year][:, top].sum(axis=1).mean())
        expected.append(p[top].sum())
        chance.append(shown * seen[year].mean())
        said.append(np.tile(p, len(seen[year])))
        happened.append(seen[year].ravel())
    said, happened = np.concatenate(said), np.concatenate(happened)
    step = np.minimum((said * 10 + 1e-9).astype(int), 9)
    return {"shown": shown, "appeared": float(np.mean(hits)), "expected": float(np.mean(expected)), "by_chance": float(np.mean(chance)),
            "stated": [{"said": round(float(said[step == n].mean()), 3), "happened": round(float(happened[step == n].mean()), 3),
                        "cases": int((step == n).sum())} for n in np.unique(step)]}


def passes(new: list[float], old: list[float]) -> bool:
    return beats(new, old)


def _scores(seen: dict, ids: list[str], predict) -> list[float]:
    return [r[2] for r in walk(seen, ids, predict)]


def current(exam: str, root: Path = ROOT) -> str:
    log = root / "log" / exam / "type_ideas.csv"
    kept = [r["idea"] for r in read_rows(log) if r["kept"] == "yes"] if log.exists() else []
    return kept[-1] if kept else "how_often"


def try_type_idea(exam: str, name: str, failed_year: int, cause: str, root: Path = ROOT, today: date | None = None) -> bool:
    today, log = today or date.today(), root / "log" / exam / "type_ideas.csv"
    rows = read_rows(log) if log.exists() else []
    refusal = "the locked years have been opened" if (log.parent / "type_final_check.json").exists() else may_try_idea(rows, today)
    if refusal:
        sys.exit(f"No more ideas: {refusal}.")
    ids, seen = load_seen(exam, root=root / "data")
    old, new = _scores(seen, ids, method(current(exam, root))), _scores(seen, ids, IDEAS[name])
    kept = passes(new, old)
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", newline="") as f:
        out = csv.writer(f)
        if not rows:
            out.writerow(IDEA_COLUMNS)
        out.writerow([len(rows) + 1, today, failed_year, cause, name, f"{np.mean(old):.3f}", f"{np.mean(new):.3f}",
                      wins(new, old), len(new), "yes" if kept else "no"])
    return kept


def practice(exam: str, root: Path = ROOT) -> dict:
    ids, seen = load_seen(exam, root=root / "data")
    name = current(exam, root)
    runs = {"mine": walk(seen, ids, method(name)), "how_often": walk(seen, ids, how_often)}
    mine, base = ([r[2] for r in run] for run in runs.values())
    return {"method": name, "passed": passes(mine, base), "wins": wins(mine, base), "years": len(mine), "score": float(np.mean(mine)),
            "how_often": float(np.mean(base)), "topic_only": float(np.mean(_scores(seen, ids, topic_only))),
            "same_for_all": float(np.mean(_scores(seen, ids, same_for_all))),
            "record": {k: track_record(run, seen) for k, run in runs.items()}}


def run_type_check(exam: str, root: Path = ROOT) -> dict:
    """Score 2023-2026 once. The result stands, whatever it is."""
    path = root / "log" / exam / "type_final_check.json"
    if path.exists():
        sys.exit(f"The locked years were already scored; see {path}.")
    before = practice(exam, root)
    ids, seen = load_seen(exam, LAST_LOCKED_YEAR, root / "data")
    names = {"mine": method(before["method"]), "how_often": how_often, "topic_only": topic_only, "same_for_all": same_for_all}
    runs = {name: [r for r in walk(seen, ids, m) if r[0] > LAST_PRACTICE_YEAR] for name, m in names.items()}
    by_year = {name: {r[0]: r[2] for r in run} for name, run in runs.items()}
    mean = {name: float(np.mean(list(years.values()))) for name, years in by_year.items()}
    good = before["passed"] and mean["mine"] <= mean["how_often"]
    commit = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    out = {"exam": exam, "date": str(date.today()), "commit": commit, "practice": before, "locked": mean, "by_year": by_year,
           "locked_record": {k: track_record(runs[k], seen) for k in ("mine", "how_often")}, "passed": good,
           "method": before["method"] if good else "how_often"}
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as f:
        json.dump(out, f, indent=1)
    return out


def removed_topics(exam: str, root: Path = DATA) -> tuple[set[str], list[str]]:
    topics = load_topics(exam, root)["topics"]
    return {t["id"] for t in topics if t["status"] == "removed"}, [t["name"] for t in topics if t["status"] == "new"]
