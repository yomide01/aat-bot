import json, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import backend.app.orchestrator.pipeline as P
from backend.app.ai import algorithm_playbook as ap, model_health as mh
from backend.app.ai.creator_brain import GeminiCreatorBrain
from backend.app.core.config import settings
from backend.app.sourcing import funny_scorer as fs, niches
from backend.app.telegram.format import build_started_message
from tests.test_pipeline_fixes import FakeBrain, FakeCompiler, clip, make_pipeline, vid, TMP, TOPIC

# Real numbers from the channel's own report (3 Shorts, 8,019 views)
VIDEOS = [
    {"title": "Ranking The Most Unbelievable Moments Caught On Camera (Wait For #1!) #Shorts", "views": 2295, "age_hours": 44.5, "duration_sec": 57,
     "avg_view_pct": 46.6, "comments": 0, "shares": 0, "likes": 41, "algo_tier": "BREAKOUT_SEED (High Algorithmic Push)"},
    {"title": "Ranking The Craziest 200 IQ Moments That Look Like CGI (Did #2 Actually Rob #1?) #Shorts", "views": 4401, "age_hours": 73.1, "duration_sec": 52,
     "avg_view_pct": 46.5, "comments": 0, "shares": 0, "likes": 37, "algo_tier": "BREAKOUT_SEED (High Algorithmic Push)"},
    {"title": "Ranking The Funniest Cameraman Laughs (Wait For #1!) #Shorts", "views": 1323, "age_hours": 95.2, "duration_sec": 22,
     "avg_view_pct": 72.7, "comments": 0, "shares": 1, "likes": 21, "algo_tier": "HEALTHY_SEED (Strong Test Pool)"},
]
ANALYTICS = {"subscribers": 4, "total_views": 8019, "total_videos": 3, "recent_videos": VIDEOS,
             "traffic_sources": [{"source": "SHORTS", "views": 4639, "share_pct": 90.9}, {"source": "YT_SEARCH", "views": 397, "share_pct": 7.8}]}
VERIFIED_MODELS = {"gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-3-flash-preview", "gemini-3.1-flash-lite", "gemini-3.5-flash",
                   "gemini-3.5-flash-lite", "gemini-3.6-flash", "gemini-3.7-flash", "gemini-3.8-flash"}   # from ListModels on the real key


class Models(unittest.TestCase):
    def test_pool_uses_only_real_free_tier_flash_models(self):
        for m in fs.MODEL_POOL + fs.LIGHT_POOL:
            self.assertIn(m, VERIFIED_MODELS)
            self.assertNotIn("pro", m)          # Pro models are paid; never in the pool

    def test_cooldowns_match_the_failure_type(self):
        self.assertEqual(mh.cooldown_seconds(404), 6 * 3600)
        self.assertEqual(mh.cooldown_seconds(503, "high demand"), 600)
        self.assertEqual(mh.cooldown_seconds(0, "TimeoutError"), 300)
        self.assertEqual(mh.cooldown_seconds(429, 'quota ... "retryDelay": "34s"'), 36)
        self.assertEqual(mh.cooldown_seconds(429, "You exceeded your current quota, please check your plan and billing"), 2700)
        for body in ("quota exceeded for metric GenerateRequestsPerDayPerProject", "... limit: 0 ..."):
            c = mh.cooldown_seconds(429, body)
            self.assertTrue(3600 < c <= 25 * 3600, c)       # sleeps until the daily quota resets

    def test_resting_models_are_tried_last_and_memory_survives_between_runs(self):
        mh.COOLDOWN_UNTIL.clear()
        mh.record("gemini-2.5-flash", 503, "")
        mh.record("gemini-3.6-flash", 429, "limit: 0")
        order = fs.ordered_active_models()
        self.assertEqual(order[0], "gemini-3.5-flash")
        self.assertEqual(set(order[-2:]), {"gemini-2.5-flash", "gemini-3.6-flash"})
        self.assertEqual(order[-1], "gemini-3.6-flash")        # longest rest goes last
        saved = {}
        with mock.patch("backend.app.core.gh_files.write_text", lambda path, text, token, msg: saved.update(path=path, text=text)):
            self.assertTrue(mh.save("tok"))
        mh.COOLDOWN_UNTIL.clear()
        with mock.patch("backend.app.core.gh_files.read_text", lambda path, token: saved["text"]):
            self.assertEqual(mh.load("tok"), 2)                # next run starts already knowing
        self.assertEqual(fs.ordered_active_models()[0], "gemini-3.5-flash")
        mh.COOLDOWN_UNTIL.clear()

    def test_video_watching_prefers_the_model_that_hears_audio_and_is_fast(self):
        mh.COOLDOWN_UNTIL.clear()
        self.assertEqual(fs.ordered_active_models()[0], "gemini-2.5-flash")                    # verified: hears audio, 1-3 s
        self.assertEqual(fs.ordered_active_models(kind="text")[0], "gemini-3.6-flash")         # writing: fast newer model
        self.assertEqual(fs.ordered_active_models(light=True)[0], "gemini-3.5-flash-lite")     # fact-check: cheapest
        # the slow / frequently overloaded models are last resorts in both pools
        self.assertEqual(set(fs.VIDEO_POOL[4:6]), {"gemini-3.8-flash", "gemini-3.7-flash"})
        self.assertEqual(set(fs.TEXT_POOL[4:6]), {"gemini-3.8-flash", "gemini-3.7-flash"})
        brain = GeminiCreatorBrain.__new__(GeminiCreatorBrain)
        self.assertEqual(brain._ordered_models(has_video=True)[0], "gemini-2.5-flash")
        self.assertEqual(brain._ordered_models(has_video=False)[0], "gemini-3.6-flash")


class WatchesLikeAHuman(unittest.TestCase):
    def test_clip_scoring_asks_gemini_for_more_than_1_frame_per_second(self):
        seen = {}
        base = {"is_raw_single_clip": True, "full_setup_and_payoff_visible": True, "is_funny_or_entertaining": True, "matches_subniche_and_vibe": True,
                "actual_vibe": "hilarious", "viral_score": 8.5, "humor_score": 8.5, "hook_strength": 8, "climax_intensity": 8, "setup_start_sec": 0.0,
                "climax_sec": 4.0, "aftermath_end_sec": 7.0, "what_happens": "w", "story_arc": "s", "audio_cue": "a", "standout_detail": "d",
                "why_rankworthy": "y", "rank_label": "L", "punchline": "p", "commentary": "c", "premise_shown": True, "theme_fit": 9, "theme_evidence": "e"}

        def fake(parts, timeout=40.0):
            seen["parts"] = parts
            return base, "m"
        with mock.patch.object(fs, "_gemini", fake):
            fs.score_clip_visually(vid("w.mp4", "mandelbrot"), "t", TOPIC, window_sec=8.0)
        video_part = next(p for p in seen["parts"] if "inline_data" in p)
        self.assertEqual(video_part["video_metadata"]["fps"], settings.GEMINI_VIDEO_FPS)
        self.assertGreater(settings.GEMINI_VIDEO_FPS, 1.0)

    def test_final_video_review_uses_higher_fps_and_checks_the_title(self):
        brain = GeminiCreatorBrain.__new__(GeminiCreatorBrain)
        seen = {}

        def fake(parts, **k):
            seen["parts"] = parts
            return {"approved": True, "viral_score": 8, "missing_setup_ranks": [], "early_cut_ranks": [], "boring_or_weak_ranks": [],
                    "label_fixes": {}, "title_problems": ["claims a cameraman"], "director_notes": "n"}
        with mock.patch.object(brain, "_call_gemini_json", fake):
            res = brain.review_video_with_gemini_vision(vid("q.mp4", "testsrc2"), expected_title="5 Cameramen", ranked_clips=[])
        self.assertEqual(next(p for p in seen["parts"] if "inline_data" in p)["video_metadata"]["fps"], settings.GEMINI_QA_FPS)
        self.assertIn("title_problems", seen["parts"][-1]["text"])
        self.assertEqual(res["title_problems"], ["claims a cameraman"]); self.assertTrue(res["qa_ran"])

    def test_qa_never_invents_a_score_when_it_cannot_run(self):
        brain = GeminiCreatorBrain.__new__(GeminiCreatorBrain)
        with mock.patch.object(brain, "_call_gemini_json", side_effect=RuntimeError("pool exhausted")):
            res = brain.review_video_with_gemini_vision(vid("q2.mp4", "testsrc2"), expected_title="t", ranked_clips=[])
        self.assertIsNone(res["viral_score"]); self.assertIsNone(res["approved"]); self.assertFalse(res["qa_ran"])
        self.assertIn("did not run", res["director_notes"])


class RewatchLoop(unittest.TestCase):
    def compile(self, brain, scored):
        pl = make_pipeline(brain)
        pl.compiler = mock.Mock(assemble_full_ranking_video=mock.Mock(side_effect=lambda title, clips, output_path: Path(output_path).write_bytes(b"x")))
        with mock.patch.object(P, "DATA_DIR", TMP), mock.patch.object(P, "OUTPUT_DIR", TMP):
            res = pl.rank_and_compile("funny", TOPIC, scored, count=5, dispatch_telegram=False)
        return res, pl

    def test_title_the_final_video_does_not_support_is_rewritten_then_the_video_is_watched_again(self):
        reviews = [{"title_problems": ["claims 5 cameramen"]}, {}]
        brain = FakeBrain(["5 Cameramen Lost It #Shorts", "Chaos Everywhere #Shorts"])
        brain.review_video_with_gemini_vision = lambda *a, **k: dict(reviews.pop(0))
        res, pl = self.compile(brain, [clip(i) for i in range(1, 8)])
        self.assertEqual(len(brain.calls), 2)
        self.assertIn("claims 5 cameramen", " ".join(brain.calls[1]["revision_notes"]))
        self.assertEqual(res["title"], "Chaos Everywhere #Shorts")
        self.assertEqual(res["qa"]["qa_rounds"], 2)                                 # the rebuilt video was reviewed again
        self.assertTrue(res["qa"]["self_healed"])
        self.assertEqual(pl.compiler.assemble_full_ranking_video.call_count, 2)

    def test_loop_always_ends_even_if_the_reviewer_never_approves(self):
        brain = FakeBrain(["T #Shorts"])
        calls = []
        brain.review_video_with_gemini_vision = lambda *a, **k: calls.append(1) or {"boring_or_weak_ranks": [3]}
        res, _ = self.compile(brain, [clip(i) for i in range(1, 6)])               # no reserve clips left to swap in
        self.assertEqual(len(calls), 1)                                             # nothing to change, so no pointless re-render

    def test_at_most_two_fix_rounds(self):
        brain = FakeBrain(["T #Shorts"])
        calls = []
        brain.review_video_with_gemini_vision = lambda *a, **k: calls.append(1) or {"boring_or_weak_ranks": [3]}
        res, _ = self.compile(brain, [clip(i) for i in range(1, 12)])              # plenty of reserves
        self.assertEqual(len(calls), 3)                                             # first look + 2 re-watches, then stop


class HonestAlgorithmAdvice(unittest.TestCase):
    def test_no_invented_tiers_and_plain_comparisons(self):
        vids = [dict(v) for v in VIDEOS]
        ap.annotate_relative_performance(vids)
        for v in vids:
            self.assertNotIn("SEED", v["algo_tier"]); self.assertIn("median", v["algo_tier"])

    def test_diagnosis_of_the_real_channel(self):
        d = ap.diagnose(json.loads(json.dumps(ANALYTICS)))
        text = " ".join(d["findings"])
        self.assertIn("No sign of suppression", text)                               # not shadowbanned: 91% of views come from the Shorts feed
        self.assertIn("0 comments", text)
        self.assertIn("Growth", text)
        self.assertTrue(any("Only 3 videos" in c for c in d["caveats"]))            # honest about sample size
        self.assertNotIn("BREAKOUT", text + str(d))

    def test_strategy_prompt_is_grounded_and_forbids_invention_and_bait(self):
        brain = GeminiCreatorBrain.__new__(GeminiCreatorBrain)
        seen = {}

        def fake(parts, **k):
            seen["p"] = parts[0]["text"]
            return {"shadowban_or_seed_status": "x " * 200, "per_video_autopsy": [], "viral_vs_stalled_reason": "y", "engagement_diagnosis": "z",
                    "peak_timing_insight": "p", "ranking_tactic": "t", "editing_pacing_sec": 9.5, "packaging_directive": "d"}
        with mock.patch.object(brain, "_call_gemini_json", fake):
            res = brain.analyze_channel_and_evolve_strategy(json.loads(json.dumps(ANALYTICS)), used_titles=[])
        p = seen["p"]
        for must in ("viewed vs swiped away", "no ideal length", "Never invent algorithm tiers", "Never suggest fake errors", "genuinely FUNNY", "No sign of suppression"):
            self.assertIn(must, p)
        self.assertNotIn("BREAKOUT_SEED", p)
        self.assertLessEqual(len(res["shadowban_or_seed_status"]), 161)            # long model output is trimmed cleanly

    def test_fallback_strategy_is_rule_based_not_the_old_50s_claim(self):
        brain = GeminiCreatorBrain.__new__(GeminiCreatorBrain)
        with mock.patch.object(brain, "_call_gemini_json", side_effect=RuntimeError("down")):
            res = brain.analyze_channel_and_evolve_strategy(json.loads(json.dumps(ANALYTICS)), used_titles=[])
        blob = json.dumps(res)
        self.assertNotIn("50s+", blob); self.assertNotIn("SEED", blob)
        self.assertIn("No sign of suppression", res["shadowban_or_seed_status"])


class TelegramMessage(unittest.TestCase):
    def test_message_is_short_clean_and_complete(self):
        a = json.loads(json.dumps(ANALYTICS)); ap.annotate_relative_performance(a["recent_videos"])
        strategy = {"ranking_tactic": "Start with a relatable, slightly absurd moment and escalate so each clip feels more unbelievable than the last. " * 3,
                    "active_model": "gemini-3.5-flash"}
        m = build_started_message("Crazy Stunts & Hilarious Close Calls", "Ranking Crazy Stunts You Can't Watch Without Laughing", a, ap.diagnose(a), strategy, 9.2)
        print("\n" + m)
        self.assertLess(len(m), 1100)                                              # the old message was ~2,800 characters
        for must in ("🎬 Building today's Short", "📂 Crazy Stunts", "📊 4 subs · 8,019 views · 3 Shorts", "🧠 What I see", "🎯 Today's plan", "📈 Latest Shorts"):
            self.assertIn(must, m)
        self.assertNotIn("Forensic", m); self.assertNotIn("(Wait For", m); self.assertNotIn("#Shorts", m)
        self.assertTrue(all(len(line) <= 150 for line in m.splitlines()))


class EverythingIsFunny(unittest.TestCase):
    def test_every_sub_niche_demands_humor(self):
        for n in niches.SUB_NICHES:
            self.assertIn("FUNNY", n["vibe_rules"], n["id"])
        self.assertIn("FUNNY", niches.for_today("skateboard fails")["vibe_rules"])
        self.assertIn("FUNNY", niches.for_today("auto")["vibe_rules"])


if __name__ == "__main__":
    unittest.main()
