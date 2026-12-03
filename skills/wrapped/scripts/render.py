#!/usr/bin/env python3
"""Inject stats.json + copy.json into the fixed slide template and write wrapped.html.

Usage:
  python3 render.py --stats stats.json --copy copy.json [-o wrapped.html]
                    [--show-longest-title] [--topics "a,b,c"]

Fields ending in `_private` (conversation titles, project names, raw title keywords) are
stripped from the page. The longest conversation's title is shown only with
--show-longest-title, after the user agreed.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html import escape
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "template.html"
MARKER = "/*__WRAP__*/null"
# BCP 47-ish: "pt", "pt-BR", "zh-Hant-TW". Anything else falls back to "en".
LANG_RE = re.compile(r"[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8}){0,3}")


def strip_private(obj):
    if isinstance(obj, dict):
        return {k: strip_private(v) for k, v in obj.items() if not k.endswith("_private")}
    if isinstance(obj, list):
        return [strip_private(v) for v in obj]
    return obj


def safe_lang(value) -> str:
    if isinstance(value, str) and LANG_RE.fullmatch(value.strip()):
        return value.strip()
    if value:
        print(f"warning: ignoring invalid lang {str(value)[:40]!r}, using 'en'", file=sys.stderr)
    return "en"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stats", default="stats.json")
    ap.add_argument("--copy", default="copy.json")
    ap.add_argument("-o", "--output", default="wrapped.html")
    ap.add_argument("--show-longest-title", action="store_true")
    ap.add_argument("--topics", help="comma-separated topic labels written by Claude (export mode)")
    args = ap.parse_args(argv)

    stats = json.loads(Path(args.stats).read_text(encoding="utf-8"))
    if stats.get("empty"):
        print("stats.json has no activity; nothing to render.", file=sys.stderr)
        return 2
    if Path(args.copy).exists():
        copy = json.loads(Path(args.copy).read_text(encoding="utf-8"))
    else:
        print(f"warning: {args.copy} not found, using default English text", file=sys.stderr)
        copy = {}
    if not isinstance(copy, dict):
        print("copy.json must be a JSON object", file=sys.stderr)
        return 1
    copy = strip_private(copy)
    copy["lang"] = safe_lang(copy.get("lang"))

    wrap = {"stats": strip_private(stats), "copy": copy}
    if args.show_longest_title:
        wrap["longest_title"] = stats.get("longest_conversation", {}).get("title_private")
    if args.topics:
        wrap["topics"] = [t.strip() for t in args.topics.split(",") if t.strip()][:5]
    elif copy.get("topics"):
        # strings, or {"name": ..., "share": 0.31} objects
        wrap["topics"] = [t for t in copy["topics"] if isinstance(t, (str, dict))][:5]

    payload = json.dumps(wrap, ensure_ascii=False)
    # keep the JSON from closing the <script> tag or starting an HTML comment
    payload = payload.replace("</", "<\\/").replace("<!--", "<\\!--")
    html = TEMPLATE.read_text(encoding="utf-8")
    if MARKER not in html:
        print(f"template marker {MARKER!r} missing", file=sys.stderr)
        return 1
    html = html.replace(MARKER, payload, 1)
    html = html.replace('<html lang="en">', f'<html lang="{escape(copy["lang"])}">', 1)
    if isinstance(copy.get("page_title"), str) and copy["page_title"]:
        html = html.replace("<title>My Claude Wrapped</title>", f"<title>{escape(copy['page_title'])}</title>", 1)
    Path(args.output).write_text(html, encoding="utf-8")
    print(f"wrote {args.output} ({len(html) // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
