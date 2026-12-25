import csv
import shutil
import tempfile
import unittest
from pathlib import Path

from gate.data import Question, agreement, audit_sample, check_folder, check_paper, load_topics, merge, merge_folder, read_labels

TOPICS = {
    "subjects": {"os": "Operating Systems", "db": "Databases", "other": "Outside the topic list"},
    "topics": [{"id": i, "name": i, "definition": "", "status": "kept"}
               for i in ("os.memory", "os.sync", "db.er", "other")],
}
META = {"questions": 3, "total_marks": 5, "ga_marks": 0, "pages": [1, 4]}


def rows(*items):
    return [Question(str(q), page, marks, topic) for q, page, marks, topic in items]


def write(path, header, body):
    with path.open("w", newline="") as f:
        csv.writer(f).writerows([header, *body])


ROWS = rows((1, 1, 1, "os.memory"), (2, 2, 2, "os.sync"), (3, 3, 2, "db.er"))


class CheckPaper(unittest.TestCase):
    def test_valid_paper_has_no_problems(self):
        self.assertEqual(check_paper(META, ROWS, TOPICS, None), [])

    def test_reports_wrong_total(self):
        wrong = rows((1, 1, 1, "os.memory"), (2, 2, 1, "os.sync"), (3, 3, 2, "db.er"))
        self.assertIn("marks add up to 4, paper states 5", check_paper(META, wrong, TOPICS, None))

    def test_reports_missing_question(self):
        self.assertIn("2 questions, paper states 3", check_paper(META, ROWS[:2], TOPICS, None))

    def test_marks_must_match_official_key_even_if_total_is_right(self):
        self.assertIn("Q1 marked 1, official key says 2",
                      check_paper(META, ROWS, TOPICS, {"1": 2, "2": 1, "3": 2}))

    def test_question_numbers_must_match_official_key(self):
        self.assertIn("question numbers differ from the official key: 3, 4",
                      check_paper(META, ROWS, TOPICS, {"1": 1, "2": 2, "4": 2}))

    def test_unknown_topic_missing_page_and_duplicate_question_are_reported(self):
        faults = rows((1, 1, 1, "os.made-up"), (2, 0, 2, "os.sync"), (2, 3, 2, "db.er"))
        self.assertEqual(len(check_paper(META, faults, TOPICS, None)), 3)

    def test_aptitude_marks_must_match(self):
        meta = {**META, "ga_marks": 2}
        self.assertIn("aptitude marks add up to 0, paper states 2", check_paper(meta, ROWS, TOPICS, None))


class Passes(unittest.TestCase):
    def test_agreement_separates_subject_from_topic(self):
        other = rows((1, 1, 1, "os.sync"), (2, 2, 2, "os.sync"), (3, 3, 2, "db.er"))
        self.assertEqual(agreement(ROWS, other), (1.0, 2 / 3))

    def test_agreement_refuses_passes_with_different_questions(self):
        with self.assertRaises(ValueError):
            agreement(ROWS, ROWS[:2])

    def test_merge_uses_third_pass_then_asks_user(self):
        second = rows((1, 1, 1, "os.memory"), (2, 2, 2, "os.memory"), (3, 3, 2, "db.er"))
        third_agrees = rows((2, 2, 2, "os.memory"))
        third_differs = rows((2, 2, 2, "db.er"))
        final, undecided = merge(ROWS, second, third_agrees)
        self.assertEqual((final[1].topic, undecided), ("os.memory", []))
        self.assertEqual(merge(ROWS, second, third_differs)[1], ["2"])
        self.assertEqual(merge(ROWS, second)[1], ["2"])


class Files(unittest.TestCase):
    def test_read_labels_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "pass1.csv"
            write(path, ("q", "page", "marks", "topic"), [("GA1", "2", "1", "ga")])
            self.assertEqual(read_labels(path), [Question("GA1", 2, 1.0, "ga")])

    def folder(self, second=ROWS, audit=10, wrong=0):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d)
        for name, labels in (("pass1", ROWS), ("pass2", second), ("final", ROWS)):
            write(d / f"{name}.csv", ("q", "page", "marks", "topic"), [(r.q, r.page, r.marks, r.topic) for r in labels])
        write(d / "key.csv", ("q", "marks"), [(r.q, r.marks) for r in ROWS])
        write(d / "audit.csv", ("q", "confirmed_by", "ok"), [(n, "x", "yes") for n in range(audit)] + [(n, "x", "no") for n in range(wrong)])
        return d

    def test_complete_folder_passes(self):
        self.assertEqual(check_folder(self.folder(), META, TOPICS), [])

    def test_low_agreement_blocks_a_paper(self):
        second = rows((1, 1, 1, "db.er"), (2, 2, 2, "os.sync"), (3, 3, 2, "db.er"))
        self.assertEqual(len(check_folder(self.folder(second), META, TOPICS)), 2)

    def test_short_or_failed_audit_blocks_a_paper(self):
        for d in (self.folder(audit=9), self.folder(audit=10, wrong=1)):
            self.assertEqual(check_folder(d, META, TOPICS), ["needs 10 audited questions with no errors"])

    def test_missing_files_are_named(self):
        d = self.folder()
        (d / "audit.csv").unlink()
        self.assertEqual(check_folder(d, META, TOPICS), ["missing audit.csv"])

    def test_merge_folder_writes_final_only_when_every_question_is_settled(self):
        d = self.folder(rows((1, 1, 1, "os.memory"), (2, 2, 2, "os.memory"), (3, 3, 2, "db.er")))
        (d / "final.csv").unlink()
        self.assertEqual(merge_folder(d), ["2"])
        self.assertFalse((d / "final.csv").exists())
        write(d / "pass3.csv", ("q", "page", "marks", "topic"), [(2, 2, 2, "os.memory")])
        self.assertEqual(merge_folder(d), [])
        self.assertEqual([r.topic for r in read_labels(d / "final.csv")], ["os.memory", "os.memory", "db.er"])

    def test_audit_sample_is_ten_core_questions_and_repeatable(self):
        labels = rows(*[(f"GA{n}", 1, 1, "ga") for n in range(1, 11)], *[(n, 1, 1, "os.sync") for n in range(1, 56)])
        sample = audit_sample("2014-1", labels)
        self.assertEqual((len(set(sample)), sample), (10, audit_sample("2014-1", labels)))
        self.assertFalse(any(q.startswith("GA") for q in sample))
        self.assertNotEqual(sample, audit_sample("2014-2", labels))

    def test_real_topic_list_loads(self):
        topics = load_topics("CS")
        ids = [t["id"] for t in topics["topics"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(i.split(".")[0] in topics["subjects"] for i in ids))


if __name__ == "__main__":
    unittest.main()
