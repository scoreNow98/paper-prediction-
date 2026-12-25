import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import numpy as np

from gate import questions as q
from gate.data import read_rows
from tests.fixtures import write
from tests.test_types import TYPES, make_types

IDS = ["a.one.x", "a.one.y", "a.two.x", "a.two.y", "a.two.z", "b.one.x", "b.one.y"]


class Bets(unittest.TestCase):
    PAST = {2007: np.array([[1, 0, 0, 0, 0, 1, 0]]), 2008: np.array([[0, 1, 0, 0, 0, 1, 0], [0, 0, 1, 0, 0, 0, 1]])}

    def test_bets_stay_in_one_subject_and_never_reuse_a_type(self):
        for name, method in q.BET_IDEAS.items():
            bets = method(self.PAST, IDS)
            used = [t for types, _ in bets for t in types]
            self.assertEqual(len(used), len(set(used)), name)
            for types, chance in bets:
                self.assertLessEqual(len(types), 4)
                self.assertEqual(len({t.split(".")[0] for t in types}), 1)
                self.assertTrue(0 <= chance <= 1)

    def test_covering_picks_types_that_fill_each_others_gaps(self):
        ids = ["a.one.p", "a.one.q", "a.one.r", "a.one.s", "a.one.t"]
        # p,q,r,s always come together; t comes exactly when they don't
        past = {2007: np.array([[1, 1, 1, 1, 0], [1, 1, 1, 1, 0], [1, 1, 1, 1, 0], [0, 0, 0, 0, 1]])}
        self.assertIn("a.one.t", q.covering(past, ids)[0][0])
        self.assertNotIn("a.one.t", q.by_count(past, ids)[0][0])

    def test_spread_shares_strong_types_between_bets(self):
        ids = [f"a.one.{n}" for n in range(8)]
        groups = q.spread(np.array([0.6, 0.6, 0.5, 0.5, 0.1, 0.1, 0.1, 0.1]), list(range(8)), 2)
        self.assertEqual([sum(i < 4 for i in g) for g in groups], [2, 2])
        self.assertEqual(sorted(len(g) for g in groups), [4, 4])

    def test_stated_chances_change_the_claim_not_the_picks(self):
        bets = q.by_count(self.PAST, IDS)
        stated = q.stated(bets, self.PAST, IDS)
        self.assertEqual({t for t, _ in stated}, {t for t, _ in bets})
        self.assertEqual([c for _, c in stated], sorted((c for _, c in stated), reverse=True))

    def test_share_true_counts_a_bet_once_however_many_of_its_types_appear(self):
        bets = [(("a.one.x", "a.one.y"), 0.9), (("b.one.x",), 0.5)]
        self.assertEqual(q.came_true(bets, IDS, np.array([[1, 1, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 1, 0]])).tolist(), [[1, 0], [0, 1]])

    def test_fair_reference_draws_from_types_already_seen_in_the_same_subject(self):
        past = {2007: np.array([[1, 1, 1, 0, 0, 0, 0]])}
        paper = np.array([[1, 0, 0, 1, 1, 0, 0]])
        # one of the three seen types of subject a appears, so a random pair of them comes true 2 times in 3
        self.assertAlmostEqual(q.fair_random([(("a.one.x", "a.two.y"), 0.9)], past, IDS, paper)[0][0], 2 / 3)
        # more types named than ever seen: all seen ones are drawn; none seen in subject b: nothing to draw
        self.assertEqual(q.fair_random([(("a.one.x", "a.one.y", "a.two.x", "a.two.y"), 0.9), (("b.one.x",), 0.5)], past, IDS, paper).tolist(), [[1.0, 0.0]])

    def test_strong_bets_are_the_counted_ones_in_order_of_stated_chance(self):
        self.assertEqual(q.strong_bets(self.PAST, IDS), q.stated(q.by_count(self.PAST, IDS), self.PAST, IDS))


class Patterns(unittest.TestCase):
    def test_hits_share_out_ties_at_the_cut(self):
        papers = [(Counter({"p": 2, "r": 1}), 5)]
        self.assertEqual(q.hits({"p": 3.0, "q": 2.0, "r": 1.0}, papers, 2), (1.0, 2 / 5))
        self.assertEqual(q.hits({"p": 1.0, "q": 1.0}, papers, 1), (0.5, 1 / 5))
        self.assertEqual(q.hits({"p": 1.0}, papers, 10), (1.0, 2 / 5))

    def test_count_is_the_number_of_earlier_papers_with_the_pattern(self):
        past = {2007: [(Counter({"p": 3}), 5)], 2008: [(Counter({"p": 1, "q": 1}), 5), (Counter({"q": 1}), 5)]}
        self.assertEqual(q.count(past), {"p": 2, "q": 2})

    PAST = {2007: [(Counter({"a.one.x.p": 1, "b.one.x.r": 1}), 9), (Counter({"a.one.x.p": 1, "b.one.x.s": 1}), 9)],
            2008: [(Counter({"a.one.x.p": 1, "b.one.x.t": 1, "a.one.x.new": 1}), 9), (Counter({"b.one.x.r": 1, "none": 1}), 9)]}

    def test_every_idea_scores_only_patterns_seen_before(self):
        for name, method in q.QUESTION_IDEAS.items():
            scores = method(self.PAST)
            self.assertEqual(set(scores), {"a.one.x.p", "b.one.x.r", "b.one.x.s", "b.one.x.t"}, name)
            self.assertGreater(scores["a.one.x.p"], scores["b.one.x.s"], name)

    def test_repeaters_prefers_subjects_that_repeat(self):
        past = {y: [(Counter({"a.one.x.p": 1, f"b.one.x.n{y}": 1}), 9)] for y in range(2007, 2013)}
        past[2013] = [(Counter({"a.one.x.z": 1, "b.one.x.z": 1}), 9)]
        scores = q.repeaters(past)
        self.assertGreater(scores["a.one.x.z"], scores["b.one.x.z"])

    def test_the_list_takes_the_most_seen_and_spreads_ties_over_subjects(self):
        past = {2007: [(Counter(["a.one.x.p", "a.one.x.q", "a.one.x.r", "b.one.x.s"]), 9)], 2008: [(Counter(["a.one.x.p"]), 9)]}
        self.assertEqual([p for p, _ in q.listed(past, set(), 2)], ["a.one.x.p", "b.one.x.s"])
        self.assertEqual(q.listed(past, {"a.one"}, 2), [("b.one.x.s", 1)])

    def test_new_patterns_cannot_be_predicted(self):
        self.assertNotIn("p.new", q.count({2007: [(Counter({"p.new": 4, "none": 1, "p": 1}), 6)]}))

    def test_contest_needs_a_better_mean_and_six_of_nine_years(self):
        old = [10.0] * 9
        self.assertTrue(q.better([11.0] * 6 + [9.0] * 3, old))
        self.assertFalse(q.better([20.0] * 5 + [9.0] * 4, old))
        self.assertTrue(q.better([12.0] * 5 + [10.0] * 2 + [9.0] * 2, old))
        self.assertFalse(q.better(old, old))


class OnDisk(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        make_types(self.root)
        for pid in json.loads((self.root / "data/FIXTURE/papers.json").read_text()):
            folder = self.root / "data/FIXTURE/types" / pid
            rows = [(r["q"], "none" if r["type"] == "none" else r["type"] + ".p") for r in read_rows(folder / "final.csv")]
            write(folder / "patterns.csv", ("q", "pattern"), rows)

    def test_locked_years_are_not_opened_by_default(self):
        asked = q.load_asked("FIXTURE", root=self.root / "data")
        self.assertEqual((min(asked), max(asked)), (2007, 2022))
        self.assertEqual(asked[2008][0][1], 6)
        self.assertEqual(asked[2008][0][0]["none"], 1)

    def test_a_pattern_outside_the_questions_type_is_refused(self):
        path = self.root / "data/FIXTURE/types/2010-1/patterns.csv"
        path.write_text(path.read_text().replace("a.one.x.p", "b.one.x.p").replace("a.one.y.p", "b.one.x.p"))
        with self.assertRaisesRegex(ValueError, "2010-1"):
            q.load_asked("FIXTURE", root=self.root / "data")

    def test_report_uses_only_earlier_papers_for_each_year(self):
        root = self.root / "data"
        before = q.report("FIXTURE", 2014, 2018, root)
        for pid in json.loads((root / "FIXTURE/papers.json").read_text()):
            if 2018 < int(pid[:4]) <= 2022:
                for name, column in (("final.csv", "type"), ("patterns.csv", "pattern")):
                    path = root / "FIXTURE/types" / pid / name
                    write(path, ("q", column), [(r["q"], "none") for r in read_rows(path)])
        self.assertEqual(before, q.report("FIXTURE", 2014, 2018, root))
        self.assertEqual(before["papers"], 5)

    def test_final_check_runs_once(self):
        first = q.run_final_check("FIXTURE", self.root)
        self.assertIn("passed", first["bets"])
        with self.assertRaisesRegex(ValueError, "already"):
            q.run_final_check("FIXTURE", self.root)

    def ready(self):
        (self.root / "data/FIXTURE/patterns.json").write_text(json.dumps({"patterns": [{"id": t + ".p", "name": f"about {t}"} for t in TYPES]}))
        q.run_final_check("FIXTURE", self.root)

    def test_a_forecast_needs_the_test_and_uses_earlier_papers_only(self):
        with self.assertRaisesRegex(ValueError, "test"):
            q.build("FIXTURE", 2027, self.root)
        self.ready()
        out = q.build("FIXTURE", 2020, self.root)
        self.assertEqual((out["status"], out["years_used"]), ("replay", [2007, 2019]))
        self.assertTrue(all(p["seen"] <= out["papers_used"] and p["name"] for p in out["questions"]))
        self.assertEqual(q.build("FIXTURE", 2027, self.root)["years_used"], [2007, 2026])

    def test_examples_are_shown_only_for_their_own_year(self):
        self.ready()
        first = q.build("FIXTURE", 2027, self.root)["questions"][0]["id"]
        (self.root / "data/FIXTURE/examples-2027.json").write_text(json.dumps({first: {"question": "Q", "answer": "4 m", "how": "H"}}))
        self.assertEqual(q.build("FIXTURE", 2027, self.root)["questions"][0]["example"]["answer"], "4 m")
        self.assertNotIn("example", q.build("FIXTURE", 2020, self.root)["questions"][0])

    def test_notes_say_how_the_test_went(self):
        self.ready()
        path = self.root / "log/FIXTURE/stage3_final_check.json"
        log = json.loads(path.read_text())
        log["mean"] |= {"bets": 0.7667, "bets_random": 0.6664, "hits": 3.19, "hits_random": 0.73}
        log["bets"]["passed"] = False
        path.write_text(json.dumps(log))
        notes = " ".join(q.build("FIXTURE", 2027, self.root)["notes"])
        for text in ("77%", "67%", "did not pass", "3.2 of", "0.7"):
            self.assertIn(text, notes)

    def test_scoring_before_there_is_a_list_or_a_paper_says_so(self):
        import questions as tool
        with patch.object(tool, "ROOT", self.root), patch("builtins.print") as said:
            self.assertEqual(tool.main(["score", "FIXTURE", "2027"]), 1)
        self.assertIn("no sealed", said.call_args[0][0])

    def test_the_expected_number_is_the_one_measured_in_the_test(self):
        self.ready()
        log = json.loads((self.root / "log/FIXTURE/stage3_final_check.json").read_text())
        self.assertEqual(q.build("FIXTURE", 2027, self.root)["expected"], log["mean"]["hits"])
        self.assertEqual(q.build("FIXTURE", 2027, self.root)["bets_came_true"], log["mean"]["bets"])

    def test_compare_says_what_really_appeared(self):
        self.ready()
        f = q.build("FIXTURE", 2020, self.root)
        out = q.compare(f, self.root)
        asked = q.load_asked("FIXTURE", root=self.root / "data")[2020][0][0]
        self.assertEqual(out["questions"], [float(p["id"] in asked) for p in f["questions"]])
        self.assertEqual(len(out["bets"]), len(f["bets"]))


if __name__ == "__main__":
    unittest.main()
