import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import numpy as np

import evaluate
import predict
from evaluate import score_forecast
from gate.data import load_topics, load_years, read_labels
from gate.rules import run_final_check
from predict import apply_syllabus, build_forecast, check_forecast, equal_marks, render, seal, split_topics, verify_seal
from tests.fixtures import make_exam

REPO = Path(predict.__file__).parent
KEPT, REMOVED, NEW = ({"id": s, "status": s} for s in ("kept", "removed", "new"))


class Shares(unittest.TestCase):
    def test_removed_topic_gets_zero_new_topic_gets_one(self):
        np.testing.assert_allclose(apply_syllabus(np.array([40., 60., 0.]), [KEPT, REMOVED, NEW]), [99, 0, 1])

    def test_topics_add_up_to_their_subject(self):
        out = split_topics(np.array([30., 70.]), np.array([10., 10., 0.]), [0, 0, 1])
        np.testing.assert_allclose(out, [15, 15, 70])


    def test_equal_marks_skips_other(self):
        np.testing.assert_allclose(equal_marks(["os", "db", "other"]), [50, 50, 0])


class Sealing(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "forecasts" / "X-2027.json"

    def test_sealed_forecast_cannot_be_replaced(self):
        seal({"a": 1}, self.path)
        with self.assertRaises(FileExistsError):
            seal({"a": 2}, self.path)
        self.assertEqual(verify_seal(self.path), {"a": 1})

    def test_forecast_changed_after_sealing_is_refused(self):
        seal({"a": 1}, self.path)
        self.path.write_text(self.path.read_text().replace("1", "2"))
        with self.assertRaisesRegex(SystemExit, "changed after it was sealed"):
            verify_seal(self.path)

    def test_deleting_the_forecast_does_not_allow_a_new_seal(self):
        seal({"a": 1}, self.path)
        self.path.unlink()
        with self.assertRaises(FileExistsError):
            seal({"a": 2}, self.path)


class Forecast(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        make_exam(self.root / "data")

    def test_forecast_fills_85_marks_and_topics_match_subjects(self):
        f = build_forecast("FIXTURE", 2027, self.root)
        self.assertAlmostEqual(sum(s["marks"] for s in f["subjects"]), 85, places=1)
        for s in f["subjects"]:
            self.assertAlmostEqual(s["marks"], sum(t["marks"] for t in f["topics"] if t["id"].split(".")[0] == s["id"]), places=1)
            self.assertTrue(s["low"] <= s["marks"] <= s["high"])
        self.assertEqual(next(t for t in f["topics"] if t["id"] == "a.two")["marks"], 0)

    def test_locked_years_are_used_only_after_the_final_check(self):
        self.assertEqual(build_forecast("FIXTURE", 2027, self.root)["years_used"], [2007, 2022])
        run_final_check("FIXTURE", self.root)
        self.assertEqual(build_forecast("FIXTURE", 2027, self.root)["years_used"], [2007, 2026])

    def test_failed_stage_1_is_said_out_loud(self):
        run_final_check("FIXTURE", self.root)
        path = self.root / "log/FIXTURE/final_check.json"
        saved = json.loads(path.read_text())
        saved["stage1"]["passed"], saved["method"] = False, "simple"
        path.write_text(json.dumps(saved))
        f = build_forecast("FIXTURE", 2027, self.root)
        self.assertEqual((f["status"], f["method"]), ("did not pass", saved["simple"]))
        self.assertIn("did not pass", render(f))

    def test_forecast_says_when_the_simple_average_made_it(self):
        run_final_check("FIXTURE", self.root)
        path = self.root / "log/FIXTURE/final_check.json"
        saved = json.loads(path.read_text())
        saved["stage1"]["passed"] = True
        for method, said in (("simple", True), ("blend", False)):
            path.write_text(json.dumps({**saved, "method": method}))
            self.assertEqual("a simpler method on 2023-2026" in render(build_forecast("FIXTURE", 2027, self.root)), said)

    def test_track_record_shows_the_equal_marks_baseline(self):
        f = build_forecast("FIXTURE", 2027, self.root)
        self.assertGreater(f["record"]["equal_marks"], 0)
        self.assertGreater(f["record"]["topics_equal"], 0)
        self.assertIn(f"equal marks for every subject: {f['record']['equal_marks']:.1f}", render(f))
        self.assertIn(f"equal marks for every topic: {f['record']['topics_equal']:.1f}", render(f))

    def test_a_perfect_topic_forecast_scores_zero(self):
        names, papers = load_years("FIXTURE", "topic", 2022, 2022, self.root / "data")
        real = {"topics": [{"id": n, "marks": m} for n, m in zip(names, papers[2022][0])]}
        self.assertAlmostEqual(score_forecast(real, "FIXTURE", 2022, self.root, "topic"), 0)
        real["topics"].reverse()
        self.assertAlmostEqual(score_forecast(real, "FIXTURE", 2022, self.root, "topic"), 0)

    def test_a_year_with_three_papers_counts_once(self):
        before = build_forecast("FIXTURE", 2027, self.root)["record"]
        exam = self.root / "data/FIXTURE"
        metas = json.loads((exam / "papers.json").read_text())
        for copy in ("2021-2", "2021-3"):
            shutil.copytree(exam / "labels/2021-1", exam / "labels" / copy)
            metas[copy] = metas["2021-1"]
        (exam / "papers.json").write_text(json.dumps(metas))
        after = build_forecast("FIXTURE", 2027, self.root)["record"]
        for key in ("misplaced", "equal_marks", "topics_misplaced", "topics_equal"):
            self.assertAlmostEqual(before[key], after[key], msg=key)

    def test_forecast_says_when_it_does_not_beat_equal_marks(self):
        for better, said in ((True, False), (False, True)):
            with patch("predict.beats", return_value=better):
                out = render(build_forecast("FIXTURE", 2027, self.root))
            self.assertEqual("not reliably better than giving every subject equal marks" in out, said)

    def test_pass_is_credited_to_the_blend_only(self):
        run_final_check("FIXTURE", self.root)
        path = self.root / "log/FIXTURE/final_check.json"
        saved = json.loads(path.read_text())
        saved["stage1"]["passed"], saved["method"] = True, "simple"
        path.write_text(json.dumps(saved))
        out = render(build_forecast("FIXTURE", 2027, self.root))
        self.assertNotIn("passed stage 1", out.splitlines()[0])
        self.assertIn("The contest blend passed stage 1", out)

    def test_only_complete_forecasts_pass_the_check(self):
        listing = load_topics("FIXTURE", self.root / "data")
        good = build_forecast("FIXTURE", 2027, self.root)
        self.assertEqual(check_forecast(good, listing), [])
        short = {**good, "subjects": good["subjects"][:-1]}
        heavy = {**good, "subjects": [{**x, "marks": x["marks"] + 1} for x in good["subjects"]]}
        moved = {**good, "topics": [{**t, "marks": 0} for t in good["topics"]]}
        negative = {**good, "topics": [{**t, "marks": -1} for t in good["topics"]]}
        blank = {**good, "subjects": [{**x, "marks": None} for x in good["subjects"]]}
        for bad in (short, heavy, moved, negative, blank, {}):
            self.assertTrue(check_forecast(bad, listing))

    def test_one_bad_file_does_not_stop_the_others_being_scored(self):
        good = build_forecast("FIXTURE", 2027, self.root)
        seal(good, self.root / "forecasts/FIXTURE-2026.json")
        seal({**good, "subjects": good["subjects"][:-1]}, self.root / "forecasts/FIXTURE-2026-claude.json")
        out = io.StringIO()
        with redirect_stdout(out):
            evaluate.score("FIXTURE", "2026", self.root)
        self.assertIn("FIXTURE-2026-claude: can't be scored", out.getvalue())
        self.assertRegex(out.getvalue(), r"FIXTURE-2026: \d")

    def test_score_compares_a_forecast_with_the_real_paper(self):
        run_final_check("FIXTURE", self.root)
        f = build_forecast("FIXTURE", 2027, self.root)
        make_exam(self.root / "data", range(2007, 2028))  # 2027 is now out: a 40, b 60
        a = sum(s["marks"] for s in f["subjects"] if s["id"] == "a") / 85 * 100
        self.assertAlmostEqual(score_forecast(f, "FIXTURE", 2027, self.root), abs(a - 40), places=1)


class Replay(unittest.TestCase):
    """Forecasts for years whose paper already exists."""
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for exam, by in (("SUB", "subject"), ("TOP", "topic")):
            make_exam(self.root / "data", exam=exam, judged_by=by)
            run_final_check(exam, self.root)

    def test_topic_exam_forecast_is_complete(self):
        f = build_forecast("TOP", 2027, self.root)
        self.assertEqual(check_forecast(f, load_topics("TOP", self.root / "data")), [])
        self.assertIsNotNone(f["subjects"][0]["low"])

    def test_the_year_itself_and_later_years_are_never_read(self):
        for exam in ("SUB", "TOP"):
            with patch("gate.data.read_labels", side_effect=read_labels) as reader:
                f = build_forecast(exam, 2024, self.root)
            years = {int(call.args[0].parent.name[:4]) for call in reader.call_args_list}
            self.assertEqual((max(years), f["years_used"]), (2023, [2007, 2023]))
            for later in (self.root / "data" / exam / "labels").glob("202[456]-1"):
                shutil.rmtree(later)
            self.assertEqual(build_forecast(exam, 2024, self.root), f)

    def test_second_year_works_from_one_paper(self):
        f = build_forecast("TOP", 2008, self.root)
        self.assertEqual((f["years_used"], f["record"], f["subjects"][0]["low"]), ([2007, 2007], None, None))
        self.assertIn("2008", render(f))

    def test_tuning_years_are_called_unfair(self):
        self.assertIn("not a fair test", render(build_forecast("TOP", 2020, self.root)))
        self.assertNotIn("not a fair test", render(build_forecast("TOP", 2024, self.root)))

    def test_locked_years_stay_locked_until_the_final_check(self):
        (self.root / "log/TOP/final_check.json").unlink()
        with self.assertRaisesRegex(ValueError, "locked"):
            build_forecast("TOP", 2024, self.root)
        self.assertEqual(build_forecast("TOP", 2020, self.root)["years_used"], [2007, 2019])

    def edit_final(self, stage1_passed, **changes):
        path = self.root / "log/TOP/final_check.json"
        final = json.loads(path.read_text())
        final["stage1"]["passed"] = stage1_passed
        path.write_text(json.dumps(final | changes))

    def test_replay_ignores_what_the_locked_years_decided(self):
        self.edit_final(True, method="simple", simple="recent")
        self.assertEqual(build_forecast("TOP", 2024, self.root)["method"], "blend")
        self.edit_final(False, method="simple", simple="average")
        with patch("predict.simple_name", return_value="recent"):  # what the practice years say
            self.assertEqual(build_forecast("TOP", 2024, self.root)["method"], "recent")

    def test_2027_syllabus_is_not_applied_to_past_years(self):
        with patch("predict.apply_syllabus", side_effect=predict.apply_syllabus) as adjust:
            build_forecast("TOP", 2024, self.root)
            adjust.assert_not_called()
            build_forecast("TOP", 2027, self.root)
            adjust.assert_called_once()

    def test_failed_stage_1_is_said_and_nothing_false_is_added(self):
        self.edit_final(False, method="simple", blend_loss=1.0, simple_loss=2.0)
        for year in (2024, 2027):
            text = render(build_forecast("TOP", year, self.root))
            self.assertIn("did not pass stage 1 on 2008-2022, so this forecast is", text)
            self.assertNotIn("reliably beat", text)
        (self.root / "log/TOP/final_check.json").unlink()
        with patch("predict.practice_verdict", return_value={"passed": False}):
            self.assertIn("did not pass stage 1", render(build_forecast("TOP", 2027, self.root)))

    def test_fair_result_and_topic_list_limit_are_shown(self):
        self.edit_final(True, method="blend", blend_loss=12.34, last_year_loss=23.45, equal_loss=34.56, coverage=0.706)
        now, past = (render(build_forecast("TOP", y, self.root)) for y in (2027, 2024))
        for number in ("12.3", "23.4", "34.6", "2023-2026", "right 71% of the time"):
            self.assertIn(number, now)
        self.assertNotIn("12.3 of 100", past)
        self.assertIn("topic list was written in 2026", past)

    def test_weak_topic_record_is_said(self):
        with patch("predict.beats", return_value=False):
            self.assertIn("By topic, this method's past forecasts were not reliably better", render(build_forecast("TOP", 2027, self.root)))

    def test_first_year_and_far_future_are_refused(self):
        for year in (2006, 2007, 2028):
            with self.assertRaises(ValueError):
                build_forecast("TOP", year, self.root)

    def test_compare_shows_the_real_marks_and_simple_forecasts(self):
        c = evaluate.compare(build_forecast("TOP", 2024, self.root), "TOP", 2024, self.root)
        self.assertAlmostEqual(sum(c["subjects"].values()), 85)
        self.assertEqual({m["name"] for m in c["missed"]}, {"this forecast", "copying last year", "equal marks for all"})
        self.assertAlmostEqual(c["subjects"]["a"], 51)  # 6 of 10 marks, on an 85-mark scale


class CommandLine(unittest.TestCase):
    def cli(self, *args):
        return subprocess.run([sys.executable, REPO / "predict.py", *args], capture_output=True, text=True)

    def test_unknown_exam_or_year_is_refused(self):
        for args in (["EC", "2027"], ["NEET", "2027"], ["CS", "2031"], ["CS", "soon"], ["../CS", "2027"]):
            run = self.cli(*args)
            self.assertNotEqual(run.returncode, 0)
            self.assertIn("I can't forecast this yet", run.stdout)
            self.assertEqual(run.stderr, "")

    def test_scoring_before_the_papers_are_out_says_so(self):
        run = subprocess.run([sys.executable, REPO / "evaluate.py", "score", "CS", "2031"], capture_output=True, text=True)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("no labelled 2031 papers yet", run.stderr)
        self.assertNotIn("Traceback", run.stderr)

    def test_a_year_has_one_spelling(self):
        self.assertIn("fingerprint c41caf54", self.cli("CS", "02027").stdout)

    def test_claudes_forecast_for_a_paper_already_out_is_refused(self):
        self.assertIn("already out", self.cli("CS", "2024", "--seal-claude", "no-such-draft.json").stdout)

    def test_no_arguments_shows_usage(self):
        self.assertIn("predict.py CS 2027", self.cli().stdout)


if __name__ == "__main__":
    unittest.main()
