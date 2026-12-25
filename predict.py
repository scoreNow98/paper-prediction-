"""Forecast a GATE paper.

predict.py CS 2027                        show the forecast
predict.py CS 2027 --seal                 save it for good, with a fingerprint
predict.py CS 2027 --seal-claude DRAFT    save Claude's own forecast next to it
"""
import hashlib
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import numpy as np

from gate.contest import BASE, next_forecast, walk_forward
from gate.data import load_papers, load_topics
from gate.rules import ROOT, beats, current_predictors, simple_name, stage1
from gate.score import best_realistic, misplaced

NEW_TOPIC_SHARE = 1.0
CORE_MARKS = 85  # 100 minus 15 for General Aptitude
OFFICIAL_MATHS = 13  # GATE 2027 question paper pattern
SUPPORTED = {("CS", "2027")}


def apply_syllabus(topic_forecast: np.ndarray, topics: list[dict]) -> np.ndarray:
    status = np.array([t["status"] for t in topics])
    out = np.where(status == "kept", topic_forecast, 0.0)
    new = status == "new"
    out *= (100 - NEW_TOPIC_SHARE * new.sum()) / out.sum()
    out[new] = NEW_TOPIC_SHARE
    return out


def equal_marks(names: list[str]) -> np.ndarray:
    """The forecast anyone could make without past papers: the same marks for everything in the syllabus."""
    core = np.array([n != "other" for n in names])
    return 100 * core / core.sum()


def yearly(papers: dict, forecasts: dict[int, np.ndarray]) -> list[float]:
    """Marks misplaced per year, so a year with three papers counts once."""
    return [float(np.mean([misplaced(f, p) for p in papers[y]])) for y, f in forecasts.items()]


def split_topics(subject_forecast: np.ndarray, topic_forecast: np.ndarray, subject_of: list[int]) -> np.ndarray:
    """Keep each subject's marks and share them out as the topic forecast suggests."""
    owner, out = np.array(subject_of), np.zeros(len(topic_forecast))
    for s, marks in enumerate(subject_forecast):
        mine = owner == s
        weight = topic_forecast[mine]
        out[mine] = marks * (weight / weight.sum() if weight.sum() > 0 else 1 / max(mine.sum(), 1))
    return out


def build_forecast(exam: str, year: int, root: Path = ROOT) -> dict:
    data, final_path = root / "data", root / "log/final_check.json"
    final = json.loads(final_path.read_text()) if final_path.exists() else None
    subjects, papers = load_papers(exam, "subject", unlocked=final is not None, root=data)
    topic_ids, topic_papers = load_papers(exam, "topic", unlocked=final is not None, root=data)
    listing, predictors = load_topics(exam, data), current_predictors(root)

    results = walk_forward(papers, predictors, tuple(subjects))
    practice = final["stage1"] if final else stage1(results, papers)
    method = final["method"] if final else "blend" if practice["passed"] else "simple"
    if method == "simple":
        method = final["simple"] if final else simple_name(results)
        predictors = {method: BASE[method]}
        results = walk_forward(papers, predictors)
    topic_results = walk_forward(topic_papers, predictors, tuple(topic_ids))

    subject_of = [subjects.index(t.split(".")[0]) for t in topic_ids]
    raw = next_forecast(papers, predictors, tuple(subjects))
    topics = apply_syllabus(split_topics(raw.forecast, next_forecast(topic_papers, predictors, tuple(topic_ids)).forecast,
                                         subject_of), listing["topics"])
    marks = np.bincount(subject_of, topics, len(subjects))
    low, high = (np.clip(edge + marks - raw.forecast, 0, 100) for edge in (raw.low, raw.high))
    misses = np.mean([np.mean([np.abs(r.forecast - p) for p in papers[r.year]], axis=0) for r in results], axis=0)
    by_subject = [r.loss for r in results]
    by_topic = yearly(topic_papers, {r.year: split_topics(r.forecast, t.forecast, subject_of)
                                     for r, t in zip(results, topic_results, strict=True)})
    equal = yearly(papers, {r.year: equal_marks(subjects) for r in results})
    topics_equal = yearly(topic_papers, {r.year: equal_marks(topic_ids) for r in results})
    scale = CORE_MARKS / 100
    maths = scale * sum(m for s, m in zip(subjects, marks) if s in ("dm", "em"))
    notes = [] if final else ["Draft: the locked years 2023-2026 have not been used or scored yet."]
    if final and final["method"] == "simple":
        kind = {"average": "a plain average of past years", "recent": "an average of past years where recent ones count more"}[method]
        verdict = "passed stage 1 but did not beat" if practice["passed"] else "did not pass stage 1 or reliably beat"
        notes.append(f"The contest blend {verdict} a simpler method on {final['years'][0]}-{final['years'][-1]}, so this forecast is {kind}.")
    if not beats(by_subject, equal):
        notes.append("By subject, this method's past forecasts were not reliably better than giving every subject equal marks, "
                     "so don't read much into the order of subjects.")
    if beats(by_topic, topics_equal):
        notes.append("By topic, its past forecasts were better than giving every topic equal marks.")
    if maths and abs(maths - OFFICIAL_MATHS) >= 1:
        notes.append(f"Mathematics comes to {maths:.1f} marks here; the official pattern says {OFFICIAL_MATHS}.")
    return {
        "exam": exam, "year": year, "status": "passed" if practice["passed"] else "did not pass", "method": method,
        "years_used": [min(papers), max(papers)],
        "subjects": [{"id": s, "name": listing["subjects"][s], "marks": round(scale * marks[i], 2), "low": round(scale * low[i], 2),
                      "high": round(scale * high[i], 2), "past_error": round(scale * misses[i], 2)} for i, s in enumerate(subjects)],
        "topics": [{"id": t["id"], "name": t["name"], "marks": round(scale * topics[i], 2), "status": t["status"]}
                   for i, t in enumerate(listing["topics"])],
        "record": {"years": len(results), "misplaced": float(np.mean([r.loss for r in results])),
                   "copy_last_year": float(np.mean([r.losses["last_year"] for r in walk_forward(papers, BASE)])),
                   "equal_marks": float(np.mean(equal)),
                   "best_realistic": best_realistic(papers), "topics_misplaced": float(np.mean(by_topic)),
                   "topics_equal": float(np.mean(topics_equal)),
                   "locked": {k: final[k] for k in ("years", "blend_loss", "simple", "simple_loss", "last_year_loss")} if final else None},
        "notes": notes,
    }


def render(f: dict) -> str:
    r = f["record"]
    title = {"passed": "passed stage 1" if f["method"] == "blend" else "simple average"}.get(f["status"], f"{f['status']} stage 1")
    lines = [f"GATE {f['exam']} {f['year']} forecast ({title})", "",
             f"{'Subject':<38}{'Marks':>6}  {'80% range':>12}  {'Usual miss':>10}"]
    for s in sorted(f["subjects"], key=lambda s: -s["marks"]):
        lines.append(f"{s['name']:<38}{s['marks']:>6.1f}  {s['low']:>4.1f} to {s['high']:>4.1f}  {s['past_error']:>10.1f}")
    lines += [f"{'General Aptitude (fixed)':<38}{15:>6.1f}", "", "Likeliest topics"]
    lines += [f"  {t['name']:<44}{t['marks']:>5.1f}" for t in sorted(f["topics"], key=lambda t: -t["marks"])[:15]]
    best = f"{r['best_realistic']:.1f}" if r["best_realistic"] is not None else "unknown"
    lines += ["", f"Track record: {r['years']} years, {r['misplaced']:.1f} of 100 marks on the wrong subject on average (Aptitude left out)",
              f"  copying last year: {r['copy_last_year']:.1f}    equal marks for every subject: {r['equal_marks']:.1f}    best realistic: {best}",
              f"  by topic: {r['topics_misplaced']:.1f}    equal marks for every topic: {r['topics_equal']:.1f}"]
    if new := [t["name"] for t in f["topics"] if t["status"] == "new"]:
        lines.append(f"Topics with no history: {', '.join(new)}")
    return "\n".join(lines + [f"Note: {n}" for n in f["notes"]])


def check_forecast(f: dict, listing: dict) -> list[str]:
    """Problems that would stop a sealed forecast from being scored."""
    try:
        subjects = {x["id"]: float(x["marks"]) for x in f["subjects"]}
        topics = {x["id"]: float(x["marks"]) for x in f["topics"]}
    except (KeyError, TypeError, ValueError) as e:
        return [f"missing or unreadable marks ({e!r})"]
    problems = []
    if set(subjects) != set(listing["subjects"]) or set(topics) != {t["id"] for t in listing["topics"]}:
        problems.append("its subjects or topics differ from the topic list")
    if not all(m >= 0 for m in [*subjects.values(), *topics.values()]):
        problems.append("some marks are negative or missing")
    if not abs(sum(subjects.values()) - CORE_MARKS) < 0.1:
        problems.append(f"subject marks add up to {sum(subjects.values()):.2f}, not {CORE_MARKS}")
    for s, marks in subjects.items():
        if not abs(sum(m for t, m in topics.items() if t.split(".")[0] == s) - marks) < 0.1:
            problems.append(f"{s}: topics don't add up to its marks")
    return problems


def seal(forecast: dict, path: Path) -> str:
    """Write once. The fingerprint file blocks a second seal even if the forecast itself is deleted."""
    text = json.dumps(forecast, indent=1)
    fingerprint = hashlib.sha256(text.encode()).hexdigest()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(".json.sha256").open("x") as f:
        f.write(fingerprint + "\n")
    with path.open("x") as f:
        f.write(text)
    return fingerprint


def verify_seal(path: Path) -> dict:
    text = path.read_text()
    if hashlib.sha256(text.encode()).hexdigest() != path.with_suffix(".json.sha256").read_text().strip():
        sys.exit(f"{path.name} was changed after it was sealed.")
    return json.loads(text)


def seal_checked(forecast: dict, path: Path) -> int:
    git = ["git", "-C", str(ROOT)]
    problems = check_forecast(forecast, load_topics(forecast.get("exam", "CS")))
    if not (ROOT / "log/final_check.json").exists():
        problems.append("run evaluate.py final-check first")
    if subprocess.run([*git, "status", "--porcelain", "data", "log", "gate", "predict.py"], capture_output=True, text=True).stdout:
        problems.append("commit the labels, logs and code first")
    if problems:
        print("Not sealed:", "; ".join(problems))
        return 1
    commit = subprocess.run([*git, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    print("Sealed, fingerprint", seal({**forecast, "sealed": str(date.today()), "commit": commit}, path))
    return 0


def main(args: list[str]) -> int:
    draft = args[3] if len(args) == 4 and args[2] == "--seal-claude" else None
    if not (len(args) == 2 or args[2:] == ["--seal"] or draft):
        print(__doc__)
        return 1
    exam, year = args[:2]
    if (exam, year) not in SUPPORTED:
        print(f"I can't forecast this yet: {exam} {year} has no checked past papers.")
        return 1
    path = ROOT / f"forecasts/{exam}-{year}{'-claude' if draft else ''}.json"
    if path.with_suffix(".json.sha256").exists() and len(args) > 2:
        print(f"Not sealed: {path.name} is already sealed and can't be replaced.")
        return 1
    if draft:
        return seal_checked({**json.loads(Path(draft).read_text()), "exam": exam, "year": int(year), "status": "unproven"}, path)
    if path.exists():
        print(render(sealed := verify_seal(path)))
        print(f"Sealed {sealed['sealed']}, fingerprint {path.with_suffix('.json.sha256').read_text().strip()}")
        return 0
    try:
        forecast = build_forecast(exam, int(year))
    except ValueError as e:
        print(f"I can't forecast this yet: {e}")
        return 1
    print(render(forecast))
    return seal_checked(forecast, path) if len(args) > 2 else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
