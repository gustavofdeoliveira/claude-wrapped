# Claude Wrapped

Your year with Claude, Spotify Wrapped style. Claude reads **your own** history,
computes the stats locally with a small Python script, writes playful copy in your
language, and publishes an animated slide recap as an artifact you can share.

> Unofficial fan project. Not affiliated with or endorsed by Anthropic.

**What you get:** prompts and conversations, your favorite hour, your busiest month,
your longest streak, your longest conversation, your top languages, and a "persona of
the year". With Claude Code data you also get your top tools, tokens, sessions and
projects. Every slide has a **Save image** button that exports a 1080×1920 PNG, ready
for Stories.

**Privacy:** only aggregates reach the page. Conversation text, titles and project names
stay out unless you explicitly say otherwise. Nothing is sent to any server other than
the Claude session you are already using.

## Use it in Claude Code (plugin)

```
/plugin marketplace add gustavofdeoliveira/claude-wrapped
/plugin install wrapped-for-claude@wrapped-for-claude
```

Then run:

```
/wrapped                     # this year, from your Claude Code history
/wrapped all                 # everything
/wrapped ~/Downloads/data-2026.zip   # from a claude.ai export instead
```

Claude Code keeps only the last **30 days** of sessions by default. For a full-year
wrap next time, raise the limit in `~/.claude/settings.json`:

```json
{ "cleanupPeriodDays": 365 }
```

## Use it on claude.ai (web, desktop, Windows, mobile)

1. Download `wrapped-skill.zip` from the
   [latest release](https://github.com/gustavofdeoliveira/claude-wrapped/releases/latest).
2. In claude.ai, go to **Settings → Capabilities**, turn on code execution, and upload
   the ZIP under **Skills**.
3. Export your data: **Settings → Privacy → Export data** (web or desktop). The link
   arrives by email.
4. Start a chat, attach the export ZIP, and ask: *"make my Claude Wrapped"*.

The mobile apps can't start the export, but once the email arrives you can attach the
ZIP from your phone. No export yet? Ask anyway: Claude can do a quick, number-free
recap from past-chat search while you wait.

## How it works

```
skills/wrapped/
├── SKILL.md              # the flow Claude follows
├── scripts/stats.py      # history → stats.json (aggregates only, stdlib only)
├── scripts/render.py     # stats.json + copy.json → wrapped.html
└── assets/template.html  # fixed, animated slide template
```

The template is fixed, so every wrap looks consistent. Claude writes only the text
(`copy.json`).

### Run the scripts yourself

```bash
cd skills/wrapped
python3 scripts/stats.py --source code -o stats.json            # Claude Code history
python3 scripts/stats.py --source export --zip ~/Downloads/data.zip --tz=America/Sao_Paulo
python3 scripts/render.py --stats stats.json --copy examples/copy.example.json -o wrapped.html
open wrapped.html
```

Preview the template with sample data:

```bash
python3 skills/wrapped/scripts/render.py \
  --stats examples/sample-stats.json \
  --copy skills/wrapped/examples/copy.example.json -o wrapped.html
```

## Development

```bash
python3 -m unittest discover tests     # parser + stats tests (synthetic data)
./scripts/build-skill-zip.sh           # dist/wrapped-skill.zip for claude.ai
```

Both history formats are undocumented and may change. The parsers skip anything they
don't recognize. If your wrap looks off, please open an issue.

## License

MIT
