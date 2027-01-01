import os
from pathlib import Path
from pydantic_settings import BaseSettings

# Base directories
BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent
WORKSPACE_DIR = BASE_DIR
DATA_DIR = WORKSPACE_DIR / "data"
CLIPS_DIR = DATA_DIR / "clips"
OUTPUT_DIR = DATA_DIR / "output"

for folder in [CLIPS_DIR, OUTPUT_DIR]:
    folder.mkdir(parents=True, exist_ok=True)

ENV_FILE_PATH = BASE_DIR / ".env"


class Settings(BaseSettings):
    """All configuration comes from environment variables (or a local .env file). See .env.example."""

    # Gemini
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"  # default for ad-hoc calls; the real selection uses the model pools in aat.sourcing.clip_scorer
    GEMINI_VIDEO_FPS: float = 4.0  # frames/second Gemini samples when judging a raw clip (its default is 1, which misses fast moments)
    GEMINI_QA_FPS: float = 3.0     # frames/second when re-watching the finished video

    # YouTube Data API v3 (OAuth)
    YOUTUBE_CLIENT_ID: str = ""
    YOUTUBE_CLIENT_SECRET: str = ""
    YOUTUBE_REDIRECT_URI: str = ""  # empty = http://localhost
    YOUTUBE_ACCESS_TOKEN: str = ""
    YOUTUBE_REFRESH_TOKEN: str = ""

    # GitHub (state storage between runs)
    GITHUB_TOKEN: str = ""
    GITHUB_REPO: str = os.environ.get("GITHUB_REPOSITORY", "")  # owner/name; set automatically in GitHub Actions
    STATE_BRANCH: str = "bot-state"  # pending-video state, run reports and model health live here, not on main

    # Telegram (approval and co-pilot)
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_CHAT_ID: str = ""

    # Output format (YouTube Shorts, 9:16)
    TARGET_FPS: int = 30
    TARGET_WIDTH: int = 1080
    TARGET_HEIGHT: int = 1920

    class Config:
        env_file = str(ENV_FILE_PATH)
        extra = "ignore"


settings = Settings()
