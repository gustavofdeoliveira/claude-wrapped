"""Run: python3 -m unittest discover tests"""
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/wrapped/scripts"))
import stats  # noqa: E402


def export_zip(tmp: Path) -> Path:
    convs = []
    for i, day in enumerate(["2026-03-01", "2026-03-02", "2026-03-03", "2026-07-10"]):
        convs.append({
            "uuid": f"c{i}", "name": f"Refatorar API em python {i}", "created_at": f"{day}T02:15:00Z",
            "chat_messages": [
                {"sender": "human", "created_at": f"{day}T02:15:00Z", "text": "", "content": [
                    {"type": "text", "text": "você pode me ajudar com esse código? eu quero entender isso, por favor. Obrigado!"}],
                 "attachments": [{"file_name": "notas.pdf"}]},
                {"sender": "assistant", "created_at": f"{day}T02:15:09Z", "text": "Claro!\n```python\nprint(1)\n```"},
            ] * (i + 1),
        })
    z = tmp / "export.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("data-2026/conversations.json", json.dumps(convs))
        zf.writestr("data-2026/users.json", "[]")
    return z


def code_dir(tmp: Path) -> Path:
    d = tmp / "projects" / "-home-dev-app"
    d.mkdir(parents=True)
    lines = [
        {"type": "user", "sessionId": "s1", "timestamp": "2026-05-05T12:00:00Z", "cwd": "/home/dev/app",
         "gitBranch": "main", "message": {"role": "user", "content": "fix the failing test please"}},
        {"type": "assistant", "sessionId": "s1", "timestamp": "2026-05-05T12:00:05Z", "message": {
            "id": "m1", "model": "claude-x", "usage": {"input_tokens": 10, "output_tokens": 5},
            "content": [{"type": "tool_use", "id": "t1", "name": "Edit", "input": {"file_path": "a.ts"}}]}},
        {"type": "assistant", "sessionId": "s1", "timestamp": "2026-05-05T12:00:06Z", "message": {
            "id": "m1", "model": "claude-x", "usage": {"input_tokens": 10, "output_tokens": 7},
            "content": [{"type": "text", "text": "Done."}]}},
        {"type": "user", "sessionId": "s1", "timestamp": "2026-05-05T12:00:07Z",
         "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "content": "ok"}]}},
        {"type": "ai-title", "sessionId": "s1", "aiTitle": "Fix test"},
        {"type": "weird-new-type", "foo": 1},
    ]
    (d / "s1.jsonl").write_text("\n".join(json.dumps(x) for x in lines) + "\nnot json\n")
    return tmp / "projects"


class StatsTest(unittest.TestCase):
    def test_export(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            out = t / "s.json"
            rc = stats.main(["--source", "export", "--zip", str(export_zip(t)), "--year", "2026",
                             "--tz=-03:00", "-o", str(out)])
            self.assertEqual(rc, 0)
            s = json.loads(out.read_text())
            self.assertEqual(s["totals"]["conversations"], 4)
            self.assertEqual(s["totals"]["user_messages"], 10)
            self.assertEqual(s["favorite_hour"], 23)          # 02:15Z at -03:00
            self.assertEqual(s["persona_hint"], "evening")
            self.assertEqual(s["streak"]["days"], 3)          # local dates Feb 28 → Mar 2
            self.assertEqual(s["language"]["top"], "pt")
            self.assertEqual(s["code_languages"][0]["name"], "python")
            self.assertEqual(s["longest_conversation"]["user_messages"], 4)
            self.assertNotIn("code", s)
            t = s["totals"]
            self.assertEqual((t["questions"], t["thanks"], t["please"], t["attachments"]), (10, 10, 10, 10))
            self.assertEqual(s["audience"], "general")              # few code blocks → not a dev wrap
            self.assertEqual(s["titles_private"][0]["prompts"], 4)
            self.assertEqual(s["first_conversation"]["date"], "2026-02-28")

    def test_code(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            out = t / "s.json"
            rc = stats.main(["--source", "code", "--projects-dir", str(code_dir(t)), "--year", "2026",
                             "--tz", "UTC", "-o", str(out)])
            self.assertEqual(rc, 0)
            s = json.loads(out.read_text())
            self.assertEqual(s["totals"]["user_messages"], 1)   # tool_result is not a prompt
            self.assertEqual(s["totals"]["assistant_messages"], 1)  # streamed chunks deduped
            c = s["code"]
            self.assertEqual(c["tokens"]["output"], 7)            # last chunk's usage, counted once
            self.assertEqual(c["tools"], [{"name": "Edit", "count": 1}])
            self.assertEqual(c["edited_languages"][0]["name"], "typescript")
            self.assertEqual(c["projects_private"][0]["name"], "app")
            self.assertEqual(s["longest_conversation"]["title_private"], "Fix test")
            self.assertEqual(s["audience"], "dev")

    def test_empty_year(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            rc = stats.main(["--source", "export", "--zip", str(export_zip(t)), "--year", "2019",
                             "-o", str(t / "s.json")])
            self.assertEqual(rc, 3)


if __name__ == "__main__":
    unittest.main()
