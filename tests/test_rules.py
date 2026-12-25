import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import numpy as np

from gate import rules
from gate.contest import BASE, YearResult, average, recent
from gate.data import read_rows
from gate.rules import beats, choose_method, current_predictors, may_try_idea, min_wins, practice_verdict, run_final_check, simple_name, stage1, try_idea
from tests.fixtures import make_exam


def result(year, loss, last, low, high):
    f = np.array([50., 50.])
    return YearResult(year, f, loss, {"last_year": last}, np.array(low, float), np.array(high, float), {})


class Acceptance(unittest.TestCase):
    def test_min_wins(self):
        self.assertEqual(min_wins(15), 11)

    def test_fewer_years_keep_the_six_percent_limit(self):
        self.assertEqual(min_wins(12), 10)

    def test_lower_average_is_not_enough(self):
        self.assertFalse(beats([0.] + [20.1] * 14, [20.] * 15))

    def test_eleven_of_fifteen_is_enough(self):
        self.assertTrue(beats([19.] * 11 + [20.] * 4, [20.] * 15))

    def test_many_small_wins_do_not_excuse_a_higher_average(self):
        self.assertFalse(beats([19.9] * 11 + [40.] * 4, [20.] * 15))

    def test_ties_are_not_wins(self):
        self.assertFalse(beats([19.] * 10 + [20.] * 5, [20.] * 15))


class Stage1(unittest.TestCase):
    PAPERS = {y: [np.array([50., 50.])] for y in range(2007, 2023)}

    def run_with(self, coverage_ok):
        low, high = ([40, 40], [60, 60]) if coverage_ok else ([60, 60], [70, 70])
        good, bad = ([40, 40], [60, 60]), (low, high)
        return stage1([result(y, 10., 20., *(good if y % 5 else bad)) for y in range(2008, 2023)], self.PAPERS)

    def test_passes_when_blend_wins_and_ranges_are_honest(self):
        out = self.run_with(coverage_ok=False)  # 3 of 15 years miss: 80% covered
        self.assertEqual((out["passed"], out["wins"], out["needed"], out["coverage"]), (True, 15, 11, 0.8))

    def test_ranges_that_are_always_right_are_too_wide_to_pass(self):
        out = self.run_with(coverage_ok=True)
        self.assertEqual((out["passed"], out["coverage"]), (False, 1.0))


    def test_ranges_shown_at_another_level_count(self):
        results = [result(y, 10., 20., [0, 0], [100, 100]) for y in range(2008, 2023)]
        for cov, passed in ((0.6, False), (0.8, True), (0.95, False), (None, False)):
            self.assertEqual(stage1(results, self.PAPERS, cov=1.0 if cov is None else cov)["passed"], passed)

    def test_plain_average_is_picked_on_the_years_asked_for(self):
        results = [YearResult(y, None, 0., {"average": 1., "recent": 2.} if y < 2023 else {"average": 2., "recent": 1.}, None, None, {})
                   for y in range(2008, 2027)]
        self.assertEqual((simple_name(results), simple_name(results, locked=True)), ("average", "recent"))

    def test_losing_to_equal_marks_fails_when_that_rule_applies(self):
        papers = {y: [np.array([50., 50.])] for y in range(2007, 2023)}  # equal marks are never wrong here
        results = [result(y, 10., 20., [40, 40] if y % 5 else [60, 60], [60, 60] if y % 5 else [70, 70]) for y in range(2008, 2023)]
        self.assertTrue(stage1(results, papers)["passed"])
        self.assertFalse(stage1(results, papers, equal=[0.] * 15)["passed"])
        self.assertTrue(stage1(results, papers, equal=[30.] * 15)["passed"])


class Stopping(unittest.TestCase):
    def test_ideas_stop_after_ten_or_after_31_january(self):
        self.assertIsNone(may_try_idea([{}] * 9, date(2027, 1, 31)))
        self.assertIsNotNone(may_try_idea([{}] * 10, date(2027, 1, 1)))
        self.assertIsNotNone(may_try_idea([], date(2027, 2, 1)))

    def test_simple_average_used_if_stage1_failed_or_blend_lost(self):
        self.assertEqual(choose_method(False, 10, 20), "simple")
        self.assertEqual(choose_method(True, 21, 20), "simple")
        self.assertEqual(choose_method(True, 20, 20), "blend")


class OnDisk(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        make_exam(self.root / "data")

    def test_one_exams_final_check_does_not_stop_another(self):
        make_exam(self.root / "data", exam="OTHER")
        run_final_check("OTHER", self.root)
        with patch.dict(rules.IDEAS, {"useless": lambda h: np.array([0., 0., 100.])}):
            try_idea("FIXTURE", "useless", 2012, "none", self.root, date(2027, 1, 1))
        self.assertFalse((self.root / "log/OTHER/ideas.csv").exists())

    def test_topic_exam_judges_ideas_by_topic(self):
        make_exam(self.root / "data", judged_by="topic")
        oracle = lambda h: np.array([20., 20., 60., 0.]) if len(h.years) % 2 == 0 else np.array([10., 50., 40., 0.])
        with patch.dict(rules.IDEAS, {"oracle": oracle}):
            self.assertTrue(try_idea("FIXTURE", "oracle", 2012, "years alternate", self.root, date(2027, 1, 1)))

    def test_topic_exam_must_also_beat_equal_marks(self):
        make_exam(self.root / "data", judged_by="topic")
        practice = run_final_check("FIXTURE", self.root)["stage1"]
        self.assertGreater(practice["equal_loss"], 0)
        self.assertIn("equal_wins", practice)

    def test_final_check_runs_once(self):
        first = run_final_check("FIXTURE", self.root)
        saved = (self.root / "log/FIXTURE/final_check.json").read_text()
        self.assertEqual(json.loads(saved)["method"], first["method"])
        with self.assertRaises(SystemExit):
            run_final_check("FIXTURE", self.root)
        self.assertEqual((self.root / "log/FIXTURE/final_check.json").read_text(), saved)

    def test_topic_exam_is_held_to_the_ranges_it_shows(self):
        make_exam(self.root / "data", judged_by="topic")
        with patch("gate.rules.covered", return_value=0.123):
            self.assertEqual(practice_verdict("FIXTURE", BASE, self.root)["coverage"], 0.123)

    def test_final_check_compares_with_the_better_average_on_the_locked_years(self):
        out = run_final_check("FIXTURE", self.root)
        means = {n: np.mean([y[n] for y in out["by_year"].values()]) for n in ("average", "recent")}
        self.assertAlmostEqual(out["simple_loss"], min(means.values()))
        self.assertEqual(out["simple"], min(means, key=means.get))

    def test_final_check_scores_only_the_locked_years(self):
        self.assertEqual(run_final_check("FIXTURE", self.root)["years"], [2023, 2024, 2025, 2026])

    def test_every_idea_is_logged_and_only_kept_ones_join(self):
        oracle = lambda h: np.array([40., 60., 0.]) if len(h.years) % 2 == 0 else np.array([60., 40., 0.])  # the fixture alternates
        with patch.dict(rules.IDEAS, {"useless": lambda h: np.array([0., 0., 100.]), "oracle": oracle}):
            self.assertFalse(try_idea("FIXTURE", "useless", 2012, "none", self.root, date(2027, 1, 1)))
            self.assertEqual(set(current_predictors("FIXTURE", self.root)), set(BASE))
            self.assertTrue(try_idea("FIXTURE", "oracle", 2012, "years alternate", self.root, date(2027, 1, 1)))
            self.assertEqual(set(current_predictors("FIXTURE", self.root)), {*BASE, "oracle"})
            rows = read_rows(self.root / "log/FIXTURE/ideas.csv")
        self.assertEqual([(r["n"], r["idea"], r["kept"], r["years"]) for r in rows],
                         [("1", "useless", "no", "15"), ("2", "oracle", "yes", "15")])

    def test_copy_of_an_existing_predictor_is_refused_and_not_logged(self):
        with patch.dict(rules.IDEAS, {"copy": lambda h: average(h)}), self.assertRaisesRegex(SystemExit, "same forecasts as average"):
            try_idea("FIXTURE", "copy", 2012, "none", self.root, date(2027, 1, 1))
        self.assertFalse((self.root / "log/FIXTURE/ideas.csv").exists())

    def test_near_copy_that_only_adds_influence_to_its_twin_is_not_kept(self):
        near = lambda h: 0.95 * average(h) + 0.05 * recent(h)  # a little worse than average, better than the blend
        with patch.dict(rules.IDEAS, {"near": near}):
            self.assertFalse(try_idea("FIXTURE", "near", 2012, "none", self.root, date(2027, 1, 1)))
        row, = read_rows(self.root / "log/FIXTURE/ideas.csv")
        self.assertGreaterEqual(int(row["wins"]), 11)  # it would have been kept without the twin test

    def test_idea_after_deadline_or_after_final_check_is_refused(self):
        with patch.dict(rules.IDEAS, {"x": average}):
            with self.assertRaises(SystemExit):
                try_idea("FIXTURE", "x", 2012, "c", self.root, date(2027, 2, 1))
            run_final_check("FIXTURE", self.root)
            with self.assertRaises(SystemExit):
                try_idea("FIXTURE", "x", 2012, "c", self.root, date(2027, 1, 1))
        self.assertFalse((self.root / "log/FIXTURE/ideas.csv").exists())


if __name__ == "__main__":
    unittest.main()
