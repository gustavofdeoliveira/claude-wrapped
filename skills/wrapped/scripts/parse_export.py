"""Parse a claude.ai data export (ZIP, folder, or conversations.json) into normalized conversations.

The export ZIP contains conversations.json: a list of conversations, each with
`uuid`, `name`, `created_at` and `chat_messages` (each with `sender`, `created_at`,
`text` and/or `content` blocks). Field access is defensive because the format is not
officially documented.
"""
from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path

from common import Conversation, Message, parse_ts

FENCE_RE = re.compile(r"```([A-Za-z0-9_+#.-]+)")


def _read_conversations(path: Path):
    if path.is_dir():
        cand = next(iter(sorted(path.rglob("conversations.json"))), None)
        if cand is None:
            raise FileNotFoundError(f"conversations.json not found under {path}")
        return json.loads(cand.read_text(encoding="utf-8"))
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as zf:
            names = [n for n in zf.namelist() if n.rsplit("/", 1)[-1] == "conversations.json"]
            if not names:
                raise FileNotFoundError(f"conversations.json not found inside {path}")
            with zf.open(sorted(names, key=len)[0]) as fh:
                return json.load(fh)
    return json.loads(path.read_text(encoding="utf-8"))


def _message_text(m: dict) -> str:
    content = m.get("content")
    if isinstance(content, list):
        parts = [str(b.get("text") or "") for b in content if isinstance(b, dict) and b.get("type") == "text"]
        joined = "\n".join(p for p in parts if p)
        if joined:
            return joined
    return str(m.get("text") or "")


def load(path: str | Path) -> list[Conversation]:
    data = _read_conversations(Path(path).expanduser())
    if isinstance(data, dict):
        data = data.get("conversations") or []
    convs: list[Conversation] = []
    for raw in data or []:
        if not isinstance(raw, dict):
            continue
        conv = Conversation(
            id=str(raw.get("uuid") or len(convs)),
            source="export",
            title=(raw.get("name") or None),
        )
        conv.extra["created_at"] = parse_ts(raw.get("created_at"))
        for m in raw.get("chat_messages") or []:
            if not isinstance(m, dict):
                continue
            ts = parse_ts(m.get("created_at")) or conv.extra["created_at"]
            if ts is None:
                continue
            sender = m.get("sender")
            role = "user" if sender == "human" else "assistant"
            text = _message_text(m)
            conv.messages.append(Message(ts=ts, role=role, text=text))
            if role == "user":
                n_files = len(m.get("attachments") or []) + len(m.get("files") or [])
                conv.extra["attachments"] = conv.extra.get("attachments", 0) + n_files
            if role == "assistant":
                for lang in FENCE_RE.findall(text):
                    conv.code_langs[lang.lower()] = conv.code_langs.get(lang.lower(), 0) + 1
        if conv.messages:
            conv.messages.sort(key=lambda x: x.ts)
            convs.append(conv)
    return convs
