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


IDEAS: dict = {"equal_start": equal_start, "no_ghosts": no_ghosts, "steady": steady}
