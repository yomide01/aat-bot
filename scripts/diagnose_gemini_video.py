"""Which pool models genuinely HEAR a video's audio? (Humor depends on laughter and timing.)
Test video: grey picture + 4 beeps, then a spoken-style tone change. We ask the beep count and check that the API reports AUDIO tokens."""
import base64, json, os, subprocess, sys, tempfile, time, urllib.error, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
KEY = os.environ["GEMINI_API_KEY"]
BASE = "https://generativelanguage.googleapis.com/v1beta"
from backend.app.sourcing.funny_scorer import MODEL_POOL


def call(model, body, timeout=75):
    req = urllib.request.Request(f"{BASE}/models/{model}:generateContent", method="POST", data=json.dumps(body).encode(),
                                 headers={"x-goog-api-key": KEY, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        try: m = json.loads(e.read())["error"]["message"][:70]
        except Exception: m = "?"
        return e.code, m
    except Exception as e:
        return 0, type(e).__name__


tmp = Path(tempfile.mkdtemp()); v = tmp / "a.mp4"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x240:r=10:d=4",
                "-f", "lavfi", "-i", "aevalsrc='sin(2*PI*880*t)*lt(mod(t,0.8),0.2)':d=4:s=16000", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(v)], check=True)
b64 = base64.b64encode(v.read_bytes()).decode()
q = 'Listen to the audio. How many separate beeps do you hear? Return JSON {"beeps": n}.'   # truth: 5 beeps (every 0.8s over 4s)
rows = []
for m in MODEL_POOL:
    t0 = time.time()
    st, r = call(m, {"contents": [{"parts": [{"inline_data": {"mime_type": "video/mp4", "data": b64}, "video_metadata": {"fps": 4.0}}, {"text": q}]}],
                     "generationConfig": {"response_mime_type": "application/json", "temperature": 0}})
    dt = time.time() - t0
    if st != 200:
        rows.append(f"{m}: HTTP {st} {r} ({dt:.0f}s)"); continue
    det = {d["modality"]: d["tokenCount"] for d in r.get("usageMetadata", {}).get("promptTokensDetails", [])}
    ans = " ".join(r["candidates"][0]["content"]["parts"][0]["text"].split())[:30]
    rows.append(f"{m}: {ans} | audio_tokens={det.get('AUDIO', 0)} ({dt:.0f}s)")
msg = "AUDIO TEST (truth: 5 beeps) -> " + " || ".join(rows)
print(msg)
print("::notice title=gemini::" + msg[:1900])
# run 5
