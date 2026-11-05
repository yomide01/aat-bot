"""Adaptive Sub-Niche Rotation & Creator Strategy Engine under the Master 'Ranking Videos' Niche.

Rotates dynamically across 17+ high-retention viral sub-niches (Epic Fails, Football Moments,
Pranks, Embarrassing Moments, Funny Moments, Wild Moments, Crazy Stunts, Instant Karma,
Gym Fails, Basketball Highlights, Cute & Wholesome Moments, Romantic Surprises, Plot Twists,
200 IQ Moves, etc.) and supports unlimited custom sub-niches.

Each sub-niche carries its own authentic `tone` ('comedy', 'thrill', 'wholesome', 'romantic', 'twist')
so the AI never forces fake 'funny' labels onto clips that are meant to be wholesome, romantic,
cute, skillful, or jaw-dropping, while keeping a touch of natural warmth and light wit where it fits.
"""
import json
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional
from aat.core.config import DATA_DIR

# West Africa Time (Lagos) is permanently UTC+1 (no DST).
LAGOS_TZ = timezone(timedelta(hours=1))

ENGAGEMENT_RULE = (
    "Every clip must be genuinely captivating, interesting, and emotionally or visually engaging for its specific sub-niche "
    "(with natural light wit or charm where it fits the moment — NEVER force fake humor onto clips that are meant to be wholesome, romantic, cute, or awe-inspiring)."
)

SUB_NICHES: List[Dict[str, Any]] = [
    {
        "id": "epic_fails",
        "label": "Epic Fails & Instant Regret",
        "topic": "Ranking Epic Fails & Instant Regret Moments",
        "vibe": "epic_fail",
        "tone": "comedy",
        "vibe_rules": (
            "MUST show a real physical fail, slip, fall, drop, or harmless instant-regret blunder with clear comedic timing. "
            "Reject calm talking-head clips or grim/harmful accidents."
        ),
        "category_id": "23",
        "viral_queries": [
            "epic fail caught on camera",
            "instant regret fail moment",
            "funny slip and fall fail",
            "what could go wrong fail",
        ],
    },
    {
        "id": "football_moments",
        "label": "Unbelievable Football Goals, Skills & Pitch Moments",
        "topic": "Ranking Football Moments You Have To See Twice",
        "vibe": "football_skill",
        "tone": "thrill",
        "vibe_rules": (
            "MUST show real football/soccer action: an insane goal, ankle-breaker skill, unbelievable goalkeeper save, "
            "cheeky nutmeg, or unforgettable pitch reaction. Can be jaw-dropping skill or a light-hearted pitch blunder. Reject non-football clips."
        ),
        "category_id": "17",
        "viral_queries": [
            "insane football moment caught on camera",
            "200 iq football skill goal",
            "unbelievable goalkeeper save reaction",
            "coldest football skill moment",
        ],
    },
    {
        "id": "pranks",
        "label": "Harmless Pranks & Priceless Reactions",
        "topic": "Ranking Pranks With Priceless Reactions",
        "vibe": "prank",
        "tone": "comedy",
        "vibe_rules": (
            "MUST show a clear, harmless prank setup and a genuine surprised, startled, or laughing human reaction. "
            "Reject clips without a clear setup and human reaction."
        ),
        "category_id": "23",
        "viral_queries": [
            "funny scare prank reaction",
            "harmless public prank caught on camera",
            "best friend prank reaction",
            "wholesome prank reaction",
        ],
    },
    {
        "id": "embarrassing_moments",
        "label": "Awkward & Embarrassing Moments Caught on Camera",
        "topic": "Ranking Awkward Moments Caught On Camera",
        "vibe": "embarrassing",
        "tone": "comedy",
        "vibe_rules": (
            "MUST show someone experiencing relatable awkwardness, public embarrassment, premature celebration, "
            "or 'dying inside' on camera with natural light humor."
        ),
        "category_id": "23",
        "viral_queries": [
            "embarrassing moment caught on camera",
            "people dying inside moment",
            "awkward public fail moment",
            "premature celebration fail",
        ],
    },
    {
        "id": "funny_moments",
        "label": "Pure Comedy & Contagious Laughter",
        "topic": "Ranking Clips With Unstoppable Contagious Laughter",
        "vibe": "hilarious",
        "tone": "comedy",
        "vibe_rules": (
            "MUST be genuinely hilarious with a clear comedic punchline, unexpected twist, or contagious laughter."
        ),
        "category_id": "23",
        "viral_queries": [
            "contagious laughter funny moment",
            "try not to laugh viral clip",
            "unexpected funny moment caught on camera",
            "hilarious reaction video",
        ],
    },
    {
        "id": "wild_moments",
        "label": "Unbelievable & Wild Moments Caught on Camera",
        "topic": "Ranking Unbelievable Moments Caught On Camera",
        "vibe": "wild_crazy",
        "tone": "thrill",
        "vibe_rules": (
            "MUST show a wild, shocking, or one-in-a-million real-life event caught on camera (close call, wild nature/weather, "
            "or surreal street moment) that keeps viewers glued to the screen. Reject slow or mundane footage."
        ),
        "category_id": "24",
        "viral_queries": [
            "unbelievable moment caught on camera",
            "if it wasnt filmed nobody would believe",
            "crazy close call caught on camera",
            "wild moment on camera",
        ],
    },
    {
        "id": "crazy_moments",
        "label": "Jaw-Dropping Stunts & Close Calls",
        "topic": "Ranking Crazy Stunts & Split-Second Saves",
        "vibe": "wild_crazy",
        "tone": "thrill",
        "vibe_rules": (
            "MUST show a high-energy stunt, parkour jump, split-second reflex save, or jaw-dropping physical feat. "
            "Reject low-energy clips."
        ),
        "category_id": "24",
        "viral_queries": [
            "insane stunt caught on camera",
            "crazy parkour jump moment",
            "1 in a million luck caught on camera",
            "extreme reflex save",
        ],
    },
    {
        "id": "instant_karma",
        "label": "Instant Karma & Showboating Backfires",
        "topic": "Ranking Instant Karma Moments Caught On Camera",
        "vibe": "instant_karma",
        "tone": "comedy",
        "vibe_rules": (
            "MUST show both the cocky/cheeky setup (what the person did) AND the instant karma backfire/reaction. "
            "Strictly REJECT serious police chases, grim news reports, or violent street fights."
        ),
        "category_id": "23",
        "viral_queries": [
            "instant karma fail caught on camera",
            "showboating gone wrong",
            "prank backfire instant karma",
            "cocky celebration fail",
        ],
    },
    {
        "id": "gym_fails",
        "label": "Gym Blunders & Ego-Lifting Chaos",
        "topic": "Ranking Gym Moments That Went Off Script",
        "vibe": "epic_fail",
        "tone": "comedy",
        "vibe_rules": (
            "MUST take place in a gym or workout setting and show a lighthearted workout blunder, treadmill slip, or ego-lifting surprise."
        ),
        "category_id": "17",
        "viral_queries": [
            "funny gym fail caught on camera",
            "treadmill fail gym",
            "ego lifting fail gym",
            "workout gone wrong moment",
        ],
    },
    {
        "id": "basketball_highlights",
        "label": "Coldest Basketball Ankle-Breakers & Buzzer Beaters",
        "topic": "Ranking Coldest Basketball Moments Caught On Camera",
        "vibe": "sports_highlight",
        "tone": "thrill",
        "vibe_rules": (
            "MUST show real basketball action: a nasty ankle-breaker, poster dunk, clutch buzzer beater, or wild court reaction."
        ),
        "category_id": "17",
        "viral_queries": [
            "ankle breaker basketball reaction",
            "insane basketball trick shot",
            "coldest basketball moment",
            "clutch buzzer beater reaction",
        ],
    },
    {
        "id": "cute_moments",
        "label": "Heartwarming & Adorable Wholesome Moments",
        "topic": "Ranking Wholesome Moments That Melt Your Heart",
        "vibe": "cute_wholesome",
        "tone": "wholesome",
        "vibe_rules": (
            "MUST be genuinely adorable, wholesome, or heartwarming (sweet toddler reaction, emotional reunion, wholesome surprise, "
            "or charming pet bond). Should make the viewer smile warmly — do NOT require slapstick comedy."
        ),
        "category_id": "15",
        "viral_queries": [
            "wholesome moment caught on camera",
            "cute toddler sweet reaction",
            "adorable puppy wholesome moment",
            "heartwarming surprise reaction",
        ],
    },
    {
        "id": "romantic_moments",
        "label": "Sweet Romantic Surprises & Couple Goals",
        "topic": "Ranking Sweet Romantic Moments Caught On Camera",
        "vibe": "romantic_sweet",
        "tone": "romantic",
        "vibe_rules": (
            "MUST show a genuine romantic gesture, surprise proposal, sweet couple reunion, or charming partner reaction "
            "with real emotion and warmth (plus a touch of playful charm if natural — never force comedy)."
        ),
        "category_id": "22",
        "viral_queries": [
            "sweet romantic surprise caught on camera",
            "wholesome couple reaction moment",
            "surprise proposal genuine reaction",
            "cute couple moment caught on camera",
        ],
    },
    {
        "id": "plot_twists",
        "label": "Unexpected Plot Twists Nobody Saw Coming",
        "topic": "Ranking Plot Twists Nobody Saw Coming",
        "vibe": "plot_twist",
        "tone": "twist",
        "vibe_rules": (
            "MUST have a clear setup followed by a clever, surprising, or ironic twist ending in the final seconds."
        ),
        "category_id": "24",
        "viral_queries": [
            "unexpected ending plot twist short",
            "wait for the end plot twist",
            "never let them know your next move",
            "unexpected twist caught on camera",
        ],
    },
    {
        "id": "wedding_party_fails",
        "label": "Unscripted Wedding & Party Moments",
        "topic": "Ranking Party Moments That Stole The Show",
        "vibe": "epic_fail",
        "tone": "comedy",
        "vibe_rules": (
            "MUST show a wedding, birthday, cake, or dance-floor celebration going unexpectedly off-script or stealing the show."
        ),
        "category_id": "23",
        "viral_queries": [
            "wedding dance floor moment caught on camera",
            "wedding fail funny moment",
            "birthday cake fail moment",
            "party moment caught on camera",
        ],
    },
    {
        "id": "work_fails",
        "label": "Bad Day at Work Blunders",
        "topic": "Ranking People Having An Unforgettable Day At Work",
        "vibe": "epic_fail",
        "tone": "comedy",
        "vibe_rules": (
            "MUST show a workplace, delivery, construction, or kitchen blunder caught on camera."
        ),
        "category_id": "23",
        "viral_queries": [
            "bad day at work fail",
            "delivery driver blunder caught on camera",
            "workplace blunder caught on camera",
            "construction fail moment",
        ],
    },
    {
        "id": "skills_200iq",
        "label": "200 IQ Moves & Dad Reflex Saves",
        "topic": "Ranking 200 IQ Moves & Split-Second Saves",
        "vibe": "genius_skill",
        "tone": "thrill",
        "vibe_rules": (
            "MUST show an extraordinary human skill, split-second dad reflex save, clever work-around, or precision trick shot."
        ),
        "category_id": "24",
        "viral_queries": [
            "dad reflex save caught on camera",
            "200 iq moment caught on camera",
            "insane human skill viral",
            "impossible trick shot reaction",
        ],
    },
    {
        "id": "animals",
        "label": "Playful & Chaotic Pet Antics",
        "topic": "Ranking Unscripted Pet Moments Caught On Camera",
        "vibe": "cute_wholesome",
        "tone": "wholesome",
        "vibe_rules": (
            "MUST show an animal or pet doing something genuinely expressive, playful, charmingly clumsy, or hilarious — NOT just sleeping or sitting still."
        ),
        "category_id": "15",
        "viral_queries": [
            "playful cat jump moment",
            "dog funny wholesome reaction",
            "chaotic pet moment caught on camera",
            "adorable animal reaction",
        ],
    },
]

ALIASES = {
    "fail": "epic_fails",
    "fails": "epic_fails",
    "epic fail": "epic_fails",
    "epic fails": "epic_fails",
    "epic_fails": "epic_fails",
    "football": "football_moments",
    "soccer": "football_moments",
    "football moments": "football_moments",
    "football_moments": "football_moments",
    "prank": "pranks",
    "pranks": "pranks",
    "embarrassing": "embarrassing_moments",
    "embarrassing moments": "embarrassing_moments",
    "embarassing": "embarrassing_moments",
    "embarassing moments": "embarrassing_moments",
    "awkward": "embarrassing_moments",
    "funny": "funny_moments",
    "funny moments": "funny_moments",
    "funny_moments": "funny_moments",
    "hilarious": "funny_moments",
    "comedy": "funny_moments",
    "wild": "wild_moments",
    "wild moments": "wild_moments",
    "wild_moments": "wild_moments",
    "crazy": "crazy_moments",
    "crazy moments": "crazy_moments",
    "crazy_moments": "crazy_moments",
    "stunts": "crazy_moments",
    "karma": "instant_karma",
    "instant karma": "instant_karma",
    "instant_karma": "instant_karma",
    "gym": "gym_fails",
    "gym fails": "gym_fails",
    "basketball": "basketball_highlights",
    "cute": "cute_moments",
    "cute moments": "cute_moments",
    "wholesome": "cute_moments",
    "romantic": "romantic_moments",
    "romance": "romantic_moments",
    "romantic moments": "romantic_moments",
    "romantic_moments": "romantic_moments",
    "couples": "romantic_moments",
    "love": "romantic_moments",
    "twist": "plot_twists",
    "plot twist": "plot_twists",
    "plot twists": "plot_twists",
    "wedding": "wedding_party_fails",
    "party": "wedding_party_fails",
    "work": "work_fails",
    "200iq": "skills_200iq",
    "skills": "skills_200iq",
    "talents": "skills_200iq",
    "sport": "football_moments",
    "sports": "football_moments",
    "animals": "animals",
    "pets": "animals",
}


def _load_recent_subniches() -> List[str]:
    recent: List[str] = []
    for p in (DATA_DIR / "pending" / "state.json", DATA_DIR / "telegram_state.json"):
        if p.exists():
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                for item in data.get("recent_subniches") or []:
                    if item and item not in recent:
                        recent.append(str(item))
                last_niche = data.get("niche")
                if last_niche and last_niche not in recent:
                    recent.insert(0, str(last_niche))
            except Exception:
                pass
    return recent[:8]


def record_used_subniche(subniche_id: str) -> List[str]:
    recent = _load_recent_subniches()
    updated = [subniche_id] + [x for x in recent if x != subniche_id]
    updated = updated[:10]
    state_file = DATA_DIR / "telegram_state.json"
    try:
        current = json.loads(state_file.read_text(encoding="utf-8")) if state_file.exists() else {}
        current["recent_subniches"] = updated
        state_file.write_text(json.dumps(current, indent=2), encoding="utf-8")
    except Exception:
        pass
    return updated


for _n in SUB_NICHES:
    if ENGAGEMENT_RULE not in _n["vibe_rules"]:
        _n["vibe_rules"] = _n["vibe_rules"].rstrip() + " " + ENGAGEMENT_RULE


def _infer_custom_tone(text: str) -> str:
    low = text.lower()
    if any(w in low for w in ("fail", "prank", "funny", "hilarious", "comedy", "blunder", "awkward", "karma", "cringe")):
        return "comedy"
    if any(w in low for w in ("romantic", "romance", "couple", "proposal", "wedding love", "anniversary", "boyfriend", "girlfriend")):
        return "romantic"
    if any(w in low for w in ("cute", "wholesome", "baby", "toddler", "puppy", "kitten", "heartwarming", "kindness", "reunion")):
        return "wholesome"
    if any(w in low for w in ("twist", "unexpected", "plot")):
        return "twist"
    return "thrill"


def for_today(
    niche: str = "",
    topic: str = "",
    target_platform: str = "youtube",
    exclude_subniches: Optional[List[str]] = None,
) -> Dict[str, Any]:
    picked = (niche or "").strip().lower()
    if picked in {"", "auto", "random", "rotate", "daily"}:
        recent = set(_load_recent_subniches()) | set(exclude_subniches or [])
        available = [s for s in SUB_NICHES if s["id"] not in recent]
        if not available:
            available = [s for s in SUB_NICHES if s["id"] != "animals"]
        now = datetime.now(LAGOS_TZ)
        seed = now.timetuple().tm_yday * 7 + now.hour + now.minute
        chosen = dict(available[seed % len(available)])
    else:
        mapped_id = ALIASES.get(picked)
        if mapped_id:
            chosen = dict(next((s for s in SUB_NICHES if s["id"] == mapped_id), SUB_NICHES[0]))
        else:
            clean = niche.strip()
            tone = _infer_custom_tone(clean)
            chosen = {
                "id": clean.lower().replace(" ", "_"),
                "label": f"{clean.title()} Moments",
                "topic": f"Ranking Top 5 {clean.title()} Moments",
                "vibe": clean.lower(),
                "tone": tone,
                "vibe_rules": (
                    f"MUST genuinely show '{clean}' in action with high viewer interest, clear emotion or payoff, and natural warmth/wit where appropriate. "
                    f"Reject any clip that does not clearly depict '{clean}'."
                ),
                "category_id": "24",
                "viral_queries": [
                    f"{clean} caught on camera",
                    f"{clean} viral moment",
                    f"best {clean} reaction",
                    f"unforgettable {clean} short clip",
                ],
            }

    custom_topic = (topic or "").strip()
    if custom_topic and custom_topic.lower() not in {"top 5 funniest fails", "top 5 funniest moments"}:
        chosen["topic"] = custom_topic

    if ENGAGEMENT_RULE not in chosen["vibe_rules"]:
        chosen["vibe_rules"] = chosen["vibe_rules"].rstrip() + " " + ENGAGEMENT_RULE
    chosen["queries"] = list(chosen["viral_queries"])
    return chosen
