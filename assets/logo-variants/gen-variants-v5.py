#!/usr/bin/env python3
"""Generate FIVE new Probols logo variants (Hexa / Interlock / Molecule /
Pixel Frame / Pulse), round 5.

Direction from the user (5 Dec ~11:34 WIB): "jangan P" — the letter-P
direction is REJECTED entirely. He wants abstract logo designs like his
reference screenshots (app-icon grid: marks centered in dark
rounded-square tiles), with NO letters or letterforms of any kind.

Rules (same as before): no flame, no ember shape, no dog, one fixed
state each, name-free as a mark, legible at 16px (fine detail dropped,
dark squircle tile behind favicons, on-light variants where needed).
Theme: ember #FF6B1A/#FFB067 + lime #A3E635. Writes SVG + favicon SVG
under assets/logo-variants/<name>/; rasterize with rasterize-variants.py.
"""
from pathlib import Path

BASE = Path.home() / "workspace" / "hackathons" / "long-tail-token-watchdog" / "assets" / "logo-variants"

EMBER = ("#FF6B1A", "#FF8A3D", "#FFB067")   # gradient stops (deep -> light)
EMBER_DEEP = ("#E85A00", "#FF7A1A", "#FF9A3D")  # deeper, for on-light variants
LIME = "#A3E635"
DARK = "#17100b"
TILE = "#17100b"


def lerp(c1, c2, t):
    a = tuple(int(c1[i:i + 2], 16) for i in (1, 3, 5))
    b = tuple(int(c2[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def grad(gid, stops, x1="50%", y1="100%", x2="50%", y2="0%"):
    inner = "".join(
        f'<stop offset="{o}%" stop-color="{c}"/>' for o, c in zip([0, 55, 100], stops))
    return (f'<linearGradient id="{gid}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">'
            f"{inner}</linearGradient>")


# ---------------- 1. Hexa ----------------
HEXA_POINTS = "50,12 82.9,31 82.9,69 50,88 17.1,69 17.1,31"


def hexa_mark(stops, stroke=10, core=11):
    g = grad("hexaGrad", stops, x1="0%", y1="100%", x2="100%", y2="0%")
    return (g + f'<polygon points="{HEXA_POINTS}" fill="none" '
            f'stroke="url(#hexaGrad)" stroke-width="{stroke}" '
            f'stroke-linejoin="round"/>'
            f'<circle cx="50" cy="50" r="{core}" fill="{LIME}"/>')


def hexa_mark_16():
    return hexa_mark(EMBER, stroke=13, core=13)


# ---------------- 2. Interlock ----------------
def ring(cx, cy, r, stroke, fill):
    return (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" '
            f'stroke="{fill}" stroke-width="{stroke}"/>')


def interlock_mark(stroke=8):
    # Three overlapping circle outlines (nlnnet-style): ember deep,
    # ember light, lime — later rings paint over earlier ones at crossings.
    return (ring(50, 32, 22, stroke, "#FF6B1A")
            + ring(31, 64, 22, stroke, "#FFB067")
            + ring(69, 64, 22, stroke, LIME))


def interlock_mark_16():
    return interlock_mark(stroke=10)


def interlock_mark_light():
    return (ring(50, 32, 22, 8, "#E85A00")
            + ring(31, 64, 22, 8, "#FF9A3D")
            + ring(69, 64, 22, 8, "#7CB518"))


# ---------------- 3. Molecule ----------------
SATELLITES = [(80, 50), (65, 76), (35, 76), (20, 50), (35, 24), (65, 24)]


def molecule_mark(sat_r=7, core_r=10, line_w=4.5, sat_fill="#FF7A1A"):
    lines = "".join(
        f'<line x1="50" y1="50" x2="{x}" y2="{y}" stroke="#FF8A3D" '
        f'stroke-width="{line_w}" stroke-linecap="round"/>'
        for (x, y) in SATELLITES)
    dots = "".join(
        f'<circle cx="{x}" cy="{y}" r="{sat_r}" fill="{sat_fill}"/>'
        for (x, y) in SATELLITES)
    return (lines + dots
            + f'<circle cx="50" cy="50" r="{core_r}" fill="{LIME}"/>')


def molecule_mark_16():
    return molecule_mark(sat_r=8, core_r=11, line_w=5.5)


def molecule_mark_light():
    return molecule_mark(sat_fill="#E85A00")


# ---------------- 4. Pixel Frame ----------------
def pixel_frame_mark(size=10, lime_corner=True):
    # Four corner brackets of 3 pixels each (like the blue pixel-C in the
    # reference); bottom-right corner lime, the rest ember by position.
    off = size + 2
    corners = {
        "tl": [(14, 14), (14, 14 + off), (14 + off, 14)],
        "tr": [(76, 14), (76, 14 + off), (76 - off, 14)],
        "bl": [(14, 76), (14, 76 - off), (14 + off, 76)],
        "br": [(76, 76), (76, 76 - off), (76 - off, 76)],
    }
    parts = []
    for name, cells in corners.items():
        for (x, y) in cells:
            if name == "br" and lime_corner:
                fill = LIME
            else:
                t = ((x - 14) / 62 + (76 - y) / 62) / 2
                fill = lerp("#FF6B1A", "#FFB067", t)
            parts.append(f'<rect x="{x}" y="{y}" width="{size}" '
                         f'height="{size}" rx="2" fill="{fill}"/>')
    return "".join(parts)


def pixel_frame_mark_16():
    return pixel_frame_mark(size=12)


# ---------------- 5. Pulse ----------------
PULSE_PATH = "M10,52 L32,52 L41,28 L55,74 L64,52 L90,52"


def pulse_mark(stops, glow_w=15, line_w=7.5):
    g = grad("pulseGrad", stops, x1="0%", y1="0%", x2="100%", y2="0%")
    return (g + f'<path d="{PULSE_PATH}" fill="none" '
            f'stroke="url(#pulseGrad)" stroke-width="{glow_w}" '
            f'stroke-linecap="round" stroke-linejoin="round" opacity="0.45"/>'
            f'<path d="{PULSE_PATH}" fill="none" stroke="{LIME}" '
            f'stroke-width="{line_w}" stroke-linecap="round" '
            f'stroke-linejoin="round"/>')


def pulse_mark_16():
    return pulse_mark(EMBER, glow_w=17, line_w=9)


def pulse_mark_light():
    # On light: deeper glow + darker lime line for contrast.
    g = grad("pulseGrad", EMBER_DEEP, x1="0%", y1="0%", x2="100%", y2="0%")
    return (g + f'<path d="{PULSE_PATH}" fill="none" '
            f'stroke="url(#pulseGrad)" stroke-width="15" '
            f'stroke-linecap="round" stroke-linejoin="round" opacity="0.45"/>'
            f'<path d="{PULSE_PATH}" fill="none" stroke="#7CB518" '
            f'stroke-width="7.5" stroke-linecap="round" '
            f'stroke-linejoin="round"/>')


# ---------------- shared writers (same as round 4) ----------------
def make_svg(inner):
    if "<linearGradient" in inner:
        head, rest = inner.split("</linearGradient>", 1)
        defs = head + "</linearGradient>"
        body = rest
    else:
        defs, body = "", inner
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
            f"<defs>{defs}</defs>{body}</svg>")


def favicon_svg(mark_inner):
    if "<linearGradient" in mark_inner:
        head, rest = mark_inner.split("</linearGradient>", 1)
        defs = head + "</linearGradient>"
        body = rest
    else:
        defs, body = "", mark_inner
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
            f"<defs>{defs}</defs>"
            f'<rect x="2" y="2" width="96" height="96" rx="22" fill="{TILE}"/>'
            f'<g transform="translate(16,16) scale(0.68)">{body}</g></svg>')


def write(name, main, light, mark16, favicon_inner=None):
    d = BASE / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "mark.svg").write_text(make_svg(main))
    (d / "mark-light.svg").write_text(make_svg(light))
    fav = favicon_inner if favicon_inner is not None else main
    (d / "favicon.svg").write_text(favicon_svg(fav))
    (d / "favicon-16.svg").write_text(favicon_svg(mark16))
    print("wrote", name)


# Hexa
write("hexa", hexa_mark(EMBER), hexa_mark(EMBER_DEEP), hexa_mark_16())
# Interlock
write("interlock", interlock_mark(), interlock_mark_light(),
      interlock_mark_16())
# Molecule
write("molecule", molecule_mark(), molecule_mark_light(),
      molecule_mark_16())
# Pixel Frame
write("pixel-frame", pixel_frame_mark(), pixel_frame_mark(),
      pixel_frame_mark_16())
# Pulse
write("pulse", pulse_mark(EMBER), pulse_mark_light(), pulse_mark_16())

print("done:", BASE)
