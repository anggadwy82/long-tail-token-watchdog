"""Probols — tiny stdlib-only web server.

Serves the one-page UI and the /api/check endpoint. No dependencies:
python3 server.py, then open http://localhost:8000

Config comes from .env (see .env.example) or environment variables:
  COINGECKO_API_KEY   Analyst key from the hackathon access form (optional
                      for a partial, on-chain-only verdict)
  COINGECKO_API_BASE  default https://pro-api.coingecko.com/api/v3
  SOLANA_RPC_URLS     comma-separated, default publicnode + mainnet-beta
  PORT                default 8000
"""

import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from watchdog import DEFAULT_RPC_URLS, check_token

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MINT_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")


def load_dotenv():
    path = os.path.join(BASE_DIR, ".env")
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_dotenv()
API_KEY = os.environ.get("COINGECKO_API_KEY", "")
API_BASE = os.environ.get("COINGECKO_API_BASE",
                          "https://pro-api.coingecko.com/api/v3")
RPC_URLS = [u.strip() for u in
            os.environ.get("SOLANA_RPC_URLS", "").split(",")
            if u.strip()] or DEFAULT_RPC_URLS
PORT = int(os.environ.get("PORT", "8000"))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep the console quiet
        pass

    def _send(self, status, body, ctype="application/json"):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            with open(os.path.join(BASE_DIR, "index.html"), "rb") as f:
                self._send(200, f.read(), "text/html; charset=utf-8")
            return
        if parsed.path == "/favicon.svg":
            with open(os.path.join(BASE_DIR, "assets", "favicon.svg"),
                      "rb") as f:
                self._send(200, f.read(), "image/svg+xml")
            return
        if parsed.path == "/favicon.ico":
            with open(os.path.join(BASE_DIR, "assets", "favicon.ico"),
                      "rb") as f:
                self._send(200, f.read(), "image/x-icon")
            return
        if parsed.path == "/api/check":
            mint = (parse_qs(parsed.query).get("mint") or [""])[0].strip()
            if not MINT_RE.match(mint):
                self._send(400, json.dumps(
                    {"error": "Invalid Solana mint address "
                              "(base58, 32-44 chars)."}))
                return
            try:
                result = check_token(mint, API_KEY, API_BASE, RPC_URLS)
            except Exception as e:  # noqa: BLE001 - surface as JSON
                self._send(502, json.dumps({"error": str(e)}))
                return
            self._send(200, json.dumps(result))
            return
        if parsed.path == "/api/quote":
            # Interactive sell simulation — a real Jupiter quote for an
            # arbitrary sell size. Read-only: no swap is built, signed
            # or sent. Params: mint, amount (human tokens, e.g. 10000),
            # output=SOL|USDC, slippageBps (default 100 = 1%).
            from watchdog import USDC_MINT, WSOL_MINT, fetch_quote
            q = parse_qs(parsed.query)
            mint = (q.get("mint") or [""])[0].strip()
            amount = (q.get("amount") or [""])[0].strip()
            output = (q.get("output") or ["SOL"])[0].strip().upper()
            try:
                slippage_bps = int((q.get("slippageBps") or ["100"])[0])
            except ValueError:
                slippage_bps = 100
            # Optional decimals (the UI already knows them from the
            # check) — skips the extra RPC round-trip in fetch_quote.
            try:
                decimals = int((q.get("decimals") or [""])[0])
                if not 0 <= decimals <= 18:
                    decimals = None
            except ValueError:
                decimals = None
            if not MINT_RE.match(mint):
                self._send(400, json.dumps(
                    {"available": False,
                     "error": "Invalid Solana mint address "
                              "(base58, 32-44 chars)."}))
                return
            if not amount:
                self._send(400, json.dumps(
                    {"available": False,
                     "error": "Missing amount — how many tokens to sell?"}))
                return
            output_mint = WSOL_MINT if output == "SOL" else (
                USDC_MINT if output == "USDC" else None)
            if output_mint is None:
                self._send(400, json.dumps(
                    {"available": False,
                     "error": "Output must be SOL or USDC."}))
                return
            try:
                result = fetch_quote(mint, amount, output_mint,
                                     slippage_bps, RPC_URLS, decimals)
            except Exception as e:  # noqa: BLE001 - surface as JSON
                self._send(502, json.dumps(
                    {"available": False, "error": str(e)}))
                return
            self._send(200, json.dumps(result))
            return
        if parsed.path == "/api/new-pools":
            try:
                from watchdog import fetch_new_pools
                pools = fetch_new_pools(API_KEY, API_BASE)
            except Exception as e:  # noqa: BLE001 - surface as JSON
                self._send(502, json.dumps({"error": str(e)}))
                return
            self._send(200, json.dumps({"pools": pools}))
            return
        if parsed.path == "/api/sol-price":
            try:
                from watchdog import fetch_sol_price
                self._send(200, json.dumps(fetch_sol_price(API_KEY, API_BASE)))
            except Exception as e:  # noqa: BLE001 - surface as JSON
                self._send(502, json.dumps({"error": str(e)}))
            return
        if parsed.path == "/api/status":
            self._send(200, json.dumps({
                "coingecko_key_configured": bool(API_KEY),
                "rpc_urls": RPC_URLS,
            }))
            return
        if parsed.path.startswith("/fonts/"):
            # Self-hosted Inter variable font (OFL). Only .woff2 under fonts/.
            name = os.path.basename(parsed.path)
            if name.endswith(".woff2"):
                path = os.path.join(BASE_DIR, "fonts", name)
                if os.path.isfile(path):
                    with open(path, "rb") as f:
                        self._send(200, f.read(), "font/woff2")
                    return
            self._send(404, json.dumps({"error": "not found"}))
            return
        if parsed.path.startswith(("/assets/source-logos/",
                                    "/assets/token-logos/")):
            # Official data-source / big-token logos (committed assets).
            name = os.path.basename(parsed.path)
            types = {".svg": "image/svg+xml", ".png": "image/png"}
            ext = os.path.splitext(name)[1]
            if ext in types:
                folder = ("token-logos" if "/token-logos/" in parsed.path
                          else "source-logos")
                path = os.path.join(BASE_DIR, "assets", folder, name)
                if os.path.isfile(path):
                    with open(path, "rb") as f:
                        self._send(200, f.read(), types[ext])
                    return
            self._send(404, json.dumps({"error": "not found"}))
            return
        if parsed.path.startswith("/static/"):
            # Built Tailwind CSS (committed). Only .css under static/.
            name = os.path.basename(parsed.path)
            if name.endswith(".css"):
                path = os.path.join(BASE_DIR, "static", name)
                if os.path.isfile(path):
                    with open(path, "rb") as f:
                        self._send(200, f.read(), "text/css; charset=utf-8")
                    return
            self._send(404, json.dumps({"error": "not found"}))
            return
        self._send(404, json.dumps({"error": "not found"}))


if __name__ == "__main__":
    print(f"Probols on http://localhost:{PORT}")
    print(f"CoinGecko key configured: {'yes' if API_KEY else 'no (on-chain only)'}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
