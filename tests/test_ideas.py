import unittest

import numpy as np

from gate.data import History
from gate.contest import walk_forward
from gate.ideas import by_paper, equal_start, no_ghosts, pooled, steady, subject_start, typical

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



class TopicIdeas(unittest.TestCase):
    H = History((2007, 2008), np.array([[60., 0., 40.], [20., 0., 80.]]), ("a.one", "a.two", "b.one"), (1, 3))

    def test_every_paper_counts_once(self):
        np.testing.assert_allclose(by_paper(self.H), [30, 0, 70])

    def test_imaginary_year_spreads_each_subject_over_its_topics(self):
        # average 40, 0, 60: subject a's 40 becomes 20 + 20 in the imaginary year
        np.testing.assert_allclose(subject_start(self.H), [100 / 3, 20 / 3, 60])

    def test_typical_takes_the_same_rank_for_every_topic(self):
        # the middle values 50, 0, 40 add up to 90 and the top ones 60, 10, 60 to 130: a quarter of the way gives 100
        h = History((1, 2, 3), np.array([[40., 0., 60.], [50., 10., 40.], [60., 0., 40.]]), ("a.one", "a.two", "b.one"))
        np.testing.assert_allclose(typical(h), [52.5, 2.5, 45], atol=1e-6)

    def test_typical_ignores_a_one_off_topic(self):
        h = History(tuple(range(5)), np.array([[60., 0., 40.]] * 4 + [[40., 20., 40.]]), ("a.one", "a.two", "b.one"))
        np.testing.assert_allclose(typical(h), [60, 0, 40], atol=1e-6)

    def test_pooled_counts_papers_starts_from_subjects_and_drops_ghosts(self):
        h = History((1, 2), np.array([[50., 0., 40., 10.], [20., 0., 80., 0.]]), ("a.one", "a.two", "b.one", "other"), (1, 3))
        # by paper 27.5, 0, 70, 2.5 over 4 papers, plus one imaginary paper 13.75, 13.75, 70, 2.5, then other goes
        np.testing.assert_allclose(pooled(h), 100 * np.array([24.75, 2.75, 70, 0]) / 97.5)

    def test_contest_tells_predictors_how_many_papers_each_year_had(self):
        seen = {}
        def spy(h):
            seen[len(h.years)] = h.sets
            return h.shares[-1]
        paper = np.array([50., 50.])
        walk_forward({2007: [paper], 2008: [paper] * 4, 2009: [paper]}, {"spy": spy})
        self.assertEqual(seen, {1: (1,), 2: (1, 4)})


if __name__ == "__main__":
    unittest.main()
