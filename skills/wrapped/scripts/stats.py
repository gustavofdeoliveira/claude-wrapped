#!/usr/bin/env python3
"""claude-wrapped: compute aggregate stats from Claude Code history and/or a claude.ai export.

Usage:
  python3 stats.py --source code                 # ~/.claude/projects
  python3 stats.py --source export --zip data.zip
  python3 stats.py --source auto [--zip data.zip] [--year 2026|all] [--tz America/Sao_Paulo] [-o stats.json]

Only aggregates are written. Conversation text is read in memory and never saved.
Titles and project names are included but flagged as private; the skill asks before showing them.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import date, datetime, timedelta, timezone, tzinfo
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import parse_code  # noqa: E402
import parse_export  # noqa: E402
from common import STOPWORDS, Conversation, guess_language_counts, strip_code  # noqa: E402

LANG_ALIASES = {
    "py": "python", "python3": "python", "js": "javascript", "jsx": "javascript", "mjs": "javascript",
    "ts": "typescript", "tsx": "typescript", "sh": "shell", "bash": "shell", "zsh": "shell", "console": "shell",
    "shell-session": "shell", "yml": "yaml", "md": "markdown", "rb": "ruby", "rs": "rust", "kt": "kotlin",
    "c++": "cpp", "cs": "csharp", "c#": "csharp", "golang": "go", "ps1": "powershell", "pwsh": "powershell",
    "htm": "html", "postgresql": "sql", "psql": "sql", "dockerfile": "docker",
}
IGNORE_FENCES = {"text", "txt", "plaintext", "output", "diff", "log", "none", "ascii"}
EXT_LANG = {
    ".py": "python", ".js": "javascript", ".jsx": "javascript", ".mjs": "javascript", ".cjs": "javascript",
    ".ts": "typescript", ".tsx": "typescript", ".go": "go", ".rs": "rust", ".rb": "ruby", ".java": "java",
    ".kt": "kotlin", ".swift": "swift", ".c": "c", ".h": "c", ".cpp": "cpp", ".cc": "cpp", ".hpp": "cpp",
    ".cs": "csharp", ".php": "php", ".sh": "shell", ".zsh": "shell", ".sql": "sql", ".html": "html",
    ".css": "css", ".scss": "css", ".vue": "vue", ".svelte": "svelte", ".md": "markdown", ".mdx": "markdown",
    ".json": "json", ".yaml": "yaml", ".yml": "yaml", ".toml": "toml", ".dart": "dart", ".ex": "elixir",
    ".exs": "elixir", ".lua": "lua", ".r": "r", ".scala": "scala", ".ipynb": "python",
}
# Only well-known language names reach the page; anything else in a code fence is dropped.
KNOWN_CODE_LANGS = set(LANG_ALIASES.values()) | set(EXT_LANG.values()) | {
    "c", "java", "swift", "php", "html", "css", "sql", "json", "xml", "graphql", "r", "matlab", "perl",
    "haskell", "clojure", "elixir", "erlang", "ocaml", "fsharp", "julia", "zig", "nim", "solidity", "terraform",
    "hcl", "nginx", "makefile", "cmake", "latex", "tex", "vim", "groovy", "objectivec", "assembly", "asm",
}
TITLE_MAX = 120
CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]+")
TITLE_STOP = set().union(*(set(w.split()) for w in STOPWORDS.values())) | {
    "help", "ajuda", "como", "how", "new", "chat", "conversation", "conversa", "untitled", "sem", "título",
    "using", "usando", "with", "com", "claude", "create", "criar", "make", "fazer",
}
THANKS_RE = re.compile(r"\b(obrigad[oa]s?|brigad[oa]|valeu|vlw|thanks|thank you|thx|gracias|merci|danke|grazie)\b", re.I)
PLEASE_RE = re.compile(r"\b(por favor|pfv|pls|plz|please|s'il (?:te|vous) pla[iî]t|bitte|per favore)\b", re.I)
WORDS_PER_PAGE = 300
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def resolve_tz(name: str | None) -> tzinfo:
    if not name:
        return datetime.now().astimezone().tzinfo or timezone.utc
    m = re.fullmatch(r"([+-])(\d{1,2}):?(\d{2})?", name.strip())
    if m:
        sign = 1 if m.group(1) == "+" else -1
        return timezone(sign * timedelta(hours=int(m.group(2)), minutes=int(m.group(3) or 0)))
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(name)
    except Exception:
        print(f"warning: unknown timezone {name!r}, using UTC", file=sys.stderr)
        return timezone.utc


def norm_lang(lang: str) -> str | None:
    lang = lang.lower().strip()
    if lang in IGNORE_FENCES:
        return None
    lang = LANG_ALIASES.get(lang, lang)
    return lang if lang in KNOWN_CODE_LANGS else None


def public_tool_name(name: str) -> str:
    """mcp__<server>__<tool> -> mcp__<tool>: the server name can identify private services."""
    if name.startswith("mcp__"):
        parts = name.split("__", 2)
        return "mcp__" + (parts[2] if len(parts) == 3 else "tool")
    return name


def clean_title(title: str) -> str:
    title = CONTROL_RE.sub(" ", title).strip()
    return title if len(title) <= TITLE_MAX else title[: TITLE_MAX - 1] + "…"


def persona_hint(hour: int) -> str:
    if hour < 5:
        return "night_owl"
    if hour < 9:
        return "early_bird"
    if hour < 18:
        return "daytime"
    return "evening"


def longest_streak(days: set[date]) -> dict:
    best = (0, None, None)
    for d in days:
        if d - timedelta(days=1) in days:
            continue
        n, end = 1, d
        while end + timedelta(days=1) in days:
            end += timedelta(days=1)
            n += 1
        if n > best[0]:
            best = (n, d, end)
    return {"days": best[0], "start": best[1] and best[1].isoformat(), "end": best[2] and best[2].isoformat()}


def top(counter: Counter, n: int, key="name") -> list[dict]:
    return [{key: k, "count": v} for k, v in counter.most_common(n)]


def compute(convs: list[Conversation], tz: tzinfo, year: int | None) -> dict:
    def local(ts):
        return ts.astimezone(tz)

    # filter messages by year (local time); drop conversations that end up empty
    kept: list[Conversation] = []
    for c in convs:
        msgs = [m for m in c.messages if year is None or local(m.ts).year == year]
        if msgs:
            c.messages = msgs
            kept.append(c)
    convs = kept

    hours, weekdays, months = [0] * 24, [0] * 7, [0] * 12
    per_day: Counter = Counter()
    lang_counts: Counter = Counter()
    code_langs: Counter = Counter()
    title_words: Counter = Counter()
    user_msgs = asst_msgs = words = 0
    questions = thanks = please = code_blocks = attachments = 0
    all_ts = []

    for c in convs:
        for m in c.messages:
            lt = local(m.ts)
            all_ts.append(lt)
            if m.role == "user":
                user_msgs += 1
                hours[lt.hour] += 1
                weekdays[lt.weekday()] += 1
                months[lt.month - 1] += 1
                per_day[lt.date()] += 1
                prose = strip_code(m.text)
                words += len(prose.split())
                lang_counts.update(guess_language_counts(prose[:4000]))
                if "?" in prose:
                    questions += 1
                thanks += len(THANKS_RE.findall(prose))
                please += len(PLEASE_RE.findall(prose))
            else:
                asst_msgs += 1
                code_blocks += m.text.count("```") // 2
        attachments += int(c.extra.get("attachments", 0) or 0)
        for lang, n in c.code_langs.items():
            nl = norm_lang(lang)
            if nl:
                code_langs[nl] += n
        if c.title:
            for w in re.findall(r"[a-zà-ÿ0-9+#.-]{3,}", c.title.lower()):
                w = w.strip(".-")
                if len(w) >= 3 and w not in TITLE_STOP and not w.isdigit():
                    title_words[w] += 1

    if not all_ts:
        return {"empty": True, "year": year, "conversations": 0}

    fav_hour = max(range(24), key=lambda h: hours[h])
    peak_m = max(range(12), key=lambda i: months[i])
    peak_wd = max(range(7), key=lambda i: weekdays[i])
    busiest = per_day.most_common(1)[0] if per_day else (None, 0)
    longest = max(convs, key=lambda c: sum(1 for m in c.messages if m.role == "user"))
    total_lang = sum(lang_counts.values()) or 1
    by_source = Counter(c.source for c in convs)
    # "dev" decides whether coding slides (languages, tools, tokens) appear at all
    dev = bool(by_source.get("code")) or (asst_msgs > 0 and code_blocks / asst_msgs >= 0.25 and code_blocks >= 30)
    weekend = weekdays[5] + weekdays[6]
    ranked = sorted(convs, key=lambda c: -sum(1 for m in c.messages if m.role == "user"))
    titles = [{"title": clean_title(c.title), "prompts": sum(1 for m in c.messages if m.role == "user")}
              for c in ranked if c.title][:400]
    first = min(convs, key=lambda c: c.messages[0].ts)

    out: dict = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "year": year,
        "timezone_private": str(tz),
        "sources": dict(by_source),
        "period": {"first": min(all_ts).date().isoformat(), "last": max(all_ts).date().isoformat()},
        "totals": {
            "conversations": len(convs),
            "user_messages": user_msgs,
            "assistant_messages": asst_msgs,
            "messages": user_msgs + asst_msgs,
            "active_days": len(per_day),
            "words_written": words,
            "pages_written": round(words / WORDS_PER_PAGE, 1),
            "questions": questions,
            "thanks": thanks,
            "please": please,
            "attachments": attachments,
            "code_blocks": code_blocks,
        },
        "audience": "dev" if dev else "general",
        "weekend_share": round(weekend / (user_msgs or 1), 3),
        "first_conversation": {"date": local(first.messages[0].ts).date().isoformat(), "title_private": first.title},
        "titles_private": titles,
        "hours": hours,
        "weekdays": weekdays,
        "months": months,
        "favorite_hour": fav_hour,
        "persona_hint": persona_hint(fav_hour),
        "peak_month": {"month": MONTHS[peak_m], "index": peak_m, "user_messages": months[peak_m]},
        "peak_weekday": {"day": WEEKDAYS[peak_wd], "index": peak_wd, "user_messages": weekdays[peak_wd]},
        "busiest_day": {"date": busiest[0] and busiest[0].isoformat(), "user_messages": busiest[1]},
        "streak": longest_streak(set(per_day)),
        "longest_conversation": {
            "user_messages": sum(1 for m in longest.messages if m.role == "user"),
            "messages": len(longest.messages),
            "date": local(longest.messages[0].ts).date().isoformat(),
            "title_private": longest.title,
        },
        "language": {
            "top": lang_counts.most_common(1)[0][0] if lang_counts else None,
            "share": {k: round(v / total_lang, 3) for k, v in lang_counts.most_common(4)},
            "spoken": [k for k, v in lang_counts.most_common() if v / total_lang >= 0.08],
        },
        "code_languages": top(code_langs, 8),
        "title_keywords_private": top(title_words, 15, key="word"),
        "notes": [],
    }

    code_convs = [c for c in convs if c.source == "code"]
    if code_convs:
        tools, models, projects, exts = Counter(), Counter(), Counter(), Counter()
        tokens = Counter()
        branches = set()
        subagents = 0
        for c in code_convs:
            ex = c.extra
            for name, n in ex.get("tools", {}).items():
                tools[public_tool_name(name)] += n
            models.update(ex.get("models", {}))
            tokens.update(ex.get("tokens", {}))
            branches |= ex.get("branches", set())
            if ex.get("sidechain"):
                subagents += 1
            cwd = ex.get("cwd")
            if cwd:
                projects[Path(cwd).name or cwd] += 1
            for ext, n in ex.get("edited_exts", {}).items():
                lang = EXT_LANG.get(ext)
                if lang:
                    exts[lang] += n
        out["code"] = {
            "sessions": len(code_convs) - subagents,
            "subagent_sessions": subagents,
            "tokens": {**{k: tokens.get(k, 0) for k in ("input", "output", "cache_read", "cache_write")},
                       "total": sum(tokens.values())},
            "models": top(models, 5),
            "tools": top(tools, 10),
            "tool_calls": sum(tools.values()),
            "projects_private": top(projects, 8),
            "project_count": len(projects),
            "branch_count": len(branches),
            "edited_languages": top(exts, 8),
            "files_edited": sum(exts.values()),
        }
        span = (max(all_ts) - min(all_ts)).days
        if year is not None and span < 60:
            out["notes"].append(
                f"Claude Code history covers only {span + 1} days. Claude Code deletes old sessions "
                "(cleanupPeriodDays, default 30). Raise it in ~/.claude/settings.json for a full-year wrap."
            )
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", choices=["auto", "code", "export"], default="auto")
    ap.add_argument("--zip", help="claude.ai export: ZIP file, extracted folder, or conversations.json")
    ap.add_argument("--projects-dir", help="Claude Code projects dir (default ~/.claude/projects)")
    ap.add_argument("--year", default=str(datetime.now().year), help="year to wrap, or 'all'")
    ap.add_argument("--tz", help="IANA timezone or offset like -03:00 (default: system local)")
    ap.add_argument("-o", "--output", default="stats.json")
    args = ap.parse_args(argv)

    year = None if args.year == "all" else int(args.year)
    tz = resolve_tz(args.tz)
    convs: list[Conversation] = []

    if args.source in ("auto", "export") and args.zip:
        convs += parse_export.load(args.zip)
    elif args.source == "export":
        ap.error("--source export needs --zip")
    if args.source == "code" or (args.source == "auto" and not args.zip):
        root = Path(args.projects_dir).expanduser() if args.projects_dir else None
        convs += parse_code.load(root)

    if not convs:
        print("No conversations found. In claude.ai, attach the export ZIP (Settings > Privacy > Export data).",
              file=sys.stderr)
        return 2

    stats = compute(convs, tz, year)
    Path(args.output).write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    if stats.get("empty"):
        print(f"No activity in {year}. Try --year all.", file=sys.stderr)
        return 3
    t = stats["totals"]
    print(f"wrote {args.output}: {t['conversations']} conversations, {t['user_messages']} prompts, "
          f"{t['active_days']} active days ({stats['period']['first']} → {stats['period']['last']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
