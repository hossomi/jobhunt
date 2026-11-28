import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "working-copy.yaml"

spec = importlib.util.spec_from_file_location("render", ROOT / "skills" / "resume-build" / "render.py")
render = importlib.util.module_from_spec(spec)
spec.loader.exec_module(render)


class ContactTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, text):
        (self.ws / name).write_text(text, encoding="utf-8")

    def test_precedence(self):
        self.write("jobhunt.toml", '[contact]\nphone = "toml-phone"\nemail = "toml@example.com"\nurl = "https://toml.example.com"\n')
        self.write("jobhunt.local.toml", '[contact]\nphone = "local-phone"\nemail = "local@example.com"\n')
        contact = render.load_contact(self.ws, environ={"CONTACT_EMAIL": "env@example.com"})
        self.assertEqual(contact, {"phone": "local-phone", "email": "env@example.com", "url": "https://toml.example.com"})

    def test_empty_values_fall_through(self):
        self.write("jobhunt.local.toml", '[contact]\nemail = ""\n')
        self.write("jobhunt.toml", '[contact]\nemail = "toml@example.com"\n')
        self.assertEqual(render.load_contact(self.ws, environ={"CONTACT_EMAIL": ""}), {"email": "toml@example.com"})

    def test_no_sources(self):
        self.write("jobhunt.toml", 'store = "markdown"\n')
        self.assertEqual(render.load_contact(self.ws, environ={}), {})


class RenderTest(unittest.TestCase):
    def test_render_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            for lang in ("en", "pt"):
                out = Path(tmp) / f"resume-{lang}.pdf"
                environ = {"CONTACT_PHONE": "+1 555 0100", "CONTACT_EMAIL": "jane@example.com"}
                report = render.render(FIXTURE, out, lang, workspace=tmp, environ=environ)
                self.assertTrue(out.read_bytes().startswith(b"%PDF"))
                self.assertEqual(report["pages"], 1)
                self.assertEqual(report["missing_contact"], [])

    def test_missing_contact_reported_without_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = render.render(FIXTURE, Path(tmp) / "r.pdf", "en", workspace=tmp, environ={"CONTACT_PHONE": "+1 555 0100"})
            self.assertEqual(report["missing_contact"], ["CONTACT_EMAIL"])
            self.assertNotIn("555", json.dumps(report))

    def test_parse_yaml(self):
        data = render.parse_yaml(FIXTURE)
        self.assertEqual(data["basics"]["name"], "Jane Doe")
        self.assertEqual(data["work"][0]["startDate"], "2021-03")

    def test_strings_files_have_same_keys(self):
        strings = ROOT / "skills" / "resume-build" / "templates" / "strings"
        en, pt = render.parse_yaml(strings / "en.yaml"), render.parse_yaml(strings / "pt.yaml")
        self.assertEqual(set(en), set(pt))
        self.assertEqual(set(en["headings"]), set(pt["headings"]))
        self.assertEqual(len(pt["months"]), 12)


if __name__ == "__main__":
    unittest.main()
