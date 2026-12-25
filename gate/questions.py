"""Stage 3: strong bets and predicted questions. Rules: docs/superpowers/specs/2026-12-26-stage-3-predicted-questions-design.md"""
import json
from collections import Counter, defaultdict
from datetime import date
from math import comb
from pathlib import Path

import numpy as np

from gate.data import DATA, LAST_PRACTICE_YEAR, load_topics, read_rows
from gate.types import _papers as _papers_of
from gate.rules import ROOT
from gate.types import how_often, learned, load_seen, load_types, removed_topics, topic_of

BETS, STRONGEST, NAMED, SHOWN, FIRST_JUDGED = 15, 5, 4, 50, 2014


def better(new: list[float], old: list[float]) -> bool:
    """Higher is better here. Ties count as half a year won."""
    won = sum((n > o + 1e-9) + 0.5 * (abs(n - o) <= 1e-9) for n, o in zip(new, old))
    return bool(np.mean(new) > np.mean(old) + 1e-9 and won >= 6 * len(old) / 9)


def _subjects(ids: list[str]) -> dict[str, list[int]]:
    out = defaultdict(list)
    for i, t in enumerate(ids):
        out[t.split(".")[0]].append(i)
    return out


def _papers(past: dict) -> np.ndarray:
    return np.vstack(list(past.values()))


def _union(papers: np.ndarray, group) -> float:
    return float((papers[:, list(group)].any(axis=1).sum() + 0.5) / (len(papers) + 1))


def _best(groups: list, ids: list[str]) -> list:
    return [(tuple(ids[i] for i in g), c) for g, c in sorted(groups, key=lambda x: -x[1])[:BETS]]


def by_count(past: dict, ids: list[str]) -> list:
    """Fours in order of past frequency within each subject; chance = how often the four together came true before."""
    papers, p, groups = _papers(past), how_often(past, ids), []
    for members in _subjects(ids).values():
        ranked = sorted(members, key=lambda i: -p[i])
        groups += [(g, _union(papers, g)) for k in range(0, len(ranked), NAMED) if (g := ranked[k:k + NAMED])]
    return _best(groups, ids)


def covering(past: dict, ids: list[str]) -> list:
    """In each subject repeatedly take the four types that together appeared in the most earlier papers."""
    papers, groups = _papers(past), []
    for members in _subjects(ids).values():
        left = list(members)
        while left:
            group: list[int] = []
            while left and len(group) < NAMED:
                pick = max(left, key=lambda i: (_union(papers, group + [i]), papers[:, i].sum()))
                group.append(pick)
                left.remove(pick)
            groups.append((group, _union(papers, group)))
    return _best(groups, ids)


def spread(p: np.ndarray, members: list[int], bets: int) -> list[list[int]]:
    """Share the likeliest types out: each goes to the bet that is still most likely to fail."""
    groups: list[list[int]] = [[] for _ in range(bets)]
    miss = np.ones(bets)
    for i in sorted(members, key=lambda i: -p[i])[:bets * NAMED]:
        g = max((g for g in range(bets) if len(groups[g]) < NAMED), key=lambda g: miss[g])
        groups[g].append(i)
        miss[g] *= 1 - p[i]
    return groups


def _spread_bets(p: np.ndarray, ids: list[str]) -> list:
    """The split of 15 bets over subjects with the highest expected number true, types taken as independent."""
    chance = lambda g: 1 - float(np.prod(1 - p[g]))
    best = {0: (0.0, [])}
    for members in _subjects(ids).values():
        options = [(k, spread(p, members, k)) for k in range(1, len(members) // NAMED + 1)] or [(1, [members])]
        for used, (value, groups) in sorted(best.items(), reverse=True):
            for k, extra in options:
                total = value + sum(chance(g) for g in extra)
                if used + k <= BETS and total > best.get(used + k, (-1.0, []))[0]:
                    best[used + k] = (total, groups + extra)
    return _best([(g, chance(g)) for g in best[max(best)][1]], ids)


def _cautious(past: dict, ids: list[str]) -> np.ndarray:
    """Halfway between the plain count and stage 2's more cautious method."""
    return (how_often(past, ids) + learned(past, ids)) / 2


def stated(bets: list, past: dict, ids: list[str]) -> list:
    """The same bets with chances that held up better in past years than each bet's own record."""
    p, at = _cautious(past, ids), {t: i for i, t in enumerate(ids)}
    return sorted(((types, 1 - float(np.prod([1 - p[at[t]] for t in types]))) for types, _ in bets), key=lambda b: -b[1])


def balanced(past: dict, ids: list[str]) -> list:
    """Spread the types seen most often before over the bets."""
    return _spread_bets(how_often(past, ids), ids)


def cautious(past: dict, ids: list[str]) -> list:
    """Like balanced, with more cautious chances."""
    return _spread_bets(_cautious(past, ids), ids)


BET_IDEAS = {"by_count": by_count, "covering": covering, "balanced": balanced, "cautious": cautious}


def came_true(bets: list, ids: list[str], papers: np.ndarray) -> np.ndarray:
    """One row per paper, one column per bet."""
    return np.array([[int(row[[ids.index(t) for t in types]].any()) for types, _ in bets] for row in papers])


def strong_bets(past: dict, ids: list[str]) -> list:
    """The method that won, strongest first."""
    return stated(by_count(past, ids), past, ids)


def fair_random(bets: list, past: dict, ids: list[str], papers: np.ndarray) -> np.ndarray:
    """Each bet's chance if it named as many random types, seen before, of the same subject."""
    old, subjects = _papers(past).any(axis=0), _subjects(ids)
    out = []
    for types, _ in bets:
        pool = [i for i in subjects[types[0].split(".")[0]] if old[i]]
        k = min(len(types), len(pool))
        out.append([1 - comb(len(pool) - int(row[pool].sum()), k) / comb(len(pool), k) for row in papers])
    return np.array(out).T


def load_asked(exam: str, last: int = LAST_PRACTICE_YEAR, root: Path = DATA, first: int = 0, column: str = "pattern") -> dict:
    """For each year, one (questions per pattern, core questions) pair per paper."""
    out = defaultdict(list)
    for pid in _papers_of(exam, root):
        if first <= int(pid[:4]) <= last:
            folder = root / exam / "types" / pid
            kinds = {r["q"]: r["type"] for r in read_rows(folder / "final.csv")}
            rows = {r["q"]: r[column] for r in read_rows(folder / "patterns.csv")}
            if rows.keys() != kinds.keys() or any((p != "none" or kinds[q] != "none") and _type(p) != kinds[q] for q, p in rows.items()):
                raise ValueError(f"{pid}: the patterns don't fit the settled question types")
            out[int(pid[:4])].append((Counter(rows.values()), len(rows)))
    return {y: out[y] for y in sorted(out)}


def _known(pattern: str) -> bool:
    return pattern != "none" and not pattern.endswith(".new")


def count(past: dict) -> dict[str, float]:
    """How many earlier papers had each pattern."""
    return dict(Counter(p for papers in past.values() for asked, _ in papers for p in asked if _known(p)))


def _type(pattern: str) -> str:
    return pattern.rsplit(".", 1)[0]


def _subject(pattern: str) -> str:
    return pattern.split(".")[0]


def type_share(past: dict) -> dict[str, float]:
    """Questions per paper on the type, times the pattern's share of them; patterns seen once are marked down."""
    seen, papers = count(past), sum(len(v) for v in past.values())
    per_type = Counter()
    for sets in past.values():
        for asked, _ in sets:
            for p, n in asked.items():
                per_type[_type(p)] += n
    once, twice = (sum(n == k for n in seen.values()) for k in (1, 2))
    discount = once / (once + 2 * twice + 1)
    return {p: per_type[_type(p)] / papers * (n - discount) / (per_type[_type(p)] + 1) for p, n in seen.items()}


def repeaters(past: dict) -> dict[str, float]:
    """Count, less the once-seen discount, times how often the subject's questions repeated an earlier pattern."""
    seen, old, asked_n, again = count(past), set(), Counter(), Counter()
    for papers in past.values():
        for asked, _ in papers:
            for p, n in asked.items():
                if p != "none" and old:
                    asked_n[_subject(p)] += n
                    again[_subject(p)] += n * (p in old)
        old |= {p for asked, _ in papers for p in asked if _known(p)}
    overall = sum(again.values()) / max(sum(asked_n.values()), 1)
    once, twice = (sum(n == k for n in seen.values()) for k in (1, 2))
    discount = once / (once + 2 * twice + 1)
    rate = {s: (again[s] + 20 * overall) / (asked_n[s] + 20) for s in {_subject(p) for p in seen}}
    return {p: (n - discount) * rate[_subject(p)] for p, n in seen.items()}


def both(past: dict) -> dict[str, float]:
    """The geometric mean of the two."""
    a, b = type_share(past), repeaters(past)
    return {p: float(np.sqrt(max(a[p], 0) * max(b[p], 0))) for p in a}


QUESTION_IDEAS = {"count": count, "type_share": type_share, "repeaters": repeaters, "both": both}


def listed(past: dict, gone: set[str], shown: int = SHOWN) -> list[tuple[str, int]]:
    """The patterns seen in most papers. Ties at the cut go to the subject with the fewest on the list; the test shared them out."""
    seen = {p: n for p, n in count(past).items() if topic_of(_type(p)) not in gone}
    out, per_subject = [], Counter()
    for n in sorted(set(seen.values()), reverse=True):
        left = sorted(p for p in seen if seen[p] == n)
        while left and len(out) < shown:
            pick = min(left, key=lambda p: (per_subject[_subject(p)], p))
            left.remove(pick)
            out.append((pick, n))
            per_subject[_subject(pick)] += 1
    return out


def hits(scores: dict[str, float], papers: list, shown: int = SHOWN) -> tuple[float, float]:
    """Predicted patterns that appear, and share of the paper's questions they cover. Ties at the cut are shared out."""
    ranked = sorted(scores.values(), reverse=True)
    cut = ranked[shown - 1] if len(ranked) >= shown else -np.inf
    above, level = sum(s > cut for s in ranked), sum(s == cut for s in ranked)
    weight = {p: 1.0 if s > cut else (shown - above) / level if s == cut else 0.0 for p, s in scores.items()}
    got = [sum(weight.get(p, 0) for p in asked) for asked, _ in papers]
    cover = [sum(weight.get(p, 0) * n for p, n in asked.items()) / total for asked, total in papers]
    return float(np.mean(got)), float(np.mean(cover))


def report(exam: str, first: int, last: int, root: Path = DATA) -> dict:
    """Both predictions scored year by year, each year from earlier papers only. Years weigh the same."""
    ids, seen = load_seen(exam, last, root)
    asked = load_asked(exam, last, root)
    years = {}
    for y in (y for y in seen if y >= first):
        past, old = {k: v for k, v in seen.items() if k < y}, count({k: v for k, v in asked.items() if k < y})
        bets = strong_bets(past, ids)
        true, fair = came_true(bets, ids, seen[y]).mean(axis=0), fair_random(bets, past, ids, seen[y]).mean(axis=0)
        (hit, cover), (chance, _) = hits(old, asked[y]), hits(dict.fromkeys(old, 1.0), asked[y])
        years[y] = {"bets": true.mean(), "bets_random": fair.mean(), "top": true[:STRONGEST].mean(), "top_random": fair[:STRONGEST].mean(),
                    "said": np.mean([c for _, c in bets]), "hits": hit, "hits_random": chance, "cover": cover,
                    "ceiling": hits(old, asked[y], 10**9)[1]}
    mean = {k: round(float(np.mean([v[k] for v in years.values()])), 4) for k in next(iter(years.values()))}
    return {"papers": sum(len(seen[y]) for y in years), "mean": mean,
            "years": {str(y): {k: round(float(x), 4) for k, x in v.items()} for y, v in years.items()}}


def run_final_check(exam: str, root: Path = ROOT) -> dict:
    path = root / "log" / exam / "stage3_final_check.json"
    if path.exists():
        raise ValueError(f"the stage 3 test for {exam} was already run")
    out = report(exam, LAST_PRACTICE_YEAR + 1, 9999, root / "data")
    m = out["mean"]
    out |= {"exam": exam, "date": str(date.today()), "bets": {"passed": m["bets"] >= 0.8}, "questions": {"beat_random": m["hits"] > m["hits_random"]}}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1) + "\n")
    return out


def build(exam: str, year: int, root: Path = ROOT) -> dict:
    data, path = root / "data", root / "log" / exam / "stage3_final_check.json"
    if not path.exists():
        raise ValueError(f"the one-time test of predicted questions for {exam} hasn't been run")
    test = json.loads(path.read_text())
    have = sorted({int(p[:4]) for p in _papers_of(exam, data)})
    if not have[0] < year <= have[-1] + 1:
        raise ValueError(f"pick a year from {have[0] + 1} to {have[-1] + 1}")
    replay = year <= have[-1]
    ids, past = load_seen(exam, year - 1, data)
    gone = set() if replay else removed_topics(exam, data)[0]
    keep = [i for i, t in enumerate(ids) if topic_of(t) not in gone]
    ids, past = [ids[i] for i in keep], {y: v[:, keep] for y, v in past.items()}
    kinds = {t["id"]: t["name"] for t in load_types(exam, data)}
    names = {p["id"]: p["name"] for p in json.loads((data / exam / "patterns.json").read_text())["patterns"]}
    subjects = load_topics(exam, data)["subjects"]
    own = data / exam / f"examples-{year}.json"
    examples = json.loads(own.read_text()) if own.exists() else {}
    m, papers = test["mean"], sum(len(v) for v in past.values())
    notes = [f"Strong bets: in the one-time test on the {min(test['years'])}-{max(test['years'])} papers {m['bets']:.0%} came true. " +
             f"Random picks of the same size, from the same subjects, would give {m['bets_random']:.0%}. " +
             ("That passed the 80% goal set beforehand." if test["bets"]["passed"] else "That did not pass the 80% goal set beforehand."),
             f"Predicted questions: in the same test {m['hits']:.1f} of the {SHOWN} appeared per paper, against {m['hits_random']:.1f} for {SHOWN} random old questions. Most of this list will not appear.",
             f"About {1 - m['ceiling']:.0%} of a paper's questions were of a kind not seen in earlier papers. No list made from old papers can name those.",
             "Use this to decide what to practise first, not to skip a topic."]
    if examples:
        notes.insert(2, "The practice questions were newly written by Claude to show each kind. Their numbers and wording are not a prediction.")
    if replay:
        notes.append(f"No {year} question was used to choose these, but the kinds of question were described from the 2007-{LAST_PRACTICE_YEAR} papers, so this is not a fair test.")
    return {"exam": exam, "year": year, "status": "replay" if replay else "upcoming", "years_used": [min(past), max(past)], "papers_used": papers,
            "expected": m["hits"], "bets_came_true": m["bets"],
            "bets": [{"subject": subjects[_subject(t[0])], "types": [{"id": i, "name": kinds[i]} for i in t], "chance": round(c, 4), "strongest": n < STRONGEST}
                     for n, (t, c) in enumerate(strong_bets(past, ids))],
            "questions": [{"id": p, "name": names[p], "subject": subjects[_subject(p)], "seen": n, **({"example": examples[p]} if p in examples else {})}
                          for p, n in listed(load_asked(exam, year - 1, data), gone)],
            "notes": notes}


def compare(f: dict, root: Path = ROOT) -> dict:
    """For each bet and question, the share of that year's papers in which it really came up."""
    ids, seen = load_seen(f["exam"], f["year"], root / "data", first=f["year"])
    asked = load_asked(f["exam"], f["year"], root / "data", first=f["year"])[f["year"]]
    bets = came_true([([t["id"] for t in b["types"]], 0) for b in f["bets"]], ids, seen[f["year"]])
    return {"sets": len(asked), "bets": bets.mean(axis=0).tolist(),
            "questions": [float(np.mean([q["id"] in paper for paper, _ in asked])) for q in f["questions"]]}
