---
description: Generate your Claude Wrapped — a Spotify-Wrapped-style recap of your Claude usage
argument-hint: "[year|all] [path/to/claude-export.zip]"
---

Make my Claude Wrapped using the `wrapped` skill.

Arguments (optional): $ARGUMENTS
- A 4-digit year or `all` sets the period. The default is the current year.
- A path to a `.zip` or `conversations.json` means: use that claude.ai export.
  With no path, use my Claude Code history.

The skill's scripts live in `${CLAUDE_PLUGIN_ROOT}/skills/wrapped/`. Write
`stats.json`, `copy.json` and `wrapped.html` to a temporary or scratch directory, not to
my current project.
