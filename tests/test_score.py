import unittest

import numpy as np

from gate.score import best_realistic, coverage, make_range, misplaced, range_width

F, A = np.array([50., 50.]), np.array([40., 60.])


class Score(unittest.TestCase):
    def test_misplaced_counts_each_moved_mark_once(self):
        self.assertEqual(misplaced(F, A), 10)

    def test_subject_never_seen_before_scores_without_crashing(self):
        self.assertEqual(misplaced(np.array([100., 0.]), np.array([90., 10.])), 10)

    def test_best_realistic_divides_gap_by_root_two(self):
        self.assertAlmostEqual(best_realistic({2024: [F, A]}), 10 / 2**.5)

    def test_best_realistic_averages_every_pair_then_every_year(self):
        three = [np.array([50., 50.]), np.array([40., 60.]), np.array([30., 70.])]  # gaps 10, 20, 10
        self.assertAlmostEqual(best_realistic({2014: three, 2016: [F, F], 2010: [F]}), (40 / 3 + 0) / 2 / 2**.5)

    def test_best_realistic_needs_a_year_with_two_papers(self):
        self.assertIsNone(best_realistic({2010: [F]}))

    def test_no_range_before_three_scored_forecasts(self):
        self.assertIsNone(range_width([F, F], [A, A]))

    def test_range_width_is_the_80th_percentile_of_scaled_misses(self):
        forecasts, actuals = [np.array([3.])] * 5, [np.array([3. + 2 * k]) for k in range(5)]  # scaled misses 0..4
        self.assertAlmostEqual(range_width(forecasts, actuals), 3.2)

    def test_range_stays_within_0_and_100(self):
        low, high = make_range(np.array([1., 99.]), 5.0)
        self.assertEqual((low[0], high[1]), (0, 100))

    def test_range_scales_with_size(self):
        low, high = make_range(np.array([3., 8.]), 1.0)
        np.testing.assert_allclose((low, high), ([1, 5], [5, 11]))

    def test_coverage_counts_edges_as_inside(self):
        ranges = [(np.array([0., 10.]), np.array([5., 20.]))]
        self.assertEqual(coverage(ranges, [np.array([5., 21.])]), 0.5)


if __name__ == "__main__":
    unittest.main()
