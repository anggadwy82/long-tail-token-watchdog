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
- **Noah polish (6 Dec 2026)** — see commit `Polish: Noah design shortlist`
  below. CSS `?v=20261206-noah1`. Production deployment URL recorded after deploy.
