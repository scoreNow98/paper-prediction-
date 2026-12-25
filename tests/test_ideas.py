import unittest

import numpy as np

from gate.data import History
from gate.ideas import equal_start, no_ghosts, steady

NAMES = ("os", "db", "other")


class Ideas(unittest.TestCase):
    def test_equal_start_adds_one_imaginary_year_of_equal_syllabus_marks(self):
        h = History((2007,), np.array([[80., 20., 0.]]), NAMES)
        np.testing.assert_allclose(equal_start(h), [65, 35, 0])

    def test_equal_start_fades_as_real_years_arrive(self):
        h = History(tuple(range(2007, 2016)), np.array([[80., 20., 0.]] * 9), NAMES)
        np.testing.assert_allclose(equal_start(h), [77, 23, 0])

    def test_no_ghosts_drops_other_after_a_year_without_it(self):
        h = History((2014, 2015), np.array([[40., 40., 20.], [50., 50., 0.]]), NAMES)
        np.testing.assert_allclose(no_ghosts(h), [50, 50, 0])

    def test_no_ghosts_keeps_other_while_it_is_still_set(self):
        h = History((2014, 2015), np.array([[50., 50., 0.], [40., 40., 20.]]), NAMES)
        np.testing.assert_allclose(no_ghosts(h), [45, 45, 10])

    def test_no_ghosts_never_drops_a_syllabus_subject(self):
        h = History((2014, 2015), np.array([[40., 60., 0.], [100., 0., 0.]]), NAMES)
        np.testing.assert_allclose(no_ghosts(h), [70, 30, 0])

    def test_steady_drops_other_and_still_pulls_towards_equal(self):
        h = History((2014, 2015), np.array([[40., 40., 20.], [80., 20., 0.]]), NAMES)
        np.testing.assert_allclose(steady(h), np.array([170, 110, 0]) / 2.8)

    def test_steady_keeps_other_while_it_is_still_set(self):
        h = History((2015,), np.array([[60., 20., 20.]]), NAMES)
        np.testing.assert_allclose(steady(h), equal_start(h))

    def test_both_work_without_names(self):
        h = History((2014, 2015), np.array([[40., 60.], [60., 40.]]))
        np.testing.assert_allclose([equal_start(h), no_ghosts(h)], [[50, 50], [50, 50]])


if __name__ == "__main__":
    unittest.main()
