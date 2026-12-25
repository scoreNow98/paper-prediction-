"""Check labels and score forecasts.

evaluate.py check CS                                     are all labels complete and correct?
evaluate.py backtest CS                                  score every practice year
evaluate.py try-idea CS NAME FAILED_YEAR "CAUSE"         test and log one new predictor
evaluate.py final-check CS                               score the locked years, once
"""
import json
import sys

from gate.contest import walk_forward
from gate.data import DATA, check_folder, load_papers, load_topics
from gate.ideas import IDEAS
from gate.rules import current_predictors, run_final_check, stage1, try_idea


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


def backtest(exam: str) -> int:
    names, papers = load_papers(exam, "subject")
    predictors = current_predictors()
    results = walk_forward(papers, predictors, tuple(names))
    print("Marks misplaced out of 100 (lower is better)\n")
    print("year  blend  " + "  ".join(f"{n:>9}" for n in predictors) + "   influence")
    for r in results:
        print(f"{r.year}  {r.loss:5.1f}  " + "  ".join(f"{r.losses[n]:9.1f}" for n in predictors)
              + "   " + " ".join(f"{r.influence[n]:.2f}" for n in predictors))
    print()
    for key, value in stage1(results, papers).items():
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


COMMANDS = {"check": (check, 1), "backtest": (backtest, 1), "try-idea": (idea, 4), "final-check": (final_check, 1)}

if __name__ == "__main__":
    name, args = sys.argv[1] if len(sys.argv) > 1 else "", sys.argv[2:]
    if name not in COMMANDS or len(args) != COMMANDS[name][1] or not (DATA / args[0]).is_dir():
        sys.exit(__doc__)
    sys.exit(COMMANDS[name][0](*args))
