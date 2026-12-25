"""Predictors proposed after a bad year. Each must pass `evaluate.py try-idea` before it joins the contest."""
import numpy as np

from gate.data import History


def _in_syllabus(h: History) -> np.ndarray:
    return np.array([n != "other" for n in h.names]) if h.names else np.ones(h.shares.shape[1], bool)


def equal_start(h: History) -> np.ndarray:
    """Average plus one imaginary year of equal marks, so one or two papers' luck counts for less."""
    core = _in_syllabus(h)
    return (h.shares.sum(axis=0) + 100 * core / core.sum()) / (len(h.years) + 1)


def _drop_ghosts(f: np.ndarray, h: History) -> np.ndarray:
    f = np.where(_in_syllabus(h) | (h.shares[-1] > 0), f, 0)
    return 100 * f / f.sum()


def no_ghosts(h: History) -> np.ndarray:
    """Average, but subjects outside the syllabus get nothing once a year passes without them."""
    return _drop_ghosts(h.shares.mean(axis=0), h)


def steady(h: History) -> np.ndarray:
    """Both fixes at once: they help in different years."""
    return _drop_ghosts(equal_start(h), h)


def by_paper(h: History) -> np.ndarray:
    """Average over papers, not years: a year with four papers says more than a year with one."""
    return np.average(h.shares, axis=0, weights=h.sets or None)


def _spread(mean: np.ndarray, h: History) -> np.ndarray:
    """Each subject's marks split equally over its topics."""
    subjects = np.array([n.split(".")[0] for n in h.names])
    return np.array([mean[subjects == s].mean() for s in subjects])


def subject_start(h: History) -> np.ndarray:
    """Average plus one imaginary year that splits each subject's average marks equally over its topics."""
    return (h.shares.sum(axis=0) + _spread(h.shares.mean(axis=0), h)) / (len(h.years) + 1)


def typical(h: History) -> np.ndarray:
    """The same rank for every topic, set so they add up to 100: near the middle value, so one-off topics count for nothing."""
    low, high = 0.0, 1.0
    for _ in range(50):
        rank = (low + high) / 2
        low, high = (rank, high) if np.quantile(h.shares, rank, axis=0).sum() < 100 else (low, rank)
    f = np.quantile(h.shares, high, axis=0)
    return 100 * f / f.sum()


def pooled(h: History) -> np.ndarray:
    """by_paper, subject_start (one imaginary paper) and no_ghosts at once."""
    mean, papers = by_paper(h), sum(h.sets) or len(h.years)
    return _drop_ghosts((papers * mean + _spread(mean, h)) / (papers + 1), h)


IDEAS: dict = {f.__name__: f for f in (equal_start, no_ghosts, steady, by_paper, subject_start, typical, pooled)}
