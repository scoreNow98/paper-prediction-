"""Scoring. Every vector holds marks per subject (or topic) out of 100."""
from itertools import combinations

import numpy as np


def misplaced(forecast: np.ndarray, actual: np.ndarray) -> float:
    """Marks out of 100 that the forecast put in the wrong place."""
    return float(np.abs(forecast - actual).sum() / 2)


def yearly(papers: dict, forecasts: dict[int, np.ndarray]) -> list[float]:
    """Marks misplaced per year, so a year with three papers counts once."""
    return [float(np.mean([misplaced(f, p) for p in papers[y]])) for y, f in forecasts.items()]


def equal_marks(names: list[str]) -> np.ndarray:
    """The forecast anyone could make without past papers: the same marks for everything in the syllabus."""
    core = np.array([n != "other" for n in names])
    return 100 * core / core.sum()


def best_realistic(papers_by_year: dict[int, list[np.ndarray]]) -> float | None:
    """What a perfect forecast would still miss: the gap between same-year papers holds two papers' luck, a forecast only one's."""
    gaps = [np.mean([misplaced(a, b) for a, b in combinations(papers, 2)])
            for papers in papers_by_year.values() if len(papers) > 1]
    return float(np.mean(gaps) / 2**0.5) if gaps else None


def range_width(forecasts: list[np.ndarray], actuals: list[np.ndarray]) -> float | None:
    """How wide past misses say an 80% range must be, scaled because big subjects vary more."""
    if len(forecasts) < 3:
        return None
    return float(np.percentile([np.abs(a - f) / np.sqrt(f + 1) for f, a in zip(forecasts, actuals)], 80))


def make_range(f: np.ndarray, width: float) -> tuple[np.ndarray, np.ndarray]:
    half = width * np.sqrt(f + 1)
    return np.clip(f - half, 0, 100), np.clip(f + half, 0, 100)


def coverage(ranges: list[tuple], actuals: list[np.ndarray]) -> float:
    return float(np.mean([(low <= a) & (a <= high) for (low, high), a in zip(ranges, actuals)]))
