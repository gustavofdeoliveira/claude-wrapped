"""Parse Claude Code history (~/.claude/projects/**/*.jsonl) into normalized conversations.

Only the Python standard library is used. The format is undocumented and changes
between versions, so every field access is defensive and unknown line types are ignored.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from common import Conversation, Message, parse_ts

FENCE_RE = re.compile(r"```([A-Za-z0-9_+#.-]+)")


def default_root() -> Path:
    base = os.environ.get("CLAUDE_CONFIG_DIR") or str(Path.home() / ".claude")
    return Path(base) / "projects"


def _text_of(content) -> str:
    """Plain text of a message `content` (str or list of blocks), ignoring tool results."""
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    parts = []
    for block in content:
        if isinstance(block, dict) and block.get("type") == "text":
            parts.append(str(block.get("text") or ""))
    return "\n".join(parts)


def _is_real_prompt(entry: dict, text: str) -> bool:
    if entry.get("isMeta"):
        return False
    stripped = text.strip()
    if not stripped:
        return False
    # Harness-injected wrappers, slash-command echoes, interrupts.
    if stripped.startswith(("<command-", "<local-command", "<system-reminder", "[Request interrupted")):
        return False
    return True


def parse_file(path: Path, sessions: dict[str, Conversation]) -> None:
    seen_assistant: dict[str, dict] = {}
    seen_tools: set[str] = set()
    try:
        fh = path.open(encoding="utf-8", errors="replace")
    except OSError:
        return
    with fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(entry, dict):
                continue
            etype = entry.get("type")
            sid = entry.get("sessionId") or entry.get("session_id") or path.stem
            conv = sessions.get(sid)
            if conv is None:
                conv = Conversation(id=sid, source="code")
                conv.extra = {
                    "cwd": None, "branches": set(), "sidechain": False,
                    "tools": {}, "models": {}, "tokens": {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0},
                    "edited_exts": {},
                }
                sessions[sid] = conv
            ex = conv.extra

            if etype == "ai-title" and entry.get("aiTitle"):
                conv.title = str(entry["aiTitle"])
                continue
            if etype not in ("user", "assistant"):
                continue

            ts = parse_ts(entry.get("timestamp"))
            if entry.get("cwd") and not ex["cwd"]:
                ex["cwd"] = entry["cwd"]
            if entry.get("gitBranch") and entry["gitBranch"] != "HEAD":
                ex["branches"].add(entry["gitBranch"])
            if entry.get("isSidechain"):
                ex["sidechain"] = True

            msg = entry.get("message") or {}
            if not isinstance(msg, dict):
                continue
            content = msg.get("content")

            if etype == "user":
                text = _text_of(content)
                if ts and _is_real_prompt(entry, text):
                    conv.messages.append(Message(ts=ts, role="user", text=text))
                continue

            # assistant: one API message is streamed as several lines sharing message.id
            mid = msg.get("id") or entry.get("uuid")
            first_time = mid not in seen_assistant
            seen_assistant[mid] = (sid, msg)
            if first_time and ts:
                conv.messages.append(Message(ts=ts, role="assistant", text=""))
                model = msg.get("model")
                if model and not str(model).startswith("<"):
                    ex["models"][model] = ex["models"].get(model, 0) + 1
            # append text of every chunk to the last assistant message of this id
            text = _text_of(content)
            if text and conv.messages and conv.messages[-1].role == "assistant":
                conv.messages[-1].text += text
            if isinstance(content, list):
                for block in content:
                    if not isinstance(block, dict) or block.get("type") != "tool_use":
                        continue
                    tid = block.get("id")
                    if tid in seen_tools:
                        continue
                    seen_tools.add(tid)
                    name = str(block.get("name") or "?")
                    ex["tools"][name] = ex["tools"].get(name, 0) + 1
                    inp = block.get("input") or {}
                    if name in ("Edit", "Write", "MultiEdit", "NotebookEdit") and isinstance(inp, dict):
                        fp = inp.get("file_path") or inp.get("notebook_path") or ""
                        ext = Path(str(fp)).suffix.lower()
                        if ext:
                            ex["edited_exts"][ext] = ex["edited_exts"].get(ext, 0) + 1

    # usage: count each API message once, using its last streamed chunk
    for sid, msg in seen_assistant.values():
        usage = msg.get("usage") or {}
        if not isinstance(usage, dict) or sid not in sessions:
            continue
        tok = sessions[sid].extra["tokens"]
        tok["input"] += int(usage.get("input_tokens") or 0)
        tok["output"] += int(usage.get("output_tokens") or 0)
        tok["cache_read"] += int(usage.get("cache_read_input_tokens") or 0)
        tok["cache_write"] += int(usage.get("cache_creation_input_tokens") or 0)


def load(root: Path | None = None) -> list[Conversation]:
    root = root or default_root()
    sessions: dict[str, Conversation] = {}
    if not root.is_dir():
        return []
    for path in sorted(root.rglob("*.jsonl")):
        parse_file(path, sessions)
    convs = [c for c in sessions.values() if c.messages]
    for c in convs:
        c.messages.sort(key=lambda m: m.ts)
        # code languages from fenced blocks in assistant text
        for m in c.messages:
            for lang in FENCE_RE.findall(m.text):
                c.code_langs[lang.lower()] = c.code_langs.get(lang.lower(), 0) + 1
    return convs
