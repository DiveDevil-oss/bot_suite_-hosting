# Changelog

## 1.0.0 (2026-12-03)

First public release.

- Control panel to start, stop and restart several bots, with live logs, stats and health lights
- Auto-restart policies, watchdog, log rotation and re-attaching to running bots
- Per-bot `.env` secrets and per-bot Python / virtual environment
- Desktop and Discord webhook crash alerts, tray icon, Start with Windows
- `bot_suite_sdk` helper module, plus basic and Discord bot templates
- Neutral, configurable branding (`ui/theme.py`)
- `bots.json` is now local and git-ignored; `bots.example.json` is the committed starting point
