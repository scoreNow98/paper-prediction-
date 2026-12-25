"""Strong bets and predicted questions for a GATE paper (stage 3).

questions.py backtest ME       score every practice year from 2014
questions.py final-check ME    score 2023-2026, once
"""
import json
import sys

from gate import questions
from gate.data import LAST_PRACTICE_YEAR
from likely import uncommitted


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
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
