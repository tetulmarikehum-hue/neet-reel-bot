"""Frame renderer: draws one 1080x1920 frame for any time t of the reel."""
import math, random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageChops
import textkit as T

W, H = 1080, 1920
A = Path(__file__).parent / "assets"
THEME = {
    "physics":   {"accent": (34, 211, 238),  "accent2": (129, 140, 248)},
    "chemistry": {"accent": (255, 122, 198), "accent2": (253, 224, 71)},
    "biology":   {"accent": (52, 211, 153),  "accent2": (190, 242, 100)},
}
WHITE, GREEN, RED = (255, 255, 255), (34, 197, 94), (239, 68, 68)


def ease_out_back(x, s=1.9):
    x = min(max(x, 0), 1) - 1
    return 1 + (s + 1) * x ** 3 + s * x ** 2

def ease_out(x):
    x = min(max(x, 0), 1)
    return 1 - (1 - x) ** 3

def clamp01(x):
    return min(max(x, 0.0), 1.0)


def rrect(size, radius, fill, outline=None, width=0):
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], radius, fill=fill, outline=outline, width=width)
    return im


def shadowed(im, blur=18, offset=(0, 12), alpha=150):
    out = Image.new("RGBA", (im.width + 2 * blur + 20, im.height + 2 * blur + 20), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, alpha))
    sh.putalpha(ImageChops.multiply(im.getchannel("A"), Image.new("L", im.size, alpha)))
    out.alpha_composite(sh, (blur + 10 + offset[0], blur + 10 + offset[1]))
    out = out.filter(ImageFilter.GaussianBlur(blur / 2))
    out.alpha_composite(im, (blur + 10, blur + 10))
    return out, blur + 10


def paste_center(canvas, im, cx, cy, scale=1.0, alpha=1.0, angle=0):
    if scale != 1.0:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.BILINEAR)
    if angle:
        im = im.rotate(angle, resample=Image.BILINEAR, expand=True)
    if alpha < 1.0:
        im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v: int(v * alpha)))
    canvas.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))


class Reel:
    def __init__(self, spec, tl, env_fn, total):
        """spec: dict from main (subject, label, chapter, class, q, options, correct, expl, hook, think, cta...)
        tl: timeline dict, env_fn(t)->voice loudness 0..1, total: seconds."""
        self.s, self.tl, self.env, self.total = spec, tl, env_fn, total
        self.th = THEME[spec["subject"]]
        self.bg = Image.open(A / "bg" / f"{spec['subject']}.jpg").convert("RGB")
        self.bg = self.bg.resize((int(W * 1.08), int(H * 1.08)), Image.BILINEAR)
        self.icon = Image.open(A / "icons" / f"{spec['subject']}.png").convert("RGBA")
        self.check = Image.open(A / "icons" / "check.png").convert("RGBA")
        self.bulb = Image.open(A / "icons" / "bulb.png").convert("RGBA")
        self.m = {p.stem: Image.open(p).convert("RGBA") for p in (A / "mascot").glob("*.png")}
        self.rnd = random.Random(spec["seed"])
        self._cache = {}
        self._build_static()
        self.confetti = [(self.rnd.uniform(-1, 1), self.rnd.uniform(.6, 1.6), self.rnd.uniform(0, 6.28), self.rnd.choice(
            [self.th["accent"], self.th["accent2"], (255, 255, 255), (250, 204, 21)]), self.rnd.uniform(8, 18)) for _ in range(70)]

    # ---------------------------------------------------------------- static pieces
    def _build_static(self):
        s, th = self.s, self.th
        acc = th["accent"]
        # header chip
        chip_w = 760
        chip = rrect((chip_w, 112), 56, (0, 0, 0, 150), acc + (255,), 3)
        d = ImageDraw.Draw(chip)
        chip.alpha_composite(self.icon.resize((84, 84), Image.LANCZOS), (16, 14))
        T.draw(d, (118, 14), s["label"], "bold", 40, acc)
        sub = f"NCERT Class {s['class']}  •  {s['chapter']}"
        size = 26
        while T.width(sub, "med", size) > chip_w - 140 and size > 16:
            size -= 1
        T.draw(d, (118, 64), sub, "med", size, (230, 235, 245))
        self.chip, _ = shadowed(chip, 10, (0, 6), 120)

        # question card
        cw = 960
        size, lines = T.fit(s["q"], "bold", cw - 120, 330, 68, 30, 1.32)
        ch = int(min(470, max(300, len(lines) * size * 1.32 + 170)))
        self.card_h = ch
        card = rrect((cw, ch), 44, (8, 12, 30, 205), acc + (255,), 4)
        d = ImageDraw.Draw(card)
        d.rounded_rectangle([0, 0, 22, ch - 1], 11, fill=acc + (255,))
        # label
        lab = rrect((150, 56), 28, acc + (255,))
        T.draw(ImageDraw.Draw(lab), (75, 8), "Q.", "anton", 38, (10, 14, 30), anchor="m")
        card.alpha_composite(lab, (50, 28))
        y = 112 + max(0, (ch - 150 - len(lines) * size * 1.32) / 2)
        for ln in lines:
            T.draw(d, (66, y), ln, "bold", size, WHITE)
            y += size * 1.32
        self.card, _ = shadowed(card, 16, (0, 10), 150)

        # options
        self.opt = []
        ow, oh = 960, 140
        for i, text in enumerate(s["options"]):
            states = {}
            for st in ("normal", "active", "correct", "dim", "wrong"):
                fill = {"normal": (14, 20, 48, 225), "active": (30, 40, 90, 245), "correct": (22, 120, 60, 245),
                        "dim": (14, 20, 48, 110), "wrong": (14, 20, 48, 110)}[st]
                outl = {"normal": (120, 130, 170, 255), "active": acc + (255,), "correct": (110, 255, 160, 255),
                        "dim": (80, 90, 120, 120), "wrong": (80, 90, 120, 120)}[st]
                im = rrect((ow, oh), 34, fill, outl, 5 if st in ("active", "correct") else 3)
                d = ImageDraw.Draw(im)
                circ = {"correct": (255, 255, 255), "active": acc}.get(st, (60, 70, 120))
                d.ellipse([22, 22, 22 + 96, 22 + 96], fill=circ + (255 if st not in ("dim", "wrong") else 120,))
                tc = (10, 14, 30) if st in ("correct", "active") else WHITE
                T.draw(d, (70, 36), "ABCD"[i], "anton", 54, tc, anchor="m")
                size, lines = T.fit(text, "bold", ow - 260, oh - 24, 44, 24, 1.15, max_lines=2)
                tot = len(lines) * size * 1.15
                y = (oh - tot) / 2 - 2
                col = WHITE if st not in ("dim", "wrong") else (170, 175, 195)
                for ln in lines:
                    T.draw(d, (148, y), ln, "bold", size, col)
                    y += size * 1.15
                if st == "correct":
                    im.alpha_composite(self.check.resize((80, 80), Image.LANCZOS), (ow - 110, 30))
                states[st] = im
            self.opt.append(states)
        # explanation card
        ew, eh = 700, 310
        ex = rrect((ew, eh), 36, (8, 12, 30, 225), (250, 204, 21, 255), 4)
        d = ImageDraw.Draw(ex)
        ex.alpha_composite(self.bulb.resize((64, 64), Image.LANCZOS), (24, 18))
        T.draw(d, (102, 24), "CONCEPT", "anton", 40, (250, 204, 21))
        size, lines = T.fit(s["expl"], "med", ew - 60, eh - 110, 36, 22, 1.28, max_lines=7)
        y = 92
        for ln in lines:
            T.draw(d, (30, y), ln, "med", size, (240, 244, 255))
            y += size * 1.28
        self.ex, _ = shadowed(ex, 12, (0, 8), 140)

    def _big_text(self, text, size, maxw, color_main=WHITE, color_acc=None, key=None):
        """Anton text with *accent* words; returns centered RGBA with thick stroke."""
        color_acc = color_acc or self.th["accent2"]
        key = key or (text, size, maxw)
        if key in self._cache:
            return self._cache[key]
        words = []
        for i, part in enumerate(text.split("*")):
            for w in part.split():
                words.append((w, i % 2 == 1))
        # greedy wrap with font-size shrink
        for sz in range(size, 40, -4):
            lines, cur, curw = [], [], 0
            for w, a in words:
                ww = T.width(w + " ", "anton", sz)
                if curw + ww > maxw and cur:
                    lines.append(cur); cur, curw = [], 0
                cur.append((w, a)); curw += ww
            if cur: lines.append(cur)
            if len(lines) <= 4 and len(lines) * sz * 1.12 < 760:
                break
        lh = int(sz * 1.12)
        im = Image.new("RGBA", (maxw + 80, lh * len(lines) + 80), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for li, ln in enumerate(lines):
            tw = sum(T.width(w + " ", "anton", sz) for w, _ in ln) - T.width(" ", "anton", sz)
            x = (im.width - tw) / 2
            for w, a in ln:
                T.draw(d, (x, 40 + li * lh + 8), w, "anton", sz, color_acc if a else color_main, stroke=max(6, sz // 14), stroke_fill=(10, 12, 30))
                x += T.width(w + " ", "anton", sz)
        out, _ = shadowed(im, 14, (0, 10), 190)
        self._cache[key] = out
        return out

    # ---------------------------------------------------------------- mascot
    def mascot(self, canvas, t, cx, cy, scale, mood="open", wing="down"):
        loud = self.env(t)
        beak = "open" if loud > .45 else "half" if loud > .12 else "closed"
        blink = (t % 3.3) < 0.13
        eyes = "blink" if (blink and mood == "open") else mood
        bob = math.sin(t * 5.0) * 7
        stack = Image.new("RGBA", self.m["body"].size, (0, 0, 0, 0))
        for p in (f"wing_{wing}", "body", f"eyes_{eyes}", f"beak_{beak}"):
            stack.alpha_composite(self.m[p])
        paste_center(canvas, stack, cx, cy + bob, scale, angle=math.sin(t * 2.2) * 2.2)

    # ---------------------------------------------------------------- confetti
    def confetti_layer(self, canvas, t, ox, oy):
        if t < 0 or t > 2.2:
            return
        d = ImageDraw.Draw(canvas)
        for vx, vy, ph, col, sz in self.confetti:
            x = ox + vx * 520 * t
            y = oy - vy * 700 * t + 900 * t * t
            a = clamp01(1 - t / 2.2)
            r = sz * (0.6 + 0.4 * math.sin(ph + t * 12))
            d.rectangle([x - r, y - r / 2, x + r, y + r / 2], fill=col + (int(255 * a),))

    # ---------------------------------------------------------------- frame
    def frame(self, t):
        tl, s, acc = self.tl, self.s, self.th["accent"]
        # background with slow zoom + drift
        z = t / self.total
        bw, bh = self.bg.size
        ox, oy = int((bw - W) * (0.5 + 0.3 * math.sin(t * .4))), int((bh - H) * (0.5 + 0.25 * math.cos(t * .33)))
        canvas = self.bg.crop((ox, oy, ox + W, oy + H)).convert("RGBA")

        # progress bar
        pb = Image.new("RGBA", (W, 12), (255, 255, 255, 40))
        canvas.alpha_composite(pb, (0, 0))
        ImageDraw.Draw(canvas).rectangle([0, 0, int(W * z), 12], fill=acc + (255,))

        hook_end = tl["hook"][1]
        if t < hook_end:
            self._draw_hook(canvas, t)
        elif t < tl["cta"][0] + .5:
            self._draw_main(canvas, t)
        if t >= tl["cta"][0]:
            self._draw_cta(canvas, t)
        # fade in/out
        if t < .18:
            canvas = Image.blend(Image.new("RGBA", canvas.size, (0, 0, 0, 255)), canvas, t / .18)
        if t > self.total - .25:
            canvas = Image.blend(canvas, Image.new("RGBA", canvas.size, (0, 0, 0, 255)), (t - (self.total - .25)) / .25)
        return canvas.convert("RGB")

    # ---- hook
    def _draw_hook(self, canvas, t):
        tl = self.tl
        k = t - tl["hook"][0]
        flash = clamp01(1 - k / .25)
        if flash > 0:
            canvas.alpha_composite(Image.new("RGBA", canvas.size, (255, 255, 255, int(150 * flash))))
        # rotating rays
        rays = Image.new("RGBA", (W, W), (0, 0, 0, 0))
        dr = ImageDraw.Draw(rays)
        for i in range(14):
            a0 = i * 360 / 14 + t * 22
            dr.pieslice([-300, -300, W + 300, W + 300], a0, a0 + 12, fill=self.th["accent"] + (40,))
        canvas.alpha_composite(rays, (0, 360))
        # subject icon pulsing
        pulse = 1 + .07 * math.sin(t * 8)
        paste_center(canvas, self.icon.resize((260, 260), Image.LANCZOS), W / 2, 420, ease_out_back(k / .5) * pulse)
        # tag
        tag = rrect((520, 70), 35, self.th["accent"] + (255,))
        T.draw(ImageDraw.Draw(tag), (260, 12), f"NEET {self.s['label']} QUESTION", "anton", 36, (10, 14, 30), anchor="m")
        paste_center(canvas, tag, W / 2, 640, ease_out_back((k - .1) / .4))
        # headline with pop + tiny shake
        big = self._big_text(self.s["hook"][0], 150, 900, key=("hook", self.s["hook"][0]))
        sc = ease_out_back((k - .05) / .5, 2.4) * (1 + .018 * math.sin(t * 14))
        shake = math.sin(t * 40) * (3 if k < 1.2 else 0)
        paste_center(canvas, big, W / 2 + shake, 1010, max(sc, .01))
        # mascot
        self.mascot(canvas, t, 250, 1600, .62, mood="wow", wing="up")
        d = ImageDraw.Draw(canvas)
        T.draw(d, (W / 2 + 130, 1560), "SWIPE ROKO!", "anton", 64, (250, 204, 21), anchor="m", stroke=6, stroke_fill=(10, 12, 30))

    # ---- question / options / think / reveal
    def _draw_main(self, canvas, t):
        tl, s = self.tl, self.s
        # header chip
        paste_center(canvas, self.chip, W / 2, 190, ease_out_back((t - tl["q"][0] + .2) / .5))
        # question card
        q0 = tl["q"][0]
        p = ease_out_back((t - q0) / .55)
        card_cy = 320 + self.card_h / 2 + 10
        paste_center(canvas, self.card, W / 2, card_cy, max(p, .01), alpha=clamp01((t - q0) / .25))
        opt_y0 = 320 + self.card_h + 130
        # options
        rev0 = tl["reveal"][0]
        ci = s["correct"]
        for i in range(4):
            o0, o1 = tl["opt"][i]
            p = clamp01((t - o0 + .35) / .45)
            if p <= 0:
                continue
            if t >= rev0:
                st = "correct" if i == ci else "dim"
            elif o0 <= t <= o1:
                st = "active"
            else:
                st = "normal"
            im = self.opt[i][st]
            x = W / 2 + (1 - ease_out(p)) * 700
            sc = 1.0
            if st == "correct":
                sc = 1 + .05 * abs(math.sin((t - rev0) * 5)) * clamp01(1 - (t - rev0) / 2)
            if st == "active":
                sc = 1.02
            y = opt_y0 + i * 156
            paste_center(canvas, im, x, y, sc, alpha=p)
        if t >= rev0:
            self.confetti_layer(canvas, t - rev0, 540, opt_y0 + ci * 156)

        # bottom zone: mascot + timer / explanation
        th0, th1 = tl["think"]
        mood, wing = "open", "down"
        if th0 <= t < rev0:
            mood = "think"
        elif t >= rev0:
            mood, wing = "happy", "up"
        self.mascot(canvas, t, 190, 1630, .58, mood=mood, wing=wing)
        if th0 <= t < rev0:
            self._draw_timer(canvas, t, th0, tl["think_count_start"], rev0)
        if t >= tl["expl"][0] - .2:
            p = ease_out_back((t - tl["expl"][0] + .2) / .5)
            paste_center(canvas, self.ex, 715, 1625, max(p, .01), alpha=clamp01(p))

    def _draw_timer(self, canvas, t, t0, count0, t1):
        # think-line banner (first part) then big countdown ring
        d = ImageDraw.Draw(canvas)
        if t < count0:
            big = self._big_text(self.s["think"][0], 76, 560, key=("think", self.s["think"][0]))
            paste_center(canvas, big, 690, 1630, ease_out_back((t - t0) / .4))
            return
        left = max(0.0, t1 - t)
        n = max(1, math.ceil(left))
        frac = left / max(.1, t1 - count0)
        cx, cy, r = 720, 1630, 125
        ring = Image.new("RGBA", (r * 2 + 60, r * 2 + 60), (0, 0, 0, 0))
        dr = ImageDraw.Draw(ring)
        c = r + 30
        dr.ellipse([c - r, c - r, c + r, c + r], fill=(8, 12, 30, 215), outline=(255, 255, 255, 60), width=14)
        col = self.th["accent"] if frac > .4 else (250, 204, 21) if frac > .2 else RED
        dr.arc([c - r, c - r, c + r, c + r], -90, -90 + 360 * frac, fill=col + (255,), width=16)
        pop = 1 + .15 * clamp01(1 - (left % 1) * 4)
        T.draw(dr, (c, c - 62), str(n), "anton", 130, WHITE, anchor="m")
        paste_center(canvas, ring, cx, cy, pop)

    # ---- CTA
    def _draw_cta(self, canvas, t):
        tl = self.tl
        k = t - tl["cta"][0]
        p = clamp01(k / .4)
        dim = Image.new("RGBA", canvas.size, (4, 6, 18, int(255 * ease_out(p))))
        canvas.alpha_composite(dim)
        d = ImageDraw.Draw(canvas)
        # badge
        badge = rrect((860, 120), 60, (250, 204, 21, 255))
        T.draw(ImageDraw.Draw(badge), (430, 14), "100% NCERT BASED", "anton", 78, (20, 20, 40), anchor="m")
        bs, _ = shadowed(badge, 12, (0, 8), 150)
        paste_center(canvas, bs, W / 2, 470, ease_out_back((k - .1) / .5) * (1 + .02 * math.sin(t * 6)))
        # phone / screenshot
        shots = sorted((A / "app").glob("*.png")) + sorted((A / "app").glob("*.jpg"))
        phone_w, phone_h = 420, 760
        phone = rrect((phone_w, phone_h), 56, (12, 14, 28, 255), (255, 255, 255, 255), 6)
        if shots:
            sh = Image.open(shots[int(k * .8) % len(shots)]).convert("RGBA")
            sh = sh.resize((phone_w - 36, int(sh.height * (phone_w - 36) / sh.width)), Image.LANCZOS).crop((0, 0, phone_w - 36, phone_h - 36))
            mask = Image.new("L", sh.size, 0); ImageDraw.Draw(mask).rounded_rectangle([0, 0, sh.width - 1, sh.height - 1], 40, fill=255)
            phone.paste(sh, (18, 18), mask)
        else:
            inner = rrect((phone_w - 36, phone_h - 36), 40, (22, 28, 60, 255))
            di = ImageDraw.Draw(inner)
            iw = inner.width
            di.rounded_rectangle([iw / 2 - 90, 120, iw / 2 + 90, 300], 44, fill=self.th["accent"] + (255,))
            inner.alpha_composite(self.icon.resize((130, 130), Image.LANCZOS), (int(iw / 2 - 65), 145))
            T.draw(di, (iw / 2, 340), self.s["app_name"][:18], "bold", 44, WHITE, anchor="m")
            T.draw(di, (iw / 2, 400), "NCERT Based Practice", "med", 28, (180, 190, 230), anchor="m")
            for j in range(4):
                di.rounded_rectangle([40, 470 + j * 56, iw - 40, 470 + j * 56 + 40], 14, fill=(34, 42, 86, 255))
                di.ellipse([52, 478 + j * 56, 76, 502 + j * 56], fill=self.th["accent"] + (255,))
            phone.alpha_composite(inner, (18, 18))
        ps, _ = shadowed(phone, 20, (0, 16), 190)
        paste_center(canvas, ps, W / 2, 1010, ease_out_back((k - .2) / .6), angle=math.sin(t * 2) * 1.2)
        # app name + button
        nm = self._big_text(self.s["app_name"].upper(), 92, 940, key=("app", self.s["app_name"]))
        paste_center(canvas, nm, W / 2, 1480, ease_out_back((k - .4) / .5))
        btn = rrect((700, 130), 65, (34, 197, 94, 255))
        db = ImageDraw.Draw(btn)
        btn.alpha_composite(Image.open(A / "icons" / "play.png").resize((64, 64), Image.LANCZOS), (70, 33))
        T.draw(db, (410, 22), "DOWNLOAD NOW", "anton", 70, WHITE, anchor="m")
        bsh, _ = shadowed(btn, 12, (0, 8), 160)
        paste_center(canvas, bsh, W / 2, 1660, ease_out_back((k - .6) / .5) * (1 + .045 * math.sin(t * 7)))
        self.mascot(canvas, t, 135, 1130, .5, mood="happy", wing="up")
