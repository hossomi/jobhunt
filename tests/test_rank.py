import importlib.util
import io
import json
import re
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "plugin"

spec = importlib.util.spec_from_file_location("rank", ROOT / "skills" / "jobs-skills" / "rank.py")
rank = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rank)


def job(skills, company="Acme", status="new"):
    return {"company": company, "status": status, "required_skills": skills}


class RankTest(unittest.TestCase):
    def test_percentages_and_order(self):
        records = rank.rank([job(["Java", "AWS"]), job(["Java"]), job(["Go", "Java"]), job(["AWS"])])
        self.assertEqual(records, [
            {"skill": "Java", "rank": 1, "jobs": 75},
            {"skill": "AWS", "rank": 2, "jobs": 50},
            {"skill": "Go", "rank": 3, "jobs": 25},
        ])

    def test_ties_share_rank(self):
        records = rank.rank([job(["Kotlin", "Java", "Go"]), job(["Java", "Kotlin"]), job(["Rust"])])
        self.assertEqual([(r["skill"], r["rank"]) for r in records],
                         [("Java", 1), ("Kotlin", 1), ("Go", 3), ("Rust", 3)])

    def test_names_ignore_case_and_whitespace(self):
        records = rank.rank([job(["PostgreSQL", "postgresql"]), job([" PostgreSQL "]), job(["POSTGRESQL"]),
                             job(["Apache  Kafka"]), job(["apache kafka"])])
        self.assertEqual(records[0], {"skill": "PostgreSQL", "rank": 1, "jobs": 60})
        self.assertEqual(records[1], {"skill": "Apache Kafka", "rank": 2, "jobs": 40})

    def test_jobs_without_skills_count(self):
        self.assertEqual(rank.rank([job(["Go"]), job([]), {"company": "B", "status": "new"}]),
                         [{"skill": "Go", "rank": 1, "jobs": 33}])

    def test_empty(self):
        self.assertEqual(rank.rank([]), [])

    def test_excludes_ignored_and_inactive(self):
        jobs = [job(["Go"]), job(["Go"], status="ignored"), job(["Go"], company="Canonical"),
                job(["Go"], company="  canonical "), job(["Go"], status="applied")]
        self.assertEqual(len(rank.counted(jobs, ["Canonical"])), 2)


class MainTest(unittest.TestCase):
    def run_main(self, jobs, *args):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "jobs.json"
            path.write_text(json.dumps(jobs), encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                code = rank.main([str(path), *args])
        return code, out.getvalue()

    def test_output(self):
        code, out = self.run_main([job(["Go"]), job(["Java"], company="Old"), job(["Go", "Java"])], "--inactive", "Old")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), {"jobs": 2, "ranking": [{"skill": "Go", "rank": 1, "jobs": 100},
                                                                  {"skill": "Java", "rank": 2, "jobs": 50}]})

    def test_invalid_input(self):
        self.assertEqual(self.run_main({"jobs": []})[0], 1)


class StoreFieldsTest(unittest.TestCase):
    def section(self, name):
        store = (ROOT / "stores" / "STORE.md").read_text(encoding="utf-8")
        return set(re.findall(r"^\| `(\w+)`", store.split(f"### {name}", 1)[1].split("###", 1)[0], re.M))

    def test_fields_in_store(self):
        self.assertLessEqual(set(rank.JOB_FIELDS), self.section("Job"))
        self.assertLessEqual(set(rank.RANK_FIELDS), self.section("Skill rank"))

    def test_excluded_status_in_store(self):
        store = (ROOT / "stores" / "STORE.md").read_text(encoding="utf-8")
        status_row = re.search(r"^\| `status` .*$", store.split("### Job", 1)[1], re.M).group(0)
        self.assertIn(f"`{rank.EXCLUDED_STATUS}`", status_row)


if __name__ == "__main__":
    unittest.main()
