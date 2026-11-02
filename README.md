# bot-state

Runtime state for the AAT bot, written by GitHub Actions through the contents API. **Do not edit by hand.**

| File | Purpose |
|---|---|
| `data/pending/state.json` | Current job, approval status and the clip/title dedupe vault |
| `data/reports/last_run.json` | Last run's analytics, strategy, clips and QA summary |
| `data/model_health.json` | Gemini models currently resting |

Code lives on `main`. This branch exists so frequent status commits never mix with it.
