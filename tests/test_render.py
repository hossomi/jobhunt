import copy
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent / "plugin"
SKILL = ROOT / "skills" / "resume-build"
TEMPLATE = SKILL / "templates" / "basic.typ"
PREVIEW = SKILL / "templates" / "preview"
LOCALES = SKILL / "locales"

spec = importlib.util.spec_from_file_location("render", SKILL / "render.py")
render = importlib.util.module_from_spec(spec)
spec.loader.exec_module(render)


class OverridesTest(unittest.TestCase):
    def test_merge_precedence(self):
        merged = render.merge_dicts(
            [
                {"basics": {"email": "env"}},
                {"basics": {"email": "local", "phone": "local"}},
                {"basics": {"email": "toml", "phone": "toml", "url": "toml"}},
                {"basics": {"name": "data", "email": "data"}, "work": []},
            ]
        )
        self.assertEqual(
            merged,
            {"basics": {"email": "env", "phone": "local", "url": "toml", "name": "data"}, "work": []},
        )

    def test_merge_skips_empty(self):
        self.assertEqual(render.merge_dicts([None, {}, {"a": 1}]), {"a": 1})

    def test_parse_env(self):
        environ = {"RESUME__BASICS__PHONE": "123", "RESUME__BASICS__LOCATION__COUNTRY_CODE": "BR", "OTHER": "x"}
        with mock.patch.dict(os.environ, environ, clear=True):
            self.assertEqual(
                render.parse_env("RESUME"),
                {"basics": {"phone": "123", "location": {"countryCode": "BR"}}},
            )

    def test_parse_env_conflict(self):
        environ = {"RESUME__BASICS": "x", "RESUME__BASICS__PHONE": "123"}
        with mock.patch.dict(os.environ, environ, clear=True):
            with self.assertRaises(TypeError):
                render.parse_env("RESUME")

    def test_parse_toml(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "jobhunt.toml"
            path.write_text('[resume.basics]\nphone = "123"\n', encoding="utf-8")
            self.assertEqual(render.parse_toml(path), {"resume": {"basics": {"phone": "123"}}})
            self.assertEqual(render.parse_toml(Path(tmp) / "missing.toml"), {})


class YamlTest(unittest.TestCase):
    def test_parse_yaml(self):
        data = render.parse_yaml(PREVIEW / "data.yaml")
        self.assertEqual(data["basics"]["name"], "Jane Doe")
        self.assertEqual(data["work"][0]["startDate"], "2023-03")

    def test_parse_yaml_missing(self):
        self.assertEqual(render.parse_yaml(PREVIEW / "missing.yaml"), {})

    def test_check_files_accepts_str_paths(self):
        render.check_files([str(PREVIEW / "data.yaml")])

    def test_parse_yaml_invalid(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.yaml"
            path.write_text("a: [1, 2\n", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                render.parse_yaml(path)


class RenderTest(unittest.TestCase):
    def setUp(self):
        self.data = render.parse_yaml(PREVIEW / "data.yaml")
        self.locale = render.parse_yaml(LOCALES / "en.yaml")

    def test_render_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out" / "Jane Doe (English).pdf"
            report = render.render(TEMPLATE, {}, self.data, self.locale, out)
            self.assertTrue(out.read_bytes().startswith(b"%PDF"))
            self.assertEqual(report, {"pdf": str(out), "pages": 1})

    def test_page_count_multiple_pages(self):
        data = copy.deepcopy(self.data)
        data["work"] = data["work"] * 6
        with tempfile.TemporaryDirectory() as tmp:
            report = render.render(TEMPLATE, {}, data, self.locale, Path(tmp) / "long.pdf")
            self.assertGreaterEqual(report["pages"], 2)


class LocalesTest(unittest.TestCase):
    def test_locales_have_same_keys(self):
        en = render.parse_yaml(LOCALES / "en.yaml")
        for path in LOCALES.glob("*.yaml"):
            with self.subTest(locale=path.stem):
                locale = render.parse_yaml(path)
                self.assertEqual(locale["code"], path.stem)
                self.assertEqual(set(locale), set(en))
                self.assertEqual(set(locale["headings"]), set(en["headings"]))
                self.assertEqual(len(locale["months"]), 12)
                self.assertEqual(len(locale["skill-levels"]), len(en["skill-levels"]))
                self.assertEqual(len(locale["language-levels"]), len(en["language-levels"]))


if __name__ == "__main__":
    unittest.main()
