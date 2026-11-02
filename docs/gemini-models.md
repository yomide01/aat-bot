# Gemini usage

All calls use the Gemini Developer API with Flash and Flash-Lite models only (they have free-tier quota). Pro models are
deliberately excluded because they are paid. Model names were verified against `ListModels` for this project's key.

## Pools

| Pool | Used for | Order (first tried to last) |
|---|---|---|
| **Video** | Judging raw clips, final QA review | `gemini-2.5-flash`, `3.6-flash`, `3.5-flash`, `3-flash-preview`, `3.8-flash`, `3.7-flash`, `3.5-flash-lite`, `3.1-flash-lite` |
| **Text** | Strategy, ranking, titles, co-pilot chat | `3.6-flash`, `3.5-flash`, `3-flash-preview`, `2.5-flash`, `3.8-flash`, `3.7-flash`, `3.5-flash-lite`, `3.1-flash-lite` |
| **Light** | Title fact-check | `3.5-flash-lite`, `2.5-flash`, `3.1-flash-lite`, `3-flash-preview`, `3.6-flash`, `3.5-flash` |

The order comes from live tests (`tools/diagnose_gemini.py`):

- `gemini-2.5-flash` was the only model that reported audio tokens and heard sounds consistently, and answered in 1-3 s.
- `gemini-3.8-flash` and `3.7-flash` took 54-127 s for a one-word reply and frequently returned HTTP 503.

## Calls

| Task | Function | Input | Temperature | Timeout |
|---|---|---|---|---|
| Judge a clip | `clip_scorer.score_clip_visually` | Video + audio at **4 fps** | 0.2 | 40 s |
| Channel strategy | `Director.analyze_channel_and_evolve_strategy` | Analytics + playbook | 0.4 | 40 s |
| Rank the top five | `Director.curate_and_rank_top_clips` | Clip descriptions | 0.35 | 40 s |
| Write packaging | `Director.generate_dynamic_short_packaging` | Final lineup | 0.45 | 40 s |
| Fact-check packaging | `Director.verify_packaging_claims` | Title vs clip descriptions | 0.0 | 40 s |
| Final QA | `Director.review_video_with_gemini_vision` | Rendered video + audio at **3 fps** | 0.15 | 50 s |
| Co-pilot chat | `TelegramCopilot.ask_gemini_copilot` | Question + live analytics | 0.55 | 25 s |

Gemini samples video at only 1 frame per second by default. In a live test it caught 2 of 8 quick color flashes at that
rate and 7 of 8 at 4 fps, so every video call sets `video_metadata.fps` explicitly.

## Model health

`ai/model_health.py` remembers failures between runs (saved to the `bot-state` branch):

| Failure | Rest time |
|---|---|
| HTTP 404 (model retired) | 6 h |
| HTTP 429, daily quota or `limit: 0` | until quota reset (midnight Pacific) |
| HTTP 429 with `retryDelay` | the delay Google gave |
| HTTP 429, generic quota | 45 min |
| HTTP 5xx (overloaded) | 10 min |
| Timeout / network | 5 min |

Resting models are tried last, soonest-to-recover first. If every model rests, the run still attempts them rather than failing silently.

## Honesty rules

- If QA cannot run, it reports `qa_ran: false` and no score. It never invents one.
- Titles, banners and descriptions are checked against what the clips really show before rendering.
