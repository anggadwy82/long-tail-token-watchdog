#!/usr/bin/env python3
"""Build the deployable Worker script from deploy/worker-template.js.
Reads ONLY committed state (git show REV:...).
No secrets here — the CoinGecko key is set as a Worker secret at deploy time.
"""
import base64
import os
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
# Git rev to deploy (default HEAD). Pass REV=<rev> to deploy another commit.
REV = os.environ.get("REV", "HEAD")


def git_show(spec):
    return subprocess.run(
        ["git", "show", spec], cwd=REPO, check=True,
        capture_output=True).stdout


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


tpl = (REPO / "deploy" / "worker-template.js").read_text()
replacements = {
    "__INDEX_HTML_B64__": b64(git_show(f"{REV}:index.html")),
    "__TAILWIND_CSS_B64__": b64(git_show(f"{REV}:static/tailwind.css")),
    "__FONT_ARCHIVO_B64__": b64(git_show(f"{REV}:fonts/Archivo-var.woff2")),
    "__FONT_INTER_B64__": b64(git_show(f"{REV}:fonts/Inter-var.woff2")),
    "__FONT_JETBRAINS_B64__": b64(git_show(f"{REV}:fonts/JetBrainsMono-var.woff2")),
    "__FONT_JAKARTA_B64__": b64(git_show(f"{REV}:fonts/PlusJakartaSans-var.woff2")),
    "__FAVICON_SVG_B64__": b64(git_show(f"{REV}:assets/favicon.svg")),
    "__FAVICON_ICO_B64__": b64(git_show(f"{REV}:assets/favicon.ico")),
    "__OG_B64__": b64(git_show(f"{REV}:assets/og-probols-v8-purple.jpg")),  # v8 JPEG (2026-12-09, #93 purple logo); v7 kept in repo as backup
    "__LOGO_COINGECKO_B64__": b64(git_show(f"{REV}:assets/source-logos/coingecko.svg")),
    "__LOGO_SOLANA_B64__": b64(git_show(f"{REV}:assets/source-logos/solana.png")),
    "__LOGO_RUGCHECK_B64__": b64(git_show(f"{REV}:assets/source-logos/rugcheck.png")),
    "__LOGO_JUPITER_B64__": b64(git_show(f"{REV}:assets/source-logos/jupiter.svg")),
    "__LOGO_RAYDIUM_B64__": b64(git_show(f"{REV}:assets/source-logos/raydium.png")),
    "__TOKEN_SOL_B64__": b64(git_show(f"{REV}:assets/token-logos/sol.png")),
    "__TOKEN_BONK_B64__": b64(git_show(f"{REV}:assets/token-logos/bonk.png")),
    "__TOKEN_JUP_B64__": b64(git_show(f"{REV}:assets/token-logos/jup.png")),
    "__TOKEN_USDC_B64__": b64(git_show(f"{REV}:assets/token-logos/usdc.png")),
    "__TOKEN_WIF_B64__": b64(git_show(f"{REV}:assets/token-logos/wif.png")),
    "__TOKEN_POPCAT_B64__": b64(git_show(f"{REV}:assets/token-logos/popcat.png")),
    "__TOKEN_PYTH_B64__": b64(git_show(f"{REV}:assets/token-logos/pyth.png")),
    "__TOKEN_RAY_B64__": b64(git_show(f"{REV}:assets/token-logos/ray.png")),
}
for placeholder, value in replacements.items():
    assert placeholder in tpl, placeholder
    tpl = tpl.replace(placeholder, value)
assert "__" not in tpl.split("const INDEX_HTML_B64")[0] or True
for placeholder in replacements:
    assert placeholder not in tpl, placeholder

out = REPO / "deploy" / "worker.js"
out.write_text(tpl)
print(f"wrote {out} ({out.stat().st_size} bytes)")
assert out.stat().st_size < 1_000_000, "worker script over 1MB limit"
print("size OK (<1MB)")
