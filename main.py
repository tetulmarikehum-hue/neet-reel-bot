"""NEET daily reels: 3 reels (physics, chemistry, biology) -> Telegram.

Usage (also driven by env CUSTOM_TEXT from GitHub Actions / Cloudflare Worker):
  python main.py                       # all 3 subjects
  python main.py --subjects physics    # one subject
  python main.py --subjects biology --chapter genetics
  python main.py --offline --no-send   # local test (no TTS network, no Telegram)
"""
import argparse, asyncio, hashlib, html, json, os, random, re, subprocess, sys, time
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import requests

import content as C
import textkit as T
from render import Reel, W, H

ROOT = Path(__file__).parent
DATA, ASSETS, OUT = ROOT / "data", ROOT / "assets", ROOT / "build"
HISTORY = ROOT / "history.json"
SR, FPS = 44100, 30

APP_NAME = os.getenv("APP_NAME", C.APP_NAME_DEFAULT)
PLAY_URL = os.getenv("PLAY_STORE_URL", "")
TG_TOKEN, TG_CHAT = os.getenv("TELEGRAM_BOT_TOKEN", "").strip(), os.getenv("TELEGRAM_CHAT_ID", "").strip()
VOICE_HI = os.getenv("TTS_VOICE_HI", "hi-IN-SwaraNeural")
VOICE_EN = os.getenv("TTS_VOICE_EN", "en-IN-NeerjaNeural")
MAX_SECONDS = 58.0

ALIASES = {"phy": "physics", "physics": "physics", "chem": "chemistry", "chemistry": "chemistry",
           "bio": "biology", "biology": "biology"}


# ----------------------------------------------------------------------------- history
def load_history():
    if HISTORY.exists():
        return json.loads(HISTORY.read_text(encoding="utf-8"))
    return {"used": {"physics": [], "chemistry": [], "biology": []}, "reels": 0}


def save_history(h):
    HISTORY.write_text(json.dumps(h, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


# ----------------------------------------------------------------------------- question pick
def pick_question(subject, hist, chapter_kw="", rnd=None):
    rnd = rnd or random.Random()
    pool = json.loads((DATA / f"{subject}.json").read_text(encoding="utf-8"))
    if chapter_kw:
        kw = chapter_kw.lower()
        sub = [q for q in pool if kw in q["chapter"].lower()]
        pool = sub or pool
    used = set(hist["used"].get(subject, []))
    fresh = [q for q in pool if q["id"] not in used]
    if not fresh:                       # whole pool used -> start a new cycle
        hist["used"][subject] = [u for u in hist["used"].get(subject, []) if u not in {q["id"] for q in pool}]
        fresh = pool
    # pick a chapter first (even spread across syllabus), then a question; prefer ones that have an explanation
    chapters = sorted({(q["class"], q["chapter"]) for q in fresh})
    ch = rnd.choice(chapters)
    cands = [q for q in fresh if (q["class"], q["chapter"]) == ch]
    good = [q for q in cands if q["e"]] or cands
    return rnd.choice(good)


# ----------------------------------------------------------------------------- audio
def est_dur(text):  # offline fallback duration
    return max(.8, len(text.split()) * .36)


async def _tts(text, voice, rate, path):
    import edge_tts
    last = None
    for attempt in range(4):
        try:
            await edge_tts.Communicate(text, voice, rate=rate).save(str(path))
            if path.exists() and path.stat().st_size > 800:
                return True
        except Exception as e:  # network hiccup -> retry
            last = e
            await asyncio.sleep(1.5 * (attempt + 1))
    print("TTS failed:", last)
    return False


def decode(path):
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                       capture_output=True, check=True)
    return np.frombuffer(p.stdout, dtype=np.float32).copy()


def fake_voice(text):
    """Offline stand-in for speech (only for local tests): soft pulsing hum shaped like syllables."""
    n = int(est_dur(text) * SR)
    t = np.arange(n) / SR
    syl = np.clip(np.sin(2 * np.pi * 4.2 * t) + .3, 0, 1)
    return (np.sin(2 * np.pi * 180 * t) * .25 * syl).astype(np.float32)


def voice_clip(text, lang, offline, tag):
    OUT.mkdir(exist_ok=True)
    if offline:
        return fake_voice(text)
    path = OUT / f"{tag}.mp3"
    voice = VOICE_HI if lang == "hi" else VOICE_EN
    ok = asyncio.run(_tts(text, voice, "+6%", path))
    if not ok:
        raise RuntimeError("TTS unavailable (edge-tts could not reach the speech service)")
    x = decode(path)
    # trim leading/trailing silence
    nz = np.where(np.abs(x) > .01)[0]
    return x[max(0, nz[0] - int(.03 * SR)): nz[-1] + int(.08 * SR)] if len(nz) else x


_BGM = {}


def _bgm(path):
    if path not in _BGM:
        _BGM[path] = decode(path)
    return _BGM[path]


def sfx(name):
    import wave
    with wave.open(str(ASSETS / "audio" / f"{name}.wav")) as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768


# ----------------------------------------------------------------------------- build one reel
def build_reel(subject, q, offline, rnd, stamp):
    hook = rnd.choice(C.HOOKS[subject])
    think = rnd.choice(C.THINK_LINES)
    letter = "ABCD"[q["a"]]
    reveal_line = rnd.choice(C.REVEAL_VOICE).format(L=letter)
    expl = q["e"] or f"Correct answer: {q['o'][q['a']]}. Source: NCERT Class {q['class']}, {q['chapter']}."
    expl_speak = expl if len(expl) <= 210 else expl[:expl.rfind(" ", 0, 210)]
    tag = f"{subject}_{stamp}"

    clips = {}
    clips["hook"] = voice_clip(hook[1], "hi", offline, tag + "_hook")
    clips["q"] = voice_clip(T.speakable(q["q"]), "en", offline, tag + "_q")
    clips["opt"] = [voice_clip(f"Option {'ABCD'[i]}. {T.speakable(o)}", "en", offline, f"{tag}_o{i}") for i, o in enumerate(q["o"])]
    clips["think"] = voice_clip(think[1], "hi", offline, tag + "_think")
    clips["reveal"] = voice_clip(reveal_line, "hi", offline, tag + "_rev")
    clips["expl"] = voice_clip(T.speakable(expl_speak), "en", offline, tag + "_expl")
    clips["cta"] = voice_clip(C.CTA_VOICE, "hi", offline, tag + "_cta")
    d = {k: (len(v) / SR if not isinstance(v, list) else [len(x) / SR for x in v]) for k, v in clips.items()}

    # ---- timeline (seconds)
    COUNT = 5.0
    t = 0.0
    tl, voice_at = {}, []
    hook_len = max(3.2, d["hook"] + .5)
    tl["hook"] = (0.0, hook_len); voice_at.append((0.25, clips["hook"]))
    t = hook_len
    tl["q"] = (t, t + d["q"] + .6); voice_at.append((t + .3, clips["q"]))
    t = tl["q"][1] + .1
    tl["opt"] = []
    for i in range(4):
        tl["opt"].append((t, t + d["opt"][i] + .25)); voice_at.append((t + .05, clips["opt"][i]))
        t += d["opt"][i] + .3
    tl["think"] = (t, 0)
    think_voice_end = t + d["think"] + .3
    voice_at.append((t + .1, clips["think"]))
    tl["think_count_start"] = think_voice_end
    t = think_voice_end + COUNT
    tl["think"] = (tl["think"][0], t)
    tl["reveal"] = (t, t + d["reveal"] + .4); voice_at.append((t + .05, clips["reveal"]))
    t += d["reveal"] + .55
    tl["expl"] = (t, t + d["expl"] + .5); voice_at.append((t + .05, clips["expl"]))
    t += d["expl"] + .7
    tl["cta"] = (t, t + d["cta"] + 1.2); voice_at.append((t + .5, clips["cta"]))
    total = tl["cta"][1]

    if total > MAX_SECONDS:  # too long -> skip reading wrong options aloud is not allowed; shorten explanation instead
        raise ValueError(f"reel too long ({total:.1f}s)")

    # ---- audio mix
    n = int((total + .3) * SR)
    voice = np.zeros(n, dtype=np.float32)
    for at, clip in voice_at:
        s = int(at * SR); voice[s:s + len(clip)] += clip[: max(0, n - s)]
    mix = np.zeros(n, dtype=np.float32)
    bgm_path = ASSETS / "audio" / "bgm.mp3"
    bgm = _bgm(bgm_path)
    bgm = np.tile(bgm, int(np.ceil(n / len(bgm))))[:n]
    duck = 1 - .55 * np.clip(np.convolve(np.abs(voice), np.ones(int(.12 * SR)) / int(.12 * SR), mode="same") * 14, 0, 1)
    mix += bgm * .20 * duck
    mix += voice * 1.0

    def add(name, at, vol=.7):
        x = sfx(name); s = int(at * SR)
        if s < n: mix[s:s + len(x)] += x[: n - s] * vol
    add("hit", 0.02, .9); add("whoosh", 0.0, .6)
    add("whoosh", tl["q"][0], .45)
    for i in range(4): add("pop", tl["opt"][i][0] - .05, .5)
    cs = tl["think_count_start"]
    for k in range(int(COUNT)):
        add("tick" if k % 2 == 0 else "tock", cs + k, .7)
    add("correct", tl["reveal"][0], .8)
    add("whoosh", tl["cta"][0], .5); add("ding", tl["cta"][0] + 1.0, .5)
    mix = np.tanh(mix * 1.1) * .95

    # loudness envelope for lip sync
    win = int(SR / FPS)
    nfr = int(total * FPS) + 2
    env = np.array([np.sqrt(np.mean(voice[i * win:(i + 1) * win] ** 2) + 1e-12) for i in range(nfr)])
    env = env / (np.percentile(env, 95) + 1e-9)
    env_fn = lambda tt: float(env[min(max(int(tt * FPS), 0), len(env) - 1)])

    spec = {"subject": subject, "label": C.SUBJECTS[subject]["label"], "chapter": q["chapter"], "class": q["class"],
            "q": q["q"], "options": q["o"], "correct": q["a"], "expl": expl, "hook": hook, "think": think,
            "app_name": APP_NAME, "seed": int(hashlib.md5(q["id"].encode()).hexdigest()[:8], 16)}
    return spec, tl, env_fn, total, mix


def render_video(subject, spec, tl, env_fn, total, mix, out_path):
    OUT.mkdir(exist_ok=True)
    wav = OUT / f"{out_path.stem}.wav"
    import wave
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(mix, -1, 1) * 32767).astype("<i2").tobytes())
    reel = Reel(spec, tl, env_fn, total)
    nframes = int(total * FPS)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-i", str(wav), "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
           "-profile:v", "high", "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(out_path)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    for i in range(nframes):
        p.stdin.write(reel.frame(i / FPS).tobytes())
        if i % 150 == 0:
            print(f"  {subject}: frame {i}/{nframes}  ({time.time() - t0:.0f}s)", flush=True)
    p.stdin.close(); p.wait()
    wav.unlink(missing_ok=True)
    if p.returncode != 0:
        raise RuntimeError("ffmpeg failed")
    return reel


# ----------------------------------------------------------------------------- telegram
def caption(subject, q):
    lab = C.SUBJECTS[subject]
    esc = html.escape
    opts = "\n".join(f"{'ABCD'[i]}) {esc(o)}" for i, o in enumerate(q["o"]))
    ans = f"{'ABCD'[q['a']]}) {esc(q['o'][q['a']])}"
    cap = (f"{lab['emoji']} <b>{lab['label']}</b> • Class {q['class']} • {esc(q['chapter'])}\n\n"
           f"<b>Q.</b> {esc(q['q'])}\n{opts}\n\n✅ Answer: <tg-spoiler>{ans}</tg-spoiler>\n\n"
           f"📲 {esc(APP_NAME)} – 100% NCERT based\n{PLAY_URL}\n\n{lab['tags']} #NCERT #NEET #MCQ")
    return cap[:1020]


def tg_send(path, cap, w=W, h=H):
    url = f"https://api.telegram.org/bot{TG_TOKEN}/sendVideo"
    for attempt in range(3):
        with open(path, "rb") as f:
            r = requests.post(url, data={"chat_id": TG_CHAT, "caption": cap, "parse_mode": "HTML", "supports_streaming": "true",
                                         "width": w, "height": h}, files={"video": f}, timeout=300)
        if r.ok:
            return True
        print("Telegram error", r.status_code, r.text[:300])
        time.sleep(3 * (attempt + 1))
    return False


def tg_text(text):
    if TG_TOKEN and TG_CHAT:
        try:
            requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage", data={"chat_id": TG_CHAT, "text": text}, timeout=30)
        except Exception:
            pass


# ----------------------------------------------------------------------------- cli
def parse_custom(text):
    """CUSTOM_TEXT like '/bio genetics', '/physics', 'all', '/chem organic' -> (subjects, chapter_kw)"""
    words = re.sub(r"[/,]", " ", text.lower()).split()
    subs = [ALIASES[w] for w in words if w in ALIASES]
    rest = [w for w in words if w not in ALIASES and w not in ("all", "next", "start", "reel", "reels")]
    return subs, " ".join(rest)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--subjects", default="")
    ap.add_argument("--chapter", default="")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--no-send", action="store_true")
    args = ap.parse_args()

    custom = os.getenv("CUSTOM_TEXT", "").strip()
    subs = [ALIASES[s.strip()] for s in args.subjects.split(",") if s.strip() in ALIASES]
    chapter = args.chapter
    if custom and not subs:
        subs, chapter2 = parse_custom(custom)
        chapter = chapter or chapter2
    subs = subs or ["physics", "chemistry", "biology"]
    send = not args.no_send and not args.offline and TG_TOKEN and TG_CHAT
    hist = load_history()
    stamp = datetime.now(timezone.utc).strftime("%m%d%H%M")
    failures = []
    for sub in subs:
        rnd = random.Random()
        try:
            q = pick_question(sub, hist, chapter, rnd)
            print(f"[{sub}] {q['chapter']} (Class {q['class']}): {q['q'][:90]}")
            for attempt in range(8):  # re-pick if the reel would be too long
                try:
                    spec, tl, env_fn, total, mix = build_reel(sub, q, args.offline, rnd, stamp)
                    break
                except ValueError as e:
                    print("  ", e, "-> picking another question")
                    q = pick_question(sub, hist, chapter, rnd)
            else:
                raise RuntimeError("could not find a short enough question")
            out = OUT / f"{sub}_{stamp}.mp4"
            render_video(sub, spec, tl, env_fn, total, mix, out)
            print(f"  -> {out}  ({total:.1f}s, {out.stat().st_size / 1e6:.1f} MB)")
            if send:
                if not tg_send(out, caption(sub, q)):
                    raise RuntimeError("Telegram send failed")
                hist["used"].setdefault(sub, []).append(q["id"]); hist["reels"] = hist.get("reels", 0) + 1
                save_history(hist)
                try:
                    import firebase_log; firebase_log.log(sub, q, total)
                except Exception as e:
                    print("firebase log skipped:", e)
        except Exception as e:
            print(f"[{sub}] FAILED: {e}")
            failures.append(f"{sub}: {e}")
    if failures:
        tg_text("⚠️ NEET reel bot: kuch reels fail hui\n" + "\n".join(failures)[:900])
        sys.exit(1)


if __name__ == "__main__":
    main()
