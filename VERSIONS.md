# Probols deployed versions

Production: https://probols.pages.dev (Cloudflare Pages, project `probols`).
Fallback Worker (untouched by Pages deploys): https://probols.sabilarosa420.workers.dev

Every Pages deployment keeps its own permanent URL, so the previous
version stays reachable after a new deploy. Do not delete old deployments.

## History

- **Cursor glow removed from hero (11 Dec 2026 ~13:18 WIB)** — user (screenshot live, kursor di hero): "di kursor itu ada cahaya yang putih itu apa ya" → setelah dijelaskan itu blob lavender pengikut kursor, user: "hilangin aja muse gpp biar kerasa efek asap nya ga ketutup sama putih putih itu". Dihapus dua gambar di #bg-interactive: blob lavender pengikut kursor (r=280, rgb 167,139,250, alpha 0.5 dark) + glow radial lembut di titik kursor (r=150, rgba 168,85,247 0.18). Aurora blob, bara jatuh (+angin kursor), fluid asap, dan tilt verdict TIDAK disentuh; tracking mouse tetap jalan (bara + fluid). Commit `bf2d70d`, CSS tidak berubah (tetap `?v=20261211-tilt`), deployment https://bf2a0117.probols.pages.dev, live di https://probols.pages.dev; Worker fallback also deployed. Tag rollback `pre-cursor-glow` → `5994b60`. Tes lokal (`~/workspace/local-chrome/test-glow-removed.mjs`): judul + #bg-interactive + #bg-fluid + kartu verdict ada, fluid 1280x800, 0 error JS (di luar 4x 404 /api + favicon lokal). Live verified by curl: 0 drawBlob(mouse.x / createRadialGradient(mouse, bg-fluid + TAU=90 tetap ada, Pages == Worker byte-identik.

- **Verdict tilt smoothing, no more stutter (11 Dec 2026 ~11:30 WIB)** — user: "gerakan kartu 3d verdict jadi agak kasar kenapa ya". Penyebab: sudut di-set mentah dari tiap mousemove DAN ada transisi CSS .18s di transform — tiap update me-restart transisi di tengah jalan, kartu ketinggalan kursor dan patah-patah; plus getBoundingClientRect() + repaint bayangan tiap event. Fix: tanpa transisi CSS (.tilt-on kini cuma marker JS); mousemove hanya set target sudut, loop requestAnimationFrame me-lerp sudut + bayangan ke target dengan easing berbasis waktu (konstanta ~90ms — rasanya sama di 30/60/120Hz); rect di-cache saat mouseenter; loop tidur saat sudah settle; saat kembali datar, inline style dibersihkan (kembali ke bayangan statis CSS). Commit `7c57592`, CSS `?v=20261211-tilt`, deployment https://0886a109.probols.pages.dev, live di https://probols.pages.dev; Worker fallback also deployed. Tag rollback `pre-tilt-smooth` → `a8b2c9f`. Tes lokal (`~/workspace/local-chrome/test-tilt-smooth.mjs`): transisi 0s; lompat ke 85%/15% naik halus 2.69→4.23→5.11→5.62→5.91→6.08→6.30° (target 6.3° tepat, tanpa overshoot); pergi turun halus 6.30→3.62→2.08→1.19→0.68→0.39→0.22→0.13→0.07→0.04→0.02 lalu inline style bersih; 0 error JS (di luar 4x 404 /api + favicon lokal). Catatan tes: headless rAF jalan ~8fps (jadi sampel berundak), tapi lerp berbasis waktu membuat konvergensi tetap benar dalam waktu dinding; titik 4px dari pojok kartu TIDAK kena hit-test karena border-radius — tes pakai titik interior. Video: shots/tilt-smooth-v2.mp4 (3 dtk, sweep).

- **Fluid cursor hero background replaces wave lines (11 Dec 2026 ~09:47 WIB)** — user: "gas pasang disini gantiin yang garis garis melengkung bergerak itu" (screenshot live hero). Wave lines v2 dihapus dari #bg-interactive (aurora blobs + falling embers + sparks tetap); WebGL fluid sim (Pavel Dobryakov MIT, tuning slow-mo ungu) jadi background hero lewat canvas baru #bg-fluid (fixed, transparan, aurora kelihatan di balik tinta). Tinta ngikutin kursor di mana saja (window mouse/touch listener, canvas pointer-events:none), klik = splash radial, auto-stir saat idle 3 dtk, reduced-motion = beku, tanpa WebGL sim di-skip (guard) dan situs tetap aurora + embers. Commit `57f389e`, CSS `?v=20261211-fluid`, deployment https://05e07f9d.probols.pages.dev, live di https://probols.pages.dev; Worker fallback also deployed. Tag rollback `pre-fluid-hero` → `e0dc2ca`. Bug kritis saat instal: tinta tidak muncul sama sekali di situs (hitam polos) padahal demo v3 jalan — penyebabnya warna awal pointer `[30,0,300]` (array) tapi splat() baca color.r/g/b → undefined → NaN ke dye texture → sim hitam permanen begitu kursor bergerak sebelum update warna pertama (~2 dtk di 60fps, jauh lebih lama di renderer lambat karena dt di-cap 1/60). Fix: warna awal jadi generateColor() (objek) di pointerPrototype + di sumber demo; diverifikasi tinta muncul jelas di atas aurora setelah 120 gerakan mouse sintetis + klik, 0 error JS. Tes lokal (`~/workspace/local-chrome/test-fluid-synth.mjs`): canvas 1440x900, WebGL2, resize ngikutin viewport (loop hidup), 0 error JS (di luar 4x 404 /api + favicon lokal). Live verified by curl: HTML 250.618 byte memuat bg-fluid + skrip fluid + ?v=20261211-fluid, 0 `var LINES`/`function lineY`, CSS live memuat #bg-fluid; Worker fallback bytes identik. Screenshot lokal: /tmp/fluid-test-synth.png (tinta magenta terang di atas aurora, garis-garis hilang).

- **Price trend dots round (10 Dec 2026 ~00:10 WIB)** — user: "titik bulat bulat itu kok kayak penyok ya" (screenshot grafik Price). Penyebab: svg trend pakai `preserveAspectRatio="none"` dengan viewBox 720x200 direntangkan selebar panel (~1450px di layar user) — skala horizontal ~2x, vertikal 1x — jadi `<circle r="4">` jadi elips datar 16x8px. Fix: titik digambar sebagai div HTML (9x9px, border-radius 50%, posisi % dari koordinat viewBox) di dalam wrapper relative setinggi 200px di atas svg; garis/area tetap di svg yang direntangkan (itu geometri grafik, aman); tooltip handler baca `data-x` bukan `cx`; titik terakhir tetap div terisi penuh yang selalu terlihat. Commit `4e42e99`, deployment https://757b83e9.probols.pages.dev, live di https://probols.pages.dev; Worker fallback also deployed. Tag rollback `pre-price-trend-dots` → `12fa0b9`. Tes lokal (test `~/workspace/local-chrome/test-price-trend-live2.mjs`): 7 titik, tooltip jalan (30m, +515.72% persis), 0 error JS (di luar 4x 404 /api lokal). Live verified by curl: kedua endpoint 200, div trend-pt + data-x handler + trend-last ada, 0 circle trend-pt lama, tilt-on + shadow + purple bars + orbit tetap ada, verdictGlare 0. Screenshot lokal: shots/price-trend-live.png (titik bulat sempurna). Catatan terkait: user sempat mengira model B yang terpasang di Fresh ("aku pilih a kok dipasang b") — dicek 00:06 WIB: B TIDAK pernah terpasang (0 `segbar` di live), yang live memang model A batang vertikal ungu (#a855f7, terakhir #d8b4fe, 7 rect) sesuai pilihan user; kemungkinan yang dilihat user adalah area chart Price (instal terpisah, sudah disetujui) atau bar likuiditas di baris Fresh.

- **Verdict card box-shadow Sedang, shadow only (10 Dec 2026 ~13:25 WIB)** — user: "pasang bayangan aja muse". HANYA bayangan: tanpa glow (border glow), tanpa kilau/glare; tilt 3D tetap. Commit `f560bd7`, CSS `?v=20261210-boxshadow`, deployment https://188e2a8c.probols.pages.dev, live di https://probols.pages.dev. Implementasi mengikuti demo yang disetujui (verdict-box-shadow-demo.html, level Sedang): statis `0 22px 48px rgba(0,0,0,.55), 0 11px 20px rgba(124,58,237,.25)` saat kartu diam; JS menggesernya berlawanan arah saat miring (baseY 22, blur 48/20, shift 1.8); kembali ke statis saat kursor pergi; touch/reduced-motion: kartu diam dengan bayangan statis. Tema live tetap hitam (bayangan hitam nyaris tak terlihat di atas hitam — komponen ungu yang kelihatan; itu sudah diketahui user dari demo putih). Tag rollback `pre-verdict-box-shadow` → `08aed23`. Tes lokal (headed Chrome Xvfb, test `~/workspace/local-chrome/box-shadow-live-test.mjs`): BONK API REAL 100 → UI 100/100 SCORE-MATCH, Flokimas API REAL 85 (−15 Top pool liquidity) → UI 85/100 SCORE-MATCH; diam: shadow statis Sedang; miring kanan-atas 7,58°/7,54° shadow −13,6px 8,4px 48px, kiri-bawah −7,42°/−7,44° shadow 13,4px 35,4px 48px; pergi: kembali statis; glareExists false di semua pembacaan; Watchlist tetap bisa diklik; footer orbit 8 tiles + slogan PASTE. PROBE. KNOW. tetap ada; Fresh pill/ticker tetap ada; 0 error JS (di luar ERR_TUNNEL_CONNECTION_FAILED dari proxy VM). Dua catatan tes (bukan regresi — diff hanya menyentuh kode tilt/shadow): scroll reveal terbaca opacity 0 di lingkungan Xvfb (kode reveal tidak disentuh; artefak yang sama sudah dicatat di ronde tilt-only), dan priceTrendGrad false sesudah cek polos karena area chart Price hanya dirender di dalam kartu detail on-demand, bukan sesudah cek biasa. Live verified by curl: HTML 200 refs ?v=20261210-boxshadow, 0 verdictGlare, autopsySkipBtn + reveal tetap ada; CSS live 0 .verdict-glare, .verdict.tilt-on memuat box-shadow, shadow statis ada; deployment URL 200. (API live saat verifikasi: BONK RISKY 50 karena Solana RPC gagal di semua endpoint saat itu — perilaku scoring lama, bukan efek perubahan ini; tes lokal dengan RPC menjawab: REAL 100.) Screenshot lokal: shots/box-shadow-bonk.png.

- **Fresh purple bar sparkline + Price trend area chart (10 Dec 2026 ~13:15 WIB)** — user picked Fresh model A purple ("yang 1 aja tapi warna ungu") and Price area chart in Gross Profit style, green up / red down ("yang price usdt ganti itu tapi tetep yang ijo naik yang merah turun"); gas'd "pasang ke web live" 12:31 WIB, installed after tilt-only was back live per user order 12:58 WIB ("setelah 3d balik kamu gas ya"). Commit `c14c470`, deployment https://4896232e.probols.pages.dev, live di https://probols.pages.dev; Worker fallback also deployed. Fresh: sparklineHtml renders purple bars (#a855f7, last bar #d8b4fe) from the same honest points, '—' when no data. Price (USD) detail: chronological area chart (24h ago → Now), gradient fill + smooth line + hover tooltip + window labels; green var(--color-real) up / #fb7185 down; no Estimated/Target lines (no data); tooltip shows price + % vs first valid point; dots hidden except hovered/last. Inline styles only — no CSS change, CSS stays ?v=20261210-tilt-only. Tag rollback `pre-fresh-bars-price-area` → `cd5e02b`. Tes lokal (test `~/workspace/local-chrome/test-fresh-bars.mjs`, `test-price-trend-live2.mjs`): 7 bars purple, 7 dots (only last visible), tooltip shows exact +515.72% (BALL$), down case red, empty fallback '—', 0 error JS (di luar 4x 404 /api lokal). Live verified by curl: both Pages + Worker serve trend-chart + Bar sparkline, tilt-on 7, verdictGlare 0, orbit 1. Screenshot lokal: shots/price-trend-live.png.

- **Verdict 3D tilt ONLY, no glare (10 Dec 2026 ~13:00 WIB)** — user: "tanpa kilau an deh kalo gtu 3d nya aja yang dipasang ulang". Keputusan akhir setelah koreksi berkali-kali: yang mengganggu HANYA glare fix (putih .55, keterangan banget); tilt + glare asli sebenarnya "gpp", tapi user memutuskan tanpa kilau sama sekali, tilt saja. Commit `1e4d949`, CSS `?v=20261210-tilt-only`, deployment https://6463c64c.probols.pages.dev, live di https://probols.pages.dev. Kartu miring maks 9° ngikutin kursor (pointer: fine, bukan reduced-motion), kembali tegak saat kursor pergi, touch diam; TIDAK ADA elemen #verdictGlare, CSS .verdict-glare, atau JS glare. tilt-on dipertahankan saat Bedah Skor swap className. Tag rollback `pre-tilt-only` → `b0c7a4f` (keadaan rollback tanpa tilt/glare). Tes lokal (headed Chrome Xvfb, test `~/workspace/local-chrome/tilt-only-test.mjs`): BONK API REAL 100 → UI 100/100 SCORE-MATCH, Flokimas API REAL 85 (−15 Top pool liquidity) → UI 85/100 SCORE-MATCH; tilt pojok kanan-atas 6,89°/7,43°, kiri-bawah −7,54°/−7,57°, kembali tegak saat pergi; glareExists false di semua pembacaan; Watchlist tetap bisa diklik; scroll reveal terkonfirmasi jalan (opacity 1 setelah scroll); footer orbit 8 tiles + slogan PASTE. PROBE. KNOW. tetap ada; 0 error JS (di luar ERR_TUNNEL_CONNECTION_FAILED dari proxy VM). Live verified by curl: HTML 200 refs ?v=20261210-tilt-only, 0 verdictGlare, autopsySkipBtn + reveal tetap ada; CSS live memuat .verdict.tilt-on dan 0 .verdict-glare; /api/check BONK REAL 100. Screenshot lokal: shots/tilt-only-bonk.png.

- **Rollback tilt+glare verdict (10 Dec 2026 ~12:34 WIB)** — user: "bakikin aja deh ngganggu ternyta" (balikin aja, ternyata mengganggu). Seluruh efek 3D tilt + kilau gradien dihapus dari kartu verdict, kartu kembali seperti sebelum efek itu dipasang. Dilakukan dengan revert tiga commit tilt (34ce85b glare fix, 8fbb76b preserve tilt-on, 39604ab tilt+glare) di atas HEAD saat itu — BUKAN checkout tag pre-verdict-3d-glare (746b1c0), karena checkout itu akan ikut membuang footer orbit (e3449ec) dan perubahan sparkline bar yang belum di-commit di working tree. Revert 39604ab sempat konflik hanya di baris ?v= (diselesaikan dengan memakai ?v= HEAD, lalu di-bump). Hasil akhir diverifikasi identik dengan 746b1c0 untuk area tilt (0 kemunculan verdictGlare/tilt-on/.verdict-glare di index.html, src/input.css, static/tailwind.css), sementara Bedah Skor (autopsySkipBtn) + scroll reveal + footer orbit tetap ada. CSS `?v=20261210-rollback-tilt`, deployment https://903132cb.probols.pages.dev, live di https://probols.pages.dev. Live verified by curl: HTML 200, 0 verdictGlare/tilt-on, refs ?v=20261210-rollback-tilt, autopsySkipBtn + reveal tetap ada; CSS live 0 .verdict-glare; /api/check BONK REAL 100. (Flokimas saat itu SKIP 35 karena Solana RPC gagal di semua endpoint — perilaku scoring lama, bukan efek rollback.)

- **Verdict glare fix (10 Dec 2026 ~12:30 WIB)** — commit `34ce85b`,
  tag `pre-glare-fix` (commit `e3449ec`) = versi sebelum perbaikan
  ini. User: "udah 3d tapi kilauannya gak ada" — tilt jalan, kilau
  tidak kelihatan. Penyebab terverifikasi di browser lokal: JS hidup
  (opacity 1, --gx/--gy benar, tilt 7,5°) tapi `.verdict > *`
  memberi `.verdict-glare` position:relative + z-index:1, sama seperti
  semua anak konten, dan karena glare ke-2 di DOM, konten menutupinya
  — screenshot sebelum perbaikan: kartu miring tanpa kilau sama sekali.
  Fix: glare dikecualikan dari selector itu, kembali ke
  position:absolute + z-index:2 (di atas konten z:1, di bawah
  .badge-live z:3, pointer-events:none), gradien dikuatkan (putih .55,
  ungu .35, radius 65%). Tes lokal: kilau kini terlihat jelas mengikuti
  kursor (screenshot glare-after-corner/center), teks tetap tajam,
  Watchlist tetap bisa diklik, BONK 100 + Flokimas 85 SCORE-MATCH,
  tilt maks 7,6° (≤9°). CSS `?v=20261210-glarefix`, deployment
  https://8b1f4a4a.probols.pages.dev, live di https://probols.pages.dev.
  Live verified by curl: HTML refs ?v=20261210-glarefix, served CSS
  memuat z-index:2 + gradient .55/.35, /api/check BONK REAL 100.
  Rollback: `git checkout pre-glare-fix` (atau tag
  `pre-verdict-3d-glare` → `746b1c0` untuk kembali ke sebelum tilt+kilau)
  lalu rebuild tailwind + deploy ulang.

- **Verdict card 3D tilt + glare (10 Dec 2026 ~10:15 WIB)** — commits
  `39604ab` + `8fbb76b`, tag `pre-verdict-3d-glare` (commit `746b1c0`) =
  versi sebelum tilt+kilau. Kartu verdict miring maks 9° mengikuti
  kursor (perspective di transform) dan kilau gradien putih-ungu
  mengikuti posisi kursor di dalam kartu, seperti pantulan cahaya di
  kartu mengkilap; kursor pergi: kartu kembali tegak, kilau memudar.
  Teks tetap tajam (kilau hanya overlay tipis, tanpa blur/filter).
  Desktop mouse only: gated on (pointer: fine) + bukan
  prefers-reduced-motion; touch / reduced-motion: kartu diam.
  Tilt memakai inline transform saja, jadi Bedah Skor (className
  swaps) dan scroll reveal tidak terganggu — `autopsyFinish` /
  `autopsyRun` kini mempertahankan class `tilt-on` saat swap
  (ditemukan saat tes: className swap menghapusnya).
  CSS `?v=20261210-3dglare`. Production deployment
  https://499f50d3.probols.pages.dev, live di https://probols.pages.dev.
  Verifikasi lokal (headed Chrome di Xvfb, pointer mouse sungguhan):
  BONK REAL 100 SCORE-MATCH, Flokimas REAL 85 SCORE-MATCH, tilt
  6,9°/7,4° pojok kanan-atas dan −7,6°/−7,6° kiri-bawah (maks 9°),
  kilau opacity 1 saat miring dan 0 saat tegak, Watchlist tetap bisa
  diklik, scroll reveal jalan, 0 error JS dari kode baru. Rollback:
  `git checkout pre-verdict-3d-glare` lalu deploy ulang (atau
  `git revert 39604ab 8fbb76b`).

- **Bedah Skor (10 Dec 2026 ~09:40 WIB)** — commit `44ce7ae`, tag
  `pre-bedah-skor` (commit `886a58e`) = versi sebelum Bedah Skor.
  Skor mulai 100 lalu turun satu kategori penalti asli per langkah
  (~0,65 dtk/langkah, total ≤ ~3 dtk); alasan yang kena penalti jatuh
  ke "Why this verdict", stacked-cards + heatmap ikut tumbuh; tombol
  Lewati langsung ke hasil akhir; reduced-motion = hasil akhir instan.
  Skor akhir TIDAK berubah (langkah dari data.checks[].penalty API).
  CSS `?v=20261210-bedahskor`. Production deployment
  https://26ea30cc.probols.pages.dev, live di https://probols.pages.dev.
  Verifikasi lokal (headless, kode commit yang sama): BONK REAL 100
  PASS, Flokimas REAL 85 PASS (skor akhir = skor API), Lewati PASS,
  0 error JS dari kode baru. Rollback: `git checkout pre-bedah-skor`
  lalu deploy ulang (atau `git revert 44ce7ae`).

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

  **BUG in that deploy (found 6 Dec 14:00 WIB, user screenshot):**
  the deploy was static-only — `_worker.js` was NOT included, so
  `/api/check` and `/api/new-pools` returned `index.html` and the UI
  showed "Check failed: Unexpected token '<', "<!DOCTYPE "... is not
  valid JSON" + "Fresh pools unavailable: ..." — the verdict card
  hung on loading and Fresh errored. Root cause: the Pages API only
  wires `_worker.js` when it is sent as its own multipart field on
  the deployment create; a manifest entry just publishes the source
  as a static file at `/_worker.js` (200, wrong). Two lessons in
  `deploy/pages_deploy.py` now: (1) `_worker.js` goes as a multipart
  field, never in the manifest; (2) the OG PNG (492 KiB) pushed the
  rebuilt Worker over the 1 MB limit (1.374.617 byte, build.py
  assert) — v7 is now embedded as JPEG
  `assets/og-probols-v7-grad.jpg` (78 KiB, quality 85, visually
  identical), meta points to the `.jpg`, Worker serves all OG paths
  as `image/jpeg`. Production deployment
  https://093682de.probols.pages.dev (6 Dec 14:02 WIB), live at
  https://probols.pages.dev. Verified live: `/api/check` returns
  JSON (PARTIAL 50 — see note below), `/api/new-pools` returns JSON
  pools, `/api/sol-price` returns JSON, `/_worker.js` is 404 (wired
  as the Worker, not a static file), OG `.jpg` is 200.
  **NOTE:** live `/api/check` for BONK currently returns PARTIAL 50
  because the upstreams fail from Cloudflare IPs — Solana RPC
  blocked, CoinGecko token endpoint HTTP 404, RugCheck HTTP 400 —
  the same result the old (feea4ee3) deployment returned. The card
  now renders a verdict instead of hanging, but it is not the
  REAL 100/100 the local server/demo recording shows. Fixing the
  upstream blocks is separate work (Main chat owns the site).

- **Check-landing motion (6 Dec 2026 ~15:28 WIB)** — the check
  felt stiff (graph + score appeared instantly). Now, when a
  verdict lands: the neon tube draws itself left → right
  (stroke-dashoffset, staggered glow → body → core → highlight,
  ~1–1.4s), the area fill fades in, the end dot pops last, the
  score counts up then pops as it lands, the verdict word blurs
  in, and the card settles with a softer entrance. All respect
  prefers-reduced-motion. CSS cache-bust `?v=20261206-motion`.
  Production deployment https://9b4b9f2b.probols.pages.dev,
  live at https://probols.pages.dev. Verified by measurement
  (local server + headless browser sampling computed styles):
  chart stroke-dashoffset animates 865px → 0 over ~1s, word
  opacity 0 → 1 over ~0.5s. Device-browser stills missed the
  effects twice because they are ~0.5–1.4s and screenshots land
  after — stills are the wrong tool for this; the numbers prove
  the motion runs. Caveat: the draw-in only exists when the
  check HAS chart data — BONK currently returns PARTIAL 50 with
  no market data, so no line at all (same upstream issue as
  above); GEP (REAL 85) shows the line, and the memo stays clean
  under the new mask fade.

- **Verdict chart fix (6 Dec 2026 ~14:40 WIB)** — the neon tube
  chart inside the verdict card ran across the whole card height
  and struck through the memo text ("above: LP lock, Creator
  holding, Insider network." read as crossed-out; confirmed by a
  live browser check 14:37–14:38 WIB, which also confirmed NO
  horizontal overflow at 100% zoom — the user's screenshot was
  zoomed in, which is why the hero/card looked cut off at the
  edges). Fix: `.verdict-chart-bg` now fades out with a mask
  (`linear-gradient(to bottom, #000 45%, transparent 62%)`) so the
  line only lives behind the token/score area, never over small
  text. CSS cache-bust `?v=20261206-chartfix`. Production
  deployment https://f9e125cf.probols.pages.dev (6 Dec 14:47 WIB),
  live at https://probols.pages.dev. Same deploy also fixed
  `deploy/pages_deploy.py` to delete its staging dir on exit —
  each staging dir is ~69 MB and six of them had filled /tmp
  (512 MB tmpfs) to 100%, breaking a deploy with "No space left
  on device" before this fix. Live verified: new CSS serves with
  the mask, `/api/check` still returns JSON.

- **Verdict top bar removed (6 Dec 2026 ~15:15 WIB)** — the
  lime → violet gradient bar was removed entirely at the user's
  request: even as an inset pill it read as a straight line that
  never reached the card's curved corners. CSS cache-bust
  `?v=20261206-nobar`. Production deployment
  https://c449b98b.probols.pages.dev, live at
  https://probols.pages.dev. Live verified: served CSS has no
  `verdict::before` rule anymore.

## 2026-12-06 ~19:31 WIB — SHOW THE DATA tidy (commit 10a02a6, deploy 63488947)
- User screenshot of Lone check (mint C158h...) showed the raw-values table looking rough: label/value cells touched ("Freeze authorityunavailable"), "unavailable (Solana RPC did not answer)" repeated 6x, raw ISO date, full 60-char logo URL.
- Fix: real cell padding + hairline row dividers + muted labels (both themes via CSS vars); RPC reason now ONE footnote under the table ("Solana RPC did not answer — on-chain values above couldn't be fetched."); pool Created date human ("6 Dec 2026, 08:27 UTC"); logo URL display truncated to 42 chars (full href kept).
- No data invented: unavailable stays unavailable; Revoked only when RPC actually answered.
- Live verified by curl: page refs tailwind.css?v=20261206-rawdata, served CSS has .raw-footnote, /api/check returns JSON (Lone RISKY 75).
- Visual check via device browser 19:32-19:33 WIB (hard refresh, section expanded): label/value gap confirmed, "Solana RPC did not answer" exactly 1x as footnote, Created "6 Dec 2026, 08:27 UTC", logo URL truncated with ellipsis. (Live verdict at that moment: SKIP 35/100 — live data varies as upstream answers.)

## 2026-12-06 ~19:36 WIB — Disclaimer spacing (commit 25f1b7e, deploy a89d18af)
- User: disclaimer line under SHOW THE DATA was too cramped ("kemepetan"). Fix: .raw-disclaimer now margin-top 14px, 12.5px muted text (was unstyled, 0 margin). Live verified: page refs tailwind.css?v=20261206-rawdata2, served CSS has the rule.
