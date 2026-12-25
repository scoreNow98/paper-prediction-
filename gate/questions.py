"""Stage 3: strong bets and predicted questions. Rules: docs/superpowers/specs/2026-12-26-stage-3-predicted-questions-design.md"""
from collections import Counter, defaultdict
from math import comb
from pathlib import Path

import numpy as np

from gate.data import DATA, LAST_PRACTICE_YEAR, read_rows
from gate.types import _papers as _papers_of
from gate.types import how_often, learned

BETS, NAMED, SHOWN, FIRST_JUDGED = 15, 4, 50, 2014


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


def random_bets(ids: list[str], papers: np.ndarray) -> float:
    """Expected share true when each bet names four random types of one subject, subjects weighted by their size."""
    total = 0.0
    for row in papers:
        for members in _subjects(ids).values():
            n, hit = len(members), int(row[members].sum())
            size = min(NAMED, n)
            total += n * (1 - comb(n - hit, size) / comb(n, size))
    return total / len(ids) / len(papers)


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
STEPS = (10, 25, 50, 100, 200)


def chances(method, past: dict) -> dict[str, float]:
    """Each pattern's chance of being in a paper: how often patterns ranked about as high came back in earlier years."""
    def bands(scores):
        order = sorted(scores, key=lambda p: (-scores[p], p))
        return {p: sum(i >= s for s in STEPS) for i, p in enumerate(order)}
    years, back, asked = list(past), Counter(), Counter()
    for i in range(1, len(years)):
        band = bands(method({y: past[y] for y in years[:i]}))
        for paper, _ in past[years[i]]:
            for p, b in band.items():
                asked[b] += 1
                back[b] += p in paper
    return {p: (back[b] + 0.1) / (asked[b] + 1) for p, b in bands(method(past)).items()}


def hits(scores: dict[str, float], papers: list, shown: int = SHOWN) -> tuple[float, float]:
    """Predicted patterns that appear, and share of the paper's questions they cover. Ties at the cut are shared out."""
    ranked = sorted(scores.values(), reverse=True)
    cut = ranked[shown - 1] if len(ranked) >= shown else -np.inf
    above, level = sum(s > cut for s in ranked), sum(s == cut for s in ranked)
    weight = {p: 1.0 if s > cut else (shown - above) / level if s == cut else 0.0 for p, s in scores.items()}
    got = [sum(weight.get(p, 0) for p in asked) for asked, _ in papers]
    cover = [sum(weight.get(p, 0) * n for p, n in asked.items()) / total for asked, total in papers]
    return float(np.mean(got)), float(np.mean(cover))
