import importlib.util
import io
import json
import re
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

spec = importlib.util.spec_from_file_location("match", ROOT / "skills" / "jobs-match" / "match.py")
match = importlib.util.module_from_spec(spec)
spec.loader.exec_module(match)

CANDIDATE = {"java", "spring boot", "aws", "docker"}


def job(required, additional=()):
    return {"url": "https://x/1", "required_skills": list(required), "additional_skills": list(additional)}


class MatchTest(unittest.TestCase):
    def test_all_required(self):
        self.assertEqual(match.match(job(["Java", "AWS"]), CANDIDATE), 100)

    def test_none(self):
        self.assertEqual(match.match(job(["Go", "Rust"], ["Kafka"]), CANDIDATE), 0)

    def test_partial(self):
        self.assertEqual(match.match(job(["Java", "Go", "Rust"]), CANDIDATE), 33)

    def test_additional_adds_over_100(self):
        self.assertEqual(match.match(job(["Java"], ["Docker", "Kafka"]), CANDIDATE), 110)

    def test_only_additional(self):
        self.assertEqual(match.match(job([], ["Docker", "Kafka"]), CANDIDATE), 10)

    def test_no_skills(self):
        self.assertIsNone(match.match(job([]), CANDIDATE))
        self.assertIsNone(match.match({"url": "https://x/1"}, CANDIDATE))

    def test_additional_at_most_20(self):
        self.assertEqual(match.match(job(["Java"], ["Docker", "AWS"]), CANDIDATE), 120)

    def test_case_and_whitespace(self):
        self.assertEqual(match.match(job(["JAVA", " spring  boot ", "Aws"]), CANDIDATE), 100)

    def test_duplicates_count_once(self):
        self.assertEqual(match.match(job(["Java", "java", "Go"]), CANDIDATE), 50)

    def test_candidate_skills_all_levels(self):
        resume = {"skills": [{"name": "Backend", "level": "Advanced", "keywords": ["Java", "Spring  Boot"]},
                             {"name": "Cloud", "level": "Practical", "keywords": ["Azure"]},
                             {"name": "Empty"}]}
        self.assertEqual(match.candidate_skills(resume), {"java", "spring boot", "azure"})


class MainTest(unittest.TestCase):
    def run_main(self, resume_text, jobs):
        with tempfile.TemporaryDirectory() as tmp:
            resume = Path(tmp) / "resume.yaml"
            resume.write_text(resume_text, encoding="utf-8")
            jobs_file = Path(tmp) / "jobs.json"
            jobs_file.write_text(json.dumps(jobs), encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                code = match.main([str(resume), str(jobs_file)])
        return code, out.getvalue()

    def test_output(self):
        resume = "skills:\n  - name: Backend\n    keywords: [Java, Spring Boot]\n"
        code, out = self.run_main(resume, [job(["Java", "Go"]), {"url": "https://x/2", "required_skills": []}])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), [{"url": "https://x/1", "match": 50}, {"url": "https://x/2", "match": None}])

    def test_resume_without_skills(self):
        self.assertEqual(self.run_main("basics:\n  name: A\n", [job(["Java"])])[0], 1)


class StoreFieldsTest(unittest.TestCase):
    def test_fields_in_store(self):
        store = (ROOT / "stores" / "STORE.md").read_text(encoding="utf-8")
        section = store.split("### Job", 1)[1].split("###", 1)[0]
        self.assertLessEqual(set(match.JOB_FIELDS), set(re.findall(r"^\| `(\w+)`", section, re.M)))


if __name__ == "__main__":
    unittest.main()
