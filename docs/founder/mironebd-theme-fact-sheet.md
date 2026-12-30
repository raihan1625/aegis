# MirOne BD theme — verified-claims fact sheet

> **Purpose:** the dossier's "second governed build" claims resolve here.
> Source: `E:\mironebdcustomtheme` — **public mirror:
> [github.com/raihan1625/mironebd-theme](https://github.com/raihan1625/mironebd-theme)**
> (own git repo since 2026-12-29; public root `1eb4c51`, amended from
> `b277c7b` during the pre-publish contact-default history scrub — real
> contact values exist in no public commit object). Powers the live store
> **[mironebd.com](https://mironebd.com)** — the e-commerce in the origin
> story. Measured 2026-12-29.

## 1. What it is

A standalone WordPress/WooCommerce theme (`mironebd/`, text domain
`custom-theme`, **GPL-2.0**) that replaced the merchant's previous stack:
the **WoodMart theme plus ~4–5 plugins**, consolidated into one
zero-dependency codebase — vanilla PHP + one CSS file + one JS file, no
frameworks, no CDN fonts, no build step.

## 2. Measured scale

| Claim | Measurement | Source |
|-------|-------------|--------|
| Size | **~17.9K LOC** — 33 PHP files, `main.css` (2,214 ln), `main.js` (1,795 ln) | `wc -l` |
| Release discipline | `style.css` **Version: 1.9.38** — 38+ patch releases, each through the documented 7-step release gate (lint → version bump → zip → staging → live → smoke) | `style.css`, `AGENTS.md` |
| Governed build | **31 Devin sessions** on `E:\mironebdcustomtheme` (2026-10-28 → 2026-12-27); file mtimes 2026-10-27 → 2026-12-16 | `sessions.db`, `find -printf` |
| Version control | `git init` 2026-12-29; public root commit `1eb4c51` on [github.com/raihan1625/mironebd-theme](https://github.com/raihan1625/mironebd-theme) — **no commit history before this**; pre-repo evidence = mtimes + sessions + version counter | `git log` |
| Live operation | Production store mironebd.com, Gazipur BD — bKash/Nagad COD orders | **owner-captured** (site verified live) |

## 3. Module map — what one theme replaced

16 feature files under `mironebd/inc/` mapped below (18 files total —
`woocommerce.php` WC glue + `template-functions.php` helpers excluded);
plugin identities confirmed where docs say so, otherwise marked
*owner-stated*:

| Module | LOC | Function (replaced) |
|--------|-----|---------------------|
| `customizer.php` | 3,589 | Merchant no-code control center — every merchant-facing string/color/layout behind a Customizer control |
| `tracking.php` | 711 | Native Meta Pixel + CAPI + GTM/GA4 module — **replaced PixelYourSite** (docs-confirmed, removed 2026-11-19) |
| `spin-wheel.php` | 1,448 | Gamified discount wheel *(owner-stated: spin plugin)* |
| `abandoned.php` | 1,125 | Abandoned-cart/order recovery *(owner-stated)* |
| `auto-reviews.php` + `real-reviews.php` | 890+413 | Review collection/display *(owner-stated: reviews plugin)* |
| `quick-order.php` | 624 | COD-first Quick Order — 15+ non-whitespace-char address validation, guest prefill, variation carry-through; creates real WC COD orders |
| `courier-check.php` | 535 | Steadfast API phone fraud-check (delivered/cancelled history before accepting COD) *(owner-stated)* |
| `product-landing.php` + `landing.php` | 523+202 | Landing-page/category sections |
| `top-products.php` | 485 | Top-products surface |
| `order-guard.php` | 359 | Fake-order/bot guard — IP rate limit (BD CGNAT-aware), JS-presence token, honeypot |
| `order-statuses.php` | 337 | Custom order statuses — single `cf_order_statuses` source, Customizer + WC-admin dual UI |
| `checkout.php` | 228 | Checkout + BD phone validation |
| `seo.php` | 236 | SEO meta/schema |
| `live-search.php` | 58 | AJAX live search |

## 4. Incident → invariant stories (the scar tissue)

Same doctrine as the SaaS: every hard rule in `AGENTS.md` is a dated
lesson, not a precaution.

**Tracking duplication (2026-11-12).** Owner reported ads results
degrading. Full-theme audit found the theme firing `fbq`/`gtag` events
for Quick Orders **without `eventID`** while PixelYourSite fired its own
deduped browser+CAPI events for the same orders — Meta could not merge
an event with no `event_id`, so every QO Purchase/AddToCart counted at
least twice and poisoned Meta optimization. Fixed via evidence pack
`CHG-20261112-tracking-dedupe` → native `inc/tracking.php` module with
deterministic eventIDs (`qo-purchase-{order_id}`); PYS removed
2026-11-19. Now a written invariant: *eventID mandatory, pixel from one
source only.*

**Fake orders (Nov 2026).** Ad campaigns attracted click-farm/bot POSTs
straight at public order endpoints — fake orders that also poisoned the
CAPI pipeline. Fix: `order-guard.php` layered defense (IP rate limit
tuned for BD mobile CGNAT, JS-presence token, honeypot), documented in
`docs/fake-order-guard.md`.

**LiteSpeed nonce lesson.** Page cache serves cached pages with expired
nonces → public/AJAX endpoints **deliberately carry no WP nonces**
(honeypot + server-side validation + rate-sanity instead). Written as
invariant #7 with "this is deliberate, do not 'fix' it" — the kind of
rule only a governed agent needs spelled out.

## 5. Governance evidence in-repo

- **`AGENTS.md`** — full operating contract: 11 hard invariants, 7
  tracking invariants, security/performance/design rules, learned WC-flow
  rules ("do NOT exit inside `woocommerce_add_to_cart`"), session-start
  checklist, and a **7-step release gate ending on live smoke tests**
- **`docs/`** — ops corpus: evidence pack (CHG-convention), tracking
  audit, pre-merge + post-deploy checklists, provider roadmap, ops guide
- **Boundaries written down** — explicit "never touch `E:\Project-1` /
  `/var/www/mirone`" rule: the multi-repo discipline is declared, not
  assumed

## 6. Business-pipeline link

The theme is one node in a verified pipeline:

```
mironebd.com (theme: COD/Quick Order, attribution capture)
    → mirone-woo-courier-bridge v1.8.4 (WP plugin, self-updates via
      WP Admin from mirone.online) — exposes courier consignment meta
      to WooCommerce REST
    → MirOne AI SaaS (courier AI status, OMS "Mobile Orders",
      marketing automation)
    → Aegis governance method over the agents building all three
```

## 7. Scenario callouts (for dossier use)

- *"A tracking plugin counted every order twice and the ads optimized
  on poisoned data"* → deterministic eventID invariant + single-pixel
  rule (relates to MirOne fact-sheet scenario 3 — same class, second stack)
- *"Bots posted fake orders straight at the public endpoint"* →
  layered guard born from the incident
- *"The page cache served expired nonces and the agent 'fixed' it the
  wrong way until the invariant was written"* → rule-as-scar-tissue

## 8. Caveats (publish honestly)

- **No commit history before `1eb4c51`** — earlier work evidenced only
  by mtimes, sessions.db, and the version counter. Public baseline was
  amended from `b277c7b` during the pre-publish contact-default scrub
  (`git log -S` on the real values → 0 matches)
- License is **GPL-2.0** (WP-required derivative terms) — theme source
  is deliberately not vendored into MIT-clean aegis
- Live-store internals (order volumes, revenue) = owner-captured only

---
*Compiled 2026-12-29 from `E:\mironebdcustomtheme` (baseline `1eb4c51`,
public at [github.com/raihan1625/mironebd-theme](https://github.com/raihan1625/mironebd-theme))
and `E:\Project-1\scripts\wp\`. Numbers are measurements, not marketing.*
