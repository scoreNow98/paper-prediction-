import csv
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import numpy as np

import likely
from gate import types
from gate.rules import run_final_check
from gate.types import brier, check_types, how_often, load_seen, merge_types, passes, run_type_check, learned, same_for_all, shrunk, sized, standouts, track_record, topic_only, try_type_idea, walk
from tests.fixtures import make_exam, write

TYPES = ["a.one.x", "a.one.y", "a.two.x", "b.one.x"]
BY_TOPIC = {"a.one": ("a.one.x", "a.one.y"), "a.two": ("a.two.x",) * 2, "b.one": ("b.one.x",) * 2}


def make_types(root: Path, exam="FIXTURE", years=range(2007, 2027)) -> None:
    """Odd years ask a.one.x, even years a.one.y; one b.one question a paper has no type."""
    make_exam(root / "data", years, exam=exam)
    base = root / "data" / exam
    (base / "types.json").write_text(json.dumps({"types": [{"id": t, "name": f"Name {t}", "definition": ""} for t in TYPES]}))
    for pid in json.loads((base / "papers.json").read_text()):
        with (base / "labels" / pid / "final.csv").open() as f:
            rows = [(r["q"], r["page"], r["topic"]) for r in csv.DictReader(f)]
        folder = base / "types" / pid
        write(folder / "sheet.csv", ("q", "page", "topic"), rows)
        labels = [(q, "none" if q == "6" else BY_TOPIC[t][int(pid[:4]) % 2 == 0]) for q, _, t in rows]
        for name in ("pass1", "pass2", "final"):
            write(folder / f"{name}.csv", ("q", "type"), labels)
        write(folder / "audit.csv", ("q", "type"), labels)


class Scores(unittest.TestCase):
    PAST = {2007: np.array([[1, 0, 0]]), 2008: np.array([[1, 1, 0], [0, 1, 0]])}

    def test_how_often_counts_papers_not_years(self):
        np.testing.assert_allclose(how_often(self.PAST, ["a.one.x", "a.one.y", "b.one.x"]), [2.5 / 4, 2.5 / 4, 0.5 / 4])

    def test_topic_only_shares_a_topics_frequency(self):
        np.testing.assert_allclose(topic_only({2007: np.array([[1, 0, 0]])}, ["a.one.x", "a.one.y", "b.one.x"]), [0.5, 0.5, 0.25])

    def test_same_for_all_gives_the_average_rate_everywhere(self):
        np.testing.assert_allclose(same_for_all(self.PAST, ["a.x", "a.y", "b.x"]), [(2.5 + 2.5 + 0.5) / 12] * 3)

    def test_shrunk_trusts_counts_only_when_types_really_differ(self):
        ids, rng = [f"a.one.{n}" for n in range(40)], np.random.default_rng(1)
        luck = {2007: (rng.random((20, 40)) < 0.3).astype(int)}
        real = {2007: np.tile([1, 0], (20, 20))}
        self.assertLess(np.ptp(shrunk(luck, ids)), np.ptp(how_often(luck, ids)) / 3)
        self.assertGreater(np.ptp(shrunk(real, ids)), 0.9)

    def test_shrunk_stays_between_the_count_and_the_topic(self):
        ids = ["a.one.x", "a.one.y", "b.one.x", "b.one.y"]
        past = {2007: np.array([[1, 0, 1, 1], [1, 0, 0, 1], [1, 1, 0, 1]])}
        p, count, topic = shrunk(past, ids), how_often(past, ids), topic_only(past, ids)
        self.assertTrue(((p >= np.minimum(count, topic) - 0.13) & (p <= np.maximum(count, topic) + 0.13)).all())

    def test_sized_discounts_longer_papers(self):
        ids = [f"a.one.{n}" for n in range(10)]
        long, short = np.array([[1] * 8 + [0] * 2]), np.array([[1] * 2 + [0] * 8, [0] * 6 + [1] * 4])
        past = {2007: long, 2008: long, 2009: short}
        self.assertAlmostEqual(sized(past, ids).mean(), 0.3, delta=0.04)
        self.assertGreater(shrunk(past, ids).mean(), 0.5)
        same = {2007: short, 2008: short}
        np.testing.assert_allclose(sized(same, ids).mean(), shrunk(same, ids).mean(), atol=0.02)

    def test_learned_trusts_history_that_held_and_drops_history_that_did_not(self):
        ids, rng = [f"{t}.{n}" for t in ("a.one", "a.two") for n in range(30)], np.random.default_rng(3)
        steady = np.where(np.arange(60) % 2, 0.8, 0.1)
        holds = {y: (rng.random((2, 60)) < steady).astype(int) for y in range(2007, 2015)}
        luck = {y: (rng.random((2, 60)) < 0.4).astype(int) for y in range(2007, 2015)}
        self.assertGreater(np.ptp(learned(holds, ids)), 0.5)
        self.assertLess(np.ptp(learned(luck, ids)), 0.2)

    def test_standouts_keeps_one_truly_common_type_high(self):
        ids, rng = [f"a.one.{n}" for n in range(60)], np.random.default_rng(5)
        def paper():  # always 12 ordinary types, so papers stay about the same size, as real ones do
            row = np.zeros(60, int)
            row[rng.choice(np.arange(1, 60), 12, replace=False)] = 1
            row[0] = rng.random() < 0.8
            return row
        past = {y: np.array([paper(), paper()]) for y in range(2007, 2019)}
        p = standouts(past, ids)
        self.assertGreater(p[0], 0.6)
        self.assertLess(np.ptp(p[1:]), 0.2)

    def test_learned_starts_as_sized(self):
        ids = ["a.one.x", "a.one.y", "b.one.x"]
        np.testing.assert_allclose(learned({2007: self.PAST[2007]}, ids), sized({2007: self.PAST[2007]}, ids))

    def test_track_record_counts_likeliest_types_and_checks_stated_chances(self):
        run = [(2008, np.array([0.9, 0.2, 0.2]), 0.0)]
        out = track_record(run, {2008: np.array([[1, 0, 1], [1, 0, 0]])}, shown=1)
        self.assertEqual((out["appeared"], out["expected"]), (1.0, 0.9))
        self.assertAlmostEqual(out["by_chance"], 0.5)
        self.assertEqual(out["stated"], [{"said": 0.2, "happened": 0.25, "cases": 4}, {"said": 0.9, "happened": 1.0, "cases": 2}])

    def test_brier_averages_types_and_papers(self):
        self.assertAlmostEqual(brier(np.array([0.5, 0.0]), np.array([[1, 0], [1, 1]])), 1000 * (0.25 + 0 + 0.25 + 1) / 4)

    def test_walk_uses_only_earlier_years(self):
        asked = []
        method = lambda past, ids: asked.append(tuple(past)) or np.zeros(3)
        years = [r[0] for r in walk(self.PAST | {2009: np.array([[0, 0, 0]])}, ["x"] * 3, method)]
        self.assertEqual((asked, years), ([(2007,), (2007, 2008)], [2008, 2009]))

    def test_impossible_chances_are_refused(self):
        for bad in (1.2, -0.1, float("nan")):
            with self.assertRaises(ValueError):
                walk(self.PAST, ["x"] * 3, lambda past, ids: np.array([bad, 0, 0]))


class OnDisk(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        make_types(self.root)
        self.folder = self.root / "data/FIXTURE/types/2008-1"

    def rewrite(self, name, q, kind):
        with (self.folder / f"{name}.csv").open() as f:
            rows = [(r["q"], kind if r["q"] == q else r["type"]) for r in csv.DictReader(f)]
        write(self.folder / f"{name}.csv", ("q", "type"), rows)

    def test_good_labels_have_no_problems(self):
        self.assertEqual(check_types("FIXTURE", self.root / "data"), [])

    def test_each_mistake_is_caught(self):
        for name, q, kind, words in (("final", "1", "a.one.zzz", "unknown type"), ("final", "1", "b.one.x", "another topic"),
                                     ("audit", "1", "none", "audit"), ("final", "1", "none", "differs from the passes")):
            before = (self.folder / f"{name}.csv").read_text()
            self.rewrite(name, q, kind)
            self.assertIn(words, " ".join(check_types("FIXTURE", self.root / "data")))
            (self.folder / f"{name}.csv").write_text(before)

    def test_disagreement_waits_for_a_third_reader(self):
        self.rewrite("pass2", "1", "none")
        self.assertEqual(merge_types(self.folder), ["1"])
        write(self.folder / "pass3.csv", ("q", "type"), [("1", "none")])
        self.assertEqual(merge_types(self.folder), [])
        self.assertIn("1,none", (self.folder / "final.csv").read_text())

    def test_a_referee_settles_what_three_readers_cannot(self):
        self.rewrite("pass2", "1", "none")
        write(self.folder / "pass3.csv", ("q", "type"), [("1", "a.one.x")])
        self.assertEqual(merge_types(self.folder), ["1"])
        write(self.folder / "referee.csv", ("q", "type"), [("1", "none")])
        self.assertEqual(merge_types(self.folder), [])
        self.assertIn("1,none", (self.folder / "final.csv").read_text())

    def test_locked_years_are_not_opened_by_default(self):
        ids, seen = load_seen("FIXTURE", root=self.root / "data")
        self.assertEqual((ids, max(seen)), (TYPES, 2022))
        np.testing.assert_array_equal(seen[2008], [[0, 1, 1, 1]])

    def test_idea_must_win_to_be_used_and_is_logged(self):
        clever = lambda past, ids: np.array([0, 1, 1, 1.]) if (max(past) + 1) % 2 == 0 else np.array([1, 0, 1, 1.])
        with patch.dict(types.IDEAS, {"clever": clever, "bad": lambda past, ids: np.full(len(ids), 0.5)}):
            self.assertFalse(try_type_idea("FIXTURE", "bad", 2009, "c", self.root, date(2027, 1, 1)))
            self.assertTrue(try_type_idea("FIXTURE", "clever", 2009, "c", self.root, date(2027, 1, 1)))
            self.assertEqual(types.current("FIXTURE", self.root), "clever")
            out = run_type_check("FIXTURE", self.root)
            self.assertTrue(out["passed"])
            self.assertEqual(set(out["locked_record"]), {"mine", "how_often"})
            with self.assertRaises(SystemExit):
                run_type_check("FIXTURE", self.root)
            with self.assertRaises(SystemExit):
                try_type_idea("FIXTURE", "bad", 2009, "c", self.root, date(2027, 1, 1))

    def test_baseline_does_not_pass_against_itself(self):
        self.assertFalse(passes([1.0] * 15, [1.0] * 15))
        out = run_type_check("FIXTURE", self.root)
        self.assertEqual((out["passed"], out["method"]), (False, "how_often"))

    def test_past_year_uses_earlier_papers_and_2023_on_waits_for_the_check(self):
        out = likely.build("FIXTURE", 2020, self.root)
        self.assertEqual(out["years_used"], [2007, 2019])
        with self.assertRaisesRegex(ValueError, "locked"):
            likely.build("FIXTURE", 2024, self.root)
        run_final_check("FIXTURE", self.root)
        run_type_check("FIXTURE", self.root)
        with patch("gate.types.read_rows", side_effect=types.read_rows) as reader:
            likely.build("FIXTURE", 2024, self.root)
        years = [int(c.args[0].parent.name[:4]) for c in reader.call_args_list if c.args[0].parent.name[:2] == "20"]
        self.assertEqual(max(years), 2023)

    def test_removed_topics_get_no_chance_in_2027(self):
        run_type_check("FIXTURE", self.root)
        out = {t["id"]: t["chance"] for t in likely.build("FIXTURE", 2027, self.root)["types"]}
        self.assertEqual(out["a.two.x"], 0)
        past = {t["id"]: t["chance"] for t in likely.build("FIXTURE", 2024, self.root)["types"]}
        self.assertGreater(past["a.two.x"], 0)

    def test_compare_counts_what_really_appeared(self):
        out = likely.compare(likely.build("FIXTURE", 2020, self.root), self.root)
        self.assertEqual(out["appeared"], {"a.one.x": 0, "a.one.y": 1, "a.two.x": 1, "b.one.x": 1})

    def test_small_differences_are_said(self):
        notes = " ".join(likely.build("FIXTURE", 2020, self.root)["notes"])
        self.assertIn("not to skip", notes)

    def test_untested_method_is_not_called_passed(self):
        out = likely.build("FIXTURE", 2027, self.root)
        self.assertEqual(out["status"], "not tested yet")
        self.assertIn("hasn't been run", " ".join(out["notes"]))

    def finished(self, mine, practice_passed=True):
        """A made-up fair test result, with the tested method scoring `mine`."""
        passed = practice_passed and mine <= 200
        out = {"practice": {"method": "learned", "passed": practice_passed}, "passed": passed, "method": "learned" if passed else "how_often",
               "locked": {"mine": mine, "how_often": 200, "topic_only": 190, "same_for_all": 185}}
        path = self.root / "log/FIXTURE/type_final_check.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(out))

    def test_a_failed_fair_test_shows_the_tested_methods_own_score(self):
        self.finished(mine=625)
        for year in (2024, 2027):
            notes = " ".join(likely.build("FIXTURE", year, self.root)["notes"])
            self.assertIn("625", notes)
            self.assertIn("did not pass", notes)

    def test_plain_counts_say_how_their_high_chances_held_up(self):
        run_type_check("FIXTURE", self.root)
        path = self.root / "log/FIXTURE/type_final_check.json"
        final = json.loads(path.read_text())
        final["locked_record"]["how_often"] = {"shown": 30, "appeared": 11.75, "expected": 13.3, "by_chance": 7.0, "stated": [
            {"said": 0.3, "happened": 0.3, "cases": 50}, {"said": 0.45, "happened": 0.4, "cases": 30}, {"said": 0.7, "happened": 0.2, "cases": 10}]}
        path.write_text(json.dumps(final))
        notes = " ".join(likely.build("FIXTURE", 2027, self.root)["notes"])
        self.assertIn("chances of 40% or more came true 35% of the time", notes)
        self.assertIn("11.8 of the plain count's 30 likeliest types appeared per paper; 30 picked at random would give 7.0", notes)

    def test_passing_does_not_hide_a_simple_guess_that_did_as_well(self):
        self.finished(mine=188)
        notes = " ".join(likely.build("FIXTURE", 2027, self.root)["notes"])
        self.assertIn("did not beat the same chance for every type", notes)
        self.finished(mine=180)
        self.assertIn("beat all three", " ".join(likely.build("FIXTURE", 2027, self.root)["notes"]))

    def test_a_sealed_list_can_be_scored_once_the_paper_is_added(self):
        self.finished(mine=180)
        sealed = likely.build("FIXTURE", 2027, self.root)
        make_types(self.root, years=range(2007, 2028))
        self.assertEqual(likely.compare(sealed, self.root)["sets"], 1)
        self.assertEqual(set(likely.score(sealed, self.root)), {"this list", "how_often", "topic_only", "same_for_all"})
        self.assertEqual(likely.build("FIXTURE", 2028, self.root)["years_used"], [2007, 2027])

    def test_loose_audit_marks_and_repeated_rows_are_caught(self):
        rows = [(r["q"], "none", "no") for r in types.read_rows(self.folder / "audit.csv")]
        write(self.folder / "audit.csv", ("q", "type", "accepted"), rows)
        self.assertIn("audit", " ".join(check_types("FIXTURE", self.root / "data")))
        make_types(self.root)
        with (self.folder / "final.csv").open("a") as f:
            f.write("1,none\n")
        self.assertIn("repeats", " ".join(check_types("FIXTURE", self.root / "data")))


if __name__ == "__main__":
    unittest.main()
