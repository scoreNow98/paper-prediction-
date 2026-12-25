"""Forecast a GATE paper.

predict.py CS 2027                        show the forecast
predict.py ME 2024                        forecast a past year from earlier papers only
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

from gate.contest import BASE, next_forecast, roll_up, walk_forward
from gate.data import LAST_LOCKED_YEAR, LAST_PRACTICE_YEAR, load_topics, load_years, owners
from gate.rules import ROOT, beats, compete, current_predictors, judged_by, practice_verdict, simple_name
from gate.score import best_realistic, equal_marks, yearly

NEW_TOPIC_SHARE = 1.0
CORE_MARKS = 85  # 100 minus 15 for General Aptitude
OFFICIAL_MATHS = 13  # GATE 2027 question paper pattern


def apply_syllabus(topic_forecast: np.ndarray, topics: list[dict]) -> np.ndarray:
    status = np.array([t["status"] for t in topics])
    out = np.where(status == "kept", topic_forecast, 0.0)
    new = status == "new"
    out *= (100 - NEW_TOPIC_SHARE * new.sum()) / out.sum()
    out[new] = NEW_TOPIC_SHARE
    return out


def split_topics(subject_forecast: np.ndarray, topic_forecast: np.ndarray, subject_of: list[int]) -> np.ndarray:
    """Keep each subject's marks and share them out as the topic forecast suggests."""
    owner, out = np.array(subject_of), np.zeros(len(topic_forecast))
    for s, marks in enumerate(subject_forecast):
        mine = owner == s
        weight = topic_forecast[mine]
        out[mine] = marks * (weight / weight.sum() if weight.sum() > 0 else 1 / max(mine.sum(), 1))
    return out


def build_forecast(exam: str, year: int, root: Path = ROOT) -> dict:
    """Forecast one year from the years before it. A year whose paper exists is a replay: neither it nor any later paper is read."""
    data, final_path = root / "data", root / "log" / exam / "final_check.json"
    final = json.loads(final_path.read_text()) if final_path.exists() else None
    have = sorted({int(pid.split("-")[0]) for pid in json.loads((data / exam / "papers.json").read_text())})
    if not have[0] < year <= have[-1] + 1:
        raise ValueError(f"pick a year from {have[0] + 1} to {have[-1] + 1}")
    replay = year <= have[-1]
    if replay and year > LAST_PRACTICE_YEAR and not final:
        raise ValueError(f"{exam} papers from {LAST_PRACTICE_YEAR + 1} on stay locked until its final check")
    last = min(year - 1, LAST_LOCKED_YEAR if final else LAST_PRACTICE_YEAR)
    subjects, papers = load_years(exam, "subject", 0, last, data)
    topic_ids, topic_papers = load_years(exam, "topic", 0, last, data)
    listing, predictors, subject_of = load_topics(exam, data), current_predictors(exam, root), owners(subjects, topic_ids)

    if replay:  # as the method stood before the locked years were opened
        practice = final["stage1"] if final else {"passed": True}
        method = "blend" if practice["passed"] else "simple"
    else:
        practice = final["stage1"] if final else practice_verdict(exam, predictors, root)
        method = final["method"] if final else "blend" if practice["passed"] else "simple"
    if method == "simple":
        method = final["simple"] if final and not replay else simple_name(compete(exam, predictors, root=root)[2])
        predictors = {method: BASE[method]}

    topic_results = walk_forward(topic_papers, predictors, tuple(topic_ids))
    topic_raw = next_forecast(topic_papers, predictors, tuple(topic_ids))
    if judged_by(exam, root) == "topic":
        *results, raw = roll_up([*topic_results, topic_raw], papers, subject_of)
        split, topic_forecasts = topic_raw.forecast, {r.year: r.forecast for r in topic_results}
    else:
        results, raw = walk_forward(papers, predictors, tuple(subjects)), next_forecast(papers, predictors, tuple(subjects))
        split = split_topics(raw.forecast, topic_raw.forecast, subject_of)
        topic_forecasts = {r.year: split_topics(r.forecast, t.forecast, subject_of) for r, t in zip(results, topic_results, strict=True)}
    topics = split if replay else apply_syllabus(split, listing["topics"])
    marks = np.bincount(subject_of, topics, len(subjects))
    scale = CORE_MARKS / 100
    shown = lambda values, i: None if values is None else round(scale * values[i], 2)
    low, high = (None if edge is None else np.clip(edge + marks - raw.forecast, 0, 100) for edge in (raw.low, raw.high))
    misses = np.mean([np.mean([np.abs(r.forecast - p) for p in papers[r.year]], axis=0) for r in results], axis=0) if results else None

    record, notes = None, []
    if results:
        by_subject, by_topic = [r.loss for r in results], yearly(topic_papers, topic_forecasts)
        equal = yearly(papers, {r.year: equal_marks(subjects) for r in results})
        topics_equal = yearly(topic_papers, {r.year: equal_marks(topic_ids) for r in results})
        copy, topics_copy = ([r.losses["last_year"] for r in walk_forward(p, BASE)] for p in (papers, topic_papers))
        record = {"years": len(results), "misplaced": float(np.mean(by_subject)), "copy_last_year": float(np.mean(copy)),
                  "equal_marks": float(np.mean(equal)), "best_realistic": best_realistic(papers),
                  "topics_misplaced": float(np.mean(by_topic)), "topics_copy": float(np.mean(topics_copy)),
                  "topics_equal": float(np.mean(topics_equal)),
                  "locked": {k: final[k] for k in ("years", "blend_loss", "simple", "simple_loss", "last_year_loss")}
                  if final and not replay else None}
    kind = {"average": "a plain average of past years", "recent": "an average of past years where recent ones count more"}.get(method)
    if not practice["passed"]:
        notes.append(f"The contest blend did not pass stage 1 on 2008-{LAST_PRACTICE_YEAR}, so this forecast is {kind}.")
    if replay:
        notes.append(f"No {year} marks were used, but the topic list was written in 2026, so it already knew which topics exist.")
        if year <= LAST_PRACTICE_YEAR:
            notes.append(f"The method's settings were chosen on 2008-{LAST_PRACTICE_YEAR}, so {year} is not a fair test of it.")
        if year < 2010:
            notes.append(f"The {year} paper had no Aptitude section; marks are shown on today's 85 + 15 scale.")
    elif not final:
        notes.append("Draft: the locked years 2023-2026 have not been used or scored yet.")
    else:
        span, level = f"{final['years'][0]}-{final['years'][-1]}", judged_by(exam, root)
        if practice["passed"] and kind:
            notes.append(f"The contest blend passed stage 1 but did not beat a simpler method on {span}, so this forecast is {kind}.")
        fair = f"On {span}, years never used for tuning, "
        fair += (f"the better of two plain averages put {final['simple_loss']:.1f} of 100 marks on the wrong {level} (slightly flattering, "
                 f"because it was picked on those years); the blend {final['blend_loss']:.1f}" if kind else
                 f"this method put {final['blend_loss']:.1f} of 100 marks on the wrong {level}; the better plain average {final['simple_loss']:.1f}")
        fair += f"; copying last year {final['last_year_loss']:.1f}"
        notes.append(fair + (f"; equal marks for all {final['equal_loss']:.1f}." if "equal_loss" in final else "."))
        notes.append(f"The 80% ranges were right {final['coverage']:.0%} of the time on {span}.")
    if results and not beats(by_subject, equal):
        notes.append("By subject, this method's past forecasts were not reliably better than giving every subject equal marks, "
                     "so don't read much into the order of subjects.")
    if results and beats(by_topic, topics_equal):
        notes.append("By topic, its past forecasts were better than giving every topic equal marks.")
    elif results:
        notes.append("By topic, this method's past forecasts were not reliably better than giving every topic equal marks.")
    maths = scale * sum(m for s, m in zip(subjects, marks) if s in ("dm", "em"))
    if not replay and maths and abs(maths - OFFICIAL_MATHS) >= 1:
        notes.append(f"Mathematics comes to {maths:.1f} marks here; the official pattern says {OFFICIAL_MATHS}.")
    return {
        "exam": exam, "year": year, "status": "replay" if replay else "passed" if practice["passed"] else "did not pass", "method": method,
        "years_used": [min(papers), max(papers)],
        "subjects": [{"id": s, "name": listing["subjects"][s], "marks": shown(marks, i), "low": shown(low, i),
                      "high": shown(high, i), "past_error": shown(misses, i)} for i, s in enumerate(subjects)],
        "topics": [{"id": t["id"], "name": t["name"], "marks": shown(topics, i), "status": t["status"]}
                   for i, t in enumerate(listing["topics"])],
        "record": record, "notes": notes,
    }


def render(f: dict) -> str:
    r = f["record"]
    title = {"passed": "passed stage 1" if f["method"] == "blend" else "simple average",
             "replay": f"replay, made only from {f['years_used'][0]}-{f['years_used'][1]} papers"}.get(f["status"], f"{f['status']} stage 1")
    wide = max(38, *(len(s["name"]) + 2 for s in f["subjects"]))
    lines = [f"GATE {f['exam']} {f['year']} forecast ({title})", "",
             f"{'Subject':<{wide}}{'Marks':>6}  {'80% range':>12}  {'Usual miss':>10}"]
    for s in sorted(f["subjects"], key=lambda s: -s["marks"]):
        span = "-" if s["low"] is None else f"{s['low']:>4.1f} to {s['high']:>4.1f}"
        miss = "-" if s["past_error"] is None else f"{s['past_error']:.1f}"
        lines.append(f"{s['name']:<{wide}}{s['marks']:>6.1f}  {span:>12}  {miss:>10}")
    lines += [f"{'General Aptitude (fixed)':<{wide}}{15:>6.1f}", "", "Likeliest topics"]
    lines += [f"  {t['name']:<44}{t['marks']:>5.1f}" for t in sorted(f["topics"], key=lambda t: -t["marks"])[:15]]
    if r:
        best = f"{r['best_realistic']:.1f}" if r["best_realistic"] is not None else "unknown"
        copy = f"    copying last year: {r['topics_copy']:.1f}" if "topics_copy" in r else ""  # CS-2027 was sealed without it
        lines += ["", f"Track record: {r['years']} years, {r['misplaced']:.1f} of 100 marks on the wrong subject on average (Aptitude left out)",
                  f"  copying last year: {r['copy_last_year']:.1f}    equal marks for every subject: {r['equal_marks']:.1f}    best realistic: {best}",
                  f"  by topic: {r['topics_misplaced']:.1f}{copy}    equal marks for every topic: {r['topics_equal']:.1f}"]
    else:
        lines += ["", "No track record yet: there is only one earlier paper to learn from."]
    if f["status"] != "replay" and (new := [t["name"] for t in f["topics"] if t["status"] == "new"]):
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
    if not (ROOT / "log" / forecast.get("exam", "CS") / "final_check.json").exists():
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
    if exam not in {p.parent.name for p in (ROOT / "data").glob("*/papers.json")} or not year.isdecimal():
        print(f"I can't forecast this yet: {exam} {year} has no checked past papers.")
        return 1
    year = str(int(year))  # one spelling, so a year can't be sealed twice
    path = ROOT / f"forecasts/{exam}-{year}{'-claude' if draft else ''}.json"
    if path.with_suffix(".json.sha256").exists() and len(args) > 2:
        print(f"Not sealed: {path.name} is already sealed and can't be replaced.")
        return 1
    if draft and int(year) <= max(int(pid.split("-")[0]) for pid in json.loads((ROOT / "data" / exam / "papers.json").read_text())):
        print("Not sealed: this paper is already out.")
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
    if len(args) > 2 and forecast["status"] == "replay":
        print("Not sealed: this paper is already out.")
        return 1
    return seal_checked(forecast, path) if len(args) > 2 else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
