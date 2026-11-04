"""Remembers which Gemini models are broken / out of free quota, so the bot stops wasting minutes on them.

Before: every new run started from zero, re-tried dead models one by one (one 'overloaded' model took 48 s to fail)
and treated 'quota exceeded' as a 65-second hiccup. Now the memory is saved to the repo between runs and
daily-quota failures sleep until Gemini resets quotas (midnight Pacific time).
"""
import json
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional
try:
    from zoneinfo import ZoneInfo
except ImportError:
    ZoneInfo = None

HEALTH_PATH = "data/model_health.json"
COOLDOWN_UNTIL: Dict[str, float] = {}
_dirty = False


def _pacific_tz():
    if ZoneInfo:
        try:
            return ZoneInfo("America/Los_Angeles")
        except Exception:
            pass
    return timezone(timedelta(hours=-7))


def seconds_until_quota_reset(now: Optional[float] = None) -> float:
    ref = datetime.fromtimestamp(now or time.time(), _pacific_tz())
    reset = (ref + timedelta(days=1)).replace(hour=0, minute=2, second=0, microsecond=0)
    return max(60.0, reset.timestamp() - ref.timestamp())


def cooldown_seconds(status: int, body: str = "") -> float:
    low = (body or "").lower()
    squashed = low.replace(" ", "").replace("_", "")
    if status == 404:
        return 6 * 3600.0                                    # model name retired
    if status == 429:
        if "limit:0" in squashed:                            # this model has NO free quota for this key
            return seconds_until_quota_reset()
        if "perday" in squashed or "daily" in low:           # free daily requests used up
            return seconds_until_quota_reset()
        m = re.search(r'retrydelay"?\s*[:=]\s*"?(\d+(?:\.\d+)?)s', low)
        if m:
            return float(m.group(1)) + 2.0                   # Google told us exactly how long to wait
        return 2700.0 if "quota" in low else 65.0            # generic "exceeded your current quota"
    if status in (500, 502, 503, 504):
        return 600.0                                         # overloaded: skip for 10 minutes
    return 300.0                                             # timeouts / network errors


def record(model: str, status: int = 0, body: str = "") -> None:
    global _dirty
    COOLDOWN_UNTIL[model] = time.time() + cooldown_seconds(status, body)
    _dirty = True


def ordered(pool: List[str]) -> List[str]:
    """Healthy models first (in the pool's order); resting models last, soonest-to-recover first."""
    now = time.time()
    ready = [m for m in pool if COOLDOWN_UNTIL.get(m, 0.0) <= now]
    resting = sorted((m for m in pool if COOLDOWN_UNTIL.get(m, 0.0) > now), key=lambda m: COOLDOWN_UNTIL[m])
    return ready + resting


def load(token: str) -> int:
    """Pull saved cooldowns from the repo (best effort). Returns how many models are currently resting."""
    try:
        from aat.core.state_store import read_text
        raw = read_text(HEALTH_PATH, token)
        now = time.time()
        for m, until in json.loads(raw or "{}").items():
            if float(until) > now:
                COOLDOWN_UNTIL[m] = max(COOLDOWN_UNTIL.get(m, 0.0), float(until))
    except Exception:
        pass
    now = time.time()
    return sum(1 for u in COOLDOWN_UNTIL.values() if u > now)


def save(token: str) -> bool:
    """Write cooldowns back to the repo if anything changed this run (best effort)."""
    global _dirty
    if not _dirty or not token:
        return False
    try:
        from aat.core.state_store import write_text
        now = time.time()
        live = {m: round(u) for m, u in COOLDOWN_UNTIL.items() if u > now}
        write_text(HEALTH_PATH, json.dumps(live, indent=1), token, "chore: remember which Gemini models are resting")
        _dirty = False
        return True
    except Exception:
        return False
