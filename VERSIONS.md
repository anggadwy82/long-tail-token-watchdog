# Probols deployed versions

Production: https://probols.pages.dev (Cloudflare Pages, project `probols`).
Fallback Worker (untouched by Pages deploys): https://probols.sabilarosa420.workers.dev

Every Pages deployment keeps its own permanent URL, so the previous
version stays reachable after a new deploy. Do not delete old deployments.

## History

- **Pre-polish (5 Dec 2026)** — git tag `probols-pre-polish-20261205`
  (commit `a539624`). Workers fallback serves this era (`?v=2132`).
- **Perf pass (5 Dec 2026)** — commits up to `7061d07`, live at
  https://7fe6e767.probols.pages.dev (production deployment 5 Dec 19:12 UTC).
  CSS `?v=20261205-perf1`.
- **Noah polish (6 Dec 2026)** — commit `37128f8`, tag `probols-noah1-20261206`.
  CSS `?v=20261206-noah1`. Production deployment
  https://24235961.probols.pages.dev (6 Dec 13:02 WIB), live at
  https://probols.pages.dev. Previous version stays live at
  https://7fe6e767.probols.pages.dev.

- **OG image v2 (6 Dec 2026)** — commit `3a433c0`, tag `og-v2-20261206`.
  Fixes: headline lines now same size/weight (hierarchy by colour only),
  logo mark clean (no stray vertical bar), even vertical spacing.
  New file `assets/og-probols-v2.png` (1200×630, 88.857 byte); meta
  og:image + twitter:image point to it. Old `assets/og-probols.png`
  kept in repo as backup; both URL paths serve v2. Production
  deployment https://feea4ee3.probols.pages.dev (6 Dec 13:38 WIB),
  live at https://probols.pages.dev. Worker 837.306 byte (< 1 MB).

- **OG image v7 (6 Dec 2026)** — white/blue/cyan theme (second theme
  colours: sky-blue glows, teal→blue gradient headline, blue gradient
  verdict card with BONK 100/100 REAL, liquidity $173.604 from the live
  check). Stronger background gradients than v6. Meta og:image +
  twitter:image point to `assets/og-probols-v7-grad.png`; all three OG
  URL paths serve v7. v1/v2/v3/v4/v5/v6 files kept as backup.
  Verdict-card top bar fixed in the same commit: two-stop lime →
  violet gradient at full opacity, inset 14px each side as a pill —
  the old three-stop bar with a teal tail looked muddy and a
  full-width bar poked past the card's rounded top corners
  (overflow:hidden is not an option: the LIVE NOW badge sticks out
  above the card). CSS cache-bust `?v=20261206-og7`. Production
  deployment https://02b5e151.probols.pages.dev (6 Dec 13:52 WIB),
  live at https://probols.pages.dev — deployed with the new
  `deploy/pages_deploy.py` direct-upload script (no wrangler login
  needed; uses the registered Cloudflare API token via
  `custom.cloudflare`).
