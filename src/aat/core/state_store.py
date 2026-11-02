"""Small JSON/text files that the bot must remember between GitHub Actions runs (pending video, reports, model health).

They live on a dedicated ``bot-state`` branch, not on ``main``, so the code history stays clean and the
bot's frequent status commits never mix with real changes. All access goes through the GitHub contents API.
"""
import base64
import json
from typing import Any, Optional

import httpx

from aat.core.config import settings

_API = "https://api.github.com"


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}


def _url(path: str) -> str:
    return f"{_API}/repos/{settings.GITHUB_REPO}/contents/{path}"


def _ensure_branch(client: httpx.Client, token: str, branch: str) -> None:
    """Creates the state branch (from the default branch head) the first time it is needed."""
    if client.get(f"{_API}/repos/{settings.GITHUB_REPO}/git/ref/heads/{branch}", headers=_headers(token)).status_code == 200:
        return
    default = client.get(f"{_API}/repos/{settings.GITHUB_REPO}", headers=_headers(token)).json()["default_branch"]
    sha = client.get(f"{_API}/repos/{settings.GITHUB_REPO}/git/ref/heads/{default}", headers=_headers(token)).json()["object"]["sha"]
    client.post(f"{_API}/repos/{settings.GITHUB_REPO}/git/refs", headers=_headers(token),
                json={"ref": f"refs/heads/{branch}", "sha": sha}).raise_for_status()


def read_text(path: str, token: str, branch: Optional[str] = None) -> Optional[str]:
    if not token:
        return None
    with httpx.Client(timeout=30.0) as client:
        res = client.get(_url(path), headers=_headers(token), params={"ref": branch or settings.STATE_BRANCH})
    if res.status_code != 200:
        return None
    return base64.b64decode(res.json()["content"]).decode("utf-8")


def write_text(path: str, text: str, token: str, message: str, branch: Optional[str] = None) -> None:
    if not token:
        raise RuntimeError("GITHUB_TOKEN is not set")
    branch = branch or settings.STATE_BRANCH
    body = {"message": message, "branch": branch, "content": base64.b64encode(text.encode("utf-8")).decode("ascii")}
    with httpx.Client(timeout=30.0) as client:
        current = client.get(_url(path), headers=_headers(token), params={"ref": branch})
        if current.status_code == 404:
            _ensure_branch(client, token, branch)
            current = client.get(_url(path), headers=_headers(token), params={"ref": branch})
        if current.status_code == 200:
            body["sha"] = current.json()["sha"]
        client.put(_url(path), headers=_headers(token), json=body).raise_for_status()


def read_json(path: str, token: str, default: Any = None) -> Any:
    raw = read_text(path, token)
    try:
        return json.loads(raw) if raw else default
    except ValueError:
        return default


def write_json(path: str, obj: Any, token: str, message: str) -> None:
    write_text(path, json.dumps(obj, indent=2, ensure_ascii=False), token, message)
