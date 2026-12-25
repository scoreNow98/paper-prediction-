"""Load topics and labels, and refuse any paper that fails its checks."""
import csv
import json
import random
from dataclasses import dataclass
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parent.parent / "data"
LAST_PRACTICE_YEAR, LAST_LOCKED_YEAR = 2022, 2026
MIN_SUBJECT_AGREEMENT, MIN_TOPIC_AGREEMENT, MIN_AUDITED = 0.95, 0.85, 10


@dataclass(frozen=True)
class Question:
    q: str
    page: int
    marks: float
    topic: str

    @property
    def subject(self) -> str:
        return self.topic.split(".")[0]


def load_topics(exam: str, root: Path = DATA) -> dict:
    return json.loads((root / exam / "topics.json").read_text())


def owners(subjects: list[str], topic_ids: list[str]) -> list[int]:
    """For each topic, the position of its subject."""
    return [subjects.index(t.split(".")[0]) for t in topic_ids]


def read_rows(path: Path) -> list[dict]:
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def read_labels(path: Path) -> list[Question]:
    return [Question(r["q"], int(r["page"]), float(r["marks"]), r["topic"]) for r in read_rows(path)]


def agreement(a: list[Question], b: list[Question]) -> tuple[float, float]:
    """Share of questions with the same subject, and with the same topic. Aptitude is left out: it always agrees."""
    left, right = ({r.q: r for r in rows} for rows in (a, b))
    if left.keys() != right.keys():
        raise ValueError(f"passes cover different questions: {sorted(left.keys() ^ right.keys())}")
    core = [q for q in left if not left[q].topic == right[q].topic == "ga"]
    return (sum(left[q].subject == right[q].subject for q in core) / len(core),
            sum(left[q].topic == right[q].topic for q in core) / len(core))


def merge(p1: list[Question], p2: list[Question], p3: list[Question] | None = None) -> tuple[list[Question], list[str]]:
    """Majority of the passes. Questions without a majority keep pass 1's row and are returned for the user."""
    second, third = {r.q: r for r in p2}, {r.q: r for r in p3 or []}
    final, undecided = [], []
    for row in p1:
        other, tie = second[row.q], third.get(row.q)
        if row.topic != other.topic:
            if tie and tie.topic == other.topic:
                row = other
            elif not tie or tie.topic != row.topic:
                undecided.append(row.q)
        final.append(row)
    return final, undecided


def merge_folder(folder: Path) -> list[str]:
    """Write final.csv once every question is settled; until then return the questions still split."""
    third = folder / "pass3.csv"
    final, undecided = merge(read_labels(folder / "pass1.csv"), read_labels(folder / "pass2.csv"),
                             read_labels(third) if third.exists() else None)
    if not undecided:
        with (folder / "final.csv").open("w", newline="") as f:
            csv.writer(f).writerows([("q", "page", "marks", "topic"), *((r.q, r.page, f"{r.marks:g}", r.topic) for r in final)])
    return undecided


def audit_sample(pid: str, rows: list[Question]) -> list[str]:
    """The same 10 random core questions every time, so a bad draw can't be swapped for a better one."""
    return random.Random(pid).sample([r.q for r in rows if r.topic != "ga"], MIN_AUDITED)


def check_paper(meta: dict, rows: list[Question], topics: dict, key_marks: dict[str, float] | None) -> list[str]:
    problems, known, seen = [], {t["id"] for t in topics["topics"]} | {"ga"}, set()
    first, last = meta["pages"]
    for r in rows:
        if r.q in seen:
            problems.append(f"Q{r.q} appears twice")
        if r.topic not in known:
            problems.append(f"Q{r.q} has unknown topic {r.topic}")
        if not first <= r.page <= last:
            problems.append(f"Q{r.q} has page {r.page}, outside {first}-{last}")
        seen.add(r.q)
    if len(rows) != meta["questions"]:
        problems.append(f"{len(rows)} questions, paper states {meta['questions']}")
    total, aptitude = sum(r.marks for r in rows), sum(r.marks for r in rows if r.topic == "ga")
    if total != meta["total_marks"]:
        problems.append(f"marks add up to {total:g}, paper states {meta['total_marks']:g}")
    if aptitude != meta["ga_marks"]:
        problems.append(f"aptitude marks add up to {aptitude:g}, paper states {meta['ga_marks']:g}")
    if key_marks is not None:
        if seen != key_marks.keys():
            problems.append(f"question numbers differ from the official key: {', '.join(sorted(seen ^ key_marks.keys()))}")
        problems += [f"Q{r.q} marked {r.marks:g}, official key says {key_marks[r.q]:g}"
                     for r in rows if r.q in key_marks and r.marks != key_marks[r.q]]
    return problems


def check_folder(folder: Path, meta: dict, topics: dict) -> list[str]:
    """Every problem that stops this paper from being scored."""
    missing = [n for n in ("pass1.csv", "pass2.csv", "final.csv", "key.csv", "audit.csv") if not (folder / n).exists()]
    if missing:
        return [f"missing {', '.join(missing)}"]
    key = {r["q"]: float(r["marks"]) for r in read_rows(folder / "key.csv")}
    problems = check_paper(meta, read_labels(folder / "final.csv"), topics, key)
    try:
        subject, topic = agreement(read_labels(folder / "pass1.csv"), read_labels(folder / "pass2.csv"))
    except ValueError as e:
        return problems + [str(e)]
    if subject < MIN_SUBJECT_AGREEMENT:
        problems.append(f"passes agree on subject for {subject:.1%}, need {MIN_SUBJECT_AGREEMENT:.0%}")
    if topic < MIN_TOPIC_AGREEMENT:
        problems.append(f"passes agree on topic for {topic:.1%}, need {MIN_TOPIC_AGREEMENT:.0%}")
    audited = read_rows(folder / "audit.csv")
    if sum(r["ok"] == "yes" for r in audited) < MIN_AUDITED or any(r["ok"] != "yes" for r in audited):
        problems.append(f"needs {MIN_AUDITED} audited questions with no errors")
    return problems


@dataclass(frozen=True)
class History:
    """All a predictor may see: one row per earlier year, the mean of that year's papers."""
    years: tuple[int, ...]
    shares: np.ndarray
    names: tuple[str, ...] = ()  # what each column is
    sets: tuple[int, ...] = ()  # how many papers each year had


def load_years(exam: str, level: str, first: int, last: int, root: Path = DATA) -> tuple[list[str], dict[int, list[np.ndarray]]]:
    """Marks out of 100 per subject or topic, without aptitude, for every paper from first to last."""
    topics, metas = load_topics(exam, root), json.loads((root / exam / "papers.json").read_text())
    names = list(topics["subjects"]) if level == "subject" else [t["id"] for t in topics["topics"]]
    papers = {}
    for pid, meta in metas.items():
        year = int(pid.split("-")[0])
        if not first <= year <= last:
            continue
        folder = root / exam / "labels" / pid
        if problems := check_folder(folder, meta, topics):
            raise ValueError(f"{pid}: {'; '.join(problems)}")
        marks = np.zeros(len(names))
        for r in read_labels(folder / "final.csv"):
            if r.topic != "ga":
                marks[names.index(r.subject if level == "subject" else r.topic)] += r.marks
        papers.setdefault(year, []).append(100 * marks / marks.sum())
    return names, papers


def load_papers(exam: str, level: str, unlocked: bool = False, root: Path = DATA) -> tuple[list[str], dict[int, list[np.ndarray]]]:
    return load_years(exam, level, 0, LAST_LOCKED_YEAR if unlocked else LAST_PRACTICE_YEAR, root)
