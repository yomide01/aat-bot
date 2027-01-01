# AAT: Autonomous YouTube Shorts Studio

AAT runs a YouTube Shorts channel end to end. Every day it reads the channel's analytics, picks a sub-niche, finds candidate
clips, has **Gemini watch and listen to them**, assembles a 9:16 ranked compilation, reviews the finished video again,
and sends it to Telegram. Nothing is published until a human taps **Approve**.

It runs entirely on GitHub Actions. No server is required.

## How it works

```mermaid
flowchart LR
    A[Analytics<br/>YouTube APIs] --> B[Strategy<br/>Gemini]
    B --> C[Discover<br/>candidate clips]
    C --> D[Dedupe<br/>IDs + visual deduplication]
    D --> E[Judge<br/>Gemini video + audio]
    E --> F[Rank #5 to #1]
    F --> G[Package<br/>title + fact-check]
    G --> H[Render 9:16<br/>ffmpeg]
    H --> I[QA<br/>Gemini re-watches]
    I --> J{Telegram<br/>approval}
    J -->|Approve| K[Publish<br/>YouTube Shorts]
    J -->|Reject| L[Record + stop]
```

See [docs/architecture.md](docs/architecture.md) for the full pipeline, [docs/gemini-models.md](docs/gemini-models.md) for how the
Gemini models are used, and [docs/operations.md](docs/operations.md) for setup and troubleshooting.

## Repository layout

```
src/aat/
  cli.py               command-line entry point (python -m aat --action ...)
  orchestrator/        pipeline.py (clip -> video) and approval.py (Telegram approval + publishing)
  ai/                  director.py (strategy, ranking, packaging, QA), model_health.py, algorithm_playbook.py, packaging_guard.py
  sourcing/            discovery.py, downloader.py, clip_scorer.py, visual_dedup.py, niches.py, rights.py
  video/               compiler.py (ffmpeg rendering), probe.py
  telegram/            dispatcher.py (approval messages), inbox.py, bot.py (co-pilot), format.py
  posting/             youtube.py (Data + Analytics API client)
  core/                config.py, state_store.py, token_store.py, logger.py, text.py
tests/                 unit and integration tests
tools/                 diagnose_gemini.py (checks which models respond and hear audio)
docs/                  architecture, Gemini models, operations
.github/workflows/     daily-run, approval-check, ci, gemini-diagnostics
```

Runtime state (pending video, run reports, model health) is stored on the `bot-state` branch so this branch stays clean.

## Install your own copy

1. Click **Use this template** (or fork) on GitHub. Each copy uses its own keys, channel and state.
2. Get a [Gemini API key](https://aistudio.google.com/apikey), create a Telegram bot with @BotFather, and note your chat ID.
3. In Google Cloud, enable the YouTube Data and YouTube Analytics APIs and create an OAuth client (type **Web application**)
   with `http://localhost` as an authorised redirect address.
4. Add the values as [repository secrets](docs/operations.md), then enable the workflows in the **Actions** tab
   (GitHub switches scheduled workflows off in forks).
5. Send `/login` to your bot to connect your YouTube channel, then run **Daily Run**.

## Quick start (on your own computer)

```bash
pip install -e ".[dev]"          # Python 3.12+, ffmpeg on PATH
cp .env.example .env             # fill in the keys
python -m unittest discover -s tests -t .
python -m aat --action prepare   # build one Short locally
```

In GitHub, add the secrets listed in [docs/operations.md](docs/operations.md), then run the **Daily Run** workflow once.

## Commands

| Command | What it does |
|---|---|
| `python -m aat --action prepare` | Analyse, source, judge, edit and QA one Short |
| `python -m aat --action announce` | Send it to Telegram and publish on Approve |
| `python -m aat --action watch` | Process late Approve/Reject taps and Telegram commands |
| `python -m aat --action daily` | `prepare` then `announce` |
| `python -m aat --action subagent` | Run the Telegram co-pilot continuously (optional, needs an always-on machine) |

## Responsible use

Operators are responsible for complying with YouTube's policies and with the rights of any content they use.
