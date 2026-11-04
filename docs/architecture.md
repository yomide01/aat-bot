# Architecture

## The daily pipeline

```mermaid
flowchart TD
    W1["Daily Run workflow<br/>15:23 UTC"] --> P1
    subgraph PREPARE ["prepare"]
        P1["1. Analytics<br/>YouTube Data + Analytics APIs"] --> P2["2. Strategy<br/>Director reads the numbers"]
        P2 --> P3["3. Pick a sub-niche + concept<br/>rotates, every niche must be funny"]
        P3 --> P4["4. Discover candidate clips"]
        P4 --> P5["5. Download + dedupe<br/>IDs, creator, visual deduplication"]
        P5 --> P6["6. Judge each clip<br/>Gemini watches video + audio at 4 fps"]
        P6 --> P7["7. Curate and rank #5 to #1<br/>prefers clips that truly show the concept"]
        P7 --> P8["8. Package<br/>title, banner, description + fact-check"]
        P8 --> P9["9. Render 9:16 with ffmpeg"]
        P9 --> P10["10. QA<br/>Gemini re-watches the final video at 3 fps"]
        P10 -->|problems found| P11["fix: swap clip / retime / retitle"]
        P11 --> P9
    end
    P10 -->|clean| A1
    subgraph ANNOUNCE ["announce"]
        A1["Send video + summary to Telegram"] --> A2{"Approve or Reject?"}
        A2 -->|Approve| A3["Upload to YouTube Shorts"]
        A2 -->|Reject| A4["Record rejection"]
    end
    W2["Approval Check workflow<br/>every 30 min"] -.late taps.-> A2
    A3 --> S["State saved on bot-state branch"]
    A4 --> S
```

## Stages in detail

| # | Stage | Module | Notes |
|---|---|---|---|
| 1 | Analytics | `posting/youtube.py` | Per-video views, retention, traffic sources, audience geography |
| 2 | Strategy | `ai/director.py`, `ai/algorithm_playbook.py` | Facts are computed from the data; advice is limited to what YouTube has publicly confirmed |
| 3 | Sub-niche | `sourcing/niches.py` | 16 sub-niches, rotated; every one carries a "must be funny" rule |
| 4 | Discovery | `sourcing/discovery.py` | Candidate clips from public short-video platforms |
| 5 | Dedupe | `orchestrator/pipeline.py`, `sourcing/visual_dedup.py` | Vault of used IDs, URLs, creators, and perceptual hashes of frames |
| 6 | Judge | `sourcing/clip_scorer.py` | Gemini receives the clip's video and audio; scores humor, hook, payoff, and whether it shows the concept |
| 7 | Rank | `ai/director.py` | Orders the final five; on-concept clips are preferred |
| 8 | Package | `orchestrator/pipeline.py`, `ai/packaging_guard.py` | Title is fact-checked against what the clips show; rewritten if not |
| 9 | Render | `video/compiler.py` | 1080x1920; vertical clips fill the frame, wide clips sit over a blurred background; top banner; audio normalised to -14 LUFS |
| 10 | QA | `ai/director.py` | Re-watches the rendered video; fixes and re-watches up to 2 rounds |
| - | Approval | `telegram/dispatcher.py`, `orchestrator/approval.py` | Human tap required before anything is published |

## Approval states

`awaiting` -> `posting` -> `posted`, or `rejected` / `expired`. The pending video is kept as the `aat-pending` workflow artifact
(10 days) so a late tap can still publish it.

## Where state lives

All persistent state is small JSON on the `bot-state` branch (`src/aat/core/state_store.py`):

| File | Purpose |
|---|---|
| `data/pending/state.json` | Current job, approval status, and the dedupe vault |
| `data/reports/last_run.json` | Last run's analytics, strategy, clips and QA summary |
| `data/model_health.json` | Gemini models currently resting (overloaded or out of free quota) |

## Workflows

| Workflow | Trigger | Purpose |
|---|---|---|
| `daily-run.yml` | 15:23 UTC daily + manual | Run `prepare` then `announce` |
| `approval-check.yml` | every 30 min, 06:00-22:59 UTC | Process late approvals and Telegram commands |
| `ci.yml` | push / pull request | Lint and test |
| `gemini-diagnostics.yml` | manual | Check which models respond and hear audio |
