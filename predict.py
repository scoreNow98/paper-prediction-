"""Forecast a GATE paper: predict.py CS 2027 [--seal]"""
import hashlib
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import numpy as np

from gate.contest import BASE, next_forecast, walk_forward
from gate.data import load_papers, load_topics
from gate.rules import ROOT, current_predictors, simple_name, stage1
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
    topic_miss = np.mean([misplaced(split_topics(r.forecast, t.forecast, subject_of), p)
                          for r, t in zip(results, topic_results, strict=True) for p in topic_papers[r.year]])
    equal, topics_equal = equal_marks(subjects), equal_marks(topic_ids)
    scale = CORE_MARKS / 100
    maths = scale * sum(m for s, m in zip(subjects, marks) if s in ("dm", "em"))
    notes = [] if final else ["Draft: the locked years 2023-2026 have not been used or scored yet."]
    if final and final["method"] == "simple":
        kind = {"average": "a plain average of past years", "recent": "an average of past years where recent ones count more"}[method]
        notes.append(f"Made by {kind}; the contest blend did not beat it on {final['years'][0]}-{final['years'][-1]}.")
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
                   "equal_marks": float(np.mean([np.mean([misplaced(equal, p) for p in papers[r.year]]) for r in results])),
                   "best_realistic": best_realistic(papers), "topics_misplaced": float(topic_miss),
                   "topics_equal": float(np.mean([misplaced(topics_equal, p) for r in results for p in topic_papers[r.year]])),
                   "locked": {k: final[k] for k in ("years", "blend_loss", "simple", "simple_loss", "last_year_loss")} if final else None},
        "notes": notes,
    }


def render(f: dict) -> str:
    r = f["record"]
    lines = [f"GATE {f['exam']} {f['year']} forecast ({f['status']} stage 1)" if f["status"] == "passed" else
             f"GATE {f['exam']} {f['year']} forecast: did not pass stage 1", "",
             f"{'Subject':<38}{'Marks':>6}  {'80% range':>12}  {'Usual miss':>10}"]
    for s in sorted(f["subjects"], key=lambda s: -s["marks"]):
        lines.append(f"{s['name']:<38}{s['marks']:>6.1f}  {s['low']:>4.1f} to {s['high']:>4.1f}  {s['past_error']:>10.1f}")
    lines += [f"{'General Aptitude (fixed)':<38}{15:>6.1f}", "", "Likeliest topics"]
    lines += [f"  {t['name']:<44}{t['marks']:>5.1f}" for t in sorted(f["topics"], key=lambda t: -t["marks"])[:15]]
    best = f"{r['best_realistic']:.1f}" if r["best_realistic"] is not None else "unknown"
    lines += ["", f"Track record: {r['years']} years, {r['misplaced']:.1f} of 100 marks on the wrong subject on average",
              f"  copying last year: {r['copy_last_year']:.1f}    equal marks for every subject: {r['equal_marks']:.1f}    best realistic: {best}",
              f"  by topic: {r['topics_misplaced']:.1f}    equal marks for every topic: {r['topics_equal']:.1f}"]
    if new := [t["name"] for t in f["topics"] if t["status"] == "new"]:
        lines.append(f"Topics with no history: {', '.join(new)}")
    return "\n".join(lines + [f"Note: {n}" for n in f["notes"]])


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


def main(args: list[str]) -> int:
    flags, args = [a for a in args if a.startswith("--")], [a for a in args if not a.startswith("--")]
    if len(args) != 2 or set(flags) - {"--seal"}:
        print(__doc__)
        return 1
    exam, year = args
    if (exam, year) not in SUPPORTED:
        print(f"I can't forecast this yet: {exam} {year} has no checked past papers.")
        return 1
    path = ROOT / f"forecasts/{exam}-{year}.json"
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
    if flags:
        if not (ROOT / "log/final_check.json").exists():
            print("Not sealed: run evaluate.py final-check first.")
            return 1
        git = ["git", "-C", str(ROOT)]
        if subprocess.run([*git, "status", "--porcelain", "data", "log", "gate", "predict.py"], capture_output=True, text=True).stdout:
            print("Not sealed: commit the labels, logs and code first.")
            return 1
        commit = subprocess.run([*git, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
        print("Sealed, fingerprint", seal({**forecast, "sealed": str(date.today()), "commit": commit}, path))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
