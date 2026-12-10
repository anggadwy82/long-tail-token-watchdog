/* Token Watchdog — Cloudflare Worker (classic service-worker format).
 * Serves the one-page UI (embedded assets, commit cef108d) + /api/check
 * reimplemented in JS with the SAME response shape as server.py/watchdog.py.
 * CoinGecko key comes from the Worker secret COINGECKO_API_KEY (never in code).
 */

const INDEX_HTML_B64 = "__INDEX_HTML_B64__";
const TAILWIND_CSS_B64 = "__TAILWIND_CSS_B64__";
const FONT_ARCHIVO_B64 = "__FONT_ARCHIVO_B64__";
const FONT_INTER_B64 = "__FONT_INTER_B64__";
const FONT_JETBRAINS_B64 = "__FONT_JETBRAINS_B64__";
const FONT_JAKARTA_B64 = "__FONT_JAKARTA_B64__";
const FAVICON_SVG_B64 = "__FAVICON_SVG_B64__";
const FAVICON_ICO_B64 = "__FAVICON_ICO_B64__";
// OG preview image (Godly Recent: social preview). Committed in assets/.
const OG_B64 = "__OG_B64__";
// Official data-source logos (committed in assets/source-logos/).
const LOGO_COINGECKO_B64 = "__LOGO_COINGECKO_B64__";
const LOGO_SOLANA_B64 = "__LOGO_SOLANA_B64__";
const LOGO_RUGCHECK_B64 = "__LOGO_RUGCHECK_B64__";
const LOGO_JUPITER_B64 = "__LOGO_JUPITER_B64__";
const LOGO_RAYDIUM_B64 = "__LOGO_RAYDIUM_B64__";
// Official big-token logos for the transparent cover decoration.
const TOKEN_SOL_B64 = "__TOKEN_SOL_B64__";
const TOKEN_BONK_B64 = "__TOKEN_BONK_B64__";
const TOKEN_JUP_B64 = "__TOKEN_JUP_B64__";
const TOKEN_USDC_B64 = "__TOKEN_USDC_B64__";
const TOKEN_WIF_B64 = "__TOKEN_WIF_B64__";
const TOKEN_POPCAT_B64 = "__TOKEN_POPCAT_B64__";
const TOKEN_PYTH_B64 = "__TOKEN_PYTH_B64__";
const TOKEN_RAY_B64 = "__TOKEN_RAY_B64__";

const CG_BASE = "https://pro-api.coingecko.com/api/v3";
const RPC_URLS = [
  "https://solana-rpc.publicnode.com",
  "https://api.mainnet-beta.solana.com",
];
const RPC_UA = "token-watchdog/0.1";
const BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36";
const WSOL_MINT = "So11111111111111111111111111111111111111112";
const USDC_MINT = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v";
// Output-token decimals, for exact base-unit <-> human conversion.
// SOL is 9 (lamports), USDC is 6. Never floats for on-chain amounts.
const OUTPUT_DECIMALS = { [WSOL_MINT]: 9, [USDC_MINT]: 6 };
const MINT_RE = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/;

function b64decode(b64) {
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return bytes;
}
function b64decodeText(b64) {
  return new TextDecoder().decode(b64decode(b64));
}

function _f(v) {
  if (v === null || v === undefined || v === "") return null;
  const n = Number(v);
  return Number.isNaN(n) ? null : n;
}
function round2(x) { return Math.round(x * 100) / 100; }
function round4(x) { return Math.round(x * 10000) / 10000; }
function fmtInt(n) { return "$" + Math.round(n).toLocaleString("en-US"); }
function fmtPrice(p) {
  if (p === null || p === undefined) return "—";
  if (p >= 1) return "$" + p.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  if (p >= 0.01) return "$" + p.toLocaleString("en-US", { minimumFractionDigits: 4, maximumFractionDigits: 4 });
  return "$" + p.toFixed(10).replace(/0+$/, "").replace(/\.$/, "");
}

/* Age in days of an ISO timestamp, or null when missing, unparseable
 * or in the future — never invents an age. */
function ageDays(iso) {
  if (!iso) return null;
  const ms = Date.parse(iso);
  if (Number.isNaN(ms)) return null;
  const days = (Date.now() - ms) / 86400000;
  return days >= 0 ? days : null;
}
/* Human pool age ('3.9 years', '7 months', '12 days', '5 hours'). */
function ageLabel(iso) {
  const days = ageDays(iso);
  if (days === null) return null;
  if (days >= 365) return (days / 365.25).toFixed(1) + " years";
  if (days >= 30) {
    const m = Math.round(days / 30.44);
    return m + " month" + (m !== 1 ? "s" : "");
  }
  if (days >= 1) {
    const d = Math.round(days);
    return d + " day" + (d !== 1 ? "s" : "");
  }
  const h = Math.max(1, Math.round(days * 24));
  return h + " hour" + (h !== 1 ? "s" : "");
}

/* Day-7 pool survival by venue — Launchpad Survival Study snapshot,
 * 3 Dec 2026 15:00 UTC, 1,888 Solana pools (CoinGecko Onchain API).
 * DATED snapshot numbers, NOT live data — always shown with the
 * snapshot date + source. Keyed by CoinGecko dex id. */
const VENUE_SURVIVAL_DAY7 = {
  pumpswap: { venue: "PumpSwap", rate: 20.4, alive: 31, total: 152 },
  raydium: { venue: "Raydium", rate: 9.1, alive: 1, total: 11 },
  "pump-fun": { venue: "Pump.fun", rate: 6.3, alive: 64, total: 1014 },
  "meteora-dbc": { venue: "Meteora DBC", rate: 4.8, alive: 1, total: 21 },
  "raydium-launchlab": { venue: "Raydium Launchlab", rate: 4.3, alive: 1, total: 23 },
  "meteora-damm-v2": { venue: "Meteora DAMM V2", rate: 0.0, alive: 0, total: 140 },
};
const VENUE_SURVIVAL_SNAPSHOT = "2026-12-03";
const VENUE_SURVIVAL_SOURCE_URL = "https://longtail-launchpad-survival.vercel.app/";

/* Alive / weak / dead label for one pool, per the Launchpad Survival
 * Study definitions: Alive = reserve >= $1,000 AND >= 1 trade in 24h;
 * Weak = reserve $100–$1,000, or >= $1,000 with zero trades in 24h;
 * Dead = reserve < $100. 'unknown' when either input is missing —
 * never guessed. */
function poolSurvival(reserveUsd, trades24h) {
  if (reserveUsd === null || reserveUsd === undefined ||
      trades24h === null || trades24h === undefined)
    return { status: "unknown", reserve_usd: reserveUsd ?? null, trades_24h: trades24h ?? null };
  let status;
  if (reserveUsd >= 1000 && trades24h >= 1) status = "alive";
  else if (reserveUsd < 100) status = "dead";
  else status = "weak";
  return { status, reserve_usd: reserveUsd, trades_24h: trades24h };
}
/* Day-7 survival rate for a CoinGecko dex id, or null when the venue
 * was not in the study's table. */
function venueSurvival(dexId) {
  const row = VENUE_SURVIVAL_DAY7[dexId || ""];
  if (!row) return null;
  return { venue: row.venue, rate: row.rate, alive: row.alive, total: row.total,
    snapshot: VENUE_SURVIVAL_SNAPSHOT, source_url: VENUE_SURVIVAL_SOURCE_URL };
}

async function httpJson(url, headers, timeoutMs) {
  const res = await fetch(url, { headers, signal: AbortSignal.timeout(timeoutMs || 20000) });
  if (!res.ok) {
    const e = new Error("HTTP " + res.status);
    e.status = res.status;
    try { e.body = await res.text(); } catch (_) { e.body = ""; }
    throw e;
  }
  return res.json();
}

async function rpcCall(rpcUrl, method, params) {
  const res = await fetch(rpcUrl, {
    method: "POST",
    headers: { "Content-Type": "application/json", "User-Agent": RPC_UA },
    body: JSON.stringify({ jsonrpc: "2.0", id: 1, method, params }),
    signal: AbortSignal.timeout(20000),
  });
  return res.json();
}

async function rpcFirst(method, params, rpcUrls) {
  let lastErr = null;
  for (const url of rpcUrls) {
    try {
      const res = await rpcCall(url, method, params);
      if (res && res.error) { lastErr = res.error; continue; }
      return res ? res.result : undefined;
    } catch (e) { lastErr = e; }
  }
  // lastErr can be an RPC error object — stringify it properly instead
  // of "[object Object]" so the failure is diagnosable.
  const detail = lastErr && lastErr.message ? lastErr.message
    : (lastErr && typeof lastErr === "object" ? JSON.stringify(lastErr) : String(lastErr));
  throw new Error("Solana RPC failed on all endpoints: " + detail);
}

/* ---------------------------------------------------------------- market */
async function fetchMarket(mint, apiKey, apiBase) {
  const out = { available: false, error: null, price_usd: null, change_24h_pct: null,
    market_cap_usd: null, volume_24h_usd: null, top_pool: null,
    top10_holder_pct: null, top_holders: null, coingecko_coin_id: null,
    symbol: null, name: null, image_url: null, oldest_pool_created_at: null,
    // Detail-screen data (same responses, fields previously discarded).
    fdv_usd: null, total_reserve_usd: null, price_changes: null,
    volume_windows: null, transactions: null, pools: null };
  if (!apiKey) {
    out.error = "No CoinGecko API key configured. Claim the free Analyst key via the hackathon access form (see README) and set COINGECKO_API_KEY.";
    return out;
  }
  const headers = { "x-cg-pro-api-key": apiKey, "Accept": "application/json" };
  const base = apiBase.replace(/\/+$/, "");
  try {
    const tok = await httpJson(base + "/onchain/networks/solana/tokens/" + mint, headers);
    const attrs = ((tok || {}).data || {}).attributes || {};
    out.price_usd = _f(attrs.price_usd);
    out.market_cap_usd = _f(attrs.market_cap_usd);
    out.fdv_usd = _f(attrs.fdv_usd);
    out.total_reserve_usd = _f(attrs.total_reserve_in_usd);
    const vol = attrs.volume_usd || {};
    out.volume_24h_usd = _f(vol.h24);
    out.coingecko_coin_id = attrs.coingecko_coin_id || null;
    out.symbol = attrs.symbol || null;
    out.name = attrs.name || null;
    // Official token logo (CoinGecko onchain image_url); null when the
    // token has no logo — the UI hides the <img> entirely then.
    out.image_url = attrs.image_url || null;
    out.available = true;
  } catch (e) {
    out.error = e.status ? ("CoinGecko token endpoint HTTP " + e.status)
                         : ("CoinGecko token endpoint failed: " + e.message);
    return out;
  }
  try {
    const pools = await httpJson(base + "/onchain/networks/solana/tokens/" + mint + "/pools?page=1", headers);
    const plist = (pools || {}).data || [];
    if (plist.length) {
      const p0 = plist[0];
      const p = p0.attributes || {};
      const poolId = p0.id || "";
      // Dex id lives in relationships, NOT attributes (verified
      // 5 Dec 2026: attributes has no dex key). Fall back to
      // attributes for endpoints that do carry it.
      let dex = (((p0.relationships || {}).dex || {}).data || {}).id || null;
      if (!dex) {
        dex = p.dex_id || null;
        if (!dex && p.dex && typeof p.dex === "object") dex = p.dex.id || null;
        else if (!dex) dex = p.dex || null;
      }
      // 24h trade count for the survival label (buys + sells).
      const txns = p.transactions || {};
      const h24 = txns.h24 || {};
      let trades24h = null;
      if (h24.buys !== null && h24.buys !== undefined ||
          h24.sells !== null && h24.sells !== undefined)
        trades24h = (h24.buys || 0) + (h24.sells || 0);
      const reserve = _f(p.reserve_in_usd);
      out.top_pool = {
        name: p.name || null,
        dex,
        liquidity_usd: reserve,
        pool_address: poolId.startsWith("solana_") ? poolId.slice(7) : poolId,
        pool_created_at: p.pool_created_at ?? null,
        trades_24h: trades24h,
        survival: poolSurvival(reserve, trades24h),
        venue_survival: venueSurvival(dex),
      };
      // Detail-screen fields from the same pool response.
      const chg = p.price_change_percentage || {};
      out.price_changes = {};
      for (const k of ["m5", "m15", "m30", "h1", "h6", "h24"])
        out.price_changes[k] = _f(chg[k]);
      out.change_24h_pct = out.price_changes.h24;
      const pvol = p.volume_usd || {};
      out.volume_windows = {};
      for (const k of ["m5", "m15", "m30", "h1", "h6", "h24"])
        out.volume_windows[k] = _f(pvol[k]);
      out.transactions = {};
      for (const k of ["m5", "m15", "m30", "h1", "h6", "h24"]) {
        const w = txns[k] || {};
        out.transactions[k] = { buys: w.buys ?? null, sells: w.sells ?? null,
          buyers: w.buyers ?? null, sellers: w.sellers ?? null };
      }
      if (out.fdv_usd === null) out.fdv_usd = _f(p.fdv_usd);
      // Pool list for the liquidity screen (display-only).
      out.pools = plist.slice(0, 8).map(q0 => {
        const q = q0.attributes || {};
        const qid = q0.id || "";
        const qdex = (((q0.relationships || {}).dex || {}).data || {}).id
          || q.dex_id || null;
        const qtx = (q.transactions || {}).h24 || {};
        let qtrades = null;
        if (qtx.buys !== null && qtx.buys !== undefined ||
            qtx.sells !== null && qtx.sells !== undefined)
          qtrades = (qtx.buys || 0) + (qtx.sells || 0);
        return { name: q.name || null, dex: qdex,
          pool_address: qid.startsWith("solana_") ? qid.slice(7) : qid,
          liquidity_usd: _f(q.reserve_in_usd),
          volume_24h_usd: _f((q.volume_usd || {}).h24),
          trades_24h: qtrades, buys_24h: qtx.buys ?? null,
          sells_24h: qtx.sells ?? null,
          pool_created_at: q.pool_created_at ?? null,
          change_24h_pct: _f((q.price_change_percentage || {}).h24) };
      });
      // Oldest pool among the returned top pools (page 1, 20 rows).
      // CoinGecko sorts this list by liquidity, so this is the oldest
      // of the biggest pools — never invented when dates are missing.
      const created = plist.map(q => (q.attributes || {}).pool_created_at).filter(Boolean);
      if (created.length) out.oldest_pool_created_at = created.sort()[0];
    }
  } catch (_) { /* pool data is optional */ }
  try {
    const holders = await httpJson(base + "/onchain/networks/solana/tokens/" + mint + "/top_holders", headers);
    const hlist = (((holders || {}).data || {}).attributes || {}).holders || [];
    const rows = [];
    for (const h of hlist.slice(0, 10)) {
      rows.push({ rank: h.rank ?? null, address: h.address ?? null,
        label: h.label ?? null,
        // Human-readable token amount as returned by CoinGecko
        // (NOT raw base units — the RPC rows carry raw units
        // instead; the UI formats each source accordingly).
        amount: h.amount ?? null,
        pct: _f(h.percentage), value_usd: _f(h.value) });
    }
    if (rows.length) {
      out.top_holders = rows;
      const total = rows.reduce((s, r) => s + (r.pct || 0), 0);
      out.top10_holder_pct = total ? round2(total) : null;
    }
  } catch (_) { /* holder data is optional */ }
  return out;
}

/* --------------------------------------------------------------- on-chain */
async function fetchOnchain(mint, rpcUrls) {
  const out = { available: false, error: null, mint_authority: null,
    freeze_authority: null, supply: null, decimals: null, token_program: null, top10_holder_pct: null,
    top_holders_rpc: { available: false, holders: [], top10_pct: null, error: null } };
  try {
    const val = await rpcFirst("getAccountInfo", [mint, { encoding: "jsonParsed" }], rpcUrls);
    const acct = (val || {}).value;
    if (!acct) { out.error = "Mint account not found on Solana mainnet."; return out; }
    const info = acct.data.parsed.info;
    out.mint_authority = info.mintAuthority ?? null;
    out.freeze_authority = info.freezeAuthority ?? null;
    out.supply = info.supply ?? null;
    out.decimals = info.decimals ?? null;
    // Owner of the mint account = the token program it lives under
    // (SPL Token or Token-2022). Raw value only — the UI labels the
    // two known programs, never guesses anything else.
    out.token_program = acct.owner ?? null;
    out.available = true;
  } catch (e) {
    out.error = "Solana RPC failed: " + e.message;
    return out;
  }
  // Holder concentration from the chain itself (keyless fallback).
  // NOTE (5 Dec 2026, verified live): publicnode BLOCKS
  // getTokenLargestAccounts/getTokenSupply on its free tier
  // ("Indexed requests require a personal token"), and mainnet-beta
  // 429s the call persistently from both this VM's and Cloudflare's
  // egress — so top_holders_rpc is often unavailable and the UI falls
  // back to the CoinGecko top_holders rows (same check, labelled
  // with their source). The rows below are still attempted first on
  // every check: if an endpoint ever answers, RPC data wins.
  try {
    const val = await rpcFirst("getTokenLargestAccounts", [mint], rpcUrls);
    const accounts = (val || {}).value || [];
    const supply = out.supply ? parseFloat(out.supply) : 0;
    if (accounts.length && supply > 0) {
      const rows = accounts.slice(0, 10).map(a => ({
        address: a.address ?? null,
        // Raw base units; the UI formats them with the mint decimals.
        amount: a.amount ?? null,
        pct: round2(parseFloat(a.amount || 0) / supply * 100),
      }));
      out.top_holders_rpc = { available: true, holders: rows,
        top10_pct: round2(rows.reduce((s, r) => s + (r.pct || 0), 0)),
        error: null };
      const top10 = accounts.slice(0, 10).reduce((s, a) => s + parseFloat(a.amount || 0), 0);
      out.top10_holder_pct = round2(top10 / supply * 100);
    }
  } catch (e) {
    out.top_holders_rpc = { available: false, holders: [],
      top10_pct: null, error: String(e && e.message ? e.message : e) };
  }
  return out;
}

/* ----------------------------------------------------------------- extras */
async function fetchChart(coinId, apiKey, apiBase) {
  const out = { available: false, points: [], change_24h_pct: null, error: null };
  if (!coinId || !apiKey) { out.error = "No CoinGecko coin id for this token."; return out; }
  try {
    const data = await httpJson(apiBase.replace(/\/+$/, "") + "/coins/" + coinId + "/market_chart?vs_currency=usd&days=1",
      { "x-cg-pro-api-key": apiKey, "Accept": "application/json" }, 15000);
    const prices = data.prices || [];
    if (prices.length < 2) { out.error = "Not enough price points."; return out; }
    const step = Math.max(1, Math.floor(prices.length / 48));
    const pts = [];
    for (let i = 0; i < prices.length; i += step) pts.push([prices[i][0], prices[i][1]]);
    const last = prices[prices.length - 1];
    if (pts[pts.length - 1] !== last) pts.push(last);
    out.points = pts;
    const first = prices[0][1], lastP = prices[prices.length - 1][1];
    if (first) out.change_24h_pct = round2((lastP - first) / first * 100);
    out.available = true;
  } catch (e) {
    out.error = e.status ? ("CoinGecko market_chart HTTP " + e.status)
                         : ("CoinGecko market_chart failed: " + e.message);
  }
  return out;
}

async function fetchLpLock(mint) {
  const out = { available: false, locked_usd: null, total_liquidity_usd: null,
    locked_pct: null, lockers_count: 0, score: null, score_normalised: null,
    risks: [], rugged: false, error: null, creator: null, creator_pct: null,
    insider_networks: [], graph_insiders: null, insider_addresses: [],
    known_accounts: {}, top_holders_rc: [], lockers_detail: [],
    creator_tokens: null };
  let d;
  try {
    d = await httpJson("https://api.rugcheck.xyz/v1/tokens/" + mint + "/report",
      { "User-Agent": BROWSER_UA, "Accept": "application/json" }, 15000);
  } catch (e) {
    out.error = e.status ? ("RugCheck HTTP " + e.status) : ("RugCheck failed: " + e.message);
    return out;
  }
  const lockers = d.lockers || {};
  let locked = 0;
  for (const v of Object.values(lockers)) {
    if (v && typeof v === "object") locked += parseFloat(v.usdcLocked || 0) || 0;
  }
  // Per-locker detail for the LP lock screen; missing values stay null.
  const lockerDetail = [];
  for (const [addr, v] of Object.entries(lockers)) {
    if (!v || typeof v !== "object") continue;
    lockerDetail.push({ address: addr, locked_usd: _f(v.usdcLocked),
      unlock_date: v.unlockDate || v.unlock_date || v.unlockTime || null });
  }
  lockerDetail.sort((a, b) => (b.locked_usd || 0) - (a.locked_usd || 0));
  out.lockers_detail = lockerDetail.slice(0, 10);
  const ct = d.creatorTokens || d.tokensCreated;
  if (Array.isArray(ct)) out.creator_tokens = ct.slice(0, 10);
  const totalLiq = _f(d.totalMarketLiquidity);
  out.locked_usd = Math.round(locked * 100) / 100;
  out.total_liquidity_usd = totalLiq;
  out.lockers_count = Object.keys(lockers).length;
  if (totalLiq) out.locked_pct = round2(locked / totalLiq * 100);
  out.score = d.score ?? null;
  out.score_normalised = d.score_normalised ?? null;
  out.risks = (d.risks || []).filter(r => r && typeof r === "object" && r.name).map(r => r.name);
  out.rugged = !!d.rugged;
  const tok = d.token || {};
  const supplyRaw = _f(tok.supply);
  out.creator = d.creator ?? null;
  const cbal = _f(d.creatorBalance);
  if (cbal !== null && supplyRaw) out.creator_pct = round4(cbal / supplyRaw * 100);
  const nets = [];
  for (const n of (d.insiderNetworks || [])) {
    if (!n || typeof n !== "object") continue;
    const hold = _f(n.currentHolding);
    nets.push({ size: n.size ?? null, active_accounts: n.activeAccounts ?? null,
      holding_pct: (hold !== null && supplyRaw) ? round2(hold / supplyRaw * 100) : null });
  }
  out.insider_networks = nets;
  out.graph_insiders = d.graphInsidersDetected ?? null;
  const rcHolders = [];
  for (const h of (d.topHolders || [])) {
    if (h && typeof h === "object") {
      rcHolders.push({ address: h.address ?? null, pct: _f(h.pct), insider: !!h.insider });
    }
  }
  out.top_holders_rc = rcHolders;
  out.insider_addresses = rcHolders.filter(h => h.insider).map(h => h.address);
  const ka = d.knownAccounts || {};
  const known = {};
  for (const [a, v] of Object.entries(ka)) {
    if (v && typeof v === "object" && v.name) known[a] = v.name;
  }
  out.known_accounts = known;
  out.available = true;
  return out;
}

/* Exact human amount -> base units (BigInt). Decimal string math
 * only — never float, so 0.1 BONK with 5 decimals is exactly 10000
 * units. Extra fractional digits are truncated, never rounded up. */
function humanToBaseUnits(amountStr, decimals) {
  const m = /^(\d+)(?:\.(\d+))?$/.exec(String(amountStr || "").trim());
  if (!m) return null;
  let frac = m[2] || "";
  if (frac.length > decimals) frac = frac.slice(0, decimals);
  frac = frac.padEnd(decimals, "0");
  try {
    const v = BigInt(m[1] + frac);
    return v > 0n && v <= 1000000000000000000000000n ? v : null;
  } catch (_) { return null; }
}
/* Exact base units -> human decimal string, trailing zeros trimmed.
 * No floats. */
function baseUnitsToHuman(raw, decimals) {
  let s = String(raw);
  if (!/^\d+$/.test(s)) return null;
  if (decimals === 0) return s;
  s = s.padStart(decimals + 1, "0");
  const whole = s.slice(0, -decimals);
  const frac = s.slice(-decimals).replace(/0+$/, "");
  return frac ? whole + "." + frac : whole;
}

/* Interactive sell simulation: a REAL Jupiter quote for an arbitrary
 * sell size. Read-only — no swap is built, signed or sent. Uses
 * api.jup.ag (Swap API v1): quote-api.jup.ag is unreachable from the
 * VM (verified 3 Dec 2026 and again 5 Dec, HTTP 000), while
 * api.jup.ag answers 200 with the same quote shape. Never raises,
 * never invents a quote — no route / network failure is reported
 * as such. */
async function fetchQuote(mint, amountHuman, outputMint, slippageBps, rpcUrls, decimalsIn) {
  const out = { available: false, error: null, mint,
    input_amount: null, input_amount_raw: null, output_mint: outputMint,
    output_amount: null, output_amount_raw: null, min_received: null,
    min_received_raw: null, price_impact_pct: null,
    slippage_bps: slippageBps, route: [], route_labels: [] };
  if (!(outputMint in OUTPUT_DECIMALS)) {
    out.error = "Output token must be SOL or USDC.";
    return out;
  }
  let bps = parseInt(slippageBps, 10);
  if (Number.isNaN(bps)) bps = 100;
  bps = Math.max(1, Math.min(5000, bps));
  out.slippage_bps = bps;
  // Decimals come from the chain itself (one RPC call) unless the
  // caller already knows them (the UI passes them from the check).
  // Without them the amount cannot be converted exactly — report
  // unavailable.
  let decimals = decimalsIn;
  if (decimals === null || decimals === undefined) {
    try {
      const val = await rpcFirst("getAccountInfo", [mint, { encoding: "jsonParsed" }], rpcUrls);
      const acct = (val || {}).value;
      if (!acct) { out.error = "Mint account not found on Solana mainnet."; return out; }
      decimals = acct.data.parsed.info.decimals;
    } catch (e) {
      out.error = "Solana RPC did not answer (" + (e && e.message ? e.message : e) + ") — decimals unknown.";
      return out;
    }
  }
  decimals = parseInt(decimals, 10);
  if (Number.isNaN(decimals) || decimals < 0 || decimals > 18) {
    out.error = "Token decimals unknown.";
    return out;
  }
  const amountRaw = humanToBaseUnits(amountHuman, decimals);
  if (amountRaw === null) {
    out.error = "Invalid sell amount — enter a positive number (at most the token's decimals of precision).";
    return out;
  }
  out.input_amount = String(amountHuman).trim();
  out.input_amount_raw = amountRaw.toString();
  const url = "https://api.jup.ag/swap/v1/quote?inputMint=" + mint +
    "&outputMint=" + outputMint + "&amount=" + amountRaw.toString() +
    "&slippageBps=" + bps;
  let d;
  try {
    d = await httpJson(url, { "User-Agent": BROWSER_UA, "Accept": "application/json" }, 15000);
  } catch (e) {
    if (e.status) {
      const body = (e.body || "").toLowerCase();
      out.error = body.includes("route") ? "no-route" : ("Jupiter quote HTTP " + e.status);
    } else {
      out.error = "Jupiter quote failed: " + e.message;
    }
    return out;
  }
  if (d.outAmount === null || d.outAmount === undefined) { out.error = "no-route"; return out; }
  const outDecimals = OUTPUT_DECIMALS[outputMint];
  out.output_amount_raw = String(d.outAmount);
  out.output_amount = baseUnitsToHuman(d.outAmount, outDecimals);
  if (d.otherAmountThreshold !== null && d.otherAmountThreshold !== undefined) {
    out.min_received_raw = String(d.otherAmountThreshold);
    out.min_received = baseUnitsToHuman(d.otherAmountThreshold, outDecimals);
  }
  out.price_impact_pct = _f(d.priceImpactPct);
  const legs = [];
  const labels = [];
  for (const leg of (d.routePlan || [])) {
    const info = leg.swapInfo || {};
    legs.push({ label: info.label ?? null, input_mint: info.inputMint ?? null,
      output_mint: info.outputMint ?? null, percent: leg.percent ?? null });
    if (info.label && !labels.includes(info.label)) labels.push(info.label);
  }
  out.route = legs;
  out.route_labels = labels;
  out.available = true;
  return out;
}

async function fetchSellQuote(mint, priceUsd, decimals) {
  const out = { available: false, out_sol: null, price_impact_pct: null, route_labels: [], error: null };
  if (!priceUsd || decimals === null || decimals === undefined) {
    out.error = "No live price/decimals to size the sell.";
    return out;
  }
  let amount;
  try { amount = Math.trunc((1.0 / priceUsd) * (10 ** parseInt(decimals, 10))); } catch (_) { amount = 0; }
  if (!amount || amount <= 0) { out.error = "Could not size the sell amount."; return out; }
  const url = "https://api.jup.ag/swap/v1/quote?inputMint=" + mint +
    "&outputMint=" + WSOL_MINT + "&amount=" + amount + "&slippageBps=100";
  let d;
  try {
    d = await httpJson(url, { "User-Agent": BROWSER_UA, "Accept": "application/json" }, 15000);
  } catch (e) {
    if (e.status) {
      const body = (e.body || "").toLowerCase();
      out.error = body.includes("route") ? "no-route" : ("Jupiter quote HTTP " + e.status);
    } else {
      out.error = "Jupiter quote failed: " + e.message;
    }
    return out;
  }
  if (d.outAmount === null || d.outAmount === undefined) { out.error = "no-route"; return out; }
  const outAmt = Number(d.outAmount);
  if (Number.isNaN(outAmt)) { out.error = "no-route"; return out; }
  out.out_sol = outAmt / 1e9;
  out.price_impact_pct = _f(d.priceImpactPct);
  const labels = [];
  for (const leg of (d.routePlan || [])) {
    const info = leg.swapInfo || {};
    if (info.label) labels.push(info.label);
  }
  out.route_labels = labels;
  out.available = true;
  return out;
}

async function fetchNewPools(apiKey, apiBase) {
  if (!apiKey) return [];
  let data;
  try {
    data = await httpJson(apiBase.replace(/\/+$/, "") + "/onchain/networks/solana/new_pools?page=1&include=base_token",
      { "x-cg-pro-api-key": apiKey, "Accept": "application/json" }, 15000);
  } catch (_) { return []; }
  const tokens = {};
  for (const inc of ((data || {}).included || [])) {
    if (inc && inc.id) tokens[inc.id] = inc.attributes || {};
  }
  const out = [];
  for (const p of ((data || {}).data || []).slice(0, 10)) {
    const attrs = p.attributes || {};
    const rels = p.relationships || {};
    const baseTok = (((rels.base_token || {}).data || {}).id) || "";
    const mint = baseTok.startsWith("solana_") ? baseTok.slice(7) : baseTok;
    let dex = attrs.dex_id || null;
    if (!dex && attrs.dex && typeof attrs.dex === "object") dex = attrs.dex.id || null;
    let mc = _f(attrs.market_cap_usd);
    if (mc === null) mc = _f(attrs.fdv_usd);
    const vol = attrs.volume_usd || {};
    const chg = attrs.price_change_percentage || {};
    const tok = tokens[baseTok] || {};
    const img = typeof tok.image_url === "string" && tok.image_url.startsWith("https://")
      ? tok.image_url : null;
    out.push({ name: attrs.name ?? null, mint, symbol: tok.symbol ?? null,
      image_url: img, price_usd: _f(attrs.base_token_price_usd),
      price_changes: { m5: _f(chg.m5), m15: _f(chg.m15), m30: _f(chg.m30),
        h1: _f(chg.h1), h6: _f(chg.h6), h24: _f(chg.h24) },
      liquidity_usd: _f(attrs.reserve_in_usd),
      market_cap_usd: mc, volume_24h_usd: _f(vol.h24), change_24h_pct: _f(chg.h24),
      pool_created_at: attrs.pool_created_at ?? null,
      launchpad: mint.endsWith("pump") ? "pump.fun" : null, dex });
  }
  // Enrich missing logos from CoinGecko's per-token endpoint — the same
  // source the verdict card uses (fetchMarket). The new_pools LIST often
  // has image_url null for 1-minute-old pools while the per-token lookup
  // already has the image. Applies to every mint, not just pump.fun.
  // Fail-silent: a 404 (token dropped from CoinGecko) or a rate limit
  // leaves image_url null and the frontend falls back to the letter
  // avatar, so Fresh never breaks.
  const cgHeaders = { "x-cg-pro-api-key": apiKey, "Accept": "application/json" };
  const cgBase = apiBase.replace(/\/+$/, "");
  const noLogo = out.filter(p => !p.image_url && p.mint);
  if (noLogo.length > 0) {
    await Promise.all(noLogo.map(async (p) => {
      try {
        const tok = await httpJson(cgBase + "/onchain/networks/solana/tokens/" + p.mint,
          cgHeaders, 4000);
        const attrs = ((tok || {}).data || {}).attributes || {};
        const img = typeof attrs.image_url === "string" && attrs.image_url.startsWith("https://")
          ? attrs.image_url : null;
        if (img) p.image_url = img;
      } catch (_) { /* leave null; letter fallback */ }
    }));
  }
  // Fallback for pump.fun mints still missing a logo: pump.fun's own
  // metadata. Often blocked from datacenter IPs (HTTP 530), so this is
  // best-effort only; fail-silent as above.
  const missing = out.filter(p => !p.image_url && p.mint && p.mint.endsWith("pump"));
  if (missing.length > 0) {
    await Promise.all(missing.map(async (p) => {
      try {
        const coin = await httpJson("https://frontend-api.pump.fun/coins/" + p.mint,
          { "Accept": "application/json", "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36" }, 4000);
        const uri = coin && typeof coin.image_uri === "string" ? coin.image_uri : null;
        if (uri && uri.startsWith("https://")) p.image_url = uri;
      } catch (_) { /* leave null; letter fallback */ }
    }));
  }
  return out;
}

async function fetchSolPrice(apiKey, apiBase) {
  const out = { price_usd: null, change_24h_pct: null };
  if (!apiKey) return out;
  try {
    const data = await httpJson(apiBase.replace(/\/+$/, "") +
      "/simple/price?ids=solana&vs_currencies=usd&include_24hr_change=true",
      { "x-cg-pro-api-key": apiKey, "Accept": "application/json" }, 10000);
    const sol = (data || {}).solana || {};
    out.price_usd = _f(sol.usd);
    out.change_24h_pct = _f(sol.usd_24h_change);
  } catch (_) { /* honest nulls */ }
  return out;
}

/* ---------------------------------------------------------------- verdict */
function verdict(market, onchain, lpLock, sellQuote) {
  let score = 100;
  const checks = [];
  const add = (label, value, status, source) => checks.push({ label, value, status, source, penalty: 0 });

  if (onchain.available) {
    if (onchain.mint_authority === null || onchain.mint_authority === undefined) {
      add("Mint authority", "Revoked", "ok", "Solana RPC");
    } else {
      add("Mint authority", "Live (" + onchain.mint_authority.slice(0, 8) + "…)", "bad", "Solana RPC");
      score -= 40; checks[checks.length - 1].penalty = 40;
    }
    if (onchain.freeze_authority === null || onchain.freeze_authority === undefined) {
      add("Freeze authority", "Revoked", "ok", "Solana RPC");
    } else {
      add("Freeze authority", "Live (" + onchain.freeze_authority.slice(0, 8) + "…)", "bad", "Solana RPC");
      score -= 25; checks[checks.length - 1].penalty = 25;
    }
    const top10 = onchain.top10_holder_pct;
    if (top10 !== null && top10 !== undefined) {
      if (top10 > 50) { add("Top-10 holders", top10 + "% of supply", "bad", "Solana RPC"); score -= 20; checks[checks.length - 1].penalty = 20; }
      else if (top10 > 30) { add("Top-10 holders", top10 + "% of supply", "warn", "Solana RPC"); score -= 10; checks[checks.length - 1].penalty = 10; }
      else { add("Top-10 holders", top10 + "% of supply", "ok", "Solana RPC"); }
    }
  } else {
    add("On-chain checks", onchain.error || "unavailable", "bad", "Solana RPC");
    score -= 50; checks[checks.length - 1].penalty = 50;
  }

  if (market.available) {
    if (market.price_usd !== null && market.price_usd !== undefined)
      add("Price (USD)", fmtPrice(market.price_usd), "info", "CoinGecko API");
    if (market.market_cap_usd !== null && market.market_cap_usd !== undefined) {
      const mc = market.market_cap_usd;
      add("Market cap", fmtInt(mc), mc < 10000 ? "warn" : "info", "CoinGecko API");
      if (mc < 10000) { score -= 5; checks[checks.length - 1].penalty = 5; }
    }
    if (market.volume_24h_usd !== null && market.volume_24h_usd !== undefined) {
      const vol = market.volume_24h_usd;
      add("Volume 24h", fmtInt(vol), vol < 1000 ? "warn" : "info", "CoinGecko API");
      if (vol < 1000) { score -= 5; checks[checks.length - 1].penalty = 5; }
    }
    const pool = market.top_pool;
    if (pool) {
      const liq = pool.liquidity_usd;
      if (liq !== null && liq !== undefined) {
        const age = ageLabel(pool.pool_created_at);
        const suffix = age ? " · this pool is " + age + " old" : "";
        const val = fmtInt(liq) + " (" + (pool.name || pool.dex) + ")" + suffix;
        if (liq < 10000) { add("Top pool liquidity", val, "bad", "CoinGecko API"); score -= 15; checks[checks.length - 1].penalty = 15; }
        else if (liq < 50000) { add("Top pool liquidity", val, "warn", "CoinGecko API"); score -= 5; checks[checks.length - 1].penalty = 5; }
        else { add("Top pool liquidity", val, "ok", "CoinGecko API"); }
      }
    }
    const cgTop10 = market.top10_holder_pct;
    if (cgTop10 !== null && cgTop10 !== undefined && (onchain.top10_holder_pct === null || onchain.top10_holder_pct === undefined))
      add("Top-10 holders (CoinGecko)", cgTop10 + "%", "info", "CoinGecko API");
  } else {
    add("Market data", market.error || "unavailable", "warn", "CoinGecko API");
  }

  if (lpLock) {
    if (lpLock.available) {
      if (lpLock.rugged) {
        add("LP lock", "RugCheck flags this token as RUGGED", "bad", "RugCheck");
        score -= 40; checks[checks.length - 1].penalty = 40;
      } else {
        const lpRisks = (lpLock.risks || []).filter(r =>
          ["lp", "liquidity", "lock", "unlock"].some(k => r.toLowerCase().includes(k)));
        const locked = lpLock.locked_usd;
        const pct = lpLock.locked_pct;
        const total = lpLock.total_liquidity_usd;
        let val;
        if (pct !== null && pct !== undefined && total)
          val = fmtInt(locked) + " locked (" + pct + "% of " + fmtInt(total) + " liquidity) · " + lpLock.lockers_count + " lockers";
        else if (locked !== null && locked !== undefined)
          val = fmtInt(locked) + " locked · " + lpLock.lockers_count + " lockers";
        else
          val = "No locker data";
        if (lpRisks.length) {
          add("LP lock", val + " — RugCheck: " + lpRisks.join(", "), "warn", "RugCheck");
          score -= 15; checks[checks.length - 1].penalty = 15;
        } else {
          add("LP lock", val, "info", "RugCheck");
        }
      }
    } else {
      add("LP lock", lpLock.error || "unavailable", "warn", "RugCheck");
    }
  }

  if (lpLock) {
    if (lpLock.available) {
      const creator = lpLock.creator;
      const cpct = lpLock.creator_pct;
      if (creator && cpct !== null && cpct !== undefined) {
        const who = creator.slice(0, 6) + "…" + creator.slice(-4);
        if (cpct > 20) { add("Creator holding", cpct.toFixed(2) + "% · " + who, "bad", "RugCheck"); score -= 15; checks[checks.length - 1].penalty = 15; }
        else if (cpct >= 5) { add("Creator holding", cpct.toFixed(2) + "% · " + who, "warn", "RugCheck"); score -= 5; checks[checks.length - 1].penalty = 5; }
        else { add("Creator holding", cpct.toFixed(2) + "% · " + who, "ok", "RugCheck"); }
      } else if (creator) {
        add("Creator holding", "creator " + creator.slice(0, 6) + "…" + creator.slice(-4) + " (balance n/a)", "info", "RugCheck");
      } else {
        add("Creator holding", "creator not reported", "info", "RugCheck");
      }
      const nets = lpLock.insider_networks || [];
      if (nets.length) {
        const totalPct = nets.reduce((s, n) => s + (n.holding_pct || 0), 0);
        const wallets = nets.reduce((s, n) => s + (n.size || 0), 0);
        const val = wallets + " linked wallets hold ~" + totalPct.toFixed(2) + "% of supply";
        if (totalPct > 20) { add("Insider network", val, "bad", "RugCheck"); score -= 10; checks[checks.length - 1].penalty = 10; }
        else if (totalPct >= 5) { add("Insider network", val, "warn", "RugCheck"); score -= 5; checks[checks.length - 1].penalty = 5; }
        else { add("Insider network", val, "ok", "RugCheck"); }
      } else {
        add("Insider network", "No linked insider network detected", "ok", "RugCheck");
      }
    } else {
      add("Creator holding", lpLock.error || "unavailable", "warn", "RugCheck");
      add("Insider network", lpLock.error || "unavailable", "warn", "RugCheck");
    }
  }

  if (sellQuote) {
    if (sellQuote.available) {
      const impact = sellQuote.price_impact_pct;
      const route = (sellQuote.route_labels || []).join(", ");
      let val = "Sell $1 → ~" + sellQuote.out_sol.toFixed(4) + " SOL via " + (route || "Jupiter");
      if (impact !== null && impact !== undefined) val += " (impact " + impact.toFixed(2) + "%)";
      add("Sell simulation", val, "ok", "Jupiter");
    } else if (sellQuote.error === "no-route") {
      add("Sell simulation", "No sell route on Jupiter — exit may be blocked", "bad", "Jupiter");
      score -= 10; checks[checks.length - 1].penalty = 10;
    } else {
      add("Sell simulation", sellQuote.error || "unavailable", "warn", "Jupiter");
    }
  }

  score = Math.max(0, Math.min(100, score));
  let label;
  if (!market.available) label = "PARTIAL";
  else if (score >= 80) label = "REAL";
  else if (score >= 50) label = "RISKY";
  else label = "SKIP";

  // "Why this verdict" — plain-English reasons, each tied to a live
  // number above. A reason is omitted when its data is missing, never
  // fabricated. Order: liquidity, supply, holders, age.
  const reasons = [];
  const pctStr = x => parseFloat(x.toFixed(2)).toString();
  const poolR = market.available ? market.top_pool : null;
  const liq = poolR ? poolR.liquidity_usd : null;
  if (liq !== null && liq !== undefined) {
    const share = 500.0 / liq * 100;
    const shareTxt = share < 0.1 ? "under 0.1%" : (share < 10 ? share.toFixed(1) + "%" : Math.round(share) + "%");
    if (liq >= 100000) {
      reasons.push({ title: "Deep liquidity",
        text: fmtInt(liq) + " in the top pool — a $500 trade is " + shareTxt + " of it, so it barely moves the price.",
        status: "ok" });
    } else if (liq >= 10000) {
      reasons.push({ title: "Modest liquidity",
        text: fmtInt(liq) + " in the top pool — a $500 trade is " + shareTxt + " of it, so it can move the price.",
        status: "warn" });
    } else {
      reasons.push({ title: "Thin liquidity",
        text: "Only " + fmtInt(liq) + " in the top pool — a $500 trade is " + shareTxt + " of it and could move the price sharply.",
        status: "bad" });
    }
  }
  if (onchain.available) {
    if (onchain.mint_authority === null || onchain.mint_authority === undefined) {
      reasons.push({ title: "Supply is fixed",
        text: "The mint authority is off, so nobody can create more of this token.",
        status: "ok" });
    } else {
      reasons.push({ title: "Mint authority is live",
        text: "The issuer can still mint more tokens.",
        status: "bad" });
    }
  }
  const top10 = (onchain.top10_holder_pct !== null && onchain.top10_holder_pct !== undefined)
    ? onchain.top10_holder_pct : market.top10_holder_pct;
  if (top10 !== null && top10 !== undefined) {
    if (top10 <= 30) {
      reasons.push({ title: "Spread out",
        text: "Top 10 hold " + pctStr(top10) + "% — no small group controls most of the supply.",
        status: "ok" });
    } else if (top10 <= 50) {
      reasons.push({ title: "Top 10 hold " + pctStr(top10) + "%",
        text: "A sizable share of the supply sits in a few wallets.",
        status: "warn" });
    } else {
      reasons.push({ title: "Concentrated",
        text: "Top 10 hold " + pctStr(top10) + "% — a small group controls most of the supply.",
        status: "bad" });
    }
  }
  const oldest = market.available ? market.oldest_pool_created_at : null;
  const ageD = ageDays(oldest);
  const ageT = ageLabel(oldest);
  if (ageD !== null && ageT !== null) {
    if (ageD >= 365) {
      reasons.push({ title: "Oldest pool is " + ageT + " old",
        text: "It has survived multiple market cycles.",
        status: "ok" });
    } else if (ageD >= 90) {
      reasons.push({ title: "Oldest pool is " + ageT + " old",
        text: "A few months of trading behind it.",
        status: "ok" });
    } else if (ageD >= 7) {
      reasons.push({ title: "Oldest pool is only " + ageT + " old",
        text: "Still early.",
        status: "warn" });
    } else {
      reasons.push({ title: "Oldest pool is just " + ageT + " old",
        text: "Brand-new launch.",
        status: "bad" });
    }
  }

  const memo = [];
  const flagged = checks.filter(c => c.status === "bad" || c.status === "warn").map(c => c.label);
  if (label === "REAL") {
    if (flagged.length)
      memo.push("Mostly clean: authorities revoked and a sell route exists — but watch the flagged checks above: " + flagged.join(", ") + ".");
    else
      memo.push("No red flags found: authorities revoked, holders spread out, real liquidity.");
  } else if (label === "RISKY") {
    memo.push("Usable with caution: at least one material risk — see the flagged checks above.");
  } else if (label === "SKIP") {
    memo.push("Too many red flags: the issuer can still mint or freeze, or the market is too thin to exit safely.");
  } else {
    memo.push("On-chain checks ran, but market data is missing (no CoinGecko API key). Verdict is on-chain only — claim the free Analyst key to complete it.");
  }
  return [label, score, checks, memo, reasons];
}

async function safe(fn) {
  try { return await fn(); }
  catch (e) { return { available: false, error: String(e && e.message ? e.message : e) }; }
}

async function checkToken(mint, apiKey, apiBase, rpcUrls) {
  const market = await fetchMarket(mint, apiKey, apiBase);
  const onchain = await fetchOnchain(mint, rpcUrls);
  const [lpLock, sellQuote, chart] = await Promise.all([
    safe(() => fetchLpLock(mint)),
    safe(() => fetchSellQuote(mint, market.price_usd, onchain.decimals)),
    safe(() => fetchChart(market.coingecko_coin_id, apiKey, apiBase)),
  ]);
  const [label, score, checks, memo, reasons] = verdict(market, onchain, lpLock, sellQuote);
  const holders = market.top_holders;
  if (holders && lpLock.available) {
    const insiders = new Set(lpLock.insider_addresses || []);
    const known = lpLock.known_accounts || {};
    for (const h of holders) {
      h.insider = insiders.has(h.address);
      if (!h.label && h.address && known[h.address]) h.label = known[h.address];
    }
  }
  // "SHOW THE DATA" — the raw values behind the verdict, for the
  // collapsible panel. Only values actually fetched; null where a
  // source did not answer. The UI renders "unavailable" for those
  // and never invents a value. onchain_available matters: a null
  // mint authority means "revoked" ONLY when the RPC actually
  // answered — on an RPC failure the same null means "unknown".
  const raw = {
    onchain_available: !!onchain.available,
    mint_authority: onchain.mint_authority ?? null,
    freeze_authority: onchain.freeze_authority ?? null,
    supply: onchain.supply ?? null,
    decimals: onchain.decimals ?? null,
    token_program: onchain.token_program ?? null,
    name: market.name ?? null,
    symbol: market.symbol ?? null,
    image_url: market.image_url ?? null,
    price_usd: market.price_usd ?? null,
    top_pool: market.top_pool ?? null,
    top10_holder_pct: (onchain.top10_holder_pct !== null && onchain.top10_holder_pct !== undefined)
      ? onchain.top10_holder_pct : (market.top10_holder_pct ?? null),
    sources: ["CoinGecko Onchain API", "Solana RPC", "RugCheck", "Jupiter"],
  };
  return { mint, symbol: market.symbol, name: market.name,
    image_url: market.image_url, verdict: label, score,
    checks, memo, reasons, raw, top_pool: market.top_pool,
    market_available: !!market.available,
    onchain_available: !!onchain.available, top_holders: holders,
    // RPC-sourced holder rows (getTokenLargestAccounts +
    // getTokenSupply). Often unavailable — see fetchOnchain note;
    // the UI falls back to top_holders (CoinGecko) when it is.
    top_holders_rpc: onchain.top_holders_rpc ?? null,
    lp_lock: lpLock, sell_quote: sellQuote, chart,
    // Detail-screen data: real fields, null where no answer.
    detail: { price_usd: market.price_usd ?? null,
      price_changes: market.price_changes ?? null,
      market_cap_usd: market.market_cap_usd ?? null,
      fdv_usd: market.fdv_usd ?? null,
      volume_24h_usd: market.volume_24h_usd ?? null,
      volume_windows: market.volume_windows ?? null,
      transactions: market.transactions ?? null,
      total_reserve_usd: market.total_reserve_usd ?? null,
      pools: market.pools ?? null,
      oldest_pool_created_at: market.oldest_pool_created_at ?? null } };
}

/* ------------------------------------------------------------------ router */
function jsonResp(obj, status) {
  return new Response(JSON.stringify(obj), {
    status: status || 200,
    headers: { "Content-Type": "application/json", "Cache-Control": "no-store" },
  });
}

async function handleRequest(request, env) {
  const url = new URL(request.url);
  const apiKey = (env && env.COINGECKO_API_KEY) ? env.COINGECKO_API_KEY
    : ((typeof COINGECKO_API_KEY !== "undefined" && COINGECKO_API_KEY) ? COINGECKO_API_KEY : "");
  const apiBase = (env && env.COINGECKO_API_BASE) ? env.COINGECKO_API_BASE
    : ((typeof COINGECKO_API_BASE !== "undefined" && COINGECKO_API_BASE) ? COINGECKO_API_BASE : CG_BASE);

  if (url.pathname === "/" || url.pathname === "/index.html") {
    return new Response(b64decode(INDEX_HTML_B64), {
      headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-cache" },
    });
  }
  if (url.pathname === "/static/tailwind.css") {
    return new Response(b64decode(TAILWIND_CSS_B64), {
      headers: { "Content-Type": "text/css; charset=utf-8", "Cache-Control": "public, max-age=3600" },
    });
  }
  if (url.pathname === "/fonts/Archivo-var.woff2") {
    return new Response(b64decode(FONT_ARCHIVO_B64), { headers: { "Content-Type": "font/woff2", "Cache-Control": "public, max-age=86400" } });
  }
  if (url.pathname === "/fonts/Inter-var.woff2") {
    return new Response(b64decode(FONT_INTER_B64), { headers: { "Content-Type": "font/woff2", "Cache-Control": "public, max-age=86400" } });
  }
  if (url.pathname === "/fonts/JetBrainsMono-var.woff2") {
    return new Response(b64decode(FONT_JETBRAINS_B64), { headers: { "Content-Type": "font/woff2", "Cache-Control": "public, max-age=86400" } });
  }
  if (url.pathname === "/fonts/PlusJakartaSans-var.woff2") {
    return new Response(b64decode(FONT_JAKARTA_B64), { headers: { "Content-Type": "font/woff2", "Cache-Control": "public, max-age=86400" } });
  }
  if (url.pathname === "/favicon.svg") {
    return new Response(b64decode(FAVICON_SVG_B64), {
      headers: { "Content-Type": "image/svg+xml", "Cache-Control": "public, max-age=86400" },
    });
  }
  if (url.pathname === "/favicon.ico") {
    return new Response(b64decode(FAVICON_ICO_B64), {
      headers: { "Content-Type": "image/x-icon", "Cache-Control": "public, max-age=86400" },
    });
  }
  if (url.pathname === "/assets/og-probols.png" || url.pathname === "/assets/og-probols-v2.png" || url.pathname === "/assets/og-probols-v7-grad.png" || url.pathname === "/assets/og-probols-v7-grad.jpg" || url.pathname === "/assets/og-probols-v8-purple.jpg") {
    // All paths serve OG v7 (2026-12-06, JPEG — the PNG was 492 KiB and
    // pushed the Worker script over the 1 MB limit; the JPEG is 78 KiB).
    // v1/v2 PNG files stay in the repo as backup.
    return new Response(b64decode(OG_B64), {
      headers: { "Content-Type": "image/jpeg", "Cache-Control": "public, max-age=86400" },
    });
  }
  const sourceLogos = {
    "/assets/source-logos/coingecko.svg": [LOGO_COINGECKO_B64, "image/svg+xml"],
    "/assets/source-logos/solana.png": [LOGO_SOLANA_B64, "image/png"],
    "/assets/source-logos/rugcheck.png": [LOGO_RUGCHECK_B64, "image/png"],
    "/assets/source-logos/jupiter.svg": [LOGO_JUPITER_B64, "image/svg+xml"],
    "/assets/source-logos/raydium.png": [LOGO_RAYDIUM_B64, "image/png"],
    "/assets/token-logos/sol.png": [TOKEN_SOL_B64, "image/png"],
    "/assets/token-logos/bonk.png": [TOKEN_BONK_B64, "image/png"],
    "/assets/token-logos/jup.png": [TOKEN_JUP_B64, "image/png"],
    "/assets/token-logos/usdc.png": [TOKEN_USDC_B64, "image/png"],
    "/assets/token-logos/wif.png": [TOKEN_WIF_B64, "image/png"],
    "/assets/token-logos/popcat.png": [TOKEN_POPCAT_B64, "image/png"],
    "/assets/token-logos/pyth.png": [TOKEN_PYTH_B64, "image/png"],
    "/assets/token-logos/ray.png": [TOKEN_RAY_B64, "image/png"],
  };
  if (sourceLogos[url.pathname]) {
    const [b64, ctype] = sourceLogos[url.pathname];
    return new Response(b64decode(b64), {
      headers: { "Content-Type": ctype, "Cache-Control": "public, max-age=86400" },
    });
  }
  if (url.pathname === "/api/check") {
    const mint = (url.searchParams.get("mint") || "").trim();
    if (!MINT_RE.test(mint)) {
      return jsonResp({ error: "Invalid Solana mint address (base58, 32-44 chars)." }, 400);
    }
    try {
      const result = await checkToken(mint, apiKey, apiBase, RPC_URLS);
      return jsonResp(result, 200);
    } catch (e) {
      return jsonResp({ error: String(e && e.message ? e.message : e) }, 502);
    }
  }
  if (url.pathname === "/api/quote") {
    // Interactive sell simulation — a real Jupiter quote for an
    // arbitrary sell size. Read-only: no swap is built, signed or
    // sent. Params: mint, amount (human tokens, e.g. 10000),
    // output=SOL|USDC, slippageBps (default 100 = 1%).
    const mint = (url.searchParams.get("mint") || "").trim();
    const amount = (url.searchParams.get("amount") || "").trim();
    const output = (url.searchParams.get("output") || "SOL").trim().toUpperCase();
    let slippageBps = parseInt(url.searchParams.get("slippageBps") || "100", 10);
    if (Number.isNaN(slippageBps)) slippageBps = 100;
    if (!MINT_RE.test(mint)) {
      return jsonResp({ available: false, error: "Invalid Solana mint address (base58, 32-44 chars)." }, 400);
    }
    if (!amount) {
      return jsonResp({ available: false, error: "Missing amount — how many tokens to sell?" }, 400);
    }
    const outputMint = output === "SOL" ? WSOL_MINT : (output === "USDC" ? USDC_MINT : null);
    if (!outputMint) {
      return jsonResp({ available: false, error: "Output must be SOL or USDC." }, 400);
    }
    // Optional decimals (the UI already knows them from the check) —
    // skips the extra RPC round-trip in fetchQuote.
    let decimals = parseInt(url.searchParams.get("decimals") || "", 10);
    if (Number.isNaN(decimals) || decimals < 0 || decimals > 18) decimals = null;
    try {
      const result = await fetchQuote(mint, amount, outputMint, slippageBps, RPC_URLS, decimals);
      return jsonResp(result, 200);
    } catch (e) {
      return jsonResp({ available: false, error: String(e && e.message ? e.message : e) }, 502);
    }
  }
  if (url.pathname === "/api/new-pools") {
    try {
      const pools = await fetchNewPools(apiKey, apiBase);
      return jsonResp({ pools }, 200);
    } catch (e) {
      return jsonResp({ error: String(e && e.message ? e.message : e) }, 502);
    }
  }
  if (url.pathname === "/api/sol-price") {
    try {
      return jsonResp(await fetchSolPrice(apiKey, apiBase), 200);
    } catch (e) {
      return jsonResp({ error: String(e && e.message ? e.message : e) }, 502);
    }
  }
  if (url.pathname === "/api/status") {
    return jsonResp({ coingecko_key_configured: !!apiKey, rpc_urls: RPC_URLS }, 200);
  }
  return jsonResp({ error: "not found" }, 404);
}

export default {
  async fetch(request, env) {
    return handleRequest(request, env);
  },
};
