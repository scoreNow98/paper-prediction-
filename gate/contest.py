"""Predictors compete year by year; the ones that miss less gain influence over the blended forecast."""
from dataclasses import dataclass, replace

import numpy as np

from gate.data import History
from gate.score import make_range, misplaced, range_width, yearly

ETA, DECAY = 8.0, 0.8  # fixed before any scoring: how fast influence shifts, how fast old years fade


def last_year(h: History) -> np.ndarray:
    return h.shares[-1]


def average(h: History) -> np.ndarray:
    return h.shares.mean(axis=0)


def recent(h: History) -> np.ndarray:
    return np.average(h.shares, axis=0, weights=[DECAY ** (h.years[-1] - y) for y in h.years])


BASE = {"last_year": last_year, "average": average, "recent": recent}


@dataclass(frozen=True)
class YearResult:
    year: int
    forecast: np.ndarray
    loss: float | None
    losses: dict[str, float]
    low: np.ndarray | None
    high: np.ndarray | None
    influence: dict[str, float]


def _ranges(forecast: np.ndarray, earlier: list[YearResult], papers: dict) -> tuple:
    """80% ranges from the misses of earlier years; none until three years are scored."""
    pairs = [(r.forecast, paper) for r in earlier for paper in papers[r.year]]
    width = range_width([f for f, _ in pairs], [a for _, a in pairs]) if len(earlier) >= 3 else None
    return (None, None) if width is None else make_range(forecast, width)


def _forecast(year: int, past: dict[int, list[np.ndarray]], predictors: dict, results: list[YearResult], names: tuple[str, ...]) -> tuple[YearResult, dict]:
    """Blend for one year, built only from the years before it."""
    shares = np.array([np.mean(papers, axis=0) for papers in past.values()])
    shares.flags.writeable = False
    h = History(tuple(past), shares, names, tuple(len(p) for p in past.values()))
    each = {name: predict(h) for name, predict in predictors.items()}
    for name, f in each.items():
        if not np.isclose(f.sum(), 100) or (f < 0).any():
            raise ValueError(f"{name} forecast for {year} is not a split of 100 marks")
    weight = {name: np.exp(-ETA * sum(r.losses[name] for r in results) / 100) for name in predictors}
    influence = {name: float(w / sum(weight.values())) for name, w in weight.items()}
    forecast = sum(influence[name] * f for name, f in each.items())
    return YearResult(year, forecast, None, {}, *_ranges(forecast, results, past), influence), each


def walk_forward(papers: dict[int, list[np.ndarray]], predictors: dict, names: tuple[str, ...] = ()) -> list[YearResult]:
    years, results = sorted(papers), []
    for i, year in enumerate(years[1:], 1):
        result, each = _forecast(year, {y: papers[y] for y in years[:i]}, predictors, results, names)
        miss = lambda f: float(np.mean([misplaced(f, paper) for paper in papers[year]]))
        results.append(replace(result, loss=miss(result.forecast), losses={n: miss(f) for n, f in each.items()}))
    return results


def next_forecast(papers: dict[int, list[np.ndarray]], predictors: dict, names: tuple[str, ...] = ()) -> YearResult:
    past = {y: papers[y] for y in sorted(papers)}
    return _forecast(max(past) + 1, past, predictors, walk_forward(papers, predictors, names), names)[0]


def roll_up(results: list[YearResult], papers: dict, subject_of: list[int]) -> list[YearResult]:
    """Topic forecasts added up to subjects, with the subjects' own losses and ranges."""
    size, out = len(next(iter(papers.values()))[0]), []
    for r in results:
        f = np.bincount(subject_of, r.forecast, size)
        loss = yearly(papers, {r.year: f})[0] if r.year in papers else None
        out.append(YearResult(r.year, f, loss, {}, *_ranges(f, out, papers), r.influence))
    return out
