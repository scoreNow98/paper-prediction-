import unittest
from collections import Counter

import numpy as np

from gate import questions as q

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

    def test_random_bets_reference_is_exact(self):
        # subject b has 2 types: a bet names both, so it is true when either appears; subject a: 4 of 5 types
        paper = np.array([[0, 0, 0, 0, 1, 1, 0]])
        self.assertAlmostEqual(q.random_bets(IDS, paper), (5 * 4 / 5 + 2 * 1) / 7)


class Patterns(unittest.TestCase):
    def test_hits_share_out_ties_at_the_cut(self):
        papers = [(Counter({"p": 2, "r": 1}), 5)]
        self.assertEqual(q.hits({"p": 3.0, "q": 2.0, "r": 1.0}, papers, 2), (1.0, 2 / 5))
        self.assertEqual(q.hits({"p": 1.0, "q": 1.0}, papers, 1), (0.5, 1 / 5))
        self.assertEqual(q.hits({"p": 1.0}, papers, 10), (1.0, 2 / 5))

    def test_count_is_the_number_of_earlier_papers_with_the_pattern(self):
        past = {2007: [(Counter({"p": 3}), 5)], 2008: [(Counter({"p": 1, "q": 1}), 5), (Counter({"q": 1}), 5)]}
        self.assertEqual(q.count(past), {"p": 2, "q": 2})

    def test_new_patterns_cannot_be_predicted(self):
        self.assertNotIn("new", q.count({2007: [(Counter({"new": 4, "none": 1, "p": 1}), 6)]}))

    def test_contest_needs_a_better_mean_and_six_of_nine_years(self):
        old = [10.0] * 9
        self.assertTrue(q.better([11.0] * 6 + [9.0] * 3, old))
        self.assertFalse(q.better([20.0] * 5 + [9.0] * 4, old))
        self.assertTrue(q.better([12.0] * 5 + [10.0] * 2 + [9.0] * 2, old))
        self.assertFalse(q.better(old, old))


if __name__ == "__main__":
    unittest.main()
