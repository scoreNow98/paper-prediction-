"""Likely question types for a GATE paper (stage 2).

likely.py ME 2024                          chance of each question type, from earlier papers only
likely.py ME 2027 --seal                   write the forecast once, with a fingerprint
likely.py check ME                         every problem in the type labels
likely.py merge ME                         settle labels and list the questions still split
likely.py backtest ME                      score every practice year
likely.py try-idea ME NAME YEAR "CAUSE"    test and log one new method
likely.py final-check ME                   score 2023-2026, once
likely.py score ME 2027                    score the sealed list against the real paper
"""
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import numpy as np

from gate import types
from gate.data import DATA, LAST_PRACTICE_YEAR
from gate.rules import ROOT
from predict import seal, verify_seal

SHOWN = 30


def build(exam: str, year: int, root: Path = ROOT) -> dict:
    data, path = root / "data", root / "log" / exam / "type_final_check.json"
    if not (data / exam / "types.json").exists():
        raise ValueError(f"{exam} has no question types yet")
    final = json.loads(path.read_text()) if path.exists() else None
    have = sorted({int(p.split("-")[0]) for p in types._papers(exam, data)})
    if not have[0] < year <= have[-1] + 1:
        raise ValueError(f"pick a year from {have[0] + 1} to {have[-1] + 1}")
    replay = year <= have[-1]
    if replay and year > LAST_PRACTICE_YEAR and not final:
        raise ValueError(f"{exam} papers from {LAST_PRACTICE_YEAR + 1} on stay locked until the final check")
    ids, past = types.load_seen(exam, year - 1 if final else min(year - 1, LAST_PRACTICE_YEAR), data)
    before = final["practice"] if final else types.practice(exam, root)
    # a past year is forecast as the method stood before the locked years were opened
    name = final["method"] if final and not replay else before["method"] if before["passed"] else "how_often"
    passed = (final if final and not replay else before)["passed"]
    p = types._chances(types.method(name), past, ids)
    gone, new = types.removed_topics(exam, data)
    if not replay:
        p = np.where([types.topic_of(t) in gone for t in ids], 0, p)
    papers = np.vstack(list(past.values()))
    kinds = types.load_types(exam, data)
    notes = ["Each chance is for one paper containing at least one such question. It does not predict wording or numbers.",
             "Use this to decide what to revise first, not to skip a topic."]
    if name != "how_often":
        notes.append("A type seen often before still gets a modest chance: in past years, much of a high count turned out to be luck.")
    if replay:
        notes.append(f"No {year} question was used to make these chances, but the list of types was written from the 2007-{LAST_PRACTICE_YEAR} papers" +
                     (f" and {year} helped to choose the method, so this is not a fair test." if year <= LAST_PRACTICE_YEAR else "."))
    if name == "how_often":
        notes.append("These chances are simply how often each type appeared before.")
    if not replay or year > LAST_PRACTICE_YEAR:
        notes.append(fair_test(final))
    if final and not replay and name == "how_often" and (record := final.get("locked_record")):
        notes.append(plain_record(record["how_often"]))
    if not replay and new:
        notes.append(f"New topics have no past questions, so they are missing here: {', '.join(new)}.")
    return {"exam": exam, "year": year, "status": "replay" if replay else "not tested yet" if not final else "passed" if passed else "did not pass", "method": name,
            "years_used": [min(past), max(past)], "papers_used": len(papers),
            "types": [{"id": t["id"], "name": t["name"], "chance": round(float(c), 4), "seen": int(n)}
                      for t, c, n in zip(kinds, p, papers.sum(axis=0))],
            "notes": notes}


def fair_test(final: dict | None) -> str:
    """The one-time result in words. Always the tested method's own score, also when it failed."""
    if not final:
        return "The fair test on the 2023-2026 papers hasn't been run, so nobody knows yet whether this works."
    simple = {"how_often": "how often each type appeared before", "topic_only": "knowing only the topic", "same_for_all": "the same chance for every type"}
    mine, locked = final["locked"]["mine"], final["locked"]
    lost = [words for name, words in simple.items() if mine >= locked[name]]
    return (f"Fair test on 2023-2026: the method {'passed' if final['passed'] else 'did not pass'}. Its error was {mine:.1f} (lower is better), against " +
            ", ".join(f"{locked[name]:.1f} for {words}" for name, words in simple.items()) +
            (f". It did not beat {' or '.join(lost)}." if lost else ". It beat all three."))


def plain_record(record: dict) -> str:
    """How the plain counts did in the fair test, so their high chances aren't taken at face value."""
    high = [s for s in record["stated"] if s["said"] >= 0.4]
    text = (f"In that test, {record['appeared']:.1f} of the plain count's {record['shown']} likeliest types appeared per paper; "
            f"{record['shown']} picked at random would give {record['by_chance']:.1f}.")
    if cases := sum(s["cases"] for s in high):
        text += f" Its chances of 40% or more came true {sum(s['happened'] * s['cases'] for s in high) / cases:.0%} of the time, so read high numbers with care."
    return text


def score(f: dict, root: Path = ROOT) -> dict:
    """A list's error on the real paper next to the simple guesses made the same day."""
    ids, past = types.load_seen(f["exam"], f["years_used"][1], root / "data")
    papers = types.load_seen(f["exam"], f["year"], root / "data", first=f["year"])[1][f["year"]]
    chance = {t["id"]: t["chance"] for t in f["types"]}
    return {"this list": types.brier(np.array([chance[t] for t in ids]), papers),
            **{m.__name__: types.brier(m(past, ids), papers) for m in (types.how_often, types.topic_only, types.same_for_all)}}


def ranked(f: dict) -> list[dict]:
    return sorted(f["types"], key=lambda t: -t["chance"])


def compare(f: dict, root: Path = ROOT) -> dict:
    """What really appeared: the share of that year's papers with each type."""
    ids, seen = types.load_seen(f["exam"], f["year"], root / "data", first=f["year"])
    papers, top = seen[f["year"]], [ids.index(t["id"]) for t in ranked(f)[:SHOWN]]
    return {"appeared": dict(zip(ids, papers.mean(axis=0).tolist())), "sets": len(papers), "shown": len(top),
            "hits": float(papers[:, top].sum(axis=1).mean()), "expected": float(sum(t["chance"] for t in ranked(f)[:SHOWN])),
            "by_chance": float(papers.mean() * len(top))}


def render(f: dict) -> str:
    made = f"replay, made only from {f['years_used'][0]}-{f['years_used'][1]} papers" if f["status"] == "replay" else f["status"]
    wide = max(len(t["name"]) for t in ranked(f)[:SHOWN]) + 2
    lines = [f"GATE {f['exam']} {f['year']} likely question types ({made})", "", f"{'Question type':<{wide}}Chance  Seen in"]
    lines += [f"{t['name']:<{wide}}{t['chance']:>5.0%}  {t['seen']} of {f['papers_used']} papers" for t in ranked(f)[:SHOWN]]
    return "\n".join(lines + ["", *(f"Note: {n}" for n in f["notes"])])


def backtest(exam: str) -> int:
    ids, seen = types.load_seen(exam)
    names = ["how_often", *types.IDEAS] if "all" in sys.argv else dict.fromkeys(["how_often", types.current(exam)])
    runs = {"same_for_all": types.walk(seen, ids, types.same_for_all), "topic_only": types.walk(seen, ids, types.topic_only), **{n: types.walk(seen, ids, types.method(n)) for n in names}}
    print("Squared gap between chance and outcome, x1000 (lower is better)\n\nyear  " + "  ".join(f"{n:>12}" for n in runs))
    for rows in zip(*runs.values()):
        print(f"{rows[0][0]}  " + "  ".join(f"{r[2]:12.1f}" for r in rows))
    for label, since in (("mean", 0), ("2018-2022", 2018)):
        print(f"{label:<10}" + "  ".join(f"{np.mean([r[2] for r in run if r[0] >= since]):.1f}" for run in runs.values()))
    print(json.dumps(types.practice(exam), indent=1))
    return 0


def uncommitted() -> list[str]:
    git = ["git", "-C", str(ROOT), "status", "--porcelain", "data", "log", "gate", "predict.py", "likely.py", "questions.py"]
    return ["commit the labels, logs and code first"] if subprocess.run(git, capture_output=True, text=True).stdout else []


def seal_likely(f: dict, path: Path) -> int:
    problems = uncommitted()
    if f["status"] == "replay":
        problems.append("this paper is already out")
    if not (ROOT / "log" / f["exam"] / "type_final_check.json").exists():
        problems.append("run likely.py final-check first")
    if problems:
        print("Not sealed:", "; ".join(problems))
        return 1
    commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    print("Sealed, fingerprint", seal({**f, "sealed": str(date.today()), "commit": commit}, path))
    return 0


def main(args: list[str]) -> int:
    if len(args) > 1 and args[0].islower() and not (DATA / args[1] / "types.json").exists():
        print(f"{args[1]} has no question types yet")
        return 1
    match args:
        case ["check", exam]:
            problems = types.check_types(exam)
            print("\n".join([*problems, f"{len(problems)} problems"]))
            return bool(problems)
        case ["merge", exam]:
            for pid in types._papers(exam, DATA):
                folder = DATA / exam / "types" / pid
                if not ((folder / "pass1.csv").exists() and (folder / "pass2.csv").exists()):
                    print(f"{pid}: waiting for both passes")
                    continue
                split = types.merge_types(folder)
                print(f"{pid}: agree on {types.agreement(folder):.1%}; " + (f"split on {', '.join(split)}" if split else "settled") +
                      (f"; referee overrode both on {', '.join(over)}" if (over := types.overruled(folder)) else ""))
            return 0
        case ["backtest", exam, *_]:
            return backtest(exam)
        case ["try-idea", exam, name, year, cause]:
            print("kept" if types.try_type_idea(exam, name, int(year), cause) else "not kept")
            return 0
        case ["score", exam, year]:
            f = verify_seal(ROOT / f"forecasts/{exam}-{year}-likely.json")
            if not any(p.startswith(f"{year}-") for p in types._papers(exam, DATA)):
                print(f"There are no labelled {year} papers yet.")
                return 1
            out = compare(f)
            print(f"{out['hits']:.1f} of the {out['shown']} likeliest types appeared per paper (expected {out['expected']:.1f}, by chance {out['by_chance']:.1f})")
            print("Error, lower is better:", ", ".join(f"{k} {v:.1f}" for k, v in score(f).items()))
            return 0
        case ["final-check", exam]:
            if problems := uncommitted():
                print("Not run:", problems[0])
                return 1
            print(json.dumps(types.run_type_check(exam), indent=1))
            return 0
        case [exam, year, *rest] if year.isdecimal() and rest in ([], ["--seal"]) and (DATA / exam / "papers.json").exists() and exam.isalnum():
            path = ROOT / f"forecasts/{exam}-{int(year)}-likely.json"
            if path.with_suffix(".json.sha256").exists():
                print(render(f := verify_seal(path)))
                print(f"Sealed {f['sealed']}, fingerprint {path.with_suffix('.json.sha256').read_text().strip()}")
                return bool(rest)
            try:
                f = build(exam, int(year))
            except ValueError as e:
                print(f"I can't forecast this yet: {e}")
                return 1
            print(render(f))
            return seal_likely(f, path) if rest else 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
