import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

import app
import likely
from gate import questions
from gate.data import read_rows
from gate.rules import run_final_check
from predict import build_forecast, seal
from tests.fixtures import make_exam, write
from tests.test_types import TYPES, make_types


class Page(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        make_exam(self.root / "data", exam="TOP", judged_by="topic")
        server = app.make_server(0, self.root)
        threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.base = f"http://127.0.0.1:{server.server_port}"

    def get(self, path, **headers):
        try:
            with urlopen(Request(self.base + path, headers=headers)) as r:
                return r.status, r.read().decode()
        except HTTPError as e:
            return e.code, e.read().decode()

    def test_page_loads_nothing_from_the_internet(self):
        status, html = self.get("/")
        self.assertEqual(status, 200)
        self.assertNotIn("http://", html)
        self.assertNotIn("https://", html)

    def test_years_open_as_the_final_check_allows(self):
        years = lambda: json.loads(self.get("/api/exams")[1])[0]["years"]
        self.assertEqual(years(), [2027, *range(2022, 2007, -1)])
        run_final_check("TOP", self.root)
        self.assertEqual(years(), list(range(2027, 2007, -1)))

    def test_past_forecast_is_the_one_predict_makes(self):
        run_final_check("TOP", self.root)
        out = json.loads(self.get("/api/forecast?exam=TOP&year=2024")[1])
        self.assertEqual({k: out[k] for k in ("subjects", "topics", "years_used")},
                         {k: v for k, v in build_forecast("TOP", 2024, self.root).items() if k in ("subjects", "topics", "years_used")})
        self.assertTrue(out["can_compare"])

    def test_forecasting_does_not_open_the_real_paper(self):
        run_final_check("TOP", self.root)
        with patch("app.compare") as real:
            self.get("/api/forecast?exam=TOP&year=2024")
        real.assert_not_called()

    def test_comparison_returns_real_marks(self):
        out = json.loads(self.get("/api/compare?exam=TOP&year=2020")[1])
        self.assertAlmostEqual(sum(out["topics"].values()), 85)

    def test_sealed_forecast_is_shown_instead_of_a_new_one(self):
        run_final_check("TOP", self.root)
        sealed = {**build_forecast("TOP", 2027, self.root), "sealed": "2026-12-25", "notes": ["the sealed one"]}
        seal(sealed, self.root / "forecasts/TOP-2027.json")
        out = json.loads(self.get("/api/forecast?exam=TOP&year=2027")[1])
        self.assertEqual((out["notes"], out["can_compare"]), (["the sealed one"], False))

    def test_exam_without_types_has_no_likely_questions(self):
        self.assertIsNone(json.loads(self.get("/api/forecast?exam=TOP&year=2020")[1])["likely"])

    def test_likely_questions_come_with_the_forecast_and_the_comparison(self):
        make_types(self.root, exam="KINDS")
        out = json.loads(self.get("/api/forecast?exam=KINDS&year=2020")[1])
        self.assertEqual(out["likely"]["types"], likely.build("KINDS", 2020, self.root)["types"])
        real = json.loads(self.get("/api/compare?exam=KINDS&year=2020")[1])
        self.assertEqual(real["likely"]["appeared"]["a.one.x"], 0)

    def test_locked_likely_questions_do_not_hide_the_marks(self):
        make_types(self.root, exam="KINDS")
        run_final_check("KINDS", self.root)
        for call in ("forecast", "compare"):
            status, body = self.get(f"/api/{call}?exam=KINDS&year=2024")
            self.assertEqual(status, 200)
            self.assertIn("locked", json.loads(body)["likely"]["error"])

    def test_sealed_likely_questions_are_shown(self):
        make_types(self.root, exam="KINDS")
        seal({**likely.build("KINDS", 2027, self.root), "notes": ["sealed list"]}, self.root / "forecasts/KINDS-2027-likely.json")
        self.assertEqual(json.loads(self.get("/api/forecast?exam=KINDS&year=2027")[1])["likely"]["notes"], ["sealed list"])

    def test_a_damaged_sealed_list_does_not_hide_the_marks(self):
        make_types(self.root, exam="KINDS")
        path = self.root / "forecasts/KINDS-2027-likely.json"
        seal(likely.build("KINDS", 2027, self.root), path)
        text = path.read_text()
        for damage in (lambda: path.write_text(text + " "), path.unlink):
            damage()
            status, body = self.get("/api/forecast?exam=KINDS&year=2027")
            self.assertEqual(status, 200)
            self.assertIn("error", json.loads(body)["likely"])

    def make_patterns(self):
        make_types(self.root, exam="KINDS")
        for pid in json.loads((self.root / "data/KINDS/papers.json").read_text()):
            folder = self.root / "data/KINDS/types" / pid
            write(folder / "patterns.csv", ("q", "pattern"), [(r["q"], "none" if r["type"] == "none" else r["type"] + ".p") for r in read_rows(folder / "final.csv")])
        (self.root / "data/KINDS/patterns.json").write_text(json.dumps({"patterns": [{"id": t + ".p", "name": f"about {t}"} for t in TYPES]}))

    def test_predicted_questions_come_with_the_forecast_and_the_comparison(self):
        self.assertIsNone(json.loads(self.get("/api/forecast?exam=TOP&year=2020")[1])["asked"])
        self.make_patterns()
        self.assertIn("test", json.loads(self.get("/api/forecast?exam=KINDS&year=2020")[1])["asked"]["error"])
        questions.run_final_check("KINDS", self.root)
        made = json.loads(self.get("/api/forecast?exam=KINDS&year=2020")[1])["asked"]
        self.assertEqual(made, questions.build("KINDS", 2020, self.root))
        self.assertEqual(len(json.loads(self.get("/api/compare?exam=KINDS&year=2020")[1])["asked"]["questions"]), len(made["questions"]))

    def test_sealed_predicted_questions_are_shown_and_a_damaged_one_is_not(self):
        self.make_patterns()
        questions.run_final_check("KINDS", self.root)
        path = self.root / "forecasts/KINDS-2027-questions.json"
        seal({**questions.build("KINDS", 2027, self.root), "notes": ["sealed questions"]}, path)
        ask = lambda: json.loads(self.get("/api/forecast?exam=KINDS&year=2027")[1])["asked"]
        self.assertEqual(ask()["notes"], ["sealed questions"])
        path.write_text(path.read_text() + " ")
        self.assertIn("error", ask())

    def test_bad_requests_get_a_plain_reason(self):
        for path in ("/api/forecast?exam=TOP&year=2024", "/api/forecast?exam=TOP&year=soon", "/api/forecast?exam=../TOP&year=2020",
                     "/api/forecast", "/api/compare?exam=TOP&year=2027", "/api/compare?exam=TOP&year=2024"):
            status, body = self.get(path)
            self.assertEqual(status, 400, path)
            self.assertTrue(json.loads(body)["error"])
        self.assertEqual(self.get("/data/TOP/papers.json")[0], 404)

    def test_unexpected_errors_are_answered_not_dropped(self):
        with patch("app.build_forecast", side_effect=KeyError("marks")):
            status, body = self.get("/api/forecast?exam=TOP&year=2020")
        self.assertEqual(status, 500)
        self.assertIn("Something went wrong", json.loads(body)["error"])

    def test_starting_twice_opens_the_page_already_running(self):
        port = int(self.base.rsplit(":", 1)[1])
        with patch("app.webbrowser.open") as opened, patch("builtins.print"):
            app.main(port)
        opened.assert_called_once_with(self.base)

    def test_other_websites_cannot_use_it(self):
        self.assertEqual(self.get("/api/exams", Host="evil.example")[0], 403)


if __name__ == "__main__":
    unittest.main()
