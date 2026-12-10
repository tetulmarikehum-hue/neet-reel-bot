"""Text helpers: font fallback (Poppins -> DejaVu for sub/superscripts, Greek, arrows), wrapping, TTS-safe text."""
import re
from functools import lru_cache
from pathlib import Path
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

FONTS = Path(__file__).parent / "assets" / "fonts"
F = {
    "anton": FONTS / "Anton-Regular.ttf",
    "bold": FONTS / "Poppins-Bold.ttf",
    "med": FONTS / "Poppins-Medium.ttf",
    "reg": FONTS / "Poppins-Regular.ttf",
    "fallback": FONTS / "DejaVuSans-Bold.ttf",
    "deva": FONTS / "NotoSansDevanagari.ttf",
}


@lru_cache(maxsize=None)
def font(kind: str, size: int):
    f = ImageFont.truetype(str(F[kind]), size)
    if kind == "deva":
        try:
            f.set_variation_by_axes([100, 800])  # wdth, wght
        except Exception:
            pass
    return f


@lru_cache(maxsize=None)
def _cmap(kind: str):
    return set(TTFont(str(F[kind])).getBestCmap())


def runs(text: str, kind: str):
    """Split text into (substring, font_kind) runs, using the fallback font for glyphs the primary lacks."""
    cm, out = _cmap(kind), []
    for ch in text:
        k = kind if (ord(ch) in cm or ch.isspace()) else "fallback"
        if out and out[-1][1] == k:
            out[-1][0] += ch
        else:
            out.append([ch, k])
    return [(a, b) for a, b in out]


def width(text: str, kind: str, size: int) -> float:
    return sum(font(k, size).getlength(t) for t, k in runs(text, kind))


def draw(d: ImageDraw.ImageDraw, xy, text, kind, size, fill, anchor="l", stroke=0, stroke_fill=None):
    """Draw text with fallback runs. anchor: l / m / r horizontally; xy[1] is the baseline-ish top (ascender anchor)."""
    x, y = xy
    w = width(text, kind, size)
    if anchor == "m":
        x -= w / 2
    elif anchor == "r":
        x -= w
    for t, k in runs(text, kind):
        f = font(k, size)
        d.text((x, y), t, font=f, fill=fill, anchor="ls" if False else "la", stroke_width=stroke, stroke_fill=stroke_fill)
        x += f.getlength(t)
    return w


def wrap(text: str, kind: str, size: int, max_w: int):
    words, lines, cur = text.split(" "), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if width(t, kind, size) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit(text: str, kind: str, max_w: int, max_h: int, start: int, minimum: int = 30, line_gap: float = 1.28, max_lines=99):
    """Largest font size where wrapped text fits the box. Returns (size, lines)."""
    for size in range(start, minimum - 1, -2):
        lines = wrap(text, kind, size, max_w)
        if len(lines) <= max_lines and len(lines) * size * line_gap <= max_h:
            return size, lines
    return minimum, wrap(text, kind, minimum, max_w)


# --------------------------------------------------------------------------- TTS-safe text
_SUB = {c: str(i) for i, c in enumerate("₀₁₂₃₄₅₆₇₈₉")}
_SUP = {c: str(i) for i, c in enumerate("⁰¹²³⁴⁵⁶⁷⁸⁹")}
_GREEK = {"α": "alpha", "β": "beta", "γ": "gamma", "δ": "delta", "Δ": "delta", "ε": "epsilon", "θ": "theta",
          "λ": "lambda", "Λ": "lambda", "μ": "mu", "ν": "nu", "π": "pi", "ρ": "rho", "σ": "sigma", "τ": "tau",
          "φ": "phi", "ω": "omega", "Ω": "ohm", "η": "eta", "ψ": "psi", "Σ": "sigma", "Φ": "phi"}


def speakable(text: str) -> str:
    t = text
    t = re.sub(r"([A-Za-z\)\]])([₀₁₂₃₄₅₆₇₈₉]+)", lambda m: m.group(1) + " " + "".join(_SUB[c] for c in m.group(2)) + " ", t)
    # ion charges first: Fe³⁺, Cl⁻, SO₄²⁻   (sign NOT followed by a superscript digit)
    t = re.sub(r"([⁰¹²³⁴⁵⁶⁷⁸⁹]*)([⁺⁻])(?![⁰¹²³⁴⁵⁶⁷⁸⁹])",
               lambda m: " " + "".join(_SUP[c] for c in m.group(1)) + (" plus " if m.group(2) == "⁺" else " minus "), t)
    # exponents: 10⁻³, s⁻¹, m², m³
    t = re.sub(r"(⁻)([⁰¹²³⁴⁵⁶⁷⁸⁹]+)", lambda m: " to the power minus " + "".join(_SUP[c] for c in m.group(2)) + " ", t)
    t = t.replace("²", " squared ").replace("³", " cubed ")
    t = re.sub(r"[⁰¹⁴⁵⁶⁷⁸⁹]+", lambda m: " to the power " + "".join(_SUP[c] for c in m.group(0)) + " ", t)
    for k, v in _GREEK.items():
        t = t.replace(k, f" {v} ")
    rep = {"→": " gives ", "⇌": " is in equilibrium with ", "×": " times ", "÷": " divided by ", "°C": " degree Celsius",
           "°": " degree ", "≈": " approximately ", "≥": " greater than or equal to ", "≤": " less than or equal to ",
           "∝": " is proportional to ", "≡": " identical to ", "′": " prime", "Å": " angstrom", "−": " minus ",
           "–": " to ", "—": ", ", "/": " per ", "=": " equals ", "+": " plus ", "ĵ": " j hat", "î": " i hat", "k̂": " k hat"}
    for k, v in rep.items():
        t = t.replace(k, v)
    t = re.sub(r"\bNCERT\b", "N C E R T", t)
    t = re.sub(r"\bDNA\b", "D N A", t)
    t = re.sub(r"\bRNA\b", "R N A", t)
    t = re.sub(r"\bATP\b", "A T P", t)
    return re.sub(r"\s+", " ", t).strip()
