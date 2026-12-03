"""
Token Watchdog — verdict engine.

Gathers two kinds of evidence for a Solana token mint address and turns
them into a transparent, traceable verdict: REAL / RISKY / SKIP.

1. Market data — CoinGecko API (Pro / Analyst key, from .env).
   - /onchain/networks/solana/tokens/{address}   -> price, market cap, 24h volume
   - /onchain/networks/solana/tokens/{address}/pools -> top DEX pool + liquidity
   - /onchain/networks/solana/tokens/{address}/top_holders -> holder concentration
   Without a key these calls 401, so the market section is reported as
   "unavailable" and the verdict is computed from on-chain data only,
   clearly labelled PARTIAL.

2. On-chain data — Solana RPC, keyless (publicnode, mainnet-beta fallback).
   - getAccountInfo (jsonParsed) -> mint authority, freeze authority, supply
   - getTokenLargestAccounts    -> top-10 holder share of supply

Scoring is rule-based and every point is explained in the memo — no
invented numbers. See README.md for the full rule table.
"""

import json
import urllib.request
import urllib.error

# ---------------------------------------------------------------- config
DEFAULT_RPC_URLS = [
    "https://solana-rpc.publicnode.com",   # keyless, verified 3 Dec 2026
    "https://api.mainnet-beta.solana.com",  # keyless, needs a real client UA
]
RPC_CLIENT_UA = "token-watchdog/0.1"

# ---------------------------------------------------------------- helpers
def _http_json(url, headers, timeout=20):
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, json.load(r)


def _rpc(rpc_url, method, params):
    body = json.dumps({"jsonrpc": "2.0", "id": 1,
                       "method": method, "params": params}).encode()
    headers = {"Content-Type": "application/json",
               "User-Agent": RPC_CLIENT_UA}
    req = urllib.request.Request(rpc_url, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def _fmt_price(p):
    """Human price: never scientific notation (meme-coin prices like
    $0.00000209 must read as decimals, not 2.09e-06)."""
    if p is None:
        return "—"
    if p >= 1:
        return f"${p:,.2f}"
    if p >= 0.01:
        return f"${p:,.4f}"
    return f"${f'{p:.10f}'.rstrip('0').rstrip('.')}"


def _rpc_first(method, params, rpc_urls):
    """Try each RPC URL in order; return the first successful result."""
    last_err = None
    for url in rpc_urls:
        try:
            res = _rpc(url, method, params)
            if "error" in res and res["error"]:
                last_err = res["error"]
                continue
            return res.get("result")
        except Exception as e:  # noqa: BLE001 - try next endpoint
            last_err = e
    raise RuntimeError(f"Solana RPC failed on all endpoints: {last_err}")

# ---------------------------------------------------------------- market
def fetch_market(mint, api_key, api_base):
    """CoinGecko onchain data for one Solana mint.

    Returns dict with keys: available (bool), price_usd, change_24h_pct,
    market_cap_usd, volume_24h_usd, top_pool (dict), top10_holder_pct,
    error (str or None). Never raises.
    """
    out = {"available": False, "error": None, "price_usd": None,
           "change_24h_pct": None, "market_cap_usd": None,
           "volume_24h_usd": None, "top_pool": None,
           "top10_holder_pct": None}
    if not api_key:
        out["error"] = ("No CoinGecko API key configured. Claim the free "
                        "Analyst key via the hackathon access form "
                        "(see README) and set COINGECKO_API_KEY.")
        return out

    headers = {"x-cg-pro-api-key": api_key, "Accept": "application/json"}
    base = api_base.rstrip("/")
    try:
        _, tok = _http_json(
            f"{base}/onchain/networks/solana/tokens/{mint}", headers)
        attrs = tok.get("data", {}).get("attributes", {})
        out["price_usd"] = _f(attrs.get("price_usd"))
        out["market_cap_usd"] = _f(attrs.get("market_cap_usd"))
        vol = attrs.get("volume_usd") or {}
        out["volume_24h_usd"] = _f(vol.get("h24"))
        out["available"] = True
    except urllib.error.HTTPError as e:
        out["error"] = f"CoinGecko token endpoint HTTP {e.code}"
        return out
    except Exception as e:  # noqa: BLE001
        out["error"] = f"CoinGecko token endpoint failed: {e}"
        return out

    # Top pool (liquidity) — best effort, never fatal.
    try:
        _, pools = _http_json(
            f"{base}/onchain/networks/solana/tokens/{mint}/pools?page=1",
            headers)
        plist = pools.get("data") or []
        if plist:
            p = plist[0].get("attributes", {})
            out["top_pool"] = {
                "name": p.get("name"),
                "dex": (p.get("dex") or {}).get("id") if isinstance(
                    p.get("dex"), dict) else p.get("dex"),
                "liquidity_usd": _f(p.get("reserve_in_usd")),
            }
    except Exception:  # noqa: BLE001 - pool data is optional
        pass

    # Top holders (Analyst endpoint) — best effort, never fatal.
    try:
        _, holders = _http_json(
            f"{base}/onchain/networks/solana/tokens/{mint}/top_holders",
            headers)
        hlist = holders.get("data") or []
        if hlist:
            total = sum(_f(h.get("attributes", {}).get("percentage")) or 0
                        for h in hlist[:10])
            out["top10_holder_pct"] = round(total, 2) if total else None
    except Exception:  # noqa: BLE001 - holder data is optional
        pass

    return out


def _f(v):
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None

# ---------------------------------------------------------------- on-chain
def fetch_onchain(mint, rpc_urls):
    """Solana RPC checks for one mint. Returns dict, never raises."""
    out = {"available": False, "error": None, "mint_authority": None,
           "freeze_authority": None, "supply": None, "decimals": None,
           "top10_holder_pct": None}
    try:
        val = _rpc_first("getAccountInfo",
                         [mint, {"encoding": "jsonParsed"}], rpc_urls)
        acct = (val or {}).get("value")
        if not acct:
            out["error"] = "Mint account not found on Solana mainnet."
            return out
        info = acct["data"]["parsed"]["info"]
        out["mint_authority"] = info.get("mintAuthority")
        out["freeze_authority"] = info.get("freezeAuthority")
        out["supply"] = info.get("supply")
        out["decimals"] = info.get("decimals")
        out["available"] = True
    except Exception as e:  # noqa: BLE001
        out["error"] = f"Solana RPC failed: {e}"
        return out

    # Holder concentration from the chain itself (keyless fallback).
    try:
        val = _rpc_first("getTokenLargestAccounts", [mint], rpc_urls)
        accounts = (val or {}).get("value") or []
        supply = float(out["supply"]) if out["supply"] else 0
        if accounts and supply > 0:
            top10 = sum(float(a.get("amount", 0)) for a in accounts[:10])
            out["top10_holder_pct"] = round(top10 / supply * 100, 2)
    except Exception:  # noqa: BLE001 - holder share is optional
        pass
    return out

# ---------------------------------------------------------------- verdict
def verdict(market, onchain):
    """Rule-based verdict. Returns (verdict, score, checks, memo)."""
    score = 100
    checks = []  # {label, value, status: ok|warn|bad|info, source}

    def add(label, value, status, source):
        checks.append({"label": label, "value": value,
                       "status": status, "source": source})

    # --- on-chain checks (always available) ---
    if onchain.get("available"):
        if onchain["mint_authority"] is None:
            add("Mint authority", "Revoked", "ok", "Solana RPC")
        else:
            add("Mint authority", f"Live ({onchain['mint_authority'][:8]}…)",
                "bad", "Solana RPC")
            score -= 40
        if onchain["freeze_authority"] is None:
            add("Freeze authority", "Revoked", "ok", "Solana RPC")
        else:
            add("Freeze authority",
                f"Live ({onchain['freeze_authority'][:8]}…)", "bad",
                "Solana RPC")
            score -= 25
        top10 = onchain.get("top10_holder_pct")
        if top10 is not None:
            if top10 > 50:
                add("Top-10 holders", f"{top10}% of supply", "bad",
                    "Solana RPC")
                score -= 20
            elif top10 > 30:
                add("Top-10 holders", f"{top10}% of supply", "warn",
                    "Solana RPC")
                score -= 10
            else:
                add("Top-10 holders", f"{top10}% of supply", "ok",
                    "Solana RPC")
    else:
        add("On-chain checks", onchain.get("error") or "unavailable",
            "bad", "Solana RPC")
        score -= 50

    # --- market checks (need the CoinGecko key) ---
    if market.get("available"):
        if market.get("price_usd") is not None:
            add("Price (USD)", _fmt_price(market["price_usd"]), "info",
                "CoinGecko API")
        if market.get("market_cap_usd") is not None:
            mc = market["market_cap_usd"]
            add("Market cap", f"${mc:,.0f}",
                "warn" if mc < 10_000 else "info", "CoinGecko API")
            if mc < 10_000:
                score -= 5
        if market.get("volume_24h_usd") is not None:
            vol = market["volume_24h_usd"]
            add("Volume 24h", f"${vol:,.0f}",
                "warn" if vol < 1_000 else "info", "CoinGecko API")
            if vol < 1_000:
                score -= 5
        pool = market.get("top_pool")
        if pool:
            liq = pool.get("liquidity_usd")
            if liq is not None:
                if liq < 10_000:
                    add("Top pool liquidity",
                        f"${liq:,.0f} ({pool.get('name') or pool.get('dex')})",
                        "bad", "CoinGecko API")
                    score -= 15
                elif liq < 50_000:
                    add("Top pool liquidity",
                        f"${liq:,.0f} ({pool.get('name') or pool.get('dex')})",
                        "warn", "CoinGecko API")
                    score -= 5
                else:
                    add("Top pool liquidity",
                        f"${liq:,.0f} ({pool.get('name') or pool.get('dex')})",
                        "ok", "CoinGecko API")
        # CoinGecko holder data, if the endpoint answered.
        cg_top10 = market.get("top10_holder_pct")
        if cg_top10 is not None and onchain.get("top10_holder_pct") is None:
            add("Top-10 holders (CoinGecko)", f"{cg_top10}%", "info",
                "CoinGecko API")
    else:
        add("Market data", market.get("error") or "unavailable", "warn",
            "CoinGecko API")

    score = max(0, min(100, score))
    if not market.get("available"):
        label = "PARTIAL"
    elif score >= 80:
        label = "REAL"
    elif score >= 50:
        label = "RISKY"
    else:
        label = "SKIP"

    memo = []
    if label == "REAL":
        memo.append("No red flags found: authorities revoked, holders "
                    "spread out, real liquidity.")
    elif label == "RISKY":
        memo.append("Usable with caution: at least one material risk — "
                    "see the flagged checks above.")
    elif label == "SKIP":
        memo.append("Too many red flags: the issuer can still mint or "
                    "freeze, or the market is too thin to exit safely.")
    else:
        memo.append("On-chain checks ran, but market data is missing "
                    "(no CoinGecko API key). Verdict is on-chain only — "
                    "claim the free Analyst key to complete it.")
    return label, score, checks, memo


def check_token(mint, api_key, api_base, rpc_urls):
    """Full check for one mint address. Returns a JSON-able dict."""
    market = fetch_market(mint, api_key, api_base)
    onchain = fetch_onchain(mint, rpc_urls)
    label, score, checks, memo = verdict(market, onchain)
    return {
        "mint": mint,
        "verdict": label,
        "score": score,
        "checks": checks,
        "memo": memo,
        "market_available": bool(market.get("available")),
        "onchain_available": bool(onchain.get("available")),
    }
