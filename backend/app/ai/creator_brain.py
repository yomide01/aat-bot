import json
import base64
import subprocess
import time
from pathlib import Path
from typing import Dict, Any, List, Optional
import httpx
from ..core.config import settings, DATA_DIR
from ..core.logger import logger
from ..sourcing.funny_scorer import MODEL_POOL, ordered_active_models, record_model_error
from ..core.text import shorten
from . import algorithm_playbook as ap

_LAST_USED_MODEL: str = "gemini-3.8-flash"


class GeminiCreatorBrain:
    """
    Self-Learning Multimodal AI Content Creator, YouTube Shorts Algorithm Scientist & Ranking Director.
    Powered by the Gemini 3.8 Flash / 3.7 Flash / 3.6 Flash / 3.5 Flash Multimodal Pool
    (with `gemini-2.5-flash` as the dead-last emergency fallback).
    - Audits every single video ever published on the channel (views, velocity views/hr, duration,
      publish hour in WAT, Average View Duration, Average View Percentage, Likes %, Comments %,
      Shares, Subscribers Gained, Shorts Feed vs Search traffic split, and US/NG/Global audience geography)
    - Formulates genuinely adaptive, non-repetitive editorial, ranking, and packaging tactics
      derived from live channel data and the actual visual/audio story arcs of the clips
    - Never repeats canned hooks, title formulas, or rigid templates.
    """

    BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"

    CATEGORY_MAP = {
        "epic_fails": "23",
        "football_moments": "17",
        "pranks": "23",
        "embarrassing_moments": "23",
        "funny_moments": "23",
        "wild_moments": "24",
        "crazy_moments": "24",
        "instant_karma": "23",
        "gym_fails": "17",
        "basketball_highlights": "17",
        "cute_moments": "15",
        "plot_twists": "24",
        "wedding_party_fails": "23",
        "work_fails": "23",
        "skills_200iq": "24",
        "animals": "15",
    }

    def __init__(self, api_key: str = settings.GEMINI_API_KEY, model: str = settings.GEMINI_MODEL):
        self.api_key = api_key
        self.model = model

    def _ordered_models(self, light: bool = False, has_video: bool = False) -> List[str]:
        return ordered_active_models(light=light, kind="video" if has_video else "text")

    def _call_gemini_json(
        self,
        parts: List[Dict[str, Any]],
        temperature: float = 0.35,
        timeout: float = 40.0,
        light: bool = False,
    ) -> Dict[str, Any]:
        global _LAST_USED_MODEL
        payload = {
            "contents": [{"parts": parts}],
            "generationConfig": {"response_mime_type": "application/json", "temperature": temperature},
        }
        last_err = None
        for model_name in self._ordered_models(light, has_video=any("inline_data" in p for p in parts)):
            endpoint = f"{self.BASE_URL}/{model_name}:generateContent"
            try:
                with httpx.Client(timeout=httpx.Timeout(timeout, connect=10.0), headers={"x-goog-api-key": self.api_key}) as client:
                    resp = client.post(endpoint, json=payload)
                if resp.status_code in (429, 500, 503, 404):
                    record_model_error(model_name, resp.status_code, resp.text[:600])
                    last_err = f"{model_name}:{resp.status_code}"
                    continue
                resp.raise_for_status()
                text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                _LAST_USED_MODEL = model_name
                return json.loads(text)
            except Exception as exc:
                record_model_error(model_name, 0, str(exc))
                last_err = f"{model_name}:{exc}"
        raise RuntimeError(f"Gemini model pool exhausted ({last_err})")

    def analyze_channel_and_evolve_strategy(
        self,
        analytics_data: Dict[str, Any],
        used_titles: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Adaptive Per-Video & Channel-Wide YouTube Shorts Intelligence Engine:
        Studies EVERY published video on the channel plus YouTube Analytics API v2 reports
        (retention %, traffic sources, audience geography, publish time in WAT, velocity)
        and synthesizes a custom, non-repetitive strategy based on what the data actually shows.
        """
        recent_videos = analytics_data.get("recent_videos") or []
        ap.annotate_relative_performance(recent_videos)  # honest labels instead of invented "algorithm tiers"
        diag = ap.diagnose(analytics_data)
        report = analytics_data.get("report") or {}
        traffic_sources = analytics_data.get("traffic_sources") or []
        top_countries = analytics_data.get("top_countries") or []
        best_window_wat = analytics_data.get("best_upload_window_wat") or "16:30 - 19:30 WAT (11:30 AM - 2:30 PM EST)"
        total_views = int(analytics_data.get("total_views") or 0)
        subs = int(analytics_data.get("subscribers") or 0)

        vid_count = len(recent_videos)
        total_recent_views = sum(int(v.get("views", 0)) for v in recent_videos)
        total_recent_likes = sum(int(v.get("likes", 0)) for v in recent_videos)
        total_recent_comments = sum(int(v.get("comments", 0)) for v in recent_videos)
        like_rate = (total_recent_likes / max(1, total_recent_views)) * 100.0
        comment_rate = (total_recent_comments / max(1, total_recent_views)) * 100.0
        avg_view_dur = float(report.get("averageViewDuration") or 0.0)
        avg_view_pct = float(report.get("averageViewPercentage") or 0.0)
        shares = int(report.get("shares") or 0)
        subs_gained = max(subs, int(report.get("subscribersGained") or 0))

        video_lines = []
        for idx, v in enumerate(recent_videos, start=1):
            avp_str = f", AVP={v.get('avg_view_pct')}%" if v.get("avg_view_pct") else ""
            avd_str = f", AVD={v.get('avg_view_duration_sec')}s" if v.get("avg_view_duration_sec") else ""
            video_lines.append(
                f"{idx}. \"{v.get('title')}\" [ID: {v.get('id')}]\n"
                f"   • Published: {v.get('published_wat')} ({v.get('age_hours')}h ago) | Length: {v.get('duration_sec')}s | Tier: {v.get('algo_tier')}\n"
                f"   • Views: {v.get('views'):,} ({v.get('velocity_vph')} views/hr) | Likes: {v.get('likes')} ({v.get('like_rate_pct')}%) | Comments: {v.get('comments')}{avd_str}{avp_str}"
            )
        videos_block = "\n".join(video_lines) if video_lines else "No published videos yet."

        traffic_block = (
            ", ".join(f"{t['source']}: {t['views']} views ({t['share_pct']}%)" for t in traffic_sources)
            or "SHORTS feed primary"
        )
        country_block = (
            ", ".join(f"{c['country']}: {c['views']} views ({c['share_pct']}%, AVP {c['avg_view_pct']}%)" for c in top_countries)
            or "Global (US/NG)"
        )
        past_titles_block = "\n".join(f"- {t}" for t in (used_titles or [])[:12]) or "None"

        facts = "\n".join(f"- {f}" for f in diag["findings"]) + "".join(f"\n- (caveat) {c}" for c in diag["caveats"])
        prompt = (
            "You are the strategist for a small YouTube Shorts COMEDY compilation channel. Be honest, plain and brief.\n\n"
            f"{ap.PLAYBOOK}\n\n"
            "=== FACTS COMPUTED FROM THE CHANNEL'S REAL DATA (never contradict these) ===\n"
            f"{facts}\n\n"
            f"=== TELEMETRY ===\n"
            f"• Subscribers: {subs} | Total views: {max(total_views, total_recent_views):,} | Shorts: {vid_count}\n"
            f"• Likes/views: {like_rate:.2f}% | Comments/views: {comment_rate:.3f}% | Shares: {shares}\n"
            f"• Traffic: {traffic_block}\n"
            f"• Audience: {country_block}\n\n"
            f"=== EVERY PUBLISHED VIDEO ({vid_count}) ===\n{videos_block}\n\n"
            f"=== PREVIOUSLY USED TITLES (do not reuse their formulas or gimmicks) ===\n{past_titles_block}\n\n"
            "RULES: 1) Use ONLY the playbook and the data above. Never invent algorithm tiers, phases or view thresholds. "
            "2) Do not claim a best upload hour or best video length from so few videos. "
            "3) Every video must be genuinely FUNNY, whatever the sub-niche. "
            "4) Never suggest fake errors or misleading details to bait comments; a genuine question about a real moment in the clips is fine. "
            "5) EVERY text field is ONE plain sentence, at most 140 characters, no jargon.\n\n"
            "Fill these fields:\n"
            "`shadowban_or_seed_status`: is the channel still being distributed, based on the facts.\n"
            "`per_video_autopsy`: for EVERY video, one short verdict (max 100 chars) using its real numbers.\n"
            "`viral_vs_stalled_reason`: the most likely reason the best video beat the weakest, or say there is not enough data.\n"
            "`engagement_diagnosis`: what the likes/comments/shares/subscribers say, plus ONE genuine way to spark reactions today.\n"
            "`peak_timing_insight`: what can honestly be said about upload timing.\n"
            "`ranking_tactic`: the order/arc for today's 5 clips so the funniest payoff lands where viewers are most likely still watching.\n"
            "`editing_pacing_sec`: seconds per clip between 8.0 and 11.5.\n"
            "`packaging_directive`: how today's title should hook in the first words while staying TRUE to the clips.\n\n"
            "Return strict JSON with exactly these keys: shadowban_or_seed_status, per_video_autopsy (list of "
            "{title, metrics, verdict}), viral_vs_stalled_reason, engagement_diagnosis, peak_timing_insight, "
            "ranking_tactic, editing_pacing_sec, packaging_directive."
        )

        try:
            res = self._call_gemini_json([{"text": prompt}], temperature=0.4, timeout=40.0)
            pacing = max(8.0, min(float(res.get("editing_pacing_sec", 9.5)), 11.5))
            res["editing_pacing_sec"] = pacing
            for k in ("shadowban_or_seed_status", "viral_vs_stalled_reason", "engagement_diagnosis", "peak_timing_insight",
                      "ranking_tactic", "packaging_directive"):
                res[k] = shorten(res.get(k, ""), 160)
            res["like_rate_pct"] = round(like_rate, 2)
            res["comment_rate_pct"] = round(comment_rate, 3)
            res["active_model"] = _LAST_USED_MODEL
            if not isinstance(res.get("per_video_autopsy"), list):
                res["per_video_autopsy"] = []
            logger.info(
                f"[bold magenta]Adaptive AI Strategist ({res['active_model']}):[/bold magenta] "
                f"Audited {vid_count} videos | Target Pacing={pacing:.1f}s/clip"
            )
            return res
        except Exception as exc:
            logger.warning(f"Channel strategy diagnosis fallback: {exc}")

        autopsies = [
            {
                "title": v.get("title", ""),
                "metrics": f"{int(v.get('views', 0)):,} views, {v.get('avg_view_pct') or '?'}% watched, {v.get('duration_sec', 0)}s",
                "verdict": f"{v.get('algo_tier')}.",
            }
            for v in recent_videos
        ]
        f = diag["findings"]
        return {
            "shadowban_or_seed_status": f[0] if f else "Not enough data yet.",
            "per_video_autopsy": autopsies,
            "viral_vs_stalled_reason": "Too few videos to say why one beat another; keep testing one change at a time.",
            "engagement_diagnosis": next((x for x in f if x.startswith("Engagement")), "Engagement looks normal for the channel size."),
            "peak_timing_insight": "Not enough videos to judge the best upload hour.",
            "ranking_tactic": "Open on the funniest visual, escalate, and save the biggest laugh for #1.",
            "editing_pacing_sec": 9.5,
            "packaging_directive": "Write a specific title that names the funniest moment shown and stays true to the clips.",
            "like_rate_pct": round(like_rate, 2),
            "comment_rate_pct": round(comment_rate, 3),
            "active_model": "rules (AI unavailable)",
        }

    def curate_and_rank_top_clips(
        self,
        subniche: Dict[str, Any],
        scored_pool: List[Dict[str, Any]],
        count: int = 5,
        strategy_directives: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Human-Editor Comparative Ranking Pass:
        Uses the full visual + audio comprehension of each watched clip (`what_happens`, `story_arc`,
        `audio_cue`, `standout_detail`, `why_rankworthy`) plus the adaptive channel strategy to
        select and rank #5 down to #1 like an experienced human creator.
        """
        if len(scored_pool) <= count:
            selected = list(scored_pool)
        else:
            selected = list(scored_pool[: max(count + 3, 8)])

        strat = strategy_directives or {}
        tactic = strat.get(
            "ranking_tactic",
            "Build a natural, escalating countdown from #5 to #1 based on the actual strength and story arc of each clip.",
        )

        pool_lines = []
        for idx, c in enumerate(selected):
            pool_lines.append(
                f"Candidate {idx}:\n"
                f"  • What Happens: \"{c.get('what_happens', '')}\"\n"
                f"  • Story Arc: \"{c.get('story_arc', '')}\" | Audio Cue: \"{c.get('audio_cue', '')}\"\n"
                f"  • Standout Human Detail: \"{c.get('standout_detail', '')}\" | Why Rankworthy: \"{c.get('why_rankworthy', '')}\"\n"
                f"  • Vibe: {c.get('actual_vibe', '')} | Score: {c.get('funny_score', 7.5)} | Hook: {c.get('hook_strength', 7.5)} | Climax: {c.get('climax_intensity', 7.5)} | Suggested Tag: \"{c.get('rank_label', '')}\""
            )

        target_n = min(count, len(selected))
        prompt = (
            "You are an experienced human YouTube Shorts creator and video editor building today's ranking compilation.\n"
            f"Sub-Niche: {subniche.get('label', subniche.get('id', 'Viral Moments'))}\n"
            f"Today's Editorial Strategy: {tactic}\n"
            f"Target Lineup: {target_n} clips played in countdown order from #{target_n} down to #1.\n\n"
            "=== WATCHED CLIPS (WITH FULL VISUAL & AUDIO NOTES) ===\n"
            + "\n".join(pool_lines) + "\n\n"
            "Your job as the Human Ranking Director:\n"
            f"1. Select the {target_n} best, most distinct clips (never include two clips of the same subject).\n"
            f"2. Rank them from #{target_n} down to #1 based on what ACTUALLY happens in each clip and how they flow together as a show:\n"
            f"   - Rank #{target_n} (Played first): Needs immediate visual clarity in the first second so viewers are hooked.\n"
            "   - Middle Ranks: Build momentum, variety, and escalating reactions.\n"
            "   - Rank #1: Delivers the most memorable, satisfying, or unbelievable climax in the lineup.\n"
            "3. For each rank, write `rank_label`: a sharp, natural 2-3 word human tag for the on-screen 1-5 list "
            "(max 18 chars) that specifically captures that clip's real action or standout detail (never generic filler).\n\n"
            "Return strict JSON:\n"
            "{\n"
            "  \"ranking\": [\n"
            f"    {{\"rank\": {target_n}, \"candidate_index\": 0, \"rank_label\": \"...\", \"punchline\": \"...\"}},\n"
            "    {\"rank\": 1, \"candidate_index\": 1, \"rank_label\": \"...\", \"punchline\": \"...\"}\n"
            "  ]\n"
            "}"
        )

        try:
            data = self._call_gemini_json([{"text": prompt}], temperature=0.35)
            items = data.get("ranking") or []
            used_indices = set()
            curated: List[Dict[str, Any]] = []
            items_sorted = sorted(items, key=lambda x: int(x.get("rank", 99)), reverse=True)
            for item in items_sorted:
                idx = int(item.get("candidate_index", -1))
                if 0 <= idx < len(selected) and idx not in used_indices:
                    used_indices.add(idx)
                    c = dict(selected[idx])
                    c["rank"] = target_n - len(curated)
                    if item.get("rank_label"):
                        c["rank_label"] = str(item["rank_label"]).strip()[:20]
                    if item.get("punchline"):
                        c["punchline"] = str(item["punchline"]).strip()[:55]
                    curated.append(c)
            if len(curated) == target_n:
                for i, c in enumerate(curated):
                    c["rank"] = len(curated) - i
                logger.info(
                    "[bold green]Director Ranked Clips (#5 -> #1):[/bold green] "
                    + " | ".join(f"#{c['rank']}: {c.get('rank_label')}" for c in curated)
                )
                return curated
        except Exception as exc:
            logger.warning(f"Director comparative ranking fallback: {exc}")

        top = sorted(selected, key=lambda c: c.get("funny_score", 0), reverse=True)[:count]
        if len(top) >= 3:
            best_climax = max(top, key=lambda c: (c.get("climax_intensity", 0), c.get("funny_score", 0)))
            rest = [c for c in top if c is not best_climax]
            best_hook = max(rest, key=lambda c: (c.get("hook_strength", 0), c.get("funny_score", 0)))
            middle = sorted([c for c in rest if c is not best_hook], key=lambda c: c.get("funny_score", 0))
            ordered = [best_hook, *middle, best_climax]
        else:
            ordered = sorted(top, key=lambda c: c.get("funny_score", 0))

        for i, c in enumerate(ordered):
            c["rank"] = len(ordered) - i
            if not c.get("rank_label"):
                c["rank_label"] = (c.get("punchline") or c.get("title", "Moment"))[:18]
        return ordered

    def generate_dynamic_short_packaging(
        self,
        niche_id: str,
        seed_topic: str,
        ranked_clips: List[Dict[str, Any]],
        credits_text: str,
        trending_titles: List[str] = None,
        used_titles: Optional[List[str]] = None,
        strategy_directives: Optional[Dict[str, Any]] = None,
        premise_verified: bool = False,
        matching_count: int = 0,
        revision_notes: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        default_cat_id = self.CATEGORY_MAP.get(niche_id, "23")
        strat = strategy_directives or {}
        past_titles_block = "\n".join(f"- {t}" for t in (used_titles or [])[:15]) or "None"

        clip_lines = []
        for c in ranked_clips:
            r = c.get("rank")
            action = c.get("what_happens") or c.get("punchline") or c.get("title", "")
            arc = c.get("story_arc") or ""
            audio = c.get("audio_cue") or ""
            detail = c.get("standout_detail") or ""
            vibe = c.get("actual_vibe") or niche_id
            label = c.get("rank_label") or ""
            comm = c.get("commentary") or ""
            clip_lines.append(
                f"- Rank #{r} [Vibe: {vibe} | On-Screen Label: '{label}']:\n"
                f"  • Action: \"{action}\"\n"
                f"  • Story Arc: \"{arc}\" | Audio: \"{audio}\" | Standout Detail: \"{detail}\"\n"
                f"  • Editorial Note: \"{comm}\""
            )
        clips_block = "\n".join(clip_lines)
        trends_block = "\n".join(f"- {t}" for t in (trending_titles or [])[:5]) or "None"

        prompt = (
            "You are a sharp, creative human YouTube Shorts creator writing the title, top banner hook, and description "
            "for the ranking video you just edited.\n\n"
            "STRICT HUMAN CREATOR RULES:\n"
            "1. Ground everything in the ACTUAL scenes, story arcs, audio cues, and standout details of the clips below.\n"
            "2. NEVER repeat or imitate any title structure or parenthetical suffix in `Previously Used Titles` "
            "(do NOT keep reusing '(Did #2 Rob #1?)' or '(Wait For #1!)').\n"
            "3. Write `video_title` like a real human YouTube Shorts creator: you can spotlight the wildest specific moment "
            "in the lineup (e.g., referencing what happens in #1 or #3) combined with the ranking theme so viewers immediately click.\n"
            "4. Write `banner_title`: a clean, punchy 2-4 word top banner header (max 24 chars) that fits the exact vibe of these clips.\n"
            "5. Write `comment_question`: a natural, specific question about a real moment or detail in THIS video that makes viewers want to reply.\n"
            f"6. Today's Adaptive Packaging Note: {strat.get('packaging_directive', 'Be specific to the real clips and avoid repetitive templates.')}\n\n"
            "7. TRUTHFULNESS (most important): the title, banner and description may ONLY claim things that are true of the clips listed below. "
            "Never mention a person, object, number or situation unless the clip descriptions show it. "
            "Counts like '5 times' are only allowed if ALL of that many clips show it.\n"
            + (
                f"8. The Original Concept below IS verified: all {len(ranked_clips)} clips show it, you may use it.\n"
                if premise_verified else
                f"8. The Original Concept below is NOT verified (only {matching_count} of {len(ranked_clips)} clips show it). "
                "Do NOT use its wording or its count. Title the video by what the clips ACTUALLY show (the shared theme of the real descriptions below).\n"
            )
            + (
                "9. YOUR PREVIOUS ATTEMPT WAS REJECTED FOR THESE FACTUAL PROBLEMS, FIX THEM: " + " | ".join(revision_notes) + "\n"
                if revision_notes else ""
            )
            + f"\nSub-Niche ID: {niche_id} | Original Concept (verified={premise_verified}): {seed_topic}\n\n"
            f"=== ACTUAL RANKED CLIPS IN THIS VIDEO (#{len(ranked_clips)} DOWN TO #1) ===\n"
            f"{clips_block}\n\n"
            f"=== PREVIOUSLY USED TITLES (NEVER REPEAT THESE FORMULAS) ===\n"
            f"{past_titles_block}\n\n"
            f"Live YouTube Trending Context:\n{trends_block}\n\n"
            "Return strict JSON:\n"
            "{\n"
            "  \"video_title\": \"Natural, specific human creator title grounded in these clips #Shorts\",\n"
            "  \"banner_title\": \"2-4 WORD TOP HOOK (max 24 chars)\",\n"
            "  \"opening_hook\": \"1-sentence human commentary about these specific clips\",\n"
            "  \"ranked_breakdown\": \"Clean #5 down to #1 breakdown for the YouTube description\",\n"
            "  \"comment_question\": \"Specific question about a real moment in this video\",\n"
            "  \"hashtags\": \"#Shorts #Ranking ...\",\n"
            "  \"tags\": [\"12 specific search keywords matching the exact clips\"],\n"
            f"  \"category_id\": \"{default_cat_id}\"\n"
            "}"
        )

        try:
            data = self._call_gemini_json([{"text": prompt}], temperature=0.45)
            v_title = str(data.get("video_title") or seed_topic).strip()
            if "#shorts" not in v_title.lower():
                v_title = f"{v_title[:85]} #Shorts"
            b_title = str(data.get("banner_title") or seed_topic).strip()[:24]
            description = (
                f"{data.get('opening_hook', '')}\n\n"
                f"👇 {data.get('comment_question', 'Which moment caught you off guard the most?')}\n\n"
                f"🎬 RANKED BREAKDOWN:\n"
                f"{data.get('ranked_breakdown', '')}\n\n"
                f"{ data.get('hashtags', '#Shorts #ViralMoments #Ranking') }"
            ).strip()
            tags = data.get("tags") if isinstance(data.get("tags"), list) else ["Shorts", niche_id, "Ranking"]
            return {
                "video_title": v_title,
                "banner_title": b_title,
                "description": description,
                "comment_question": str(data.get("comment_question") or ""),
                "tags": [str(t) for t in tags[:15]],
                "category_id": str(data.get("category_id") or default_cat_id),
            }
        except Exception as exc:
            logger.warning(f"Dynamic packaging fallback: {exc}")

        if not premise_verified:
            from .packaging_guard import safe_packaging
            return safe_packaging(niche_id, ranked_clips, default_cat_id)
        top_clip = next((c for c in ranked_clips if int(c.get("rank", 0)) == 1), ranked_clips[-1] if ranked_clips else {})
        top_lbl = top_clip.get("rank_label") or "Moment #1"
        breakdown_lines = [
            f"#{c.get('rank')} ({c.get('rank_label', 'Moment')}): {c.get('what_happens') or c.get('title')}"
            for c in ranked_clips
        ]
        fallback_desc = (
            f"{seed_topic} — Ranked from #{len(ranked_clips)} down to #1!\n\n"
            f"👇 Which clip in this list was your #1 favorite?\n\n"
            f"🎬 RANKED BREAKDOWN:\n" + "\n".join(breakdown_lines) + "\n\n"
            f"#Shorts #Ranking #ViralMoments"
        )
        return {
            "video_title": f"{seed_topic} (#1: {top_lbl}) #Shorts",
            "banner_title": seed_topic[:24],
            "description": fallback_desc,
            "comment_question": "Which clip in this list was your #1 favorite?",
            "tags": ["Shorts", niche_id, "Ranking", "Viral Shorts"],
            "category_id": default_cat_id,
        }

    def verify_packaging_claims(
        self,
        title: str,
        banner: str,
        description: str,
        ranked_clips: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Second, independent pass: does every claim in the title/banner/description hold for the clips that are really in the video?"""
        lines = "\n".join(
            f"#{c.get('rank')}: {c.get('what_happens') or c.get('title')} (evidence: {c.get('theme_evidence', '') or 'n/a'})"
            for c in sorted(ranked_clips, key=lambda x: -int(x.get("rank", 0)))
        )
        prompt = (
            "You are a strict fact-checker for YouTube Shorts packaging. Below is what each clip in the video REALLY shows, "
            "then the title, on-screen banner and description opening that will be published.\n\n"
            f"CLIPS:\n{lines}\n\nTITLE: {title}\nBANNER: {banner}\nDESCRIPTION OPENING: {description[:400]}\n\n"
            "List every claim in the title/banner/description that is NOT true of ALL the clips (wrong subject, wrong count, "
            "something not shown, an event that only some clips show presented as if all do). "
            "Return strict JSON: {\"ok\": true|false, \"issues\": [\"short description of each false claim\"]}. "
            "ok must be false if there is any issue."
        )
        try:
            data = self._call_gemini_json([{"text": prompt}], temperature=0.0, light=True)
            issues = [str(i) for i in (data.get("issues") or []) if str(i).strip()]
            return {"ok": bool(data.get("ok", not issues)) and not issues, "issues": issues, "checked": True}
        except Exception as exc:
            logger.warning(f"Packaging fact-check unavailable: {exc}")
            return {"ok": True, "issues": [], "checked": False}

    @staticmethod
    def _qa_unavailable(why: str) -> Dict[str, Any]:
        """Honest result when QA could not run. (It used to return a made-up 8.5/10 'approved'.)"""
        return {"approved": None, "viral_score": None, "qa_ran": False, "missing_setup_ranks": [], "early_cut_ranks": [],
                "boring_or_weak_ranks": [], "label_fixes": {}, "title_problems": [], "director_notes": f"QA did not run: {why}"}

    def review_video_with_gemini_vision(
        self,
        video_path: Path,
        expected_title: str = "",
        ranked_clips: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """
        Active Self-Healing Director QA Gate:
        Watches the entire compiled MP4 video (up to 95s at 360p @ 6fps + audio) and audits EVERY rank segment (#5 down to #1)
        to verify:
          1) `missing_setup_ranks`: Did any clip start too late so the viewer missed what caused the action/karma/fail?
          2) `early_cut_ranks`: Did any clip cut off too early before the result/reaction finished?
          3) `boring_or_weak_ranks`: Is any clip unfunny, dry, or boring?
          4) `label_fixes`: Does every on-screen `rank_label` accurately reflect what the viewer actually sees?
        """
        qa_dir = DATA_DIR / "qa_review_frames"
        qa_dir.mkdir(parents=True, exist_ok=True)
        proxy_video = qa_dir / f"{Path(video_path).stem}_director_qa.mp4"

        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(video_path),
            "-t", "95",
            "-vf", "scale=360:-2,fps=6",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "30", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "48k", "-ac", "1", "-ar", "22050",
            str(proxy_video),
        ]
        subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        media_parts = []
        if proxy_video.exists() and 1000 < proxy_video.stat().st_size < 12 * 1024 * 1024:
            b64_vid = base64.b64encode(proxy_video.read_bytes()).decode("utf-8")
            # video_metadata.fps: default sampling is 1 frame/second, which misses quick payoffs and reactions
            media_parts.append({"inline_data": {"mime_type": "video/mp4", "data": b64_vid}, "video_metadata": {"fps": settings.GEMINI_QA_FPS}})
            proxy_video.unlink(missing_ok=True)

        if not media_parts:
            return self._qa_unavailable("could not prepare the video for review")

        clips_manifest = ""
        if ranked_clips:
            lines = [
                f"- Rank #{c.get('rank')}: Label='{c.get('rank_label')}' | Expected Story='{c.get('what_happens')}' | CutDuration={c.get('duration', 0):.1f}s (Raw={c.get('raw_duration', 0):.1f}s)"
                for c in ranked_clips
            ]
            clips_manifest = "\nSegments in this compiled video:\n" + "\n".join(lines) + "\n"

        prompt = (
            f"You are the ruthless Senior YouTube Shorts Director QA AI watching our finished compilation: '{expected_title}'.\n"
            f"{clips_manifest}\n"
            "Watch the full compiled video from start to finish and audit EVERY segment (#5 down to #1) strictly:\n"
            "1. `missing_setup_ranks`: Did any segment start TOO LATE so the viewer could NOT see what happened at the beginning that caused the fail/karma/twist?\n"
            "2. `early_cut_ranks`: Did any segment cut off TOO EARLY at the end before the viewer could see the final result/payoff/reaction?\n"
            "3. `boring_or_weak_ranks`: Did any segment feel boring, unfunny, confusing, or weak so it should be swapped out for a better reserve clip?\n"
            "4. `label_fixes`: If any rank's on-screen `Label` promises something that does not visually happen in that segment, provide a corrected 2-3 word label (e.g. `{\"1\": \"Instant Regret\"}`).\n\n"
            "5. `title_problems`: List every claim in the title '" + expected_title + "' that is NOT true of what you actually SAW and HEARD in this video "
            "(wrong subject, wrong count, something that never happens). Empty list if the title is truthful.\n"
            "6. Also LISTEN: judge laughter, reactions and comedic timing from the audio, not just the picture. A segment nobody would laugh at belongs in `boring_or_weak_ranks`.\n"
            "Return strict JSON:\n"
            "{\n"
            "  \"approved\": true,\n"
            "  \"viral_score\": 9.0,\n"
            "  \"missing_setup_ranks\": [],\n"
            "  \"early_cut_ranks\": [],\n"
            "  \"boring_or_weak_ranks\": [],\n"
            "  \"label_fixes\": {},\n"
            "  \"title_problems\": [],\n"
            "  \"director_notes\": \"Concise 1-sentence human summary of the compilation's pacing and humor\"\n"
            "}"
        )
        try:
            res = self._call_gemini_json([*media_parts, {"text": prompt}], temperature=0.15, timeout=50.0)
            for key in ("missing_setup_ranks", "early_cut_ranks", "boring_or_weak_ranks"):
                if not isinstance(res.get(key), list):
                    res[key] = []
            if not isinstance(res.get("label_fixes"), dict):
                res["label_fixes"] = {}
            if not isinstance(res.get("title_problems"), list):
                res["title_problems"] = []
            res["qa_ran"] = True
            res["reviewed_by_model"] = _LAST_USED_MODEL
            logger.info(
                f"[bold magenta]Final Director QA ({_LAST_USED_MODEL}):[/bold magenta] "
                f"Score={res.get('viral_score')}/10 | MissingSetup={res['missing_setup_ranks']} | "
                f"EarlyCut={res['early_cut_ranks']} | Boring={res['boring_or_weak_ranks']} | "
                f"Notes='{str(res.get('director_notes', ''))[:80]}'"
            )
            return res
        except Exception as e:
            logger.warning(f"Gemini QA fallback: {e}")

        return self._qa_unavailable("no Gemini model answered")
