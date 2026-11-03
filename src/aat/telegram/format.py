"""Short, clean Telegram messages."""
import re
from typing import Any, Dict, List

from aat.core.text import compact_number, shorten


def _clean_title(t: str) -> str:
    t = re.sub(r"#\w+", "", str(t or ""))
    t = re.sub(r"\s*\([^)]*\)\s*", " ", t)
    return " ".join(t.split())


def build_started_message(
    sub_label: str,
    seed_topic: str,
    analytics: Dict[str, Any],
    diag: Dict[str, Any],
    strategy: Dict[str, Any],
    pacing_sec: float,
    youtube_ok: bool = True,
) -> str:
    if not youtube_ok:
        return "\n".join([
            "🎬 Building today's Short", "", f"📂 {sub_label}", f"💡 {seed_topic}", "",
            "⚠️ YouTube access lost",
            "Google rejected the saved login (it expired or was revoked), so I can't read your channel or publish yet.",
            "Send /login here to reconnect. This Short will still be built.",
            "", f"🤖 {strategy.get('active_model', 'Gemini')}",
        ])
    lines: List[str] = [
        "🎬 Building today's Short",
        "",
        f"📂 {sub_label}",
        f"💡 {seed_topic}",
        f"📊 {int(analytics.get('subscribers', 0)):,} subs · {int(analytics.get('total_views', 0)):,} views · "
        f"{analytics.get('total_videos', 0)} Shorts",
        "",
        "🧠 What I see",
    ]
    lines += ["• " + shorten(f, 110) for f in (diag.get("findings") or [])[:4]]
    if diag.get("caveats"):
        lines.append("• ⚠️ " + shorten(diag["caveats"][-1], 100))
    tactic = shorten(strategy.get("ranking_tactic", ""), 130)
    lines += ["", "🎯 Today's plan", f"{tactic} (~{pacing_sec:.0f}s per clip)".strip()]

    recent = sorted(analytics.get("recent_videos") or [], key=lambda v: float(v.get("age_hours") or 0))[:3]
    if recent:
        lines += ["", "📈 Latest Shorts"]
        for v in recent:
            watched = f" · {float(v['avg_view_pct']):.0f}% watched" if v.get("avg_view_pct") else ""
            lines.append(f"• {shorten(_clean_title(v.get('title')), 34)} — {compact_number(v.get('views', 0))} views{watched}")
    lines += ["", f"🤖 {strategy.get('active_model', 'Gemini')}"]
    return "\n".join(lines)[:1500]
