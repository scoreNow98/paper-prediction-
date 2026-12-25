"""Check labels and score forecasts. Usage: evaluate.py check CS"""
import json
import sys

from gate.data import DATA, check_folder, load_topics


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


COMMANDS = {"check": check}

if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in COMMANDS or not (DATA / sys.argv[2]).is_dir():
        sys.exit(f"Usage: evaluate.py {{{'|'.join(COMMANDS)}}} CS")
    sys.exit(COMMANDS[sys.argv[1]](*sys.argv[2:]))
