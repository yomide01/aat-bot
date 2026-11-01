"""Checks (1) which Gemini models exist for this key and respond, (2) that Gemini really receives VIDEO and AUDIO,
(3) how much a higher frame rate helps catch fast moments. Never prints the key."""
import base64, json, os, subprocess, sys, tempfile, urllib.error, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

KEY = os.environ["GEMINI_API_KEY"]
BASE = "https://generativelanguage.googleapis.com/v1beta"


def note(msg):
    print(msg); print("::notice title=gemini::" + msg.replace("\n", " ")[:900])


def call(path, body=None, method="POST", timeout=120):
    req = urllib.request.Request(BASE + path, method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"x-goog-api-key": KEY, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        try: m = json.loads(e.read())["error"]["message"][:160]
        except Exception: m = "?"
        return e.code, m.replace(KEY, "***")
    except Exception as e:
        return 0, type(e).__name__


# 1. models that exist for this key
st, d = call("/models?pageSize=200", method="GET")
names = sorted(m["name"].split("/")[1] for m in d.get("models", []) if "generateContent" in m.get("supportedGenerationMethods", [])) if st == 200 else []
note(f"MODELS listed ({st}): " + ", ".join(n for n in names if "gemini" in n and "embedding" not in n)[:700])

from backend.app.sourcing.funny_scorer import MODEL_POOL
for m in MODEL_POOL:
    st, r = call(f"/models/{m}:generateContent", {"contents": [{"parts": [{"text": "Reply with the word: ok"}]}]}, timeout=60)
    ok = st == 200
    note(f"POOL {m}: " + ("OK" if ok else f"HTTP {st} {str(r)[:110]}") + ("" if m in names or not names else " [not in model list]"))

# 2/3. a synthetic video: 8 color flashes (0.25s each, red,green,blue,yellow,white,magenta,cyan,orange) + 4 beeps
tmp = Path(tempfile.mkdtemp()); vid = tmp / "t.mp4"
colors = ["red", "green", "blue", "yellow", "white", "magenta", "cyan", "orange"]
inputs, flt = [], ""
for i, c in enumerate(colors):
    inputs += ["-f", "lavfi", "-i", f"color=c={c}:s=320x240:r=25:d=0.25"]
    flt += f"[{i}:v]"
flt += f"concat=n={len(colors)}:v=1:a=0[v]"
# 4 beeps in 2 seconds (one every 0.5s)
subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-f", "lavfi", "-i", "aevalsrc='sin(2*PI*880*t)*lt(mod(t,0.5),0.12)':d=2:s=16000",
                "-filter_complex", flt, "-map", "[v]", "-map", f"{len(colors)}:a", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(vid)], check=True)
b64 = base64.b64encode(vid.read_bytes()).decode()
model = next((m for m in MODEL_POOL if call(f"/models/{m}:generateContent", {"contents": [{"parts": [{"text": "ok"}]}]}, timeout=60)[0] == 200), None)
note(f"VIDEO TEST model: {model}")
q = ("This 2-second video shows full-screen color flashes. List every color in order, then say how many separate beeps you hear. "
     "Return JSON {\"colors\": [..], \"beeps\": n}.")
for label, meta in (("default fps (1)", None), ("fps=8", {"fps": 8})):
    part = {"inline_data": {"mime_type": "video/mp4", "data": b64}}
    if meta: part["video_metadata"] = meta
    st, r = call(f"/models/{model}:generateContent", {"contents": [{"parts": [part, {"text": q}]}],
                 "generationConfig": {"response_mime_type": "application/json", "temperature": 0}})
    if st != 200:
        note(f"VIDEO {label}: HTTP {st} {r}"); continue
    txt = r["candidates"][0]["content"]["parts"][0]["text"]
    det = {d["modality"]: d["tokenCount"] for d in r.get("usageMetadata", {}).get("promptTokensDetails", [])}
    note(f"VIDEO {label}: answer={txt.strip()[:200]} | prompt tokens by type={det}")
# run 1793509801
