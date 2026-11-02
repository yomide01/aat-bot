# Operations

## Secrets (Settings > Secrets and variables > Actions)

| Secret | Purpose |
|---|---|
| `GEMINI_API_KEY` | Gemini Developer API key (free tier works) |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Approval messages and co-pilot |
| `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET` | Google OAuth client |
| `YOUTUBE_REFRESH_TOKEN`, `YOUTUBE_ACCESS_TOKEN` | Created by sending `/youtube CODE` to the Telegram bot; refreshed automatically |

`GITHUB_TOKEN` is provided by Actions. Workflows need `contents: write` (already set) to save state and refresh tokens.

## First run

1. Add the secrets above.
2. Run **Daily Run** manually (Actions tab > Daily Run > Run workflow).
3. Approve the video in Telegram. Later runs happen daily at 15:23 UTC.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Telegram says "only N brand-new clips passed" | Strict clip checks or all candidates already used | Run again; check `data/reports/last_run.json` on `bot-state` |
| "QA: not run" in the approval message | No Gemini model answered | Check `data/model_health.json`; quota resets at midnight Pacific |
| Workflows stopped running | GitHub disables scheduled workflows after 60 days of repo inactivity | Re-enable in the Actions tab |
| Approval tap does nothing | Pending video artifact expired (10 days) | Send `/reset` and run **Daily Run** again |
| A Gemini model keeps failing | Overloaded or out of free quota | It rests automatically; see [gemini-models.md](gemini-models.md) |

## Development

```bash
pip install -e ".[dev]"
python -m pyflakes src tests tools
python -m unittest discover -s tests -t .
python tools/diagnose_gemini.py   # needs GEMINI_API_KEY
```

CI runs lint and tests on every push and pull request.
