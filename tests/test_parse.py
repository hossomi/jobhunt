import importlib.util
import json
import re
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "plugin"
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "jobs-find"

spec = importlib.util.spec_from_file_location("parse", ROOT / "skills" / "jobs-find" / "parse.py")
parse = importlib.util.module_from_spec(spec)
spec.loader.exec_module(parse)


class HelpersTest(unittest.TestCase):
    def test_to_text(self):
        self.assertEqual(parse.to_text("<p>Hello <b>world</b></p><ul><li>Java</li><li>Go</li></ul>"), "Hello world\n\n- Java\n- Go")
        self.assertEqual(parse.to_text("&lt;p&gt;Escaped&lt;/p&gt;"), "Escaped")
        self.assertEqual(parse.to_text("<script>x()</script>Text"), "Text")
        self.assertIsNone(parse.to_text(""))

    def test_to_date(self):
        today = date(2026, 12, 3)
        self.assertEqual(parse.to_date("2026-11-30T10:00:00Z"), "2026-11-30")
        self.assertEqual(parse.to_date(1767225600000), "2026-01-01")
        self.assertEqual(parse.to_date(1767225600), "2026-01-01")
        self.assertEqual(parse.to_date("Thu, 01 Jan 2026 10:00:00 +0000"), "2026-01-01")
        self.assertEqual(parse.to_date("2026-01-01 10:00:00 UTC"), "2026-01-01")
        self.assertEqual(parse.to_date("Posted Today", today), "2026-12-03")
        self.assertEqual(parse.to_date("Posted Yesterday", today), "2026-12-02")
        self.assertEqual(parse.to_date("Posted 3 Days Ago", today), "2026-11-30")
        self.assertIsNone(parse.to_date("Posted 30+ Days Ago", today))
        self.assertIsNone(parse.to_date("soon"))

    def test_to_remote(self):
        self.assertTrue(parse.to_remote("remote"))
        self.assertTrue(parse.to_remote("fully"))
        self.assertFalse(parse.to_remote("hybrid"))
        self.assertFalse(parse.to_remote("on-site"))
        self.assertIsNone(parse.to_remote("unspecified"))
        self.assertIsNone(parse.to_remote(None))

    def test_to_location(self):
        self.assertEqual(parse.to_location({"name": "Remote - Brazil"}), "Remote - Brazil")
        self.assertEqual(parse.to_location({"city": "Lisbon", "country": "Portugal"}), "Lisbon, Portugal")
        self.assertEqual(parse.to_location(["Brazil", "Brazil", "Mexico"]), "Brazil; Mexico")


class ParsersTest(unittest.TestCase):
    def parse(self, fixture, fmt=None, url=None):
        raw = (FIXTURES / fixture).read_text(encoding="utf-8")
        return parse.PARSERS[fmt or Path(fixture).stem](raw, url)

    def assertRecord(self, record, **expected):
        for field, value in expected.items():
            self.assertEqual(record.get(field), value, field)

    def test_greenhouse(self):
        [r] = self.parse("greenhouse.json")
        self.assertRecord(r, title="Backend Engineer", url="https://job-boards.greenhouse.io/acme/jobs/1", location="Remote - LATAM",
                          remote=None, posted="2026-11-01", text="Java")

    def test_gem(self):
        [r] = self.parse("gem.json")
        self.assertRecord(r, title="SRE", posted="2026-10-01", text="Go")

    def test_lever(self):
        [r] = self.parse("lever.json")
        self.assertRecord(r, title="Senior Engineer", url="https://jobs.lever.co/acme/1", location="Brazil", remote=True, posted="2026-01-01")
        self.assertEqual(r["text"], "About us\n\nRequirements\n\n- Kotlin\n\nBenefits")

    def test_ashby(self):
        records = self.parse("ashby.json")
        self.assertEqual(len(records), 1)
        self.assertRecord(records[0], location="Brazil; Mexico", remote=True, posted="2026-11-02", text="Rust")

    def test_workable(self):
        [r] = self.parse("workable.json")
        self.assertRecord(r, location="Porto, Portugal", remote=True, posted="2026-09-01", text="Python")

    def test_smartrecruiters(self):
        [r] = self.parse("smartrecruiters.json")
        self.assertRecord(r, url="https://jobs.smartrecruiters.com/Acme/123", company="Acme Inc", location="Recife, br", remote=True, text=None)

    def test_recruitee(self):
        [r] = self.parse("recruitee.json")
        self.assertRecord(r, remote=True, posted="2026-07-01", text="A\n\nB")

    def test_personio(self):
        [r] = self.parse("personio.xml", url="https://acme.jobs.personio.de/xml?language=en")
        self.assertRecord(r, title="Dev", url="https://acme.jobs.personio.de/job/42", location="Berlin", posted="2026-06-01", text="Tasks\n\nBuild")

    def test_teamtailor(self):
        [r] = self.parse("teamtailor.xml")
        self.assertRecord(r, url="https://acme.teamtailor.com/jobs/1", location="Stockholm, Sweden", remote=True, posted="2026-06-01", text="Elixir")

    def test_pinpoint(self):
        [r] = self.parse("pinpoint.json")
        self.assertRecord(r, location="London", remote=False, posted=None, text="C#")

    def test_polymer(self):
        [r] = self.parse("polymer.json")
        self.assertRecord(r, url="https://jobs.polymer.co/acme/1", remote=True, posted="2026-05-01")

    def test_breezy(self):
        [r] = self.parse("breezy.json")
        self.assertRecord(r, location="Remote", remote=True, posted="2026-04-01")

    def test_bamboohr(self):
        [r] = self.parse("bamboohr.json", url="https://acme.bamboohr.com/careers/list")
        self.assertRecord(r, url="https://acme.bamboohr.com/careers/7", location="Austin, Texas", remote=False)

    def test_rippling(self):
        [r] = self.parse("rippling.json")
        self.assertRecord(r, location="Remote (Brazil)", remote=True)

    def test_manatal(self):
        [r] = self.parse("manatal.json")
        self.assertRecord(r, location="Lima, Peru", remote=True, posted="2026-03-01", text="PHP")

    def test_workday(self):
        [r] = self.parse("workday.json", url="https://acme.wd5.myworkdayjobs.com/wday/cxs/acme/External/jobs")
        self.assertRecord(r, url="https://acme.wd5.myworkdayjobs.com/External/job/Remote/Dev_R1", location="Remote", posted=None)

    def test_gupy(self):
        [r] = self.parse("gupy.json")
        self.assertRecord(r, company="Acme", location="Brasil", remote=True, posted="2026-11-10", text="Spring")

    def test_himalayas(self):
        [r] = self.parse("himalayas.json")
        self.assertRecord(r, company="Acme", location="Brazil", remote=True, posted="2026-01-01", text="Go")

    def test_himalayas_many_countries(self):
        def location(countries):
            raw = json.dumps({"jobs": [{"title": "Dev", "locationRestrictions": countries}]})
            return parse.parse_himalayas(raw, None)[0]["location"]
        self.assertEqual(location([f"Country {i}" for i in range(10)]), "Worldwide")
        self.assertEqual(location([f"Country {i}" for i in range(9)]), "; ".join(f"Country {i}" for i in range(9)))

    def test_linkedin_search(self):
        [r] = self.parse("linkedin-search.html", "linkedin")
        self.assertRecord(r, title="Senior Engineer", url="https://www.linkedin.com/jobs/view/3901234567", company="Acme",
                          location="Brazil", posted="2026-11-28", text=None)

    def test_linkedin_posting(self):
        [r] = self.parse("linkedin-posting.html", "linkedin", "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/3901234567")
        self.assertRecord(r, title="Senior Engineer", company="Acme", url="https://www.linkedin.com/jobs/view/3901234567")
        self.assertEqual(r["text"], "Need Java\n\n- AWS")

    def test_linkedin_blocked(self):
        self.assertEqual(parse.parse_linkedin("", None), [])
        self.assertEqual(parse.parse_linkedin("<!DOCTYPE html>\n\n<!---->", None), [])
        with self.assertRaises(ValueError):
            parse.parse_linkedin("<script>var _0x26bb58=_0x3a5d;</script>", None)

    def test_parse_files_names_invalid_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "blocked.html"
            path.write_text("<script>var _0x1=1;</script>", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "blocked.html"):
                parse.parse_files("linkedin", [path])

    def test_invalid_json(self):
        with self.assertRaises(ValueError):
            self.parse("linkedin-search.html", "greenhouse")

    def test_all_formats_have_fixtures(self):
        stems = {f.stem.split("-")[0] for f in FIXTURES.iterdir()}
        self.assertEqual(stems, set(parse.PARSERS))


class OutputTest(unittest.TestCase):
    def test_parse_files_dedupes_and_writes_texts(self):
        page = json.dumps({"jobs": [{"title": "A", "absolute_url": "https://x/1", "content": "<p>Text</p>"},
                                    {"title": "B", "absolute_url": "https://x/2"}]})
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "p1.json").write_text(page, encoding="utf-8")
            (tmp / "p2.json").write_text(page, encoding="utf-8")
            records = parse.parse_files("greenhouse", [tmp / "p1.json", tmp / "p2.json"])
            result = parse.write_records(records, tmp / "out", "acme")
            self.assertEqual([r["url"] for r in result], ["https://x/1", "https://x/2"])
            self.assertEqual(Path(result[0]["text_file"]).name, "acme-1.txt")
            self.assertEqual(Path(result[0]["text_file"]).read_text(encoding="utf-8"), "Text\n")
            self.assertIsNone(result[1]["text_file"])
            self.assertNotIn("text", result[0])

    def test_record_fields_in_store(self):
        store = (ROOT / "stores" / "STORE.md").read_text(encoding="utf-8")
        job_section = store.split("### Job", 1)[1].split("###", 1)[0]
        job_fields = set(re.findall(r"^\| `(\w+)`", job_section, re.M))
        self.assertLessEqual(set(parse.RECORD_FIELDS), job_fields)

    def test_formats_match_template_sources(self):
        import tomllib
        config = tomllib.loads((ROOT / "skills" / "init" / "templates" / "jobhunt.toml").read_text(encoding="utf-8"))
        sources = set(config["sources"]["aggregators"]) | set(config["sources"]["ats"])
        self.assertLessEqual(sources, set(parse.PARSERS))


if __name__ == "__main__":
    unittest.main()
