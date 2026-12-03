# Claude Wrapped

Your year with Claude, Spotify Wrapped style. 🎁

Ask Claude for your Wrapped and it turns your own conversations into a short, animated
story: what you talked about most, the hour you're most curious, your longest streak,
how many pages you wrote, how many times you said "thank you", and the persona that
sums up your year. Every slide has a **Save image** button, ready for Stories.

It works for everyone, whether you plan trips, study, cook, write, or code. People who
use Claude Code get a few extra slides about coding.

> Unofficial fan project. Not affiliated with or endorsed by Anthropic.

**Your privacy:** Claude reads your history inside your own chat, in the sandbox it
already uses. Only totals and general themes reach the page. The content of your
conversations, their titles and project names are never shown, and nothing is sent to
any other server.

## Use it on claude.ai (web, desktop, Windows, phone)

1. **Get the skill:** download `wrapped-skill.zip` from the
   [latest release](https://github.com/gustavofdeoliveira/claude-wrapped/releases/latest).
2. **Add it to Claude:** in claude.ai, open **Settings → Capabilities**, make sure code
   execution is on, and upload the ZIP under **Skills**.
3. **Export your history:** **Settings → Privacy → Export data** (in a browser or the
   desktop app). You'll get an email with a download link.
4. **Ask for your Wrapped:** start a new chat, attach the ZIP from the email, and say
   *"make my Claude Wrapped"*.

On a phone, the export can't be requested from the app, but once the email arrives you
can attach the ZIP from your phone. No export yet? Ask anyway: Claude can make a quick
recap from your past chats while you wait (themes and highlights, without exact numbers).

## Use it in Claude Code

```
/plugin marketplace add gustavofdeoliveira/claude-wrapped
/plugin install wrapped-for-claude@wrapped-for-claude
```

Then:

```
/wrapped                             # this year, from your Claude Code history
/wrapped all                         # everything
/wrapped ~/Downloads/data-2026.zip   # from a claude.ai export instead
```

Claude Code keeps only the last **30 days** of sessions by default. For a full-year
wrap, raise the limit in `~/.claude/settings.json`:

```json
{ "cleanupPeriodDays": 365 }
```

## What's in your Wrapped

| Everyone | Also for people who code |
|---|---|
| Messages, conversations, active days | Top programming languages |
| Favorite hour and busiest month | Top tools |
| Longest streak and longest conversation | Tokens, sessions, projects |
| Top topics (travel, studying, recipes…) | |
| Pages written, questions, files shared | |
| "Thank you" and "please" counter | |
| Your persona of the year + share card | |

## How it works

```
skills/wrapped/
├── SKILL.md              # the flow Claude follows
├── scripts/stats.py      # history → stats.json (totals only, Python stdlib)
├── scripts/render.py     # stats.json + copy.json → wrapped.html
├── assets/template.html  # fixed, animated slide template
└── examples/             # sample copy for general and developer audiences
```

The template is fixed, so every Wrapped looks consistent. Claude only writes the text,
in your language.

### Run the scripts yourself

```bash
mkdir -p out   # outputs hold your history: keep them out of skills/wrapped (out/ is gitignored)
python3 skills/wrapped/scripts/stats.py --source export --zip ~/Downloads/data.zip --tz=America/Sao_Paulo -o out/stats.json
python3 skills/wrapped/scripts/stats.py --source code -o out/stats.json     # Claude Code history
python3 skills/wrapped/scripts/render.py --stats out/stats.json --copy skills/wrapped/examples/copy.example.json -o out/wrapped.html
open out/wrapped.html
```

Preview the template with sample data:

```bash
python3 skills/wrapped/scripts/render.py --stats examples/sample-stats.general.json \
  --copy skills/wrapped/examples/copy.example.json -o out/wrapped.html
python3 skills/wrapped/scripts/render.py --stats examples/sample-stats.dev.json \
  --copy skills/wrapped/examples/copy.example.dev.json -o out/wrapped-dev.html
```

## Development

```bash
python3 -m unittest discover tests     # parser + stats tests (synthetic data)
./scripts/build-skill-zip.sh           # dist/wrapped-skill.zip for claude.ai (git-tracked files only)
```

Both history formats are undocumented and may change. The parsers skip anything they
don't recognize. If your Wrapped looks off, please open an issue.

## License

MIT
