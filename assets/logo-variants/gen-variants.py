#!/usr/bin/env python3
"""Generate the three Probols logo variants (Lantern / Eye / Shield Check).
No flame, no ember shape, no dog. One fixed state each.
Writes SVG + favicon SVG/PNG/ICO under assets/logo-variants/<name>/.
"""
from pathlib import Path

BASE = Path.home() / "workspace" / "hackathons" / "long-tail-token-watchdog" / "assets" / "logo-variants"

EMBER = ("#FF6B1A", "#FF8A3D", "#FFB067")   # gradient stops (deep -> light)
EMBER_DEEP = ("#E85A00", "#FF7A1A", "#FF9A3D")  # deeper, for on-light variants
LIME = "#A3E635"
DARK = "#17100b"
TILE = "#17100b"
CAP = "#3A241A"


def grad(gid, stops, x1="50%", y1="100%", x2="50%", y2="0%"):
    inner = "".join(
        f'<stop offset="{o}%" stop-color="{c}"/>' for o, c in zip([0, 55, 100], stops))
    return (f'<linearGradient id="{gid}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">'
            f"{inner}</linearGradient>")


# ---------------- Lantern ----------------
def lantern_mark(stops, beam=True, handle=True, glass=True):
    g = grad("lanGrad", stops)
    parts = [g]
    if handle:
        parts.append('<path d="M36,26 Q50,8 64,26" stroke="#FF8A3D" stroke-width="4.5" '
                     'fill="none" stroke-linecap="round"/>')
    parts.append('<rect x="38" y="24" width="24" height="9" rx="3" fill="#3A241A"/>')
    parts.append('<rect x="30" y="33" width="40" height="49" rx="9" fill="url(#lanGrad)"/>')
    if glass:
        parts.append('<rect x="36" y="39" width="28" height="37" rx="6" fill="#2A1608"/>')
        parts.append('<circle cx="50" cy="57" r="15" fill="#A3E635" opacity="0.28"/>')
        parts.append('<circle cx="50" cy="57" r="9.5" fill="#A3E635"/>')
    else:
        parts.append('<circle cx="50" cy="57" r="11" fill="#A3E635"/>')
    parts.append('<rect x="34" y="82" width="32" height="7" rx="3" fill="#3A241A"/>')
    if beam:
        parts.append('<polygon points="70,44 94,32 94,64" fill="#A3E635" opacity="0.30"/>')
    return "".join(parts)


def lantern_mark_16():
    # Simplified for 16px: no handle, no beam, no glass inset.
    g = grad("lanGrad", EMBER)
    return (g + '<rect x="38" y="22" width="24" height="10" rx="3" fill="#3A241A"/>'
            '<rect x="28" y="32" width="44" height="52" rx="10" fill="url(#lanGrad)"/>'
            '<circle cx="50" cy="58" r="12" fill="#A3E635"/>'
            '<rect x="33" y="84" width="34" height="8" rx="3" fill="#3A241A"/>')


# ---------------- Eye ----------------
def eye_mark(stroke):
    # One gradient def only; stroke is either the gradient or a solid color.
    g = grad("eyeGrad", EMBER) if stroke == "grad" else ""
    stroke_attr = 'url(#eyeGrad)' if stroke == "grad" else stroke
    return (g +
            '<path d="M10,50 Q50,12 90,50 Q50,88 10,50 Z" fill="none" '
            f'stroke="{stroke_attr}" stroke-width="7" stroke-linejoin="round"/>'
            '<circle cx="50" cy="50" r="16" fill="#A3E635"/>'
            '<circle cx="50" cy="50" r="7.5" fill="#17100b"/>')


def eye_mark_16():
    # 16px: almond + iris only, pupil dropped.
    g = grad("eyeGrad", EMBER)
    return (g +
            '<path d="M10,50 Q50,12 90,50 Q50,88 10,50 Z" fill="none" '
            'stroke="url(#eyeGrad)" stroke-width="8" stroke-linejoin="round"/>'
            '<circle cx="50" cy="50" r="15" fill="#A3E635"/>')


# ---------------- Shield Check ----------------
def shield_mark(stops, check_w=9):
    g = grad("shGrad", stops)
    return (g +
            '<path d="M50,4 L86,16 V50 C86,72 70,88 50,96 C30,88 14,72 14,50 V16 Z" '
            'fill="url(#shGrad)"/>'
            f'<path d="M33,51 L45,64 L69,35" fill="none" stroke="#A3E635" '
            f'stroke-width="{check_w}" stroke-linecap="round" stroke-linejoin="round"/>')


def shield_mark_16():
    return shield_mark(EMBER, check_w=10)


def make_svg(inner):
    # inner already contains its <linearGradient> defs; wrap properly.
    if "<linearGradient" in inner:
        head, rest = inner.split("</linearGradient>", 1)
        defs = head + "</linearGradient>"
        body = rest
    else:
        defs, body = "", inner
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
            f"<defs>{defs}</defs>{body}</svg>")


def favicon_svg(mark_inner):
    # Dark squircle tile + mark scaled to 68x68, centered.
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


VARIANTS = {
    "lantern": {
        "main": lambda: lantern_mark(EMBER),
        "light": lambda: lantern_mark(EMBER_DEEP),
        "mark16": lantern_mark_16,
    },
    "eye": {
        "main": lambda: eye_mark("grad"),
        "light": lambda: eye_mark("#C24900"),
        "mark16": eye_mark_16,
    },
    "shield": {
        "main": lambda: shield_mark(EMBER),
        "light": lambda: shield_mark(EMBER_DEEP),
        "mark16": shield_mark_16,
    },
}

for name, v in VARIANTS.items():
    d = BASE / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "mark.svg").write_text(make_svg(v["main"]()))
    (d / "mark-light.svg").write_text(make_svg(v["light"]()))
    (d / "favicon.svg").write_text(favicon_svg(v["main"]()))
    (d / "favicon-16.svg").write_text(favicon_svg(v["mark16"]()))
    print("wrote", name)

print("done:", BASE)
