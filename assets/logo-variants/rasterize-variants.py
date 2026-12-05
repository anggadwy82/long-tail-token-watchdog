#!/usr/bin/env python3
"""Rasterize logo-variant favicon SVGs to PNG + ICO (cairosvg + PIL).
Run with the venv that has cairosvg: ~/workspace/video/audio-tools-venv/bin/python
Usage: rasterize-variants.py [lens radar monogram]  (default: all six)

Rules (matching the first three variants):
- favicon.svg (full mark) -> favicon-24/32/48.png
- favicon-16.svg (simplified mark) -> favicon-16.png
- favicon.ico built from the 48px source (PIL quirk: largest first), 16/32/48.
"""
import sys
from pathlib import Path
from PIL import Image
import cairosvg

BASE = Path.home() / "workspace" / "hackathons" / "long-tail-token-watchdog" / "assets" / "logo-variants"

names = sys.argv[1:] or ["lantern", "eye", "shield", "lens", "radar", "monogram"]
for name in names:
    d = BASE / name
    full = (d / "favicon.svg").read_bytes()
    simple = (d / "favicon-16.svg").read_bytes()
    (d / "favicon-16.png").write_bytes(
        cairosvg.svg2png(bytestring=simple, output_width=16, output_height=16))
    for s in (24, 32, 48):
        (d / f"favicon-{s}.png").write_bytes(
            cairosvg.svg2png(bytestring=full, output_width=s, output_height=s))
    imgs = [Image.open(d / f"favicon-{s}.png") for s in (48, 32, 16)]
    imgs[0].save(d / "favicon.ico", sizes=[(48, 48), (32, 32), (16, 16)])
    print("rasterized", name)
print("done")
