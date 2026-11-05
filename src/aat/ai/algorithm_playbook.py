"""What the bot knows about how YouTube Shorts distribution works, and an honest diagnosis of the channel's numbers.

Rules for this file: only things YouTube has publicly said (or that the channel's own data shows) are stated as fact.
Everything else is labelled a guess. The old code invented 'algorithm tiers' (BREAKOUT_SEED, CAPPED_SEED...) that are
not YouTube concepts; those are gone.
"""
import statistics
from typing import Any, Dict, List

PLAYBOOK = """HOW YOUTUBE SHORTS DISTRIBUTION WORKS
KNOWN (YouTube's own statements and widely documented behaviour):
- Each Short is first shown to a small test audience. If those viewers respond well it is shown to more people; if they swipe away it stops. A video is judged by viewer response, not by the channel's size or age.
- The main signal is 'viewed vs swiped away' (YouTube Studio > Analytics > Engagement): of everyone it was shown to, how many stayed instead of swiping. The first 1-3 seconds decide most of it.
- Then: how much of the Short people watch (average percentage viewed), replays/loops, and satisfaction (likes, shares, comments, subscribing).
- YouTube's Shorts product lead said there is no ideal length: make it as long as the story needs. YouTube never publishes exact thresholds.
- There is no official 'shadowban'. Reach falls when viewers respond poorly, or when content breaks policy. Channels that mostly repost others' clips with no original contribution risk lower reach and losing monetization.
GUESSES (never present these as facts): a 'best upload hour' (minor for Shorts and impossible to measure from a few videos), magic lengths, hashtag tricks, fixed view-count 'tiers' or 'phases'.
WHAT WINS: an instant hook, a payoff that arrives quickly, humor that makes people laugh, share or comment on their own, and a title that is TRUE to the video (viewers who feel tricked swipe away).
NEVER: plant fake mistakes or misleading details to bait comments; make claims the video does not show."""


def _median(xs: List[float]) -> float:
    return statistics.median(xs) if xs else 0.0


def annotate_relative_performance(videos: List[Dict[str, Any]]) -> None:
    """Replaces the invented 'algo_tier' with a plain comparison against the channel's own median."""
    if not videos:
        return
    med = _median([float(v.get("views") or 0) for v in videos])
    for v in videos:
        age = float(v.get("age_hours") or 0)
        views = float(v.get("views") or 0)
        if age < 24:
            v["algo_tier"] = "too new to judge (under 24h)"
        elif len(videos) < 2 or med <= 0:
            v["algo_tier"] = "no comparison yet"
        else:
            pct = round((views / med - 1) * 100)
            v["algo_tier"] = f"{abs(pct)}% {'above' if pct >= 0 else 'below'} your median"


def diagnose(a: Dict[str, Any]) -> Dict[str, Any]:
    """Facts computed straight from the analytics. Returns {'findings': [...], 'caveats': [...]} in plain English."""
    vids = [v for v in (a.get("recent_videos") or []) if v.get("views") is not None]
    n = len(vids)
    findings: List[str] = []
    caveats: List[str] = []
    if not n:
        return {"findings": ["No published Shorts to analyse yet."], "caveats": [], "n": 0}

    total = sum(int(v["views"]) for v in vids)
    subs = int(a.get("subscribers") or 0)

    feed = next((t for t in (a.get("traffic_sources") or []) if str(t.get("source")).upper() in ("SHORTS", "SHORTS_FEED")), None)
    if feed and float(feed.get("share_pct", 0)) >= 50:
        findings.append(f"Reach: still served in the Shorts feed ({float(feed['share_pct']):.0f}% of views). No sign of suppression.")
    elif feed:
        findings.append(f"Reach: only {float(feed.get('share_pct', 0)):.0f}% of views come from the Shorts feed. Check Studio.")
    else:
        findings.append("Reach: no Shorts-feed traffic detected. Check Studio.")

    ordered = sorted(vids, key=lambda v: float(v.get("age_hours") or 0))
    latest, others = ordered[0], ordered[1:]
    if float(latest.get("age_hours") or 0) < 48:
        caveats.append(f"Latest video is only {float(latest.get('age_hours') or 0):.0f}h old; Shorts keep gaining for days.")
    elif others:
        med = _median([float(v["views"]) for v in others])
        if med > 0:
            pct = round((float(latest["views"]) / med - 1) * 100)
            findings.append(f"Latest: {int(latest['views']):,} views, {abs(pct)}% {'above' if pct >= 0 else 'below'} your usual.")

    stayed = [float(v["stayed_pct"]) for v in vids if v.get("stayed_pct")]
    avps = [float(v["avg_view_pct"]) for v in vids if v.get("avg_view_pct")]
    if stayed and avps:
        findings.append(f"Retention: {statistics.mean(stayed):.0f}% stayed past the hook (vs swiped away) and watched {statistics.mean(avps):.0f}% on average.")
    elif avps:
        findings.append(f"Hold: viewers watch about {statistics.mean(avps):.0f}% of each Short on average.")
    short = [v for v in vids if float(v.get("duration_sec") or 0) <= 30 and v.get("avg_view_pct")]
    long_ = [v for v in vids if float(v.get("duration_sec") or 0) > 30 and v.get("avg_view_pct")]
    if short and long_:
        findings.append(f"Length: ≤30s Shorts held {statistics.mean(float(v['avg_view_pct']) for v in short):.0f}% vs "
                        f"{statistics.mean(float(v['avg_view_pct']) for v in long_):.0f}% for longer ones (few videos, a hint only).")

    comments = sum(int(v.get("comments") or 0) for v in vids)
    shares = sum(int(v.get("shares") or 0) for v in vids)
    if total >= 1000 and comments == 0:
        findings.append(f"Engagement: {comments} comment{'s' if comments != 1 else ''} and {shares} share{'s' if shares != 1 else ''} "
                        f"on {total:,} views. People watch but don't react.")
    if total >= 1000 and subs <= max(1, total // 1000):
        findings.append(f"Growth: {subs} subscribers from {total:,} views. Viewers aren't converting.")

    if n < 10:
        caveats.append(f"Only {n} videos so far: patterns are hints, and the best upload hour can't be known yet.")
    return {"findings": findings, "caveats": caveats, "n": n}
