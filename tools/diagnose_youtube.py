"""Checks the YouTube connection: can the stored refresh token still be exchanged, and can the channel be read?
Prints only status codes and Google's error names. Never prints tokens."""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request


def call(url, data=None, token=None):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode() if data else None,
                                 headers={"Authorization": f"Bearer {token}"} if token else {})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read())
        except Exception:
            return e.code, {}
    except Exception as e:
        return 0, {"error": type(e).__name__}


def note(msg):
    print(msg)
    print("::notice title=youtube::" + msg)


env = os.environ
note("secrets present: " + ", ".join(f"{k}={'yes' if env.get(k) else 'NO'}" for k in
     ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN", "YOUTUBE_ACCESS_TOKEN")))
st, res = call("https://oauth2.googleapis.com/token", {
    "client_id": env.get("YOUTUBE_CLIENT_ID", ""), "client_secret": env.get("YOUTUBE_CLIENT_SECRET", ""),
    "refresh_token": env.get("YOUTUBE_REFRESH_TOKEN", ""), "grant_type": "refresh_token"})
if "access_token" in res:
    note(f"REFRESH: OK (HTTP {st}), new access token valid {res.get('expires_in')}s, scopes: {res.get('scope', '?').replace('https://www.googleapis.com/auth/', '')}")
    token = res["access_token"]
else:
    note(f"REFRESH: FAILED (HTTP {st}) error={res.get('error')} description={res.get('error_description')}")
    token = env.get("YOUTUBE_ACCESS_TOKEN") or None
    note("falling back to the stored access token (usually expired)")

if token:
    st, ch = call("https://www.googleapis.com/youtube/v3/channels?part=snippet,statistics&mine=true", token=token)
    if st == 200 and ch.get("items"):
        it = ch["items"][0]
        s = it["statistics"]
        note(f"CHANNEL: OK '{it['snippet']['title']}' subs={s.get('subscriberCount')} views={s.get('viewCount')} videos={s.get('videoCount')}")
    else:
        note(f"CHANNEL: FAILED (HTTP {st}) {json.dumps(ch.get('error', ch))[:200]}")
    d = time.strftime("%Y-%m-%d", time.gmtime())
    st, an = call("https://youtubeanalytics.googleapis.com/v2/reports?" + urllib.parse.urlencode(
        {"ids": "channel==MINE", "metrics": "views", "startDate": "2026-10-01", "endDate": d}), token=token)
    note(f"ANALYTICS API: HTTP {st}" + ("" if st == 200 else f" {json.dumps(an.get('error', an))[:160]}"))
