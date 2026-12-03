"""Regression tests for the security audit findings. Run: python3 -m unittest discover tests"""
import json
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/wrapped/scripts"))
import render  # noqa: E402
import stats  # noqa: E402


def leaky_projects(tmp: Path) -> Path:
    d = tmp / "projects" / "-home-dev-secretproj"
    d.mkdir(parents=True)
    lines = [
        {"type": "user", "sessionId": "s1", "timestamp": "2026-05-05T12:00:00Z", "cwd": "/home/dev/SECRETPROJ",
         "gitBranch": "SECRETBRANCH", "message": {"role": "user", "content": "go"}},
        {"type": "assistant", "sessionId": "s1", "timestamp": "2026-05-05T12:00:05Z", "message": {
            "id": "m1", "model": "claude-x", "usage": {"output_tokens": 5},
            "content": [{"type": "text", "text": "```SECRETFENCE\nx\n```\n```python\nprint(1)\n```"},
                        {"type": "tool_use", "id": "t1", "name": "mcp__SECRETSERVER__lookup", "input": {}}]}},
        {"type": "ai-title", "sessionId": "s1", "aiTitle": "SECRETTITLE " + "x" * 500},
    ]
    (d / "s1.jsonl").write_text("\n".join(json.dumps(x) for x in lines) + "\n")
    return tmp / "projects"


class ScriptTags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.scripts, self.html_attrs = 0, None

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.scripts += 1
        if tag == "html":
            self.html_attrs = dict(attrs)


class PrivacyTest(unittest.TestCase):
    def render(self, tmp: Path, copy: dict) -> str:
        s, c, o = tmp / "s.json", tmp / "c.json", tmp / "w.html"
        self.assertEqual(stats.main(["--source", "code", "--projects-dir", str(leaky_projects(tmp)),
                                     "--year", "2026", "--tz", "UTC", "-o", str(s)]), 0)
        c.write_text(json.dumps(copy))
        self.assertEqual(render.main(["--stats", str(s), "--copy", str(c), "-o", str(o)]), 0)
        return o.read_text()

    def test_history_identifiers_not_published(self):
        with tempfile.TemporaryDirectory() as t:
            html = self.render(Path(t), {"lang": "en"})
            for marker in ("SECRETSERVER", "SECRETFENCE", "secretfence", "SECRETPROJ", "SECRETBRANCH",
                           "SECRETTITLE", "America/", "timezone\""):
                self.assertNotIn(marker, html)
            self.assertIn('"mcp__lookup"', html)
            self.assertIn('"python"', html)

    def test_titles_are_bounded(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            stats.main(["--source", "code", "--projects-dir", str(leaky_projects(t)), "--year", "2026",
                        "--tz", "UTC", "-o", str(t / "s.json")])
            title = json.loads((t / "s.json").read_text())["titles_private"][0]["title"]
            self.assertLessEqual(len(title), stats.TITLE_MAX)

    def test_lang_cannot_inject_markup(self):
        with tempfile.TemporaryDirectory() as t:
            evil = 'en"><script>window.x=1</script><meta x="'
            html = self.render(Path(t), {"lang": evil, "page_title": "</title><script>y</script>",
                                         "secret_private": "SECRETCOPY"})
            p = ScriptTags()
            p.feed(html)
            self.assertEqual(p.html_attrs, {"lang": "en"})
            self.assertEqual(p.scripts, 2)  # only the template's own scripts
            self.assertNotIn("window.x=1", html)
            self.assertNotIn("SECRETCOPY", html)

    def test_valid_lang_kept(self):
        self.assertEqual(render.safe_lang("pt-BR"), "pt-BR")
        self.assertEqual(render.safe_lang("zh-Hant-TW"), "zh-Hant-TW")
        self.assertEqual(render.safe_lang("x"), "en")

    def test_mcp_tool_label_not_empty(self):
        # stats.py emits "mcp__tool"; the template must still show "tool", not an empty label
        tpl = (ROOT / "skills/wrapped/assets/template.html").read_text()
        self.assertIn('n.split("__").pop()', tpl)
        self.assertNotIn('n.split("__").slice(2)', tpl)

    def test_html2canvas_has_sri(self):
        tpl = (ROOT / "skills/wrapped/assets/template.html").read_text()
        self.assertIn('s.integrity = "sha512-', tpl)


class BuildZipTest(unittest.TestCase):
    def test_refuses_stray_outputs(self):
        if subprocess.run(["git", "-C", str(ROOT), "rev-parse"], capture_output=True).returncode:
            self.skipTest("not a git checkout")
        stray = ROOT / "skills/wrapped/stats.json"
        if stray.exists():
            self.skipTest("a real stats.json is already there")
        stray.write_text("{}")
        try:
            r = subprocess.run([str(ROOT / "scripts/build-skill-zip.sh")], capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("refusing to package", r.stderr)
        finally:
            stray.unlink()


if __name__ == "__main__":
    unittest.main()
