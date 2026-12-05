"""
Probols — verdict engine.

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
RPC_CLIENT_UA = "probols/0.1"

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


def _age_days(iso):
    """Age in days of an ISO timestamp, or None when missing,
    unparseable or in the future — never invents an age."""
    if not iso:
        return None
    try:
        from datetime import datetime, timezone
        dt = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        days = (datetime.now(timezone.utc) - dt).total_seconds() / 86400
    except (ValueError, TypeError):
        return None
    return days if days >= 0 else None


def _age_label(iso):
    """Human pool age ('3.9 years', '7 months', '12 days', '5 hours')."""
    days = _age_days(iso)
    if days is None:
        return None
    if days >= 365:
        return f"{days / 365.25:.1f} years"
    if days >= 30:
        m = round(days / 30.44)
        return f"{m} month" + ("s" if m != 1 else "")
    if days >= 1:
        d = round(days)
        return f"{d} day" + ("s" if d != 1 else "")
    h = max(1, round(days * 24))
    return f"{h} hour" + ("s" if h != 1 else "")


# ---------------------------------------------------------------- survival
# Day-7 pool survival by venue — Launchpad Survival Study snapshot,
# 3 Dec 2026 15:00 UTC, 1,888 Solana pools (CoinGecko Onchain API).
# These are DATED snapshot numbers, NOT live data — always shown with
# the snapshot date + source. Keyed by CoinGecko dex id.
VENUE_SURVIVAL_DAY7 = {
    "pumpswap": {"venue": "PumpSwap", "rate": 20.4, "alive": 31, "total": 152},
    "raydium": {"venue": "Raydium", "rate": 9.1, "alive": 1, "total": 11},
    "pump-fun": {"venue": "Pump.fun", "rate": 6.3, "alive": 64, "total": 1014},
    "meteora-dbc": {"venue": "Meteora DBC", "rate": 4.8, "alive": 1, "total": 21},
    "raydium-launchlab": {"venue": "Raydium Launchlab", "rate": 4.3,
                          "alive": 1, "total": 23},
    "meteora-damm-v2": {"venue": "Meteora DAMM V2", "rate": 0.0, "alive": 0,
                        "total": 140},
}
VENUE_SURVIVAL_SNAPSHOT = "2026-12-03"
VENUE_SURVIVAL_SOURCE_URL = "https://longtail-launchpad-survival.vercel.app/"


def _pool_survival(reserve_usd, trades_24h):
    """Alive / weak / dead label for one pool, per the Launchpad Survival
    Study definitions: Alive = reserve >= $1,000 AND >= 1 trade in 24h;
    Weak = reserve $100–$1,000, or >= $1,000 with zero trades in 24h;
    Dead = reserve < $100. 'unknown' when either input is missing —
    never guessed."""
    if reserve_usd is None or trades_24h is None:
        return {"status": "unknown", "reserve_usd": reserve_usd,
                "trades_24h": trades_24h}
    if reserve_usd >= 1000 and trades_24h >= 1:
        status = "alive"
    elif reserve_usd < 100:
        status = "dead"
    else:
        status = "weak"
    return {"status": status, "reserve_usd": reserve_usd,
            "trades_24h": trades_24h}


def _venue_survival(dex_id):
    """Day-7 survival rate for a CoinGecko dex id, or None when the venue
    was not in the study's table."""
    row = VENUE_SURVIVAL_DAY7.get(dex_id or "")
    if not row:
        return None
    out = dict(row)
    out["snapshot"] = VENUE_SURVIVAL_SNAPSHOT
    out["source_url"] = VENUE_SURVIVAL_SOURCE_URL
    return out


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
           "top10_holder_pct": None, "top_holders": None,
           "coingecko_coin_id": None, "symbol": None, "name": None,
           "image_url": None, "oldest_pool_created_at": None,
           # Detail-screen data (same responses, fields previously
           # discarded): FDV, reserve total, per-window price changes /
           # volumes / transactions from the top pool, and the pool list.
           "fdv_usd": None, "total_reserve_usd": None,
           "price_changes": None, "volume_windows": None,
           "transactions": None, "pools": None}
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
        out["fdv_usd"] = _f(attrs.get("fdv_usd"))
        out["total_reserve_usd"] = _f(attrs.get("total_reserve_in_usd"))
        vol = attrs.get("volume_usd") or {}
        out["volume_24h_usd"] = _f(vol.get("h24"))
        out["coingecko_coin_id"] = attrs.get("coingecko_coin_id")
        out["symbol"] = attrs.get("symbol")
        out["name"] = attrs.get("name")
        # Official token logo (CoinGecko onchain image_url); None when
        # the token has no logo — the UI hides the <img> entirely then.
        out["image_url"] = attrs.get("image_url") or None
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
            p0 = plist[0]
            p = p0.get("attributes", {})
            pool_id = p0.get("id") or ""
            # Dex id lives in relationships, NOT attributes (verified
            # 5 Dec 2026: attributes has no dex key). Fall back to
            # attributes for endpoints that do carry it.
            dex = ((p0.get("relationships") or {}).get("dex") or {}
                   ).get("data", {}).get("id")
            if not dex:
                dex = p.get("dex_id")
                if not dex and isinstance(p.get("dex"), dict):
                    dex = p["dex"].get("id")
                elif not dex:
                    dex = p.get("dex")
            # 24h trade count for the survival label (buys + sells).
            txns = p.get("transactions") or {}
            h24 = txns.get("h24") or {}
            trades_24h = None
            if h24.get("buys") is not None or h24.get("sells") is not None:
                trades_24h = int((h24.get("buys") or 0)
                                 + (h24.get("sells") or 0))
            reserve = _f(p.get("reserve_in_usd"))
            out["top_pool"] = {
                "name": p.get("name"),
                "dex": dex,
                "liquidity_usd": reserve,
                "pool_address": (pool_id[7:] if pool_id.startswith("solana_")
                                 else pool_id),
                "pool_created_at": p.get("pool_created_at"),
                "trades_24h": trades_24h,
                "survival": _pool_survival(reserve, trades_24h),
                "venue_survival": _venue_survival(dex),
            }
            # Detail-screen fields from the same pool response.
            chg = p.get("price_change_percentage") or {}
            out["price_changes"] = {k: _f(chg.get(k)) for k in
                                    ("m5", "m15", "m30", "h1", "h6", "h24")}
            out["change_24h_pct"] = out["price_changes"]["h24"]
            pvol = p.get("volume_usd") or {}
            out["volume_windows"] = {k: _f(pvol.get(k)) for k in
                                     ("m5", "m15", "m30", "h1", "h6", "h24")}
            tx_out = {}
            for k in ("m5", "m15", "m30", "h1", "h6", "h24"):
                w = txns.get(k) or {}
                tx_out[k] = {
                    "buys": w.get("buys"), "sells": w.get("sells"),
                    "buyers": w.get("buyers"), "sellers": w.get("sellers"),
                }
            out["transactions"] = tx_out
            if out["fdv_usd"] is None:
                out["fdv_usd"] = _f(p.get("fdv_usd"))
            # Pool list for the liquidity screen (page 1, liquidity
            # order as returned). Display-only; scoring uses top_pool.
            pool_rows = []
            for q0 in plist[:8]:
                q = q0.get("attributes", {})
                qid = q0.get("id") or ""
                qdex = ((q0.get("relationships") or {}).get("dex") or {}
                        ).get("data", {}).get("id") or q.get("dex_id")
                qtx = (q.get("transactions") or {}).get("h24") or {}
                qtrades = None
                if qtx.get("buys") is not None or qtx.get("sells") is not None:
                    qtrades = int((qtx.get("buys") or 0)
                                  + (qtx.get("sells") or 0))
                pool_rows.append({
                    "name": q.get("name"),
                    "dex": qdex,
                    "pool_address": (qid[7:] if qid.startswith("solana_")
                                     else qid),
                    "liquidity_usd": _f(q.get("reserve_in_usd")),
                    "volume_24h_usd": _f((q.get("volume_usd") or {})
                                         .get("h24")),
                    "trades_24h": qtrades,
                    "buys_24h": qtx.get("buys"),
                    "sells_24h": qtx.get("sells"),
                    "pool_created_at": q.get("pool_created_at"),
                    "change_24h_pct": _f((q.get("price_change_percentage")
                                          or {}).get("h24")),
                })
            out["pools"] = pool_rows
            # Oldest pool among the returned top pools (page 1, 20 rows).
            # CoinGecko sorts this list by liquidity, so this is the
            # oldest of the biggest pools — never invented when dates
            # are missing.
            created = [q.get("attributes", {}).get("pool_created_at")
                       for q in plist]
            created = [c for c in created if c]
            if created:
                out["oldest_pool_created_at"] = min(created)
    except Exception:  # noqa: BLE001 - pool data is optional
        pass

    # Top holders (Analyst endpoint) — best effort, never fatal.
    # Verified shape (3 Dec): {"data": {"type": "top_holder",
    #   "attributes": {"holders": [{rank, address, label, amount,
    #   percentage, value}, ...]}}} — NOT a list under "data".
    try:
        _, holders = _http_json(
            f"{base}/onchain/networks/solana/tokens/{mint}/top_holders",
            headers)
        hlist = ((holders.get("data") or {}).get("attributes") or {}
                 ).get("holders") or []
        rows = []
        for h in hlist[:10]:
            rows.append({
                "rank": h.get("rank"),
                "address": h.get("address"),
                "label": h.get("label"),
                # Human-readable token amount as returned by CoinGecko
                # (NOT raw base units — the RPC rows carry raw units
                # instead; the UI formats each source accordingly).
                "amount": h.get("amount"),
                "pct": _f(h.get("percentage")),
                "value_usd": _f(h.get("value")),
            })
        if rows:
            out["top_holders"] = rows
            total = sum(r["pct"] or 0 for r in rows)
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
           "token_program": None, "top10_holder_pct": None}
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
        # Owner of the mint account = the token program it lives under
        # (SPL Token or Token-2022). Raw value only — the UI labels the
        # two known programs, never guesses anything else.
        out["token_program"] = acct.get("owner")
        out["available"] = True
    except Exception as e:  # noqa: BLE001
        out["error"] = f"Solana RPC failed: {e}"
        return out

    # Holder concentration from the chain itself (keyless fallback).
    # NOTE (5 Dec 2026, verified live): publicnode BLOCKS
    # getTokenLargestAccounts/getTokenSupply on its free tier
    # ("Indexed requests require a personal token"), and mainnet-beta
    # 429s the call persistently from both this VM's and Cloudflare's
    # egress — so top_holders_rpc is often unavailable and the UI falls
    # back to the CoinGecko top_holders rows (same check, labelled
    # with their source). The rows below are still attempted first on
    # every check: if an endpoint ever answers, RPC data wins.
    out["top_holders_rpc"] = {"available": False, "holders": [],
                              "top10_pct": None, "error": None}
    try:
        val = _rpc_first("getTokenLargestAccounts", [mint], rpc_urls)
        accounts = (val or {}).get("value") or []
        supply = float(out["supply"]) if out["supply"] else 0
        if accounts and supply > 0:
            rows = []
            for a in accounts[:10]:
                amt = float(a.get("amount", 0))
                rows.append({"address": a.get("address"),
                             # Raw base units; the UI formats them with
                             # the mint decimals (humanSupply, BigInt).
                             "amount": a.get("amount"),
                             "pct": round(amt / supply * 100, 2)})
            out["top_holders_rpc"] = {
                "available": True, "holders": rows,
                "top10_pct": round(sum(r["pct"] for r in rows), 2),
                "error": None}
            top10 = sum(float(a.get("amount", 0)) for a in accounts[:10])
            out["top10_holder_pct"] = round(top10 / supply * 100, 2)
    except Exception as e:  # noqa: BLE001 - holder share is optional
        out["top_holders_rpc"] = {"available": False, "holders": [],
                                  "top10_pct": None, "error": str(e)}
    return out

# ---------------------------------------------------------------- extras
# Best-effort feature fetches. Each returns a dict with "available" and
# "error"; none of them ever raises, so a dead secondary source degrades
# to an "unavailable" label instead of breaking the verdict.

BROWSER_UA = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/120.0 Safari/537.36"),
    "Accept": "application/json",
}
WSOL_MINT = "So11111111111111111111111111111111111111112"
USDC_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
# Output-token decimals, for exact base-unit <-> human conversion.
# SOL is 9 (lamports), USDC is 6. Never floats for on-chain amounts.
OUTPUT_DECIMALS = {WSOL_MINT: 9, USDC_MINT: 6}


def _human_to_base_units(amount_str, decimals):
    """Exact human amount -> base units (int). Decimal arithmetic only —
    never float, so 0.1 BONK with 5 decimals is exactly 10000 units."""
    from decimal import Decimal, InvalidOperation
    try:
        amt = Decimal(str(amount_str).strip())
    except (InvalidOperation, ValueError, AttributeError):
        return None
    if amt <= 0 or amt > Decimal("1000000000000000"):
        return None
    scaled = amt * (Decimal(10) ** int(decimals))
    if scaled != scaled.to_integral_value():
        # More fractional digits than the token has decimals — truncate,
        # never round up (a sell must never exceed the typed amount).
        scaled = scaled.to_integral_value(rounding="ROUND_DOWN")
    return int(scaled)


def _base_units_to_human(raw, decimals):
    """Exact base units (int/str) -> human decimal string, trailing
    zeros trimmed. No floats."""
    try:
        s = str(int(raw))
    except (TypeError, ValueError):
        return None
    if decimals == 0:
        return s
    s = s.rjust(decimals + 1, "0")
    whole, frac = s[:-decimals], s[-decimals:].rstrip("0")
    return whole + "." + frac if frac else whole


def fetch_quote(mint, amount_human, output_mint, slippage_bps, rpc_urls,
                decimals=None):
    """Interactive sell simulation: a REAL Jupiter quote for an
    arbitrary sell size. Read-only — no swap is built, signed or sent.
    Uses api.jup.ag (Swap API v1): quote-api.jup.ag is unreachable
    from this VM (verified 3 Dec 2026 and again 5 Dec, HTTP 000),
    while api.jup.ag answers 200 with the same quote shape.
    `decimals` may be passed in (the UI already knows it from the
    check) to skip the extra RPC round-trip — the upstream RPC is
    flaky, and a quote must not fail just because a redundant
    getAccountInfo call hit the flake. When decimals is not given it
    is fetched from the chain (one RPC call).
    Returns a dict with available/error; never raises, never invents
    a quote — no route / network failure is reported as such."""
    out = {"available": False, "error": None, "mint": mint,
           "input_amount": None, "input_amount_raw": None,
           "output_mint": output_mint, "output_amount": None,
           "output_amount_raw": None, "min_received": None,
           "min_received_raw": None, "price_impact_pct": None,
           "slippage_bps": slippage_bps, "route": [],
           "route_labels": []}
    if output_mint not in OUTPUT_DECIMALS:
        out["error"] = "Output token must be SOL or USDC."
        return out
    try:
        slippage_bps = int(slippage_bps)
    except (TypeError, ValueError):
        slippage_bps = 100
    slippage_bps = max(1, min(5000, slippage_bps))
    out["slippage_bps"] = slippage_bps
    # Decimals come from the chain itself (one RPC call) unless the
    # caller already knows them (the UI passes them from the check).
    # Without them the amount cannot be converted exactly — report
    # unavailable.
    if decimals is None:
        try:
            val = _rpc_first("getAccountInfo",
                             [mint, {"encoding": "jsonParsed"}], rpc_urls)
            acct = (val or {}).get("value")
            if not acct:
                out["error"] = "Mint account not found on Solana mainnet."
                return out
            decimals = acct["data"]["parsed"]["info"].get("decimals")
        except Exception as e:  # noqa: BLE001
            out["error"] = (f"Solana RPC did not answer ({e}) — "
                            "decimals unknown.")
            return out
    try:
        decimals = int(decimals)
    except (TypeError, ValueError):
        decimals = None
    if decimals is None or not 0 <= decimals <= 18:
        out["error"] = "Token decimals unknown."
        return out
    amount_raw = _human_to_base_units(amount_human, decimals)
    if amount_raw is None or amount_raw <= 0:
        out["error"] = ("Invalid sell amount — enter a positive number "
                        "(at most the token's decimals of precision).")
        return out
    out["input_amount"] = str(amount_human).strip()
    out["input_amount_raw"] = str(amount_raw)
    url = (f"https://api.jup.ag/swap/v1/quote?inputMint={mint}"
           f"&outputMint={output_mint}&amount={amount_raw}"
           f"&slippageBps={slippage_bps}")
    try:
        _, d = _http_json(url, dict(BROWSER_UA), timeout=15)
    except urllib.error.HTTPError as e:
        try:
            body = e.read().decode("utf-8", "replace")
        except Exception:  # noqa: BLE001
            body = ""
        if "route" in body.lower():
            out["error"] = "no-route"
        else:
            out["error"] = f"Jupiter quote HTTP {e.code}"
        return out
    except Exception as e:  # noqa: BLE001
        out["error"] = f"Jupiter quote failed: {e}"
        return out
    if d.get("outAmount") is None:
        out["error"] = "no-route"
        return out
    out_decimals = OUTPUT_DECIMALS[output_mint]
    out["output_amount_raw"] = str(d["outAmount"])
    out["output_amount"] = _base_units_to_human(d["outAmount"],
                                                out_decimals)
    if d.get("otherAmountThreshold") is not None:
        out["min_received_raw"] = str(d["otherAmountThreshold"])
        out["min_received"] = _base_units_to_human(
            d["otherAmountThreshold"], out_decimals)
    out["price_impact_pct"] = _f(d.get("priceImpactPct"))
    legs = []
    labels = []
    for leg in (d.get("routePlan") or []):
        info = leg.get("swapInfo") or {}
        legs.append({"label": info.get("label"),
                     "input_mint": info.get("inputMint"),
                     "output_mint": info.get("outputMint"),
                     "percent": leg.get("percent")})
        if info.get("label") and info["label"] not in labels:
            labels.append(info["label"])
    out["route"] = legs
    out["route_labels"] = labels
    out["available"] = True
    return out


def fetch_chart(coin_id, api_key, api_base):
    """24h price series for the sparkline.

    NOTE: the onchain OHLCV endpoint
    (/onchain/networks/solana/pools/{pool}/ohlcv) returns 404 on the
    Analyst plan (verified 3 Dec 2026, all parameter variants), so the
    chart uses the base /coins/{id}/market_chart endpoint instead. It
    only works for tokens that have a CoinGecko coin id; new long-tail
    tokens without one report "unavailable" — never invented data.
    """
    out = {"available": False, "points": [], "change_24h_pct": None,
           "error": None}
    if not coin_id or not api_key:
        out["error"] = "No CoinGecko coin id for this token."
        return out
    try:
        _, data = _http_json(
            f"{api_base.rstrip('/')}/coins/{coin_id}/market_chart"
            f"?vs_currency=usd&days=1",
            {"x-cg-pro-api-key": api_key, "Accept": "application/json"},
            timeout=15)
        prices = data.get("prices") or []
        if len(prices) < 2:
            out["error"] = "Not enough price points."
            return out
        step = max(1, len(prices) // 48)
        pts = [[p[0], p[1]] for p in prices[::step]]
        if pts[-1] != prices[-1]:
            pts.append(prices[-1])
        out["points"] = pts
        first, last = prices[0][1], prices[-1][1]
        if first:
            out["change_24h_pct"] = round((last - first) / first * 100, 2)
        out["available"] = True
    except urllib.error.HTTPError as e:
        out["error"] = f"CoinGecko market_chart HTTP {e.code}"
    except Exception as e:  # noqa: BLE001
        out["error"] = f"CoinGecko market_chart failed: {e}"
    return out


def fetch_lp_lock(mint):
    """LP lock / burn signal from RugCheck (free public API, no key).

    Returns locked USD (sum of all lockers), total market liquidity,
    locked % and the RugCheck score + risk names. Locked % alone never
    condemns a token (established tokens keep most LP unlocked by
    design); only an explicit RugCheck LP risk or a rugged flag deducts
    score. If RugCheck is unreachable, the check is "unavailable".
    """
    out = {"available": False, "locked_usd": None,
           "total_liquidity_usd": None, "locked_pct": None,
           "lockers_count": 0, "score": None, "score_normalised": None,
           "risks": [], "rugged": False, "error": None,
           "creator": None, "creator_pct": None,
           "insider_networks": [], "graph_insiders": None,
           "insider_addresses": [], "known_accounts": {},
           "top_holders_rc": [], "lockers_detail": [],
           "creator_tokens": None}
    try:
        _, d = _http_json(
            f"https://api.rugcheck.xyz/v1/tokens/{mint}/report",
            dict(BROWSER_UA), timeout=15)
    except urllib.error.HTTPError as e:
        out["error"] = f"RugCheck HTTP {e.code}"
        return out
    except Exception as e:  # noqa: BLE001
        out["error"] = f"RugCheck failed: {e}"
        return out
    lockers = d.get("lockers") or {}
    locked = sum(float(v.get("usdcLocked") or 0)
                 for v in lockers.values() if isinstance(v, dict))
    # Per-locker detail for the LP lock screen. Field names vary by
    # locker program; missing values stay None (honest dash in UI).
    detail = []
    for addr, v in lockers.items():
        if not isinstance(v, dict):
            continue
        detail.append({
            "address": addr,
            "locked_usd": _f(v.get("usdcLocked")),
            "unlock_date": (v.get("unlockDate") or v.get("unlock_date")
                            or v.get("unlockTime")),
        })
    detail.sort(key=lambda r: -(r["locked_usd"] or 0))
    out["lockers_detail"] = detail[:10]
    # Other tokens by the same creator, when RugCheck reports them.
    ct = d.get("creatorTokens") or d.get("tokensCreated")
    if isinstance(ct, list):
        out["creator_tokens"] = ct[:10]
    total_liq = _f(d.get("totalMarketLiquidity"))
    out["locked_usd"] = round(locked, 2)
    out["total_liquidity_usd"] = total_liq
    out["lockers_count"] = len(lockers)
    if total_liq:
        out["locked_pct"] = round(locked / total_liq * 100, 2)
    out["score"] = d.get("score")
    out["score_normalised"] = d.get("score_normalised")
    out["risks"] = [r.get("name") for r in (d.get("risks") or [])
                    if isinstance(r, dict) and r.get("name")]
    out["rugged"] = bool(d.get("rugged"))
    # Creator + insider data ride on the same free RugCheck report —
    # no extra API call. Creator balance and insider holdings are
    # measured against the token's raw supply from the same report.
    tok = d.get("token") or {}
    supply_raw = _f(tok.get("supply"))
    out["creator"] = d.get("creator")
    cbal = _f(d.get("creatorBalance"))
    if cbal is not None and supply_raw:
        out["creator_pct"] = round(cbal / supply_raw * 100, 4)
    nets = []
    for n in (d.get("insiderNetworks") or []):
        if not isinstance(n, dict):
            continue
        hold = _f(n.get("currentHolding"))
        nets.append({
            "size": n.get("size"),
            "active_accounts": n.get("activeAccounts"),
            "holding_pct": (round(hold / supply_raw * 100, 2)
                            if hold is not None and supply_raw else None),
        })
    out["insider_networks"] = nets
    out["graph_insiders"] = d.get("graphInsidersDetected")
    rc_holders = []
    for h in (d.get("topHolders") or []):
        if isinstance(h, dict):
            rc_holders.append({"address": h.get("address"),
                               "pct": _f(h.get("pct")),
                               "insider": bool(h.get("insider"))})
    out["top_holders_rc"] = rc_holders
    out["insider_addresses"] = [h["address"] for h in rc_holders
                                if h["insider"]]
    ka = d.get("knownAccounts") or {}
    out["known_accounts"] = {a: (v or {}).get("name")
                             for a, v in ka.items()
                             if isinstance(v, dict) and v.get("name")}
    out["available"] = True
    return out


def fetch_sell_quote(mint, price_usd, decimals):
    """Sell simulation: READ-ONLY Jupiter quote, token -> wSOL.

    Requests a quote to sell ~$1 worth of the token. No swap is built,
    signed or sent — the quote request alone proves whether an exit
    route exists. Uses api.jup.ag (Swap API v1): quote-api.jup.ag is
    unreachable from this VM (verified 3 Dec 2026, HTTP 000 while
    google.com returns 200). A "no route" answer is a real warning
    signal; a network failure is reported as "unavailable".
    """
    out = {"available": False, "out_sol": None, "price_impact_pct": None,
           "route_labels": [], "error": None}
    if not price_usd or decimals is None:
        out["error"] = "No live price/decimals to size the sell."
        return out
    try:
        amount = int((1.0 / price_usd) * (10 ** int(decimals)))
    except Exception:  # noqa: BLE001
        out["error"] = "Could not size the sell amount."
        return out
    if amount <= 0:
        out["error"] = "Could not size the sell amount."
        return out
    url = (f"https://api.jup.ag/swap/v1/quote?inputMint={mint}"
           f"&outputMint={WSOL_MINT}&amount={amount}&slippageBps=100")
    try:
        _, d = _http_json(url, dict(BROWSER_UA), timeout=15)
    except urllib.error.HTTPError as e:
        try:
            body = e.read().decode("utf-8", "replace")
        except Exception:  # noqa: BLE001
            body = ""
        if "route" in body.lower():
            out["error"] = "no-route"
        else:
            out["error"] = f"Jupiter quote HTTP {e.code}"
        return out
    except Exception as e:  # noqa: BLE001
        out["error"] = f"Jupiter quote failed: {e}"
        return out
    if d.get("outAmount") is None:
        out["error"] = "no-route"
        return out
    try:
        out["out_sol"] = int(d["outAmount"]) / 1e9
    except (TypeError, ValueError):
        out["error"] = "no-route"
        return out
    out["price_impact_pct"] = _f(d.get("priceImpactPct"))
    labels = []
    for leg in (d.get("routePlan") or []):
        info = leg.get("swapInfo") or {}
        if info.get("label"):
            labels.append(info["label"])
    out["route_labels"] = labels
    out["available"] = True
    return out


def fetch_new_pools(api_key, api_base):
    """Newest Solana pools from CoinGecko (for the 'Fresh on Solana'
    feed + hero ticker). Returns a list of {name, mint, symbol,
    image_url, price_usd, liquidity_usd, dex}; empty list on any
    failure — the feed just shows 'unavailable'. include=base_token
    makes the same call carry each token's logo/symbol, and the pool
    attributes carry base_token_price_usd."""
    if not api_key:
        return []
    try:
        _, data = _http_json(
            f"{api_base.rstrip('/')}/onchain/networks/solana/new_pools"
            f"?page=1&include=base_token",
            {"x-cg-pro-api-key": api_key, "Accept": "application/json"},
            timeout=15)
    except Exception:  # noqa: BLE001
        return []
    tokens = {}
    for inc in (data.get("included") or []):
        if isinstance(inc, dict) and inc.get("id"):
            tokens[inc["id"]] = inc.get("attributes") or {}
    out = []
    for p in (data.get("data") or [])[:10]:
        attrs = p.get("attributes") or {}
        rels = p.get("relationships") or {}
        base_tok = ((rels.get("base_token") or {}).get("data") or {}
                    ).get("id", "")
        mint = base_tok[7:] if base_tok.startswith("solana_") else base_tok
        dex = attrs.get("dex_id")
        if not dex and isinstance(attrs.get("dex"), dict):
            dex = attrs["dex"].get("id")
        # Market cap is usually null for brand-new pools; FDV is the
        # honest stand-in (same value while the full supply is out).
        mc = _f(attrs.get("market_cap_usd"))
        if mc is None:
            mc = _f(attrs.get("fdv_usd"))
        vol = attrs.get("volume_usd") or {}
        chg = attrs.get("price_change_percentage") or {}
        tok = tokens.get(base_tok) or {}
        img = tok.get("image_url")
        out.append({
            "name": attrs.get("name"),
            "mint": mint,
            "symbol": tok.get("symbol"),
            "image_url": img if isinstance(img, str)
                and img.startswith("https://") else None,
            "price_usd": _f(attrs.get("base_token_price_usd")),
            # Real % changes per window; the UI derives sparkline
            # points from these (price then = now / (1 + chg/100)).
            "price_changes": {k: _f(chg.get(k)) for k in
                              ("m5", "m15", "m30", "h1", "h6", "h24")},
            "liquidity_usd": _f(attrs.get("reserve_in_usd")),
            "market_cap_usd": mc,
            "volume_24h_usd": _f(vol.get("h24")),
            "change_24h_pct": _f(chg.get("h24")),
            "pool_created_at": attrs.get("pool_created_at"),
            "launchpad": ("pump.fun" if mint.endswith("pump") else None),
            "dex": dex,
        })
    return out


def fetch_sol_price(api_key, api_base):
    """Live SOL/USD from CoinGecko simple price (header pill).
    Returns {price_usd, change_24h_pct}; Nones on any failure."""
    out = {"price_usd": None, "change_24h_pct": None}
    if not api_key:
        return out
    try:
        _, data = _http_json(
            f"{api_base.rstrip('/')}/simple/price?ids=solana"
            f"&vs_currencies=usd&include_24hr_change=true",
            {"x-cg-pro-api-key": api_key, "Accept": "application/json"},
            timeout=10)
    except Exception:  # noqa: BLE001
        return out
    sol = (data or {}).get("solana") or {}
    out["price_usd"] = _f(sol.get("usd"))
    out["change_24h_pct"] = _f(sol.get("usd_24h_change"))
    return out

# ---------------------------------------------------------------- verdict
def verdict(market, onchain, lp_lock=None, sell_quote=None):
    """Rule-based verdict. Returns (verdict, score, checks, memo)."""
    score = 100
    checks = []  # {label, value, status: ok|warn|bad|info, source}

    def add(label, value, status, source):
        checks.append({"label": label, "value": value,
                       "status": status, "source": source, "penalty": 0})

    # --- on-chain checks (always available) ---
    if onchain.get("available"):
        if onchain["mint_authority"] is None:
            add("Mint authority", "Revoked", "ok", "Solana RPC")
        else:
            add("Mint authority", f"Live ({onchain['mint_authority'][:8]}…)",
                "bad", "Solana RPC")
            score -= 40; checks[-1]["penalty"] = 40
        if onchain["freeze_authority"] is None:
            add("Freeze authority", "Revoked", "ok", "Solana RPC")
        else:
            add("Freeze authority",
                f"Live ({onchain['freeze_authority'][:8]}…)", "bad",
                "Solana RPC")
            score -= 25; checks[-1]["penalty"] = 25
        top10 = onchain.get("top10_holder_pct")
        if top10 is not None:
            if top10 > 50:
                add("Top-10 holders", f"{top10}% of supply", "bad",
                    "Solana RPC")
                score -= 20; checks[-1]["penalty"] = 20
            elif top10 > 30:
                add("Top-10 holders", f"{top10}% of supply", "warn",
                    "Solana RPC")
                score -= 10; checks[-1]["penalty"] = 10
            else:
                add("Top-10 holders", f"{top10}% of supply", "ok",
                    "Solana RPC")
    else:
        add("On-chain checks", onchain.get("error") or "unavailable",
            "bad", "Solana RPC")
        score -= 50; checks[-1]["penalty"] = 50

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
                score -= 5; checks[-1]["penalty"] = 5
        if market.get("volume_24h_usd") is not None:
            vol = market["volume_24h_usd"]
            add("Volume 24h", f"${vol:,.0f}",
                "warn" if vol < 1_000 else "info", "CoinGecko API")
            if vol < 1_000:
                score -= 5; checks[-1]["penalty"] = 5
        pool = market.get("top_pool")
        if pool:
            liq = pool.get("liquidity_usd")
            if liq is not None:
                age = _age_label(pool.get("pool_created_at"))
                suffix = f" · this pool is {age} old" if age else ""
                val = (f"${liq:,.0f} "
                       f"({pool.get('name') or pool.get('dex')}){suffix}")
                if liq < 10_000:
                    add("Top pool liquidity", val, "bad", "CoinGecko API")
                    score -= 15; checks[-1]["penalty"] = 15
                elif liq < 50_000:
                    add("Top pool liquidity", val, "warn", "CoinGecko API")
                    score -= 5; checks[-1]["penalty"] = 5
                else:
                    add("Top pool liquidity", val, "ok", "CoinGecko API")
        # CoinGecko holder data, if the endpoint answered.
        cg_top10 = market.get("top10_holder_pct")
        if cg_top10 is not None and onchain.get("top10_holder_pct") is None:
            add("Top-10 holders (CoinGecko)", f"{cg_top10}%", "info",
                "CoinGecko API")
    else:
        add("Market data", market.get("error") or "unavailable", "warn",
            "CoinGecko API")

    # --- LP lock (RugCheck, best effort) ---
    if lp_lock:
        if lp_lock.get("available"):
            if lp_lock.get("rugged"):
                add("LP lock", "RugCheck flags this token as RUGGED",
                    "bad", "RugCheck")
                score -= 40; checks[-1]["penalty"] = 40
            else:
                lp_risks = [r for r in (lp_lock.get("risks") or [])
                            if any(k in r.lower() for k in
                                   ("lp", "liquidity", "lock", "unlock"))]
                locked = lp_lock.get("locked_usd")
                pct = lp_lock.get("locked_pct")
                total = lp_lock.get("total_liquidity_usd")
                if pct is not None and total:
                    val = (f"${locked:,.0f} locked ({pct}% of "
                           f"${total:,.0f} liquidity) · "
                           f"{lp_lock.get('lockers_count')} lockers")
                elif locked is not None:
                    val = (f"${locked:,.0f} locked · "
                           f"{lp_lock.get('lockers_count')} lockers")
                else:
                    val = "No locker data"
                if lp_risks:
                    add("LP lock",
                        f"{val} — RugCheck: {', '.join(lp_risks)}",
                        "warn", "RugCheck")
                    score -= 15; checks[-1]["penalty"] = 15
                else:
                    add("LP lock", val, "info", "RugCheck")
        else:
            add("LP lock", lp_lock.get("error") or "unavailable",
                "warn", "RugCheck")

    # --- creator holding + insider network (same RugCheck report) ---
    if lp_lock:
        if lp_lock.get("available"):
            creator = lp_lock.get("creator")
            cpct = lp_lock.get("creator_pct")
            if creator and cpct is not None:
                who = creator[:6] + "…" + creator[-4:]
                if cpct > 20:
                    add("Creator holding", f"{cpct:.2f}% · {who}",
                        "bad", "RugCheck")
                    score -= 15; checks[-1]["penalty"] = 15
                elif cpct >= 5:
                    add("Creator holding", f"{cpct:.2f}% · {who}",
                        "warn", "RugCheck")
                    score -= 5; checks[-1]["penalty"] = 5
                else:
                    add("Creator holding", f"{cpct:.2f}% · {who}",
                        "ok", "RugCheck")
            elif creator:
                add("Creator holding",
                    f"creator {creator[:6]}…{creator[-4:]} (balance n/a)",
                    "info", "RugCheck")
            else:
                add("Creator holding", "creator not reported",
                    "info", "RugCheck")
            nets = lp_lock.get("insider_networks") or []
            if nets:
                total_pct = sum(n.get("holding_pct") or 0 for n in nets)
                wallets = sum(n.get("size") or 0 for n in nets)
                val = (f"{wallets} linked wallets hold "
                       f"~{total_pct:.2f}% of supply")
                if total_pct > 20:
                    add("Insider network", val, "bad", "RugCheck")
                    score -= 10; checks[-1]["penalty"] = 10
                elif total_pct >= 5:
                    add("Insider network", val, "warn", "RugCheck")
                    score -= 5; checks[-1]["penalty"] = 5
                else:
                    add("Insider network", val, "ok", "RugCheck")
            else:
                add("Insider network",
                    "No linked insider network detected", "ok", "RugCheck")
        else:
            add("Creator holding", lp_lock.get("error") or "unavailable",
                "warn", "RugCheck")
            add("Insider network", lp_lock.get("error") or "unavailable",
                "warn", "RugCheck")

    # --- sell simulation (Jupiter quote, read-only) ---
    if sell_quote:
        if sell_quote.get("available"):
            impact = sell_quote.get("price_impact_pct")
            route = ", ".join(sell_quote.get("route_labels") or [])
            val = (f"Sell $1 → ~{sell_quote['out_sol']:.4f} SOL"
                   f" via {route or 'Jupiter'}")
            if impact is not None:
                val += f" (impact {impact:.2f}%)"
            add("Sell simulation", val, "ok", "Jupiter")
        elif sell_quote.get("error") == "no-route":
            add("Sell simulation",
                "No sell route on Jupiter — exit may be blocked",
                "bad", "Jupiter")
            score -= 10; checks[-1]["penalty"] = 10
        else:
            add("Sell simulation",
                sell_quote.get("error") or "unavailable",
                "warn", "Jupiter")

    score = max(0, min(100, score))
    if not market.get("available"):
        label = "PARTIAL"
    elif score >= 80:
        label = "REAL"
    elif score >= 50:
        label = "RISKY"
    else:
        label = "SKIP"

    # --- "Why this verdict" — plain-English reasons, each tied to a
    # live number above. A reason is omitted when its data is missing,
    # never fabricated. Order: liquidity, supply, holders, age.
    reasons = []

    def _pct_str(x):
        return f"{x:.2f}".rstrip("0").rstrip(".")

    pool = market.get("top_pool") if market.get("available") else None
    liq = pool.get("liquidity_usd") if pool else None
    if liq is not None:
        share = 500.0 / liq * 100
        share_txt = ("under 0.1%" if share < 0.1 else
                     f"{share:.1f}%" if share < 10 else f"{share:.0f}%")
        if liq >= 100_000:
            reasons.append({"title": "Deep liquidity",
                            "text": (f"${liq:,.0f} in the top pool — a $500 "
                                     f"trade is {share_txt} of it, so it "
                                     f"barely moves the price."),
                            "status": "ok"})
        elif liq >= 10_000:
            reasons.append({"title": "Modest liquidity",
                            "text": (f"${liq:,.0f} in the top pool — a $500 "
                                     f"trade is {share_txt} of it, so it can "
                                     f"move the price."),
                            "status": "warn"})
        else:
            reasons.append({"title": "Thin liquidity",
                            "text": (f"Only ${liq:,.0f} in the top pool — a "
                                     f"$500 trade is {share_txt} of it and "
                                     f"could move the price sharply."),
                            "status": "bad"})
    if onchain.get("available"):
        if onchain["mint_authority"] is None:
            reasons.append({"title": "Supply is fixed",
                            "text": "The mint authority is off, so nobody "
                                    "can create more of this token.",
                            "status": "ok"})
        else:
            reasons.append({"title": "Mint authority is live",
                            "text": "The issuer can still mint more tokens.",
                            "status": "bad"})
    top10 = (onchain.get("top10_holder_pct")
             if onchain.get("top10_holder_pct") is not None
             else market.get("top10_holder_pct"))
    if top10 is not None:
        if top10 <= 30:
            reasons.append({"title": "Spread out",
                            "text": (f"Top 10 hold {_pct_str(top10)}% — no "
                                     f"small group controls most of the "
                                     f"supply."),
                            "status": "ok"})
        elif top10 <= 50:
            reasons.append({"title": f"Top 10 hold {_pct_str(top10)}%",
                            "text": "A sizable share of the supply sits in "
                                    "a few wallets.",
                            "status": "warn"})
        else:
            reasons.append({"title": "Concentrated",
                            "text": (f"Top 10 hold {_pct_str(top10)}% — a "
                                     f"small group controls most of the "
                                     f"supply."),
                            "status": "bad"})
    oldest = (market.get("oldest_pool_created_at")
              if market.get("available") else None)
    age_days = _age_days(oldest)
    age_txt = _age_label(oldest)
    if age_days is not None and age_txt is not None:
        if age_days >= 365:
            reasons.append({"title": f"Oldest pool is {age_txt} old",
                            "text": "It has survived multiple market cycles.",
                            "status": "ok"})
        elif age_days >= 90:
            reasons.append({"title": f"Oldest pool is {age_txt} old",
                            "text": "A few months of trading behind it.",
                            "status": "ok"})
        elif age_days >= 7:
            reasons.append({"title": f"Oldest pool is only {age_txt} old",
                            "text": "Still early.",
                            "status": "warn"})
        else:
            reasons.append({"title": f"Oldest pool is just {age_txt} old",
                            "text": "Brand-new launch.",
                            "status": "bad"})

    memo = []
    flagged = [c["label"] for c in checks if c["status"] in ("bad", "warn")]
    if label == "REAL":
        if flagged:
            memo.append("Mostly clean: authorities revoked and a sell route "
                        "exists — but watch the flagged checks above: "
                        + ", ".join(flagged) + ".")
        else:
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
    return label, score, checks, memo, reasons


def check_token(mint, api_key, api_base, rpc_urls):
    """Full check for one mint address. Returns a JSON-able dict."""
    market = fetch_market(mint, api_key, api_base)
    onchain = fetch_onchain(mint, rpc_urls)
    # Best-effort extras in parallel (bounded, never fatal to the verdict).
    from concurrent.futures import ThreadPoolExecutor

    def _safe(fn, *args):
        try:
            return fn(*args)
        except Exception as e:  # noqa: BLE001
            return {"available": False, "error": str(e)}

    with ThreadPoolExecutor(max_workers=3) as ex:
        f_lp = ex.submit(_safe, fetch_lp_lock, mint)
        f_sell = ex.submit(_safe, fetch_sell_quote, mint,
                           market.get("price_usd"), onchain.get("decimals"))
        f_chart = ex.submit(_safe, fetch_chart,
                            market.get("coingecko_coin_id"), api_key,
                            api_base)
        lp_lock = f_lp.result()
        sell_quote = f_sell.result()
        chart = f_chart.result()
    label, score, checks, memo, reasons = verdict(market, onchain, lp_lock,
                                                 sell_quote)
    # Mark insider-linked holders + known-account names on the
    # CoinGecko top-10 list (data: same RugCheck report).
    holders = market.get("top_holders")
    if holders and lp_lock.get("available"):
        insiders = set(lp_lock.get("insider_addresses") or [])
        known = lp_lock.get("known_accounts") or {}
        for h in holders:
            h["insider"] = h.get("address") in insiders
            if not h.get("label") and h.get("address") in known:
                h["label"] = known[h["address"]]
    # "SHOW THE DATA" — the raw values behind the verdict, for the
    # collapsible panel. Only values actually fetched; None where a
    # source did not answer. The UI renders "unavailable" for those
    # and never invents a value. onchain_available matters: a null
    # mint authority means "revoked" ONLY when the RPC actually
    # answered — on an RPC failure the same null means "unknown".
    raw = {
        "onchain_available": bool(onchain.get("available")),
        "mint_authority": onchain.get("mint_authority"),
        "freeze_authority": onchain.get("freeze_authority"),
        "supply": onchain.get("supply"),
        "decimals": onchain.get("decimals"),
        "token_program": onchain.get("token_program"),
        "name": market.get("name"),
        "symbol": market.get("symbol"),
        "image_url": market.get("image_url"),
        "price_usd": market.get("price_usd"),
        "top_pool": market.get("top_pool"),
        "top10_holder_pct": (
            onchain.get("top10_holder_pct")
            if onchain.get("top10_holder_pct") is not None
            else market.get("top10_holder_pct")),
        "sources": ["CoinGecko Onchain API", "Solana RPC",
                    "RugCheck", "Jupiter"],
    }
    return {
        "mint": mint,
        "symbol": market.get("symbol"),
        "name": market.get("name"),
        "image_url": market.get("image_url"),
        "verdict": label,
        "score": score,
        "checks": checks,
        "memo": memo,
        "reasons": reasons,
        "raw": raw,
        "top_pool": market.get("top_pool"),
        "market_available": bool(market.get("available")),
        "onchain_available": bool(onchain.get("available")),
        "top_holders": holders,
        # RPC-sourced holder rows (getTokenLargestAccounts +
        # getTokenSupply). Often unavailable — see fetch_onchain note;
        # the UI falls back to top_holders (CoinGecko) when it is.
        "top_holders_rpc": onchain.get("top_holders_rpc"),
        "lp_lock": lp_lock,
        "sell_quote": sell_quote,
        "chart": chart,
        # Detail-screen data: real fields from the same responses,
        # None where a source did not answer. Display-only.
        "detail": {
            "price_usd": market.get("price_usd"),
            "price_changes": market.get("price_changes"),
            "market_cap_usd": market.get("market_cap_usd"),
            "fdv_usd": market.get("fdv_usd"),
            "volume_24h_usd": market.get("volume_24h_usd"),
            "volume_windows": market.get("volume_windows"),
            "transactions": market.get("transactions"),
            "total_reserve_usd": market.get("total_reserve_usd"),
            "pools": market.get("pools"),
            "oldest_pool_created_at": market.get("oldest_pool_created_at"),
        },
    }
