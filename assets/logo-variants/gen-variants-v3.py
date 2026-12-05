#!/usr/bin/env python3
"""Generate FIVE new Probols logo variants (Prism / Owl / Fox / Bolt / Cat).

Abstract + mascot directions. The user rejected all six earlier variants
(Lantern / Eye / Shield Check / Lens / Radar / Monogram P) — the letter-P
and radar styles were called ugly and monotonous — so these five are
visually distinct from each other AND from the old ones: different
geometry, different color emphasis, no P-letterform, no rings.

Rules (same as before): no flame, no ember shape, no dog, one fixed
state each, name-free, legible at 16px (fine detail dropped, dark
squircle tile behind favicons, on-light variants where needed).
Writes SVG + favicon SVG under assets/logo-variants/<name>/;
rasterize with rasterize-variants.py.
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


# ---------------- Prism (ABSTRACT) ----------------
def prism_mark(stops, beam=True, rays=True):
    # Faceted triangle splitting one lime beam into lime + ember rays.
    g = grad("priGrad", stops)
    parts = [g]
    if beam:
        parts.append('<line x1="2" y1="50" x2="26" y2="50" stroke="#A3E635" '
                     'stroke-width="5" stroke-linecap="round"/>')
    parts.append('<path d="M50,10 L84,84 L16,84 Z" fill="url(#priGrad)"/>')
    # Facet lines from the apex.
    parts.append('<line x1="50" y1="10" x2="50" y2="84" stroke="#17100b" '
                 'stroke-width="2.5" opacity="0.45"/>')
    parts.append('<line x1="50" y1="10" x2="67" y2="84" stroke="#17100b" '
                 'stroke-width="2.5" opacity="0.45"/>')
    if rays:
        parts.append('<line x1="72" y1="52" x2="97" y2="38" stroke="#A3E635" '
                     'stroke-width="5" stroke-linecap="round"/>')
        parts.append('<line x1="72" y1="64" x2="97" y2="78" stroke="#FFB067" '
                     'stroke-width="5" stroke-linecap="round"/>')
    return "".join(parts)


def prism_mark_16():
    # 16px: triangle + one facet line only, beam and rays dropped.
    g = grad("priGrad", EMBER)
    return (g + '<path d="M50,10 L84,84 L16,84 Z" fill="url(#priGrad)"/>'
            '<line x1="50" y1="10" x2="50" y2="84" stroke="#17100b" '
            'stroke-width="3" opacity="0.45"/>')


# ---------------- Owl (MASCOT) ----------------
def owl_mark(stops, beak=True):
    # Geometric owl face: ear tufts, big lime eyes, small dark beak.
    g = grad("owlGrad", stops)
    parts = [g]
    parts.append('<path d="M28,8 L44,22 L56,22 L72,8 L78,30 Q86,52 80,72 '
                 'Q72,92 50,92 Q28,92 20,72 Q14,52 22,30 Z" fill="url(#owlGrad)"/>')
    parts.append('<circle cx="36" cy="52" r="12" fill="#A3E635"/>')
    parts.append('<circle cx="64" cy="52" r="12" fill="#A3E635"/>')
    parts.append('<circle cx="36" cy="52" r="5.5" fill="#17100b"/>')
    parts.append('<circle cx="64" cy="52" r="5.5" fill="#17100b"/>')
    if beak:
        parts.append('<path d="M50,62 L44,73 L56,73 Z" fill="#17100b"/>')
    return "".join(parts)


def owl_mark_16():
    # 16px: same face, beak kept (it is one small triangle).
    return owl_mark(EMBER)


# ---------------- Fox (MASCOT) ----------------
def fox_mark(stops):
    # Angular fox head: sharp ears, slanted lime eyes, light muzzle.
    g = grad("foxGrad", stops, x1="0%", y1="0%", x2="100%", y2="100%")
    parts = [g]
    parts.append('<path d="M50,92 L16,44 L24,6 L44,24 L56,24 L76,6 L84,44 Z" '
                 'fill="url(#foxGrad)"/>')
    parts.append('<path d="M24,14 L30,34 L40,26 Z" fill="#3A241A"/>')
    parts.append('<path d="M76,14 L70,34 L60,26 Z" fill="#3A241A"/>')
    # Slanted eyes.
    parts.append('<line x1="30" y1="52" x2="44" y2="56" stroke="#A3E635" '
                 'stroke-width="6" stroke-linecap="round"/>')
    parts.append('<line x1="70" y1="52" x2="56" y2="56" stroke="#A3E635" '
                 'stroke-width="6" stroke-linecap="round"/>')
    # Light muzzle + dark nose.
    parts.append('<path d="M38,64 L62,64 L50,90 Z" fill="#FFB067" opacity="0.9"/>')
    parts.append('<path d="M46,74 L54,74 L50,80 Z" fill="#17100b"/>')
    return "".join(parts)


def fox_mark_16():
    # 16px: same head, eyes thickened, muzzle kept.
    g = grad("foxGrad", EMBER, x1="0%", y1="0%", x2="100%", y2="100%")
    return (g +
            '<path d="M50,92 L16,44 L24,6 L44,24 L56,24 L76,6 L84,44 Z" '
            'fill="url(#foxGrad)"/>'
            '<path d="M24,14 L30,34 L40,26 Z" fill="#3A241A"/>'
            '<path d="M76,14 L70,34 L60,26 Z" fill="#3A241A"/>'
            '<line x1="30" y1="52" x2="44" y2="56" stroke="#A3E635" '
            'stroke-width="8" stroke-linecap="round"/>'
            '<line x1="70" y1="52" x2="56" y2="56" stroke="#A3E635" '
            'stroke-width="8" stroke-linecap="round"/>'
            '<path d="M38,64 L62,64 L50,90 Z" fill="#FFB067" opacity="0.9"/>'
            '<path d="M46,74 L54,74 L50,80 Z" fill="#17100b"/>')


# ---------------- Bolt (ABSTRACT) ----------------
def bolt_mark(stops):
    # Bold lightning bolt with a lime checkmark cut through it.
    g = grad("boltGrad", stops, x1="0%", y1="100%", x2="100%", y2="0%")
    parts = [g]
    parts.append('<polygon points="60,4 22,58 42,58 36,96 78,40 56,40" '
                 'fill="url(#boltGrad)"/>')
    parts.append('<path d="M36,62 L47,73 L67,45" fill="none" stroke="#A3E635" '
                 'stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/>')
    return "".join(parts)


def bolt_mark_16():
    # 16px: same — already bold, nothing to drop.
    return bolt_mark(EMBER)


# ---------------- Cat (MASCOT) ----------------
def cat_mark(stops, forehead=True):
    # Sleek geometric cat head: pointed ears, almond lime eyes,
    # small lime diamond on the forehead.
    g = grad("catGrad", stops)
    parts = [g]
    parts.append('<polygon points="24,34 28,8 50,26" fill="url(#catGrad)"/>')
    parts.append('<polygon points="76,34 72,8 50,26" fill="url(#catGrad)"/>')
    parts.append('<polygon points="28,28 31,14 44,24" fill="#3A241A"/>')
    parts.append('<polygon points="72,28 69,14 56,24" fill="#3A241A"/>')
    parts.append('<path d="M50,28 Q74,28 76,54 Q78,84 50,88 Q22,84 24,54 '
                 'Q26,28 50,28 Z" fill="url(#catGrad)"/>')
    # Almond eyes.
    parts.append('<path d="M30,56 Q37,47 44,56 Q37,63 30,56 Z" fill="#A3E635"/>')
    parts.append('<path d="M56,56 Q63,47 70,56 Q63,63 56,56 Z" fill="#A3E635"/>')
    parts.append('<circle cx="37" cy="56" r="3" fill="#17100b"/>')
    parts.append('<circle cx="63" cy="56" r="3" fill="#17100b"/>')
    if forehead:
        parts.append('<path d="M50,34 L45,44 L55,44 Z" fill="#A3E635"/>')
    parts.append('<path d="M46,72 L54,72 L50,78 Z" fill="#17100b"/>')
    return "".join(parts)


def cat_mark_16():
    # 16px: head + ears + lime eye dots (almonds/pupils dropped) + nose.
    g = grad("catGrad", EMBER)
    return (g +
            '<polygon points="24,34 28,8 50,26" fill="url(#catGrad)"/>'
            '<polygon points="76,34 72,8 50,26" fill="url(#catGrad)"/>'
            '<path d="M50,28 Q74,28 76,54 Q78,84 50,88 Q22,84 24,54 '
            'Q26,28 50,28 Z" fill="url(#catGrad)"/>'
            '<circle cx="37" cy="56" r="7" fill="#A3E635"/>'
            '<circle cx="63" cy="56" r="7" fill="#A3E635"/>'
            '<path d="M46,72 L54,72 L50,78 Z" fill="#17100b"/>')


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


VARIANTS = {
    "prism": {
        "main": lambda: prism_mark(EMBER),
        "light": lambda: prism_mark(EMBER_DEEP),
        "mark16": prism_mark_16,
    },
    "owl": {
        "main": lambda: owl_mark(EMBER),
        "light": lambda: owl_mark(EMBER_DEEP),
        "mark16": owl_mark_16,
    },
    "fox": {
        "main": lambda: fox_mark(EMBER),
        "light": lambda: fox_mark(EMBER_DEEP),
        "mark16": fox_mark_16,
    },
    "bolt": {
        "main": lambda: bolt_mark(EMBER),
        "light": lambda: bolt_mark(EMBER_DEEP),
        "mark16": bolt_mark_16,
    },
    "cat": {
        "main": lambda: cat_mark(EMBER),
        "light": lambda: cat_mark(EMBER_DEEP),
        "mark16": cat_mark_16,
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
