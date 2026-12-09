import importlib.util
import io
import json
import re
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "plugin"

spec = importlib.util.spec_from_file_location("match", ROOT / "skills" / "jobs-match" / "match.py")
match = importlib.util.module_from_spec(spec)
spec.loader.exec_module(match)

CANDIDATE = {"java": 1, "spring boot": 1, "aws": 1, "docker": 1}
LEVELS = ["Advanced", "Proficient", "Practical"]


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
        self.assertEqual(match.candidate_skills(resume, LEVELS), {"java": 1, "spring boot": 1, "azure": 0.5})

    def test_low_levels(self):
        self.assertEqual(match.low_levels(LEVELS), {"practical"})
        self.assertEqual(match.low_levels(["A", "B", "C", "D"]), {"c", "d"})
        self.assertEqual(match.low_levels(["A", "B"]), {"b"})
        self.assertEqual(match.low_levels(["A"]), set())

    def test_highest_level_wins(self):
        resume = {"skills": [{"level": "Practical", "keywords": ["Java"]}, {"level": "Proficient", "keywords": ["java"]},
                             {"level": "Unknown", "keywords": ["Go"]}]}
        self.assertEqual(match.candidate_skills(resume, LEVELS), {"java": 1, "go": 1})

    def test_low_level_counts_half(self):
        candidate = {"java": 1, "azure": 0.5}
        self.assertEqual(match.match(job(["Java", "Azure"]), candidate), 75)
        self.assertEqual(match.match(job(["Java"], ["Azure"]), candidate), 110)


class MainTest(unittest.TestCase):
    def run_main(self, resume_text, jobs, locale_text="skill-levels: [Advanced, Proficient, Practical]\n"):
        with tempfile.TemporaryDirectory() as tmp:
            resume = Path(tmp) / "resume.yaml"
            resume.write_text(resume_text, encoding="utf-8")
            locale = Path(tmp) / "en.yaml"
            locale.write_text(locale_text, encoding="utf-8")
            jobs_file = Path(tmp) / "jobs.json"
            jobs_file.write_text(json.dumps(jobs), encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                code = match.main([str(resume), str(jobs_file), "--locale", str(locale)])
        return code, out.getvalue()

    def test_output(self):
        resume = "skills:\n  - name: Backend\n    keywords: [Java, Spring Boot]\n"
        code, out = self.run_main(resume, [job(["Java", "Go"]), {"url": "https://x/2", "required_skills": []}])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), [{"url": "https://x/1", "match": 50}, {"url": "https://x/2", "match": None}])

    def test_output_low_level(self):
        resume = "skills:\n  - level: Advanced\n    keywords: [Java]\n  - level: Practical\n    keywords: [Go]\n"
        code, out = self.run_main(resume, [job(["Java", "Go"])])
        self.assertEqual(json.loads(out), [{"url": "https://x/1", "match": 75}])

    def test_resume_without_skills(self):
        self.assertEqual(self.run_main("basics:\n  name: A\n", [job(["Java"])])[0], 1)

    def test_locale_without_levels(self):
        resume = "skills:\n  - keywords: [Java]\n"
        self.assertEqual(self.run_main(resume, [job(["Java"])], "code: en\n")[0], 1)

    def test_real_locale_levels(self):
        en = match.parse_yaml(ROOT / "skills" / "resume-build" / "locales" / "en.yaml")
        self.assertEqual(match.low_levels(en["skill-levels"]), {"practical"})


class StoreFieldsTest(unittest.TestCase):
    def test_fields_in_store(self):
        store = (ROOT / "stores" / "STORE.md").read_text(encoding="utf-8")
        section = store.split("### Job", 1)[1].split("###", 1)[0]
        self.assertLessEqual(set(match.JOB_FIELDS), set(re.findall(r"^\| `(\w+)`", section, re.M)))


if __name__ == "__main__":
    unittest.main()
