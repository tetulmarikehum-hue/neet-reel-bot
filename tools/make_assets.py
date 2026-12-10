"""Draws EVERY visual + audio asset once (no external downloads, no API). Output goes to assets/ and is committed.
Run:  python tools/make_assets.py          (only if you want to redo the look)
"""
import math, random, wave, subprocess
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops

ROOT = Path(__file__).resolve().parent.parent / "assets"
W, H = 1080, 1920
for d in ("bg", "mascot", "icons", "audio"):
    (ROOT / d).mkdir(parents=True, exist_ok=True)

THEMES = {  # top, bottom, accent, accent2
    "physics":   ((6, 10, 32),  (12, 36, 92),  (34, 211, 238), (129, 140, 248)),
    "chemistry": ((22, 6, 40),  (74, 14, 96),  (255, 122, 198), (253, 224, 71)),
    "biology":   ((3, 24, 18),  (6, 78, 59),   (52, 211, 153),  (190, 242, 100)),
}


def vgrad(top, bot):
    a = np.linspace(0, 1, H)[:, None, None]
    arr = (np.array(top)[None, None, :] * (1 - a) + np.array(bot)[None, None, :] * a)
    return Image.fromarray(np.repeat(arr, W, axis=1).astype("uint8"), "RGB").convert("RGBA")


def glow(img, xy, r, color, alpha=120):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse([xy[0] - r, xy[1] - r, xy[0] + r, xy[1] + r], fill=color + (alpha,))
    layer = layer.filter(ImageFilter.GaussianBlur(r / 2.2))
    img.alpha_composite(layer)


def line_layer(draw_fn, blur=0):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(layer))
    return layer.filter(ImageFilter.GaussianBlur(blur)) if blur else layer


# ------------------------------------------------------------------ backgrounds
def pattern_physics(d, c1, c2):
    for i, rx in enumerate(range(200, 1000, 130)):  # orbits
        d.ellipse([W / 2 - rx, 520 - rx * .38, W / 2 + rx, 520 + rx * .38], outline=c1 + (46,), width=3)
    for k in range(0, 1920, 60):
        d.line([(0, k), (W, k)], fill=(255, 255, 255, 8), width=1)
    for k in range(0, W, 60):
        d.line([(k, 0), (k, H)], fill=(255, 255, 255, 8), width=1)
    for base, col in ((1500, c1), (1580, c2)):  # waves
        pts = [(x, base + 60 * math.sin(x / 90 + (0 if col == c1 else 1.5))) for x in range(0, W + 8, 8)]
        d.line(pts, fill=col + (70,), width=5)
    rnd = random.Random(3)
    for _ in range(26):  # particles
        x, y, r = rnd.randint(0, W), rnd.randint(0, H), rnd.randint(3, 8)
        d.ellipse([x - r, y - r, x + r, y + r], fill=c1 + (90,))


def hexagon(cx, cy, r, rot=0):
    return [(cx + r * math.cos(math.radians(60 * i + rot)), cy + r * math.sin(math.radians(60 * i + rot))) for i in range(6)]


def pattern_chemistry(d, c1, c2):
    r, rnd = 62, random.Random(5)
    for row in range(-1, 18):
        for col in range(-1, 9):
            cx = col * r * 3 + (r * 1.5 if row % 2 else 0)
            cy = row * r * 0.87 * 1.0 + 40
            if rnd.random() < 0.28:
                d.polygon(hexagon(cx, cy, r * .92, 0), outline=c1 + (50,))
    for (x, y) in ((140, 330), (900, 700), (200, 1250), (880, 1620)):  # molecules
        pts = [(x, y), (x + 90, y - 50), (x + 180, y), (x + 270, y - 50)]
        d.line(pts, fill=c2 + (110,), width=6)
        for (px, py), rr, col in zip(pts, (20, 14, 20, 14), (c1, c2, c1, c2)):
            d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=col + (150,))
    for k in range(18):  # bubbles
        x, y, rr = rnd.randint(0, W), rnd.randint(900, H), rnd.randint(6, 26)
        d.ellipse([x - rr, y - rr, x + rr, y + rr], outline=c1 + (90,), width=3)


def pattern_biology(d, c1, c2):
    rnd = random.Random(7)
    for i in range(0, 1920, 18):  # DNA helix at right
        a = i / 130
        x1, x2 = 905 + 70 * math.sin(a), 905 - 70 * math.sin(a)
        if i % 54 == 0:
            d.line([(x1, i), (x2, i)], fill=c2 + (70,), width=4)
        d.ellipse([x1 - 7, i - 7, x1 + 7, i + 7], fill=c1 + (110,))
        d.ellipse([x2 - 7, i - 7, x2 + 7, i + 7], fill=c2 + (110,))
    for _ in range(11):  # cells
        x, y, rr = rnd.randint(0, 760), rnd.randint(0, H), rnd.randint(40, 110)
        d.ellipse([x - rr, y - rr, x + rr, y + rr], outline=c1 + (46,), width=4)
        d.ellipse([x - rr * .35, y - rr * .3, x + rr * .35, y + rr * .4], fill=c2 + (34,))
    for x0 in (60, 160):  # leaves
        d.polygon([(x0, 1900), (x0 + 120, 1650), (x0 + 240, 1900)], fill=c1 + (24,))


def make_bg(name):
    top, bot, c1, c2 = THEMES[name]
    img = vgrad(top, bot)
    glow(img, (200, 260), 420, c1, 90)
    glow(img, (900, 1400), 520, c2, 70)
    fn = {"physics": pattern_physics, "chemistry": pattern_chemistry, "biology": pattern_biology}[name]
    img.alpha_composite(line_layer(lambda d: fn(d, c1, c2)))
    vig = Image.new("L", (W, H), 0)
    ImageDraw.Draw(vig).ellipse([-260, -180, W + 260, H + 180], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(220))
    dark = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    dark.putalpha(ImageChops.invert(vig).point(lambda v: int(v * .55)))
    img.alpha_composite(dark)
    img.convert("RGB").save(ROOT / "bg" / f"{name}.jpg", quality=90)


# ------------------------------------------------------------------ icons
def ss(size, fn, scale=3):
    im = Image.new("RGBA", (size * scale, size * scale), (0, 0, 0, 0))
    fn(ImageDraw.Draw(im), size * scale)
    return im.resize((size, size), Image.LANCZOS)


def icon_atom(color, s=200):
    def f(d, n):
        c = n / 2
        for ang in (0, 60, 120):
            tmp = Image.new("RGBA", (n, n), (0, 0, 0, 0))
            ImageDraw.Draw(tmp).ellipse([n * .06, n * .3, n * .94, n * .7], outline=color + (255,), width=int(n * .035))
            d._image.alpha_composite(tmp.rotate(ang, resample=Image.BICUBIC))
        d.ellipse([c - n * .09, c - n * .09, c + n * .09, c + n * .09], fill=(255, 255, 255, 255))
    return ss(s, f)


def icon_flask(color, s=200):
    def f(d, n):
        d.rounded_rectangle([n * .4, n * .08, n * .6, n * .22], 12, fill=(255, 255, 255, 255))
        d.polygon([(n * .42, n * .2), (n * .58, n * .2), (n * .86, n * .84), (n * .14, n * .84)], outline=(255, 255, 255, 255), width=int(n * .045))
        d.polygon([(n * .3, n * .6), (n * .7, n * .6), (n * .8, n * .8), (n * .2, n * .8)], fill=color + (230,))
        for (x, y, r) in ((.42, .5, .035), (.55, .42, .028), (.5, .33, .02)):
            d.ellipse([n * (x - r), n * (y - r), n * (x + r), n * (y + r)], outline=(255, 255, 255, 255), width=int(n * .018))
    return ss(s, f)


def icon_dna(color, s=200):
    def f(d, n):
        w = int(n * .05)
        for sign, col in ((1, (255, 255, 255, 255)), (-1, color + (255,))):
            pts = [(n * (.5 + .27 * sign * math.sin(t / 60 * math.pi * 2 * 1.5)), n * (.06 + .88 * t / 60)) for t in range(61)]
            d.line(pts, fill=col, width=w, joint="curve")
        for t in range(4, 60, 8):
            x = n * .27 * math.sin(t / 60 * math.pi * 2 * 1.5)
            d.line([(n * .5 + x, n * (.06 + .88 * t / 60)), (n * .5 - x, n * (.06 + .88 * t / 60))], fill=color + (200,), width=int(n * .03))
    return ss(s, f)


def icon_check(s=120):
    def f(d, n):
        d.ellipse([0, 0, n - 1, n - 1], fill=(34, 197, 94, 255))
        d.line([(n * .26, n * .53), (n * .44, n * .7), (n * .75, n * .33)], fill=(255, 255, 255, 255), width=int(n * .11), joint="curve")
    return ss(s, f)


def icon_bulb(s=120):
    def f(d, n):
        d.ellipse([n * .2, n * .06, n * .8, n * .66], fill=(253, 224, 71, 255))
        d.rounded_rectangle([n * .36, n * .66, n * .64, n * .88], 8, fill=(203, 213, 225, 255))
        d.line([(n * .4, n * .78), (n * .6, n * .78)], fill=(100, 116, 139, 255), width=int(n * .03))
    return ss(s, f)


def icon_play(s=120):
    def f(d, n):
        d.polygon([(n * .12, n * .06), (n * .12, n * .94), (n * .88, n * .5)], fill=(255, 255, 255, 255))
    return ss(s, f)


# ------------------------------------------------------------------ mascot "Neeti" the topper owl
def mascot():
    S, SC = (420, 520), 3
    def canvas():
        return Image.new("RGBA", (S[0] * SC, S[1] * SC), (0, 0, 0, 0))
    def fin(im, name):
        im.resize(S, Image.LANCZOS).save(ROOT / "mascot" / f"{name}.png")
    k = SC
    brown, belly, orange, dark = (122, 78, 52, 255), (255, 232, 196, 255), (255, 170, 30, 255), (30, 22, 40, 255)

    body = canvas(); d = ImageDraw.Draw(body)
    d.ellipse([40 * k, 150 * k, 380 * k, 500 * k], fill=brown)              # body
    d.ellipse([105 * k, 270 * k, 315 * k, 490 * k], fill=belly)             # belly
    for y in (320, 370, 420):                                                # belly feathers
        for x in (160, 210, 260):
            d.arc([(x - 18) * k, y * k, (x + 18) * k, (y + 30) * k], 20, 160, fill=(222, 190, 150, 255), width=4 * k)
    d.ellipse([60 * k, 40 * k, 360 * k, 330 * k], fill=brown)               # head
    d.polygon([(80 * k, 90 * k), (60 * k, 20 * k), (140 * k, 60 * k)], fill=brown)   # ear tufts
    d.polygon([(340 * k, 90 * k), (360 * k, 20 * k), (280 * k, 60 * k)], fill=brown)
    d.ellipse([85 * k, 105 * k, 205 * k, 225 * k], fill=belly)              # face discs
    d.ellipse([215 * k, 105 * k, 335 * k, 225 * k], fill=belly)
    d.ellipse([110 * k, 480 * k, 170 * k, 510 * k], fill=orange)            # feet
    d.ellipse([250 * k, 480 * k, 310 * k, 510 * k], fill=orange)
    # graduation cap
    d.polygon([(210 * k, 8 * k), (350 * k, 52 * k), (210 * k, 96 * k), (70 * k, 52 * k)], fill=(24, 24, 36, 255))
    d.rectangle([160 * k, 86 * k, 260 * k, 112 * k], fill=(24, 24, 36, 255))
    d.line([(340 * k, 56 * k), (360 * k, 120 * k)], fill=(250, 204, 21, 255), width=5 * k)
    d.ellipse([350 * k, 114 * k, 372 * k, 136 * k], fill=(250, 204, 21, 255))
    # glasses
    d.ellipse([86 * k, 106 * k, 206 * k, 226 * k], outline=dark, width=8 * k)
    d.ellipse([214 * k, 106 * k, 334 * k, 226 * k], outline=dark, width=8 * k)
    d.line([(206 * k, 160 * k), (214 * k, 160 * k)], fill=dark, width=8 * k)
    fin(body, "body")

    def eyes(kind):
        im = canvas(); d = ImageDraw.Draw(im)
        for cx in (146, 274):
            if kind == "open":
                d.ellipse([(cx - 36) * k, 124 * k, (cx + 36) * k, 196 * k], fill=(255, 255, 255, 255))
                d.ellipse([(cx - 20) * k, 140 * k, (cx + 20) * k, 180 * k], fill=dark)
                d.ellipse([(cx - 9) * k, 146 * k, (cx + 3) * k, 158 * k], fill=(255, 255, 255, 255))
            elif kind == "blink":
                d.line([((cx - 30) * k, 162 * k), ((cx + 30) * k, 162 * k)], fill=dark, width=7 * k)
            elif kind == "happy":
                d.arc([(cx - 30) * k, 142 * k, (cx + 30) * k, 192 * k], 200, 340, fill=dark, width=9 * k)
            elif kind == "think":
                d.ellipse([(cx - 36) * k, 124 * k, (cx + 36) * k, 196 * k], fill=(255, 255, 255, 255))
                d.ellipse([(cx - 6) * k, 128 * k, (cx + 30) * k, 164 * k], fill=dark)
            elif kind == "wow":
                d.ellipse([(cx - 42) * k, 118 * k, (cx + 42) * k, 202 * k], fill=(255, 255, 255, 255))
                d.ellipse([(cx - 12) * k, 144 * k, (cx + 12) * k, 168 * k], fill=dark)
        if kind == "think":
            d.line([(220 * k, 108 * k), (320 * k, 94 * k)], fill=dark, width=8 * k)
        return im
    for kname in ("open", "blink", "happy", "think", "wow"):
        fin(eyes(kname), f"eyes_{kname}")

    for kname, h in (("closed", 6), ("half", 26), ("open", 46)):  # beak = mouth (lip-sync)
        im = canvas(); d = ImageDraw.Draw(im)
        d.polygon([(186 * k, 214 * k), (234 * k, 214 * k), (210 * k, (236 + h * .35) * k)], fill=orange)
        if h > 10:
            d.polygon([(190 * k, 232 * k), (230 * k, 232 * k), (210 * k, (236 + h) * k)], fill=(225, 120, 20, 255))
        else:
            d.polygon([(190 * k, 226 * k), (230 * k, 226 * k), (210 * k, 252 * k)], fill=(255, 190, 60, 255))
        fin(im, f"beak_{kname}")

    for kname, ang in (("down", 0), ("up", 1)):  # wings
        im = canvas(); d = ImageDraw.Draw(im)
        if ang == 0:
            d.ellipse([10 * k, 270 * k, 90 * k, 440 * k], fill=(96, 60, 40, 255))
            d.ellipse([330 * k, 270 * k, 410 * k, 440 * k], fill=(96, 60, 40, 255))
        else:
            d.polygon([(40 * k, 300 * k), (-10 * k, 190 * k), (70 * k, 270 * k)], fill=(96, 60, 40, 255))
            d.ellipse([10 * k, 200 * k, 90 * k, 330 * k], fill=(96, 60, 40, 255))
            d.ellipse([330 * k, 270 * k, 410 * k, 440 * k], fill=(96, 60, 40, 255))
        fin(im, f"wing_{kname}")


# ------------------------------------------------------------------ audio
SR = 44100
def save_wav(path, x):
    x = np.clip(x, -1, 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((x * 32767).astype("<i2").tobytes())
def env(n, a=0.005, r=0.1):
    e = np.ones(n); na, nr = int(a * SR), int(r * SR)
    e[:na] = np.linspace(0, 1, na); e[-nr:] = np.linspace(1, 0, nr); return e
def tone(f, d, vol=.5, harm=(1,)):
    t = np.arange(int(d * SR)) / SR
    return vol * sum(np.sin(2 * np.pi * f * (i + 1) * t) / (i + 1) for i in range(len(harm))) * env(len(t), .004, min(.2, d * .8))
def noise_sweep(d, f0, f1, vol=.4):
    n = int(d * SR); t = np.arange(n) / SR
    freq = np.linspace(f0, f1, n); ph = np.cumsum(freq) / SR * 2 * np.pi
    rng = np.random.default_rng(1)
    s = (np.sin(ph) * .3 + rng.standard_normal(n) * .25)
    k = np.convolve(s, np.ones(24) / 24, mode="same")
    return vol * k * np.sin(np.linspace(0, np.pi, n)) ** 1.5

def make_audio():
    A = ROOT / "audio"
    save_wav(A / "whoosh.wav", noise_sweep(.55, 300, 2400, .8))
    save_wav(A / "pop.wav", tone(740, .12, .6, (1, 2)) * np.linspace(1, .2, int(.12 * SR)))
    save_wav(A / "tick.wav", tone(1800, .05, .5) )
    save_wav(A / "tock.wav", tone(1100, .06, .5))
    ding = np.concatenate([tone(880, .13, .5, (1, 2, 3)), tone(1320, .5, .55, (1, 2, 3))])
    save_wav(A / "ding.wav", ding)
    fan = np.concatenate([tone(f, .14, .5, (1, 2)) for f in (523, 659, 784)] + [tone(1046, .6, .55, (1, 2, 3))])
    save_wav(A / "correct.wav", fan)
    save_wav(A / "hit.wav", np.concatenate([tone(70, .35, .9, (1, 2)) * np.linspace(1, 0, int(.35 * SR))]) + noise_sweep(.3, 200, 900, .3)[: int(.35 * SR)].tolist().__len__() * 0)
    # background music: 100 BPM lofi loop (Am - F - C - G), 16 bars
    bpm, bars = 100, 16
    beat = 60 / bpm; total = int(bars * 4 * beat * SR); out = np.zeros(total)
    chords = [(220, 261.6, 329.6), (174.6, 220, 261.6), (261.6, 329.6, 392), (196, 246.9, 293.7)]
    for b in range(bars):
        ch = chords[b % 4]; st = int(b * 4 * beat * SR); n = int(4 * beat * SR)
        t = np.arange(n) / SR
        pad = sum(np.sin(2 * np.pi * f * t) + .4 * np.sin(2 * np.pi * f * 2 * t) for f in ch) / 6
        out[st:st + n] += pad * env(n, .3, .6) * .5
        for i in range(4):  # kick + hat
            s = st + int(i * beat * SR)
            kk = np.arange(int(.22 * SR)) / SR
            kick = np.sin(2 * np.pi * (110 * np.exp(-kk * 22) + 40) * kk) * np.exp(-kk * 12)
            out[s:s + len(kick)] += kick * .55
            hs = s + int(beat * SR / 2)
            hat = np.random.default_rng(i + b).standard_normal(int(.04 * SR)) * np.linspace(1, 0, int(.04 * SR)) * .12
            out[hs:hs + len(hat)] += hat
        bs = int(st); bt = np.arange(int(2 * beat * SR)) / SR
        out[bs:bs + len(bt)] += np.sin(2 * np.pi * (ch[0] / 2) * bt) * env(len(bt), .01, .4) * .25
    out = out / np.max(np.abs(out)) * .9
    save_wav(A / "bgm.wav", out)
    for f in ("bgm",):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(A / f"{f}.wav"), "-ac", "1", "-b:a", "96k", str(A / f"{f}.mp3")], check=False)
        if (A / f"{f}.mp3").exists():
            (A / f"{f}.wav").unlink()


if __name__ == "__main__":
    for n in THEMES:
        make_bg(n)
    mkcol = {"physics": THEMES["physics"][2], "chemistry": THEMES["chemistry"][2], "biology": THEMES["biology"][2]}
    icon_atom(mkcol["physics"]).save(ROOT / "icons" / "physics.png")
    icon_flask(mkcol["chemistry"]).save(ROOT / "icons" / "chemistry.png")
    icon_dna(mkcol["biology"]).save(ROOT / "icons" / "biology.png")
    icon_check().save(ROOT / "icons" / "check.png")
    icon_bulb().save(ROOT / "icons" / "bulb.png")
    icon_play().save(ROOT / "icons" / "play.png")
    mascot()
    make_audio()
    print("assets ready:", sum(1 for _ in ROOT.rglob("*") if _.is_file()), "files")
