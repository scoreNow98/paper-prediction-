import tempfile
import unittest
from pathlib import Path

import numpy as np

from gate.contest import BASE, average, last_year, next_forecast, recent, roll_up, walk_forward
from gate.data import History, load_papers
from tests.fixtures import make_exam


def mixes(years, seed=0, spread=30):
    r = np.random.default_rng(seed)
    return {y: [r.multinomial(100, (.4, .3, .2, .1)).astype(float) * spread / 30 + (1 - spread / 30) * 25] for y in years}


PAPERS = mixes(range(2007, 2013))


class Predictors(unittest.TestCase):
    H = History((2010, 2011, 2012), np.array([[0., 100.], [50., 50.], [100., 0.]]))

    def test_last_year_copies_the_latest_row(self):
        np.testing.assert_array_equal(last_year(self.H), [100, 0])

    def test_average_uses_every_year_equally(self):
        np.testing.assert_allclose(average(self.H), [50, 50])

    def test_recent_halves_nothing_but_fades_by_a_fifth_each_year(self):
        w = np.array([.64, .8, 1.]) / 2.44
        np.testing.assert_allclose(recent(self.H), [w[1] * 50 + w[2] * 100, w[0] * 100 + w[1] * 50])

    def test_recent_counts_real_years_across_a_gap(self):
        h = History((2008, 2012), np.array([[0., 100.], [100., 0.]]))
        self.assertAlmostEqual(recent(h)[1], 100 * .8**4 / (1 + .8**4))


class WalkForward(unittest.TestCase):
    def test_predictors_only_ever_see_earlier_years(self):
        seen = []

        def spy(h):
            seen.append(h.years)
            return h.shares[-1]
        results = walk_forward(PAPERS, {"spy": spy})
        self.assertEqual(len(results), 5)
        for r, years in zip(results, seen, strict=True):
            self.assertLess(max(years), r.year)

    def test_changing_the_future_does_not_change_a_forecast(self):
        changed = {**PAPERS, 2010: [np.array([0., 0., 0., 100.])], 2011: [np.array([100., 0., 0., 0.])]}
        before, after = (walk_forward(p, BASE)[2] for p in (PAPERS, changed))
        self.assertEqual(before.year, 2010)
        np.testing.assert_array_equal(before.forecast, after.forecast)

    def test_a_predictor_cannot_damage_the_shared_history(self):
        def vandal(h):
            h.shares[:] = 25
            return h.shares[-1]
        with self.assertRaises(ValueError):
            walk_forward(PAPERS, {"vandal": vandal, "average": average})

    def test_2008_is_forecast_from_2007_alone(self):
        first = walk_forward(PAPERS, BASE)[0]
        self.assertEqual(first.year, 2008)
        np.testing.assert_allclose(first.forecast, PAPERS[2007][0])

    def test_missing_year_is_skipped_not_zero(self):
        without = {y: p for y, p in PAPERS.items() if y != 2010}
        self.assertEqual([r.year for r in walk_forward(without, BASE)], [2008, 2009, 2011, 2012])

    def test_same_year_papers_count_as_one_year(self):
        a, b = np.array([100., 0., 0., 0.]), np.array([0., 100., 0., 0.])
        results = walk_forward({**PAPERS, 2009: [a, b]}, {"last_year": last_year})
        self.assertEqual(len(results), 5)
        f = results[1].forecast
        self.assertAlmostEqual(results[1].loss, (np.abs(f - a).sum() + np.abs(f - b).sum()) / 4)
        np.testing.assert_allclose(results[2].forecast, [50, 50, 0, 0])

    def test_better_predictor_gains_influence(self):
        last = walk_forward(mixes(range(2007, 2023)), BASE)[-1]
        self.assertGreater(last.influence["average"], last.influence["last_year"])
        self.assertAlmostEqual(sum(last.influence.values()), 1)

    def test_influence_starts_equal(self):
        self.assertEqual(set(walk_forward(PAPERS, BASE)[0].influence.values()), {1 / 3})

    def test_every_forecast_sums_to_100(self):
        for r in walk_forward(PAPERS, BASE):
            self.assertAlmostEqual(r.forecast.sum(), 100)

    def test_a_predictor_that_does_not_sum_to_100_is_refused(self):
        with self.assertRaises(ValueError):
            walk_forward(PAPERS, {"bad": lambda h: h.shares[-1] / 2})

    def test_ranges_start_after_three_scored_years(self):
        self.assertEqual([r.low is None for r in walk_forward(PAPERS, BASE)], [True, True, True, False, False])

    def test_next_forecast_uses_every_year(self):
        nxt = next_forecast(PAPERS, {"last_year": last_year})
        self.assertEqual((nxt.year, nxt.loss), (2013, None))
        np.testing.assert_array_equal(nxt.forecast, PAPERS[2012][0])


class LoadPapers(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = make_exam(Path(tmp.name), range(2007, 2028))

    def test_locked_years_are_left_out_by_default(self):
        self.assertEqual(max(load_papers("FIXTURE", "subject", root=self.root)[1]), 2022)

    def test_unlocked_stops_before_the_year_being_forecast(self):
        self.assertEqual(max(load_papers("FIXTURE", "subject", unlocked=True, root=self.root)[1]), 2026)

    def test_shares_are_out_of_100_at_both_levels(self):
        names, papers = load_papers("FIXTURE", "subject", root=self.root)
        self.assertEqual(names, ["a", "b", "other"])
        np.testing.assert_allclose(papers[2007][0], [40, 60, 0])
        names, papers = load_papers("FIXTURE", "topic", root=self.root)
        self.assertEqual(names, ["a.one", "a.two", "b.one", "other"])
        np.testing.assert_allclose(papers[2007][0], [20, 20, 60, 0])

    def test_paper_that_fails_its_checks_stops_everything(self):
        (self.root / "FIXTURE/labels/2010-1/audit.csv").unlink()
        with self.assertRaisesRegex(ValueError, "2010-1: missing audit.csv"):
            load_papers("FIXTURE", "subject", root=self.root)



class RollUp(unittest.TestCase):
    TOPICS = {y: [np.array([10. + y % 3, 30. - y % 3, 60.])] for y in range(2007, 2015)}
    SUBJECTS = {y: [np.array([40., 60.])] for y in TOPICS}

    def test_subject_forecast_is_the_sum_of_its_topics(self):
        topics = walk_forward(self.TOPICS, BASE)
        for r in roll_up(topics, self.SUBJECTS, [0, 0, 1]):
            np.testing.assert_allclose(r.forecast, [40, 60])
            self.assertAlmostEqual(r.loss, 0)

    def test_ranges_start_after_three_scored_years_and_a_future_year_has_no_loss(self):
        rolled = roll_up([*walk_forward(self.TOPICS, BASE), next_forecast(self.TOPICS, BASE)], self.SUBJECTS, [0, 0, 1])
        self.assertEqual([r.low is None for r in rolled], [True] * 3 + [False] * 5)
        self.assertEqual((rolled[-1].year, rolled[-1].loss), (2015, None))


if __name__ == "__main__":
    unittest.main()
