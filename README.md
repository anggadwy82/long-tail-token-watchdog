# Probols 🔍

An AI agent that verifies a new Solana token before you buy. Paste a
token address; the agent gathers live market data and checks the chain
itself, then gives a verdict — **REAL / RISKY / SKIP** — with every number
traceable to its source.

Built for the **Long Tail hackathon** (CoinGecko API × Superteam, Solana,
1–15 Dec 2026), **AI Agents** track. Built from 1 Dec 2026 onwards — this
is a new project, not a re-skin of anything.

## The problem

Every day, hundreds of new tokens launch on Solana. Most free-mint and
early-token hunters check the same things by hand: is the price real, is
there liquidity to exit, can the issuer still mint more, can they freeze
my tokens, and do a few wallets own everything? Probols automates
that checklist into one verdict card.

## How it works

```
mint address
    ├─ CoinGecko API ── price, market cap, 24h volume, top DEX pool + liquidity,
    │                   top-10 holders (address + % + value), 24h price chart,
    │                   newest Solana pools ("Fresh on Solana" feed)
    ├─ Solana RPC ───── mint authority, freeze authority, supply, decimals,
    │                   top-10 holder share (getTokenLargestAccounts)
    ├─ RugCheck ─────── LP lockers (locked USD vs total liquidity), score + risks
    └─ Jupiter ───────── read-only sell quote ($1 → wSOL): proves an exit
                        route exists, no swap is ever built or sent
         │
         ▼
   rule-based verdict: REAL (≥80) · RISKY (50–79) · SKIP (<50)
   PARTIAL when no CoinGecko key is configured (on-chain data only)
```

### Verdict rules (transparent — no invented numbers)

| Check | Effect |
|---|---|
| Mint authority still live (issuer can print more) | −40 |
| Freeze authority still live (issuer can freeze your tokens) | −25 |
| Top-10 holders own > 50% of supply | −20 |
| Top-10 holders own 30–50% | −10 |
| Top pool liquidity < $10k | −15 |
| Top pool liquidity $10k–$50k | −5 |
| 24h volume < $1k | −5 |
| Market cap < $10k | −5 |
| RugCheck flags an LP/lock/liquidity risk | −15 |
| RugCheck flags the token as rugged | −40 |
| No sell route on Jupiter (exit may be blocked) | −10 |

Every deduction is shown on the verdict card with its source. The memo
under the verdict names any flagged checks when the verdict is REAL but
the score is below 100, so a "REAL 85" never claims "no red flags".

Note: issuer-controlled tokens (e.g. USDC, with live mint + freeze
authorities by design) score low on purpose — this tool is built for new
long-tail tokens, where live authorities are a red flag, not for rating
established stablecoins.

## How CoinGecko API is used

CoinGecko API is the market-data core of the product. For each token the
agent calls the onchain endpoints:

- `GET /onchain/networks/solana/tokens/{address}` — price, market cap,
  24h volume
- `GET /onchain/networks/solana/tokens/{address}/pools` — top DEX pool
  and its liquidity (the exit door)
- `GET /onchain/networks/solana/tokens/{address}/top_holders` — holder
  concentration: the actual top-10 list (address, % of supply, USD value).
  Note: the response nests the list under `data.attributes.holders`, not
  under `data` itself — the parser was fixed for this shape (3 Dec 2026).
- `GET /coins/{id}/market_chart?vs_currency=usd&days=1` — 24h price
  series for the sparkline. Used only when the token has a CoinGecko coin
  id; the onchain OHLCV endpoint
  (`/onchain/networks/solana/pools/{pool}/ohlcv`) returns **404 on the
  Analyst plan** (verified 3 Dec 2026, all parameter variants), so the
  chart shows "unavailable" for tokens without a coin id instead of
  inventing data.
- `GET /onchain/networks/solana/new_pools` — newest Solana pools for the
  "Fresh on Solana" feed (each row runs the verdict with one tap).

These endpoints need an API key — the public demo API answers 401 for
them (verified 3 Dec 2026). The hackathon's complimentary **Analyst**
plan key (500k calls, 500 RPM, free until 31 Dec) is the intended key.
Market data is attributed wherever it is shown ("Market data by
CoinGecko API").

## Other data sources (secondary — CoinGecko stays the market core)

- **RugCheck** (`api.rugcheck.xyz/v1/tokens/{mint}/report`, free, no key)
  — LP lockers: locked USD summed across lockers vs total market
  liquidity, locker count, score and risk names. Locked % alone never
  condemns a token (established tokens keep most LP unlocked by design);
  only an explicit LP risk or a rugged flag deducts score. Unreachable →
  "unavailable", never faked.
- **Jupiter** (`api.jup.ag/swap/v1/quote`, free, no key) — sell
  simulation: a read-only quote to sell ~$1 of the token for wSOL. It
  proves an exit route exists (output amount, route, price impact). No
  swap is built, signed or sent. Note: `quote-api.jup.ag` is unreachable
  from this VM (HTTP 000, verified 3 Dec 2026); the current
  `api.jup.ag` Swap API v1 is used instead.

## How Solana is used

Solana is the verification half: the agent reads the chain directly
through Solana RPC (keyless public endpoints), so the safety checks never
depend on any third-party indexer:

- `getAccountInfo` (jsonParsed) on the mint account — mint authority,
  freeze authority, supply, decimals
- `getTokenLargestAccounts` — top-10 holder share of supply

## Setup

```bash
# 1. Claim the free Analyst key (hackathon access form, closes 12 Dec 23:59 UTC):
#    https://tally.so/r/4arjxO
#    You'll need your Superteam Earn profile link. The key is emailed to you.

# 2. Configure (no real keys in the repo — ever):
cp .env.example .env
# edit .env and paste your COINGECKO_API_KEY

# 3. Build the frontend CSS (Tailwind v4, local CLI — no CDN):
#    edit src/input.css, then rebuild the committed static file:
./node_modules/.bin/tailwindcss -i ./src/input.css -o ./static/tailwind.css
#    (first time only: npm install -D @tailwindcss/cli)

# 4. Run (Python 3.10+, no dependencies — stdlib only):
python3 server.py
# open http://localhost:8000
```

Without a key the app still runs: the market section reports
"unavailable" and the verdict is computed from on-chain data only,
labelled **PARTIAL**.

## Screenshots

![Probols dashboard — dark theme (default), transparent token symbols, verdict chart](shots/probols-themefix-dashboard-dark-v5-20261205.png)
![Probols dashboard — white-blue theme via header toggle](shots/probols-themefix-dashboard-light-v5-20261205.png)
![Top-10 holders — wave (Gelombang) concentration view](shots/probols-theme-dark-holders-wave-v3-20261205.png)
![Top pool liquidity — full-screen menu detail](shots/probols-themefix-liquidity-dark-v5-20261205.png)

## Project

- Track: **AI Agents** — "Token due-diligence agent" (the track's own
  idea #1: give it a token address, it gathers price history, liquidity,
  holder concentration and security flags, then writes a short memo).
- Team: Angga Prahara ([@anggadwy82](https://x.com/anggadwy82)),
  [Superteam Earn](https://earn.superteam.fun/t/Nitroboy27)
- Submission: Long Tail hackathon, 15 Dec 2026 23:59 UTC
- Demo video: _TODO — max 3 min, Jupiter Lend v2.5 branded-spot style
  (5-act structure) + the combined 14-tools flow_

## License

MIT. Market data by CoinGecko API. This is a research tool, not
financial advice.
