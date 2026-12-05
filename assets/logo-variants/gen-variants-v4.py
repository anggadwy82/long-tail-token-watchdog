#!/usr/bin/env python3
"""Generate FIVE new Probols logo variants (Flow P / Diamond P / Pixel P /
Wordmark / Bold P), round 4.

Direction from the user (5 Dec ~11:29 WIB): all marks shaped like the
letter P, modern SaaS style from his three references — activepieces
(flowing ribbon letterform), kestra (diamond-cluster mark + bold lowercase
wordmark "kestra." with a pink dot), and an app-icon grid (marks centered
in dark rounded-square tiles, e.g. Arc's bold white "A").

Rules (same as before): no flame, no ember shape, no dog, one fixed
state each, name-free as a mark (wordmark lockups are separate), legible
at 16px (fine detail dropped, dark squircle tile behind favicons,
on-light variants where needed). Theme: ember #FF6B1A/#FFB067 + lime
#A3E635. Writes SVG + favicon SVG under assets/logo-variants/<name>/;
rasterize with rasterize-variants.py.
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


# ---------------- 1. Flow P (activepieces-style ribbon) ----------------
def flow_p_mark(stops):
    # One continuous ribbon stroke forming a P, round caps/joins,
    # ember gradient, lime dot floating in the bowl counter.
    g = grad("flowGrad", stops, x1="0%", y1="100%", x2="100%", y2="0%")
    body = ('<path d="M32,90 L32,20 Q32,10 42,10 L56,10 Q76,10 76,30 '
            'Q76,50 56,50 L32,50" fill="none" stroke="url(#flowGrad)" '
            'stroke-width="12" stroke-linecap="round" stroke-linejoin="round"/>'
            '<circle cx="54" cy="30" r="7" fill="#A3E635"/>')
    return g + body


def flow_p_mark_16():
    # 16px: identical — already bold, nothing to drop.
    return flow_p_mark(EMBER)


# ---------------- 2. Diamond P (kestra-style cluster) ----------------
def diamond(cx, cy, d, fill):
    h = d // 2
    return (f'<path d="M{cx},{cy - h} L{cx + h},{cy} L{cx},{cy + h} '
            f'L{cx - h},{cy} Z" fill="{fill}"/>')


def diamond_p_mark():
    # P built from small diamonds (diagonal 14, spacing 15), colour
    # interpolated deep ember (bottom-left) -> light ember (top-right),
    # bowl's bottom-right diamond lime as the accent dot.
    cells = [(22, 16), (22, 31), (22, 46), (22, 61), (22, 76), (22, 91),
             (37, 16), (52, 16), (67, 16), (67, 31),
             (37, 46), (52, 46), (67, 46)]
    parts = []
    for (x, y) in cells:
        if (x, y) == (67, 46):
            parts.append(diamond(x, y, 14, LIME))
        else:
            t = ((x - 22) / 45 + (91 - y) / 75) / 2
            parts.append(diamond(x, y, 14, lerp("#FF6B1A", "#FFB067", t)))
    return "".join(parts)


def diamond_p_mark_16():
    # 16px: chunkier diamonds (diagonal 20, spacing 24), same layout.
    cells = [(26, 14), (26, 38), (26, 62), (26, 86),
             (50, 14), (74, 14), (74, 38), (50, 62), (74, 62)]
    parts = []
    for (x, y) in cells:
        if (x, y) == (74, 62):
            parts.append(diamond(x, y, 20, LIME))
        else:
            t = ((x - 26) / 48 + (86 - y) / 72) / 2
            parts.append(diamond(x, y, 20, lerp("#FF6B1A", "#FFB067", t)))
    return "".join(parts)


# ---------------- 3. Pixel P ----------------
def pixel_p_mark():
    # P from square pixel blocks (5x7 grid), ember gradient by position,
    # bowl's end block lime as the accent.
    rows = {0: [0, 1, 2, 3], 1: [0, 4], 2: [0, 4], 3: [0, 1, 2, 3],
            4: [0], 5: [0], 6: [0]}
    parts = []
    for r, cols in rows.items():
        for c in cols:
            x, y = 17 + c * 13, 6 + r * 13
            if (r, c) == (3, 3):
                fill = LIME
            else:
                t = (c / 4 + (6 - r) / 6) / 2
                fill = lerp("#FF6B1A", "#FFB067", t)
            parts.append(f'<rect x="{x}" y="{y}" width="11" height="11" '
                         f'rx="1.5" fill="{fill}"/>')
    return "".join(parts)


def pixel_p_mark_16():
    # 16px: identical — already chunky.
    return pixel_p_mark()


# ---------------- 4. Wordmark "probols." ----------------
WORDMARK_FONT = "Arial Black, 'Helvetica Neue', Arial, sans-serif"


def wordmark_lockup(text_fill):
    # Bold lowercase wordmark lockup, lime dot at the end (kestra-style).
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 260 64">'
            f'<text x="2" y="46" font-family="{WORDMARK_FONT}" '
            f'font-size="46" font-weight="900" fill="{text_fill}">probols'
            f'<tspan fill="{LIME}">.</tspan></text></svg>')


def wordmark_favicon_p(stops):
    # Simplified P for the favicon/header: solid bold P (ember gradient),
    # counter hole with a lime dot floating inside it.
    g = grad("wmGrad", stops, x1="0%", y1="100%", x2="100%", y2="0%")
    body = ('<path fill-rule="evenodd" fill="url(#wmGrad)" d="M30,92 L30,8 '
            'L58,8 Q78,8 78,29 Q78,50 58,50 L44,50 L44,92 Z '
            'M44,22 L56,22 Q64,22 64,29 Q64,36 56,36 L44,36 Z"/>'
            '<circle cx="54" cy="29" r="5" fill="#A3E635"/>')
    return g + body


# ---------------- 5. Bold P (Arc-style) ----------------
BOLD_P_PATH = ('M26,10 H58 Q78,10 78,32 Q78,54 58,54 H42 V90 H26 Z '
               'M42,26 H56 Q62,26 62,32 Q62,38 56,38 H42 Z')


def bold_p_mark(stops):
    # Thick uniform-stroke geometric P (16-unit stroke), ember gradient.
    g = grad("boldGrad", stops, x1="0%", y1="100%", x2="100%", y2="0%")
    return (g + f'<path fill-rule="evenodd" fill="url(#boldGrad)" '
            f'd="{BOLD_P_PATH}"/>')


def bold_p_mark_16():
    # 16px: identical — already bold, nothing to drop.
    return bold_p_mark(EMBER)


def bold_p_favicon():
    # Arc-style: WHITE bold P on the dark squircle tile.
    return (f'<path fill-rule="evenodd" fill="#FFFFFF" d="{BOLD_P_PATH}"/>')


# ---------------- shared writers ----------------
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


# Flow P
write("flow-p",
      flow_p_mark(EMBER), flow_p_mark(EMBER_DEEP), flow_p_mark_16())
# Diamond P
write("diamond-p",
      diamond_p_mark(), diamond_p_mark(), diamond_p_mark_16())
# Pixel P
write("pixel-p",
      pixel_p_mark(), pixel_p_mark(), pixel_p_mark_16())
# Wordmark: mark files are the lockup SVG (wide viewBox); favicon is the
# simplified P.
d = BASE / "wordmark"
d.mkdir(parents=True, exist_ok=True)
(d / "mark.svg").write_text(wordmark_lockup("#FFFFFF"))
(d / "mark-light.svg").write_text(wordmark_lockup(DARK))
(d / "favicon.svg").write_text(favicon_svg(wordmark_favicon_p(EMBER)))
(d / "favicon-16.svg").write_text(favicon_svg(wordmark_favicon_p(EMBER)))
print("wrote wordmark")
# Bold P: favicon is the WHITE P (Arc-style) on the dark tile.
write("bold-p",
      bold_p_mark(EMBER), bold_p_mark(EMBER_DEEP), bold_p_mark_16(),
      favicon_inner=bold_p_favicon())

print("done:", BASE)
