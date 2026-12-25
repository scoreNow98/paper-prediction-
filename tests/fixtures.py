"""A tiny made-up exam: 3 subjects, 4 topics, 6 questions worth 10 marks per paper."""
import csv
import json
from pathlib import Path

TOPICS = [("a.one", "kept"), ("a.two", "removed"), ("b.one", "kept"), ("other", "kept")]
SUBJECTS = {"a": "Subject A", "b": "Subject B", "other": "Outside the topic list"}
PATTERNS = (("a.one", "a.one", "a.two", "b.one", "b.one", "b.one"), ("a.one", "a.two", "a.two", "a.two", "b.one", "b.one"))
MARKS = (1, 1, 2, 2, 2, 2)


def write(path: Path, header, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        csv.writer(f).writerows([header, *body])


def make_exam(root: Path, years=range(2007, 2027), exam="FIXTURE", judged_by="subject") -> Path:
    papers = {}
    for n, year in enumerate(years):
        pid, topics = f"{year}-1", PATTERNS[n % 2]
        papers[pid] = {"questions": 6, "total_marks": 10, "ga_marks": 0, "pages": [1, 2]}
        folder = root / exam / "labels" / pid
        for name in ("pass1", "pass2", "final"):
            write(folder / f"{name}.csv", ("q", "page", "marks", "topic"),
                  [(q, 1, m, t) for q, (m, t) in enumerate(zip(MARKS, topics), 1)])
        write(folder / "key.csv", ("q", "marks"), list(enumerate(MARKS, 1)))
        write(folder / "audit.csv", ("q", "confirmed_by", "ok"), [(q, "test", "yes") for q in range(10)])
    (root / exam / "papers.json").write_text(json.dumps(papers))
    (root / exam / "topics.json").write_text(json.dumps({"judged_by": judged_by, "subjects": SUBJECTS, "topics": [
        {"id": i, "name": i, "definition": "", "status": s} for i, s in TOPICS]}))
    return root
