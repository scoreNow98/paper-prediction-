"""Strong bets and predicted questions for a GATE paper (stage 3).

questions.py ME 2024             strong bets and predicted questions, from earlier papers only
questions.py ME 2027 --seal      write the forecast once, with a fingerprint
questions.py score ME 2027       score the sealed list against the real paper
questions.py backtest ME       score every practice year from 2014
questions.py final-check ME    score 2023-2026, once
"""
import json
import subprocess
import sys
from datetime import date

from gate import questions
from gate.data import DATA, LAST_PRACTICE_YEAR
from gate.rules import ROOT
from likely import uncommitted
from predict import seal, verify_seal


def render(f: dict) -> str:
    lines = [f"GATE {f['exam']} {f['year']} predicted questions, made from the {f['years_used'][0]}-{f['years_used'][1]} papers", "", "STRONG BETS: at least one question on any of these"]
    lines += [f"{b['chance']:.0%}{' strongest' if b['strongest'] else ''}  {b['subject']}: {'; '.join(t['name'] for t in b['types'])}" for b in f["bets"]]
    lines += ["", "QUESTIONS TO PRACTISE FIRST"]
    for n, p in enumerate(f["questions"], 1):
        lines.append(f"{n}. {p['name']} ({p['subject']}, seen in {p['seen']} of {f['papers_used']} papers)")
        if e := p.get("example"):
            lines += [f"   {e['question']}", f"   Answer: {e['answer']}. {e['how']}"]
    return "\n".join(lines + ["", *(f"Note: {n}" for n in f["notes"])])


def seal_questions(f: dict, path) -> int:
    problems = uncommitted() + (["this paper is already out"] if f["status"] == "replay" else [])
    if problems:
        print("Not sealed:", "; ".join(problems))
        return 1
    commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    print("Sealed, fingerprint", seal({**f, "sealed": str(date.today()), "commit": commit}, path))
    return 0


def main(args: list[str]) -> int:
    match args:
        case ["backtest", exam]:
            out = questions.report(exam, questions.FIRST_JUDGED, LAST_PRACTICE_YEAR)
            for y, row in [*out["years"].items(), ("mean", out["mean"])]:
                print(y, " ".join(f"{k} {v:.2f}" for k, v in row.items()))
            return 0
        case ["final-check", exam]:
            if problems := uncommitted():
                print("Not run:", problems[0])
                return 1
            print(json.dumps(questions.run_final_check(exam), indent=1))
            return 0
        case ["score", exam, year]:
            path = ROOT / f"forecasts/{exam}-{year}-questions.json"
            if not path.exists():
                print(f"There is no sealed list of {exam} questions for {year}.")
                return 1
            f = verify_seal(path)
            try:
                out = questions.compare(f)
            except (KeyError, OSError):
                print(f"The {year} questions haven't been labelled and matched yet.")
                return 1
            print(f"{sum(out['bets']):.1f} of {len(f['bets'])} strong bets came true; {sum(out['questions']):.1f} of {len(f['questions'])} predicted questions appeared")
            return 0
        case [exam, year, *rest] if year.isdecimal() and rest in ([], ["--seal"]) and exam.isalnum() and (DATA / exam / "patterns.json").exists():
            path = ROOT / f"forecasts/{exam}-{int(year)}-questions.json"
            if path.with_suffix(".json.sha256").exists():
                print(render(verify_seal(path)))
                print("Sealed, fingerprint", path.with_suffix(".json.sha256").read_text().strip())
                return bool(rest)
            try:
                f = questions.build(exam, int(year))
            except ValueError as e:
                print(f"I can't forecast this yet: {e}")
                return 1
            print(render(f))
            return seal_questions(f, path) if rest else 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
