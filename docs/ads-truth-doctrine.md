# Ads Truth Doctrine — Agent Reasoning Baseline

**Living baseline (v1)** — distilled from CHG-20261031-pixel-healing-velocity +
CHG-20261101-omniads-truth-layer. Every agent session touching Meta ads / pixel /
CAPI / OmniAds MUST inherit this baseline before proposing or implementing
anything — and MUST upgrade it when verified new Meta mechanics or anti-patterns
emerge (mark evidence: observed vs confirmed; don't regress valid rules).

## §1 The Prime Rule

**Optimization event = instruction. Everything else = data.**
An event arriving in a pixel teaches the algorithm nothing unless an ad set
optimizes on it. The whole "pixel healing" job reduces to: which event the
merchant's ad set chases. Events that merely arrive are neutral data.

## §2 Verified Meta mechanics

- Learning is **per-ad-set**, not per-pixel. A new ad set on a new event ≈ fresh
  learning; old corrupt learning dies with retired ad sets (there is no reset
  button — replace, don't reset).
- Learning exit ≈ **~50 optimized conversions/week**. Below that = "learning
  limited", still delivering, still learning — not failure.
- Conversion model weighs a **~7-day rolling window** — old anchors decay.
- Delivery is **stochastic path-dependent**: identical setups diverge mid-flight
  (bad exploration pocket → re-weight → death spiral). Not fully explainable.
- Audience exhaustion: cheapest converters are served first; the pool drains.
- fbclid is **not** reverse-mappable to campaign — UTM is the only honest join.
- Dedupe = same `event_name` + same `event_id`. Different names never collide.
- Server events: Meta accepts ≤~7 days of `event_time`. Attribution uses
  event_time; CC counting happens at **ingestion** — a newly created CC only
  counts arrivals after it exists.
- Custom (non-standard) events are now directly selectable in the ad set picker
  (verified on Live UI) — a CC is only needed for category mapping/filters.

## §3 The COD truth gap

Checkout ≠ sale. In BD COD, browser `Purchase` = intent, courier `delivered` =
money. Expected claim-vs-delivered gap: structural ~20–35% + attribution
inflation ~10–20%, **concentrated in pockets (~80/20)** — a few ad sets carry
most of the waste. Delivery lag (3–7d) is unavoidable, honest, and the price of
truth signals.

## §4 Honest boundaries — never claim

- No literal pixel reset/clean — only forward truth + audience correction.
- No velocity/spike injection — fake timing bursts fail and risk anomaly flags.
- No real-time matching before delivery exists — physics, not a missing feature.
- No `ads_management` calls without a separate elevated plan + Meta review.
- Never sell determinism: Meta's drift can't be predicted or prevented, only
  detected early and re-rolled cheaply.
- `delivered_as_purchase` flag: ONLY for merchants with no browser Purchase
  (inbox-only). Site Purchase + flag ON = guaranteed double count.

## §5 Merchant playbooks

| Merchant | Optimize on | Tools |
|---|---|---|
| Stable (low RTO, browser Purchase real) | Purchase | signals for reporting + exclusion audiences |
| Fresh + low volume (<~50 delivered/wk) | Purchase (or densest real event) | truth via exclusion + LAL only — OrderDelivered-optimize starves Meta |
| Fresh + high volume (≥50 delivered/wk) | OrderDelivered (raw or CC) | clean from day 1 — direct truth optimize works only at scale |
| Corrupt (intent-trained) | OrderDelivered if volume allows, else Purchase | new ad set, exclusion + delivered CSV, ≤7d backfill, decay watch |
| Inbox-only (no site Purchase) | flag ON → Purchase | standard event route; CC unnecessary |

Dual setup blueprint: browser pixel = intent funnel (PageView/VC/ATC/IC),
server CAPI = truth (`Lead` at order create, `OrderDelivered` etc.). Distinct
event names → zero dedupe conflict. Browser Purchase may keep firing — harmless
as long as nothing optimizes on it.

## §6 Allowed vs forbidden proposals

MAY propose: signal-honesty fixes, UTM joins, delivered-rate/delivered-CPA
metrics, decay alarms, exclusion/delivered audiences, guided re-roll
(duplicate ad set), campaign-level RTO audit, backfill ≤7d.
MUST NOT propose: synthetic/fake events, timestamp manipulation, auto-pause or
any `ads_management` write, "reset the pixel", burst sends, guess-joining
orders to campaigns (Unattributed bucket only).

## §7 Anti-patterns (real incidents)

- Asserting model fields that don't exist (`AIAutoOrder.updated_at` → Live 500;
  mock fixtures hid it). Verify the actual model schema.
- Claiming UI exists before reading the template (audience/backfill buttons).
- CSV resave in Excel kills phones + UTF-8 names — upload files untouched.
- Test Event Code left saved → every event lands in Meta's test stream.
- Flag ON + browser Purchase → duplicate Purchase stream (observed on Live).

## §8 Thinking model for sessions

1. Verify in code/templates first — never trust memory or the example.
2. Separate the claim from the mechanism — what literally happens in Meta.
3. Name what's stochastic vs controllable — control only what we own.
4. State the merchant-observable outcome, not the internal elegance.
5. Never promise invisible-Meta behavior we can't see or audit.

## §9 Signal density — choose the event by volume, not by truth

**The optimization event must be the densest honest signal, not the truest.**
Meta learns only from what it chases; a starved optimized event means blind
spend — verified live: `OrderDelivered` at $20/day burned $41 with zero result
while identical `Purchase` ad sets delivered $1.47–1.62/result on the same
account, audience and pixel.

- Rule of thumb: an ad set needs **≥~50 optimized events/week** to exit
  learning. Estimate the merchant's real weekly volume for each candidate
  event BEFORE recommending — check Events Manager last-7-day counts, never
  assume ("Purchase is dense" or "Lead is dense" both failed in real cases).
- Delivered-optimization (`OrderDelivered`, raw or as-Purchase) is a
  **high-volume privilege** — below ~50 delivered/wk it starves the ad set.
- At low volume the funnel is: optimize on the densest honest intent event
  (usually `Purchase`; `Lead` if OMS order volume is the denser feed), and
  let truth work through **exclusion audiences + delivered LAL** — Meta never
  unlearns, it just gets a better population.
- Cold-start tax: duplicating an ad set resets learning — early reads (high
  CPM, low CTR, zero results in the first 12–24h) are exploration noise.
  Verdict window is 72–96h, never a partial day.
- ASC-forced accounts (no manual option): work inside — dense event +
  ad-set audience controls (suggestions + exclusions). Never promise manual
  flows the account can't reach.
- Pixel-side pollution (e.g. PixelYourSite server-ATC ~80x browser count)
  corrupts ATC audiences/verdicts — flag inflated server streams when seen.
- Same wiring, three eras on one account: wiring was never the failure;
  learning state was. Diagnose the signal before touching the setup.

## §10 Third-party automation claims — verified vs impossible (Nov 2026)

Baseline for evaluating Revealbot/Madgicx/WCR-style feature requests and
steering Meta's algorithm. Cross-checked against Marketing API reality.
The honest frame is **Signal Supply Chain**: we control what we feed the
algorithm — optimization event, honest CAPI events, exclusion/seed
audiences, learning discipline — not the auction internals.

### Real mechanics (may propose, advisor-layer)

- Statistical-significance gates before kill/scale verdicts (our
  `sufficiency_verdict` binomial-CI — must be consulted by the rec path,
  not only displayed).
- Attribution-lag grace: Meta files conversions under the impression date
  and back-attributes up to the click window; rows keep changing ~7d and
  settle ≤28d. Treat the most recent week as provisional; measure the lag
  from our own `day:` snapshots rather than guessing a fixed grace.
- Delivered-vs-claimed arbitration before any kill (`_cpa_arbiter` —
  COD delivered truth beats Meta-reported CPR).
- Funnel friction ratios (`decompose_funnel`), marginal-CPR cliff from
  day series, hook/hold decay (requires `video_*_watched_actions` fields).
- Audience-overlap heuristic via adset `targeting` spec similarity.
- Micro-scale steps (3–5%): budget edits are magnitude-conditional
  significant edits; ~20% is practitioner folklore — Meta documents only
  +1% safe vs +900% risky. Meta writes still need elevated plan + review.
- Ads webhooks (since Jul 2026): `ad_account` fields `effective_status`
  (ID-only payload — status needs one lookup), `with_issues_ad_objects`
  (error_code/summary/message), `in_process_ad_objects`,
  `ad_recommendations`, `creative_fatigue` (native Meta signal —
  corroborate our heuristic, don't replace blindly). Unified
  `subscriptions` edge: 88+ notifications, threshold/filter grammar on
  insights metrics. Two-token setup: app-token `/<APP_ID>/subscriptions`
  + admin-token `act_<id>/subscribed_apps`. HMAC `X-Hub-Signature-256`.

### API-impossible / forbidden (never propose)

- Raw "telemetry socket" vs Ads Manager cache — insights API is the only
  data source and is itself aggregated; no faster stream exists.
- Real-time per-adset auction-overlap % or FTIR — removed from the API;
  honest approximation is targeting-spec similarity only.
- `pacing_type` override mid-flight — reserved buying types only, not
  auction adsets.
- "Bid-dip-and-return" — `bid_strategy`/`bid_amount`/`bid_constraints`
  edits are ALWAYS significant edits → learning reset each time.
- Meta's own automated rules are `adrules_library` API objects, not a
  privileged frontend channel — third parties poll the same insights API.
- `inline_link_clicks` carries a fixed 1-day attribution window while
  `link_clicks` uses the report window — mind the denominator in lag math.

### 2026 platform facts (verified)

- Jan-12-2026: two view-through attribution windows removed + retention
  caps on 8 insights endpoints — applies to ALL API versions; verify
  per-merchant impact before promising historical windows.
- Mar-31-2026: webhook mTLS moved to Meta-owned CA — Live trust store
  needs `meta-outbound-api-ca-2025-12.pem` before webhook adoption.
- Feb-18-2026: Marketing API v25.0 (legacy ASC/AAC creation blocked).
  Repo graph calls sit on v21.0 — drift is tracked, not urgent.
- Jul-2026: Meta ads MCP server opened to developers — optional
  integration surface, not core to the truth pipeline.

## §10 Catalog ads — UTM and product truth (CHG-20261205)

**One dynamic campaign-level UTM template on every link — never a
product-specific `utm_campaign`.** In catalog/DPA campaigns Meta appends
the ad/adset "URL parameters" to every destination it serves — the video's
product landing link AND the catalog product pages it rotates. The
`{{campaign.name}}`/`{{adset.name}}`/`{{ad.name}}` tokens resolve at
click-time to the same campaign either way, so video-link sales and
catalog-driven sales land in the same honest campaign bucket.

- *Which product sold is a line-item fact, not a UTM fact.* Per-campaign
  product composition comes from `order_line_items` → catalog Content-ID
  (`meta_ads_catalog_items.retailer_id`), never from a product-named utm.
- A hardcoded product UTM (`utm_campaign=backpack`) mints a fake campaign
  bucket: video sales split from catalog sales, spend never joins, truth
  breaks. Flag fake-bucket utm values when seen.
- **Content-ID ≠ SKU.** Meta's `product_id` breakdown and catalog Content
  ID are the feed `id`/`retailer_id` keyspace; Woo `sku`/`product_id` is a
  different keyspace. Exact-match joins silently miss — unmatched keys go
  to an `unmatched` bucket and a merchant-correctable alias map, never
  guess-joined (verified: owner production catalog, Content IDs like
  `32601` are not Woo SKUs).
- **Group ID** (`item_group_id`) is the variant parent — variant-level
  truth needs both fields, not a name match.
- **Unattributed recovery is a hypothesis layer.** An order without
  `utm_campaign` whose site session `ref` was facebook/instagram is
  *probably* ad-driven — surface it as `সম্ভাব্য`, never merge it into
  attributed counts or a campaign bucket.
