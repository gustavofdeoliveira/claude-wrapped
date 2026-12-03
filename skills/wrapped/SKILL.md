---
name: wrapped
description: Build the user's "Claude Wrapped" — a Spotify-Wrapped-style, animated slide recap of how they used Claude this year — from their Claude Code history (~/.claude/projects) or a claude.ai data export ZIP, and publish it as an HTML artifact. Use when the user asks for their Claude Wrapped, a year in review / retrospective of their Claude usage, "my stats with Claude", or runs /wrapped.
---

# Claude Wrapped

You turn the user's own Claude history into a short, fun, shareable slide recap. A fixed
template does the design. Your job: get the data, compute stats with the bundled script,
write the personal copy, render, publish.

All paths below are relative to this skill's directory (the folder that holds this
SKILL.md). Run the scripts with `python3`. They need only the standard library.

## 1. Find the data

Pick the first that applies:

1. **Claude Code** (a `~/.claude/projects` folder exists in this environment): use
   `--source code`. No upload needed.
2. **claude.ai export ZIP attached** (look in the uploads folder, for example
   `/mnt/user-data/uploads/`, for a `.zip` or `conversations.json`): use
   `--source export --zip <path>`.
   If both exist and the user wants both, pass `--source auto --zip <path>`; that
   reads the ZIP only. Run twice and tell the user which one you used, rather than
   double-counting.
3. **Neither**: tell the user how to get the export, in their language. Keep it short:
   - On claude.ai web or the Desktop app: Settings → Privacy → Export data. A download
     link arrives by email. Attach the ZIP here and ask again.
   - The mobile apps can't start the export, but the ZIP can be attached from the phone
     once it has arrived.
   Offer a **quick mode** while they wait: if past-chat search is available, search
   their history and write a qualitative recap (themes, memorable moments) with no
   exact numbers, using the same template and copy, with every stat field you can't know
   left out. Say clearly that the numbers need the export.

## 2. Compute the stats

```bash
python3 scripts/stats.py --source code --year 2026 --tz=America/Sao_Paulo -o stats.json
```

- `--year`: defaults to the current year; `all` covers everything. If the script exits
  with code 3 (no activity that year), offer `--year all`.
- `--tz`: the hours and dates depend on it. In Claude Code the system timezone is
  usually right, so omit it. In the claude.ai sandbox the clock is UTC: infer the user's
  timezone from context (their language or city) or ask in one short question. Pass offsets
  with `=` (`--tz=-03:00`).
- The script prints a one-line summary. Read `stats.json` before writing anything.

`stats.json` holds aggregates only. Fields ending in `_private` (the longest
conversation's title, project names, title keywords) are for your understanding, and
`render.py` strips them from the page.

## 3. Write the copy (`copy.json`)

Write in the user's language: `stats.language.top` (`pt` → `pt-BR`, …), unless the user
has been writing to you in another language. Set `lang` to a BCP 47 tag; the template
formats dates and numbers with it.

Tone: like Spotify Wrapped. Warm, playful, a little teasing, never mean. Short lines.
Specific beats generic: tie every line to a real number from `stats.json`. Don't invent
numbers. Don't mention conversation titles, project names, or anything private unless
the user agreed (step 5).

Follow the shape of `examples/copy.example.json` (a full Portuguese example; outline here):

```json
{
  "lang": "pt-BR",
  "page_title": "Meu Claude Wrapped 2026",
  "brand": "Claude Wrapped",
  "slides": {
    "intro":     {"kicker": "2026", "title": "...", "body": "..."},
    "volume":    {"kicker": "...", "title": "prompts this year", "body": "..."},
    "hours":     {"kicker": "...", "title": "...", "body": "..."},
    "calendar":  {"kicker": "...", "body": "..."},
    "streak":    {"kicker": "...", "title": "days in a row", "body": "..."},
    "longest":   {"kicker": "...", "title": "prompts in one conversation", "body": "..."},
    "languages": {"kicker": "...", "title": "...", "body": "..."},
    "tools":     {"kicker": "...", "title": "...", "body": "..."},
    "tokens":    {"kicker": "...", "title": "tokens", "body": "..."},
    "topics":    {"kicker": "...", "title": "...", "body": "..."},
    "persona":   {"kicker": "..."},
    "summary":   {"kicker": "2026", "title": "...", "body": "..."}
  },
  "persona": {"emoji": "🛠️", "name": "...", "description": "..."},
  "topics": ["...", "..."],
  "labels": {
    "conversations": "...", "active_days": "...", "peak_weekday": "...", "tool_calls": "...",
    "output_tokens": "...", "cache_tokens": "...", "sessions": "...", "projects": "...",
    "persona": "...", "prompts": "...", "favorite_hour": "...", "streak": "...",
    "top_language": "...", "tokens": "...", "unofficial": "...", "history_note": "...",
    "top_languages": "...", "top_tools": "...", "top_topics": "...", "next": "...",
    "save_image": "...", "save": "...", "share": "...", "close": "...", "saving": "...",
    "saved": "...", "save_hint": "...", "save_error": "..."
  }
}
```

- Every field is optional; missing ones fall back to short English defaults, so translate
  all the `labels`.
- **Slides that show up depend on the data**: `streak` only if the streak is longer than 1
  day; `tools` and `tokens` only with Claude Code data; `topics` only if you set
  `topics`. Don't write copy for slides that won't show.
- **Persona**: the closing slide. Base it on `persona_hint` (night_owl, early_bird,
  daytime, evening) combined with the strongest trait (top tool, top language, streak,
  volume). Give it an original name of two to four words, one emoji, and one or two
  sentences.
- **Topics** (export mode): read `title_keywords_private` and group them into up to 5
  short, general labels ("Python & data", "Travel plans"). Labels must not reveal
  anything sensitive (health, finances, people's names, work secrets). When in doubt,
  leave them out.
- **`history_note`**: only if `stats.notes` is not empty (Claude Code keeps 30 days by
  default). One short sentence in the user's language.

## 4. Render

```bash
python3 scripts/render.py --stats stats.json --copy copy.json -o wrapped.html
```

Add `--show-longest-title` only if the user said the longest conversation's title may
appear. Never edit `assets/template.html` or redesign the page for a single wrap.

## 5. Privacy check, then publish

Before publishing, tell the user in one or two lines what the page will show (numbers,
persona, top languages and tools, topic labels if any) and that conversation text,
titles and project names are not included. Ask about the longest title only if it would
add something.

Then publish `wrapped.html`:

- **Claude Code with the Artifact tool**: publish the file as an artifact (icon: `chart`)
  with `capabilities: {"downloads": true}`, so the "Save image" button can hand
  the PNG to the viewer. Give the user the link.
- **claude.ai**: create an HTML artifact whose content is exactly the contents of
  `wrapped.html`.
- **Neither available**: tell the user where `wrapped.html` is so they can open it in a
  browser.

End with one line: the link (or the file), and a tip that every slide has a "Save image"
button that exports a 1080×1920 PNG for Stories, with the last slide made for sharing.

## Notes

- Unofficial fan project: never use Anthropic logos or present the page as an Anthropic
  product. The footer says so already.
- If a script fails, show the error and fix the call (path, flag). Don't hand-compute
  stats instead of the script.
