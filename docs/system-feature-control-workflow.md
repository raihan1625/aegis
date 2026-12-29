# System Master Feature Control — Workflow & Function Map

> **⚠ Reference-deployment artifact.** This is the upstream MirOne SaaS's
> Feature Control spec — kept in this repo as evidence of the governed
> domain model, **not** part of the Aegis kit surface. Do not follow its
> paths/keys in a consumer repo; for the kit's own docs start at
> `docs/README.md`. (Audit G-09 disposition, 2026-12-29.)

> **Status:** Phase 2 complete · OmniAds AI (Phase 2.5) live at `/ai_ads_control` · DB migration `g7h8i9j0k1l2`  
> **Last publish:** Run `python scripts/setup_feature_control_db.py` or admin **Publish Live**

---

## 1. Mission Overview

Fully dynamic admin control center — plans, features, limits, teasers, ledger:

- Plans: **Startup** (Basic) · **Advance** · **Master** (Pro) · **Custom** (per-user override)
- Publish matrix → Redis (+ `broadcast_config.json` / `shop_limits_backup.json` as **export-only** backups)
- User-facing limit messages (Bengali) before and at limit cross
- Teaser campaigns + push updates from admin center
- **OmniAds AI:** plan-gated page + API quotas **plus** separate `ads_ai_credits` wallet (BDT top-up)

---

## 2. Limit-Cross Flow (complete)

Every enforced action follows one of two patterns.

### 2a. Standard quota flow (Studio, Shop, Broadcast, etc.)

```
1. is_feature_enabled / page guard     → denial message (plan/lock)
2. get_quota_status / check_quota      → denial if at/over limit
3. format_limit_warning_message        → ⚠️ when 1–2 remaining (Studio API)
4. Action executes
5. increment usage counter (Redis / User column)
6. Success response includes credits_left + limit_warning
```

### 2b. OmniAds dual-layer flow (plan quota + credit wallet)

```
1. is_feature_enabled(page.ai_ads_control)     → page/API denial (403)
2. is_feature_enabled(api.*)                   → per-action plan denial (403)
3. check_quota + increment_feature_usage       → daily API quota (403)
4. can_afford(action_key)                      → INSUFFICIENT_ADS_CREDITS (402)
5. deduct_credits (Redis lock)                 → before or inside Celery task
6. Celery ai_tasks job runs (Gemini / Meta API)
7. SocketIO: ads_credits_updated / ads_recommendation_new
8. Success JSON includes credits_remaining + credits_used
```

| Action | Feature key | Credit cost | Quota key | Deduct timing |
|--------|-------------|-------------|-----------|---------------|
| Page access | `page.ai_ads_control` | — | — | — |
| Meta connect | `platform.meta_ads` | — | lifetime limit | — |
| Insights sync | `api.medium.ads_insights` | **free** | daily | usage only |
| AI scan | — | **5 cr** | — | Celery `run_ads_ai_scan_task` |
| Angle generate | `api.low.ads_copy_generate` | **2 cr** | daily | API before task |
| Catalog sync | `api.medium.ads_catalog_sync` | **1 cr** | daily | API before task |
| Auto pause/scale | `api.high.ads_automation` | — | daily | approve path |

**Note:** `sync_ads_insights_task` chains into `run_ads_ai_scan_task` — a successful Meta sync auto-triggers AI scan and deducts **5 cr** if balance allows.

### User-facing message helpers

| Function | When |
|----------|------|
| `format_limit_denial_message(user, feature_key)` | Feature off, locked, or quota exceeded |
| `format_limit_warning_message(feature_key, remaining, limit)` | 1–2 uses left (soft warning) |
| `get_quota_status(user, feature_key, usage)` | Full snapshot for API JSON |
| `get_shop_limit_message(user, limit_key, count)` | Shop product/category/batch errors |
| `get_page_access_denied_message(user, page_key)` | Frontend redirect flash |
| `can_afford(user_id, action_key)` | OmniAds credit pre-check (English) |
| `credit_preview(user_id)` | Badge + buy modal (cr balance, packs) |

### Example denial phrases

| Context | Message pattern |
|---------|-----------------|
| Studio images (daily) | `🔒 Studio AI Image লিমিট (4) শেষ! আগামীকাল আবার চেষ্টা করুন।` |
| Studio video (monthly) | `🔒 Studio AI Video লিমিট (10) শেষ! অগামী মাসে লিমিট রিসেট হবে।` |
| Page blocked | `🔒 AI Studio আপনার Startup প্ল্যানে সক্রিয় নয়। Advance বা Master-এ আপগ্রেড করুন।` |
| OmniAds page blocked | `🔒 OmniAds AI আপনার Startup প্ল্যানে সক্রিয় নয়। Advance বা Master-এ আপগ্রেড করুন।` |
| Broadcast WA | `🔒 Daily WA Broadcast Cap লিমিট (100) শেষ! আগামীকাল আবার চেষ্টা করুন।` |
| Platform connect | `🔒 Facebook কানেকশন লিমিট (1) পূর্ণ। অতিরিক্ত সংযোগের জন্য প্ল্যান আপগ্রেড করুন।` |
| Meta Ads accounts | `🔒 Meta Ads কানেকশন লিমিট (1) পূর্ণ।` (Advance=1, Pro=3) |
| Ads credits low | `Need 5 Ads AI credits for this action. You have 2. Buy a pack or recharge wallet.` |
| Pre-limit warning | `⚠️ সতর্কতা: আজ আর মাত্র ১টি Studio AI Image বাকি।` |

---

## 3. Architecture Flow

### 3a. Admin publish path

```mermaid
flowchart TB
    AdminUI["admin_system_control.html"] --> API["admin.py REST"]
    API --> FCS["feature_control_service.py"]
    FCS --> DB[(admin_settings.feature_control_matrix)]
    FCS --> Redis[(published matrix cache)]
    FCS --> BC[broadcast_config.json backup]
    FCS --> Routes["Enforced routes/services"]
```

### 3b. OmniAds runtime path

```mermaid
flowchart TB
    Page["/ai_ads_control"] --> Guard["_guard_feature_page"]
    Guard --> FCS["feature_control_service"]
    JS["ai_ads_control.js"] --> AdsAPI["api_ads.py"]
    AdsAPI --> FCS
    AdsAPI --> ACS["ads_credit_service"]
    AdsAPI --> MAS["meta_ads_service"]
    ACS --> Wallet[(UserWallet.ads_ai_credits)]
    ACS --> RedisLock[(Redis lock:ads_credits)]
    AdsAPI --> Celery["Celery ai_tasks"]
    Celery --> AIS["ads_ai_service / ads_catalog_service"]
    Celery --> Socket["SocketIO user room"]
    Socket --> JS
    MAS --> Meta["Meta Marketing API"]
    AIS --> Gemini["Gemini cached in Redis"]
```

### 3c. OmniAds connect → scan journey

```mermaid
sequenceDiagram
    participant U as User
    participant FE as ai_ads_control.js
    participant API as api_ads.py
    participant FCS as feature_control
    participant Meta as Meta OAuth
    participant C as Celery ai_tasks
    participant W as ads_ai_credits wallet

    U->>FE: Open /ai_ads_control
    FE->>API: GET /api/ads/status
    API->>FCS: is_feature_enabled(page.ai_ads_control)
  alt plan blocked
        API-->>FE: 403 denial
    else allowed
        API-->>FE: credits + connection state
    end
    U->>FE: Connect with Meta
    FE->>API: GET /api/ads/connect-url
    API->>FCS: platform.meta_ads
    API-->>FE: OAuth URL
    U->>Meta: Authorize
    Meta->>API: /ads-meta-callback
    API-->>U: redirect + account picker
    U->>FE: Save ad account
    FE->>API: POST /api/ads/select-account
    U->>FE: Sync Meta Data
    FE->>API: POST /api/ads/sync
    API->>FCS: quota api.medium.ads_insights
    API->>C: sync_ads_insights_task
    C->>C: run_ads_ai_scan_task chained
    C->>W: deduct 5 cr (ai_scan)
    C-->>FE: ads_sync_complete + ads_recommendation_new
```

### 3d. Developing Preview (global WIP → read-only visit mode)

Separate from plan **Lock** / upgrade modal. Matrix root key `page_developing_preview` (not plan rules).

**Priority:** Page routes check **plan lock first** (`feature_lock` redirect → upgrade modal), then developing visit — WIP visit mode is for plan-eligible users only. API feature gates check **developing denial first**: `build_feature_denial_payload` → `developing_denial_payload_for_feature` maps the feature key through `DEVELOPING_PREVIEW_API_PAGE_MAP` and returns `developing_preview` before plan/quota denial when the owning page is WIP — **except GET/HEAD/OPTIONS**, which pass through so a visited page can still load its data (read-only visit contract; plan/quota checks still apply downstream). Action GETs that *complete* a write are carved out: `/api/ads/connect-url` and `/ads-meta-callback` run an explicit `is_page_developing_blocked` check (403 `developing_preview` JSON / flash `developing_preview` + redirect back to the WIP page) so OAuth cannot create a connection during a visit. Teasers and custom overrides stay below developing unless the override sets `bypass_developing`.

| Layer | Behavior |
|-------|----------|
| Admin | Tab **③d Developing Preview** → Save Draft → **Publish Live** |
| Nav/cards | Stay visible; `data-fc-developing="1"` + teal “Developing” pill on dashboard nav, landing module/hub cards, pricing bullets, marketing guide cards |
| Click | `#fcDevelopingPreviewModal` (no checkout) — every entry path (nav click, flash, fetch-denial) resolves a **Visit** CTA via `visit_href` (server payload or `PAGE_HREF_MAP` fallback); `visit_allowed=false` keeps the upgrade path |
| Direct URL | `_guard_feature_page`: plan lock → `feature_lock` redirect; else WIP sets `g.fc_developing_visit` → page renders read-only (`/index` keeps no plan gate — light `_developing_visit_flag` only) |
| Visit UX | `base.html`: persistent `#fcVisitDevelopingBanner` + once-per-page-per-session modal via `#fc-visit-developing` payload → `showVisitDevelopingOnce` (sessionStorage) |
| Mutations | `_developing_visit_write_guard` (`http_security.py`, registered after `_global_csrf_guard`, before `_ai_crawler_telemetry`) → 403 `developing_preview` |
| Bypass | Platform master (`is_system_master_user`: `is_admin` or the platform-master flag), or a live custom override with `bypass_developing: true` (teaser rows do not set this) |
| Excluded | `page.dashboard` cannot be toggled |

**Visit-mode write guard** — `developing_write_block_response()` runs as a `before_request` hook: non-GET/HEAD/OPTIONS only, requires `session['user_id']`, resolves the workspace user, maps `request.path` through `DEVELOPING_VISIT_MUTATION_PATHS` (boundary-aware longest-prefix — `path == prefix` or `prefix + '/'`, so `/api/studio-cart` never collides with `/api/studio`), and calls `developing_visit_denial_response` when the owning page is WIP-blocked for that user. `/api/*` or JSON → 403 `developing_preview` payload; browser form post → flash `developing_preview` + redirect back. `DEVELOPING_VISIT_MUTATION_EXCLUDE` (`/api/studio/webhooks`, `/api/studio/credits`, `/api/ads/credits`) keeps external webhooks and credit purchases open — payment paths are never WIP-blocked. Only single-owner mutation surfaces are mapped; shared/global endpoints (`/api/user`, `/api/wallet`, `/api/payment`, `/api/notifications`, `/api/oms` generic, `/api/marketer/*`, `/api/feature-control`, auth/admin) stay unmapped so one WIP page never blocks another feature.

**Badge surfaces** — public “Developing” signals are user-agnostic marketing badges read from the **published** matrix via `is_page_developing_preview_active`; pricing bullets derive `developing` from the *passed* matrix so the admin draft preview shows draft WIP while `/api/landing-plans` shows published WIP:

| Surface | Source | Sync |
|---------|--------|------|
| Landing module / smart / power-hook cards | `LANDING_MODULE_PAGE_MAP` (card key → `page.*`) × `get_landing_developing_pages()` (one published-matrix read) → `developing` on `/api/landing-plans` | SSR always-hidden `.landing-dev-badge`; `landing.js` `syncDevelopingBadges` toggles in place on matrix version bump (no re-render flash) |
| Landing marketing-hub cards + guide hero | `MARKETING_SLUG_PAGE_MAP` (slug → `page.*`) → `developing` on hub cards + `page.html` pill | same badge toggle; guide pages re-render per request |
| Pricing bullets (`/` `#pricing`, `/pricing`) | `_developing_active_pages(matrix)` + `resolve_developing_page_key` on bullet `feature_keys` | `pricing_live_sync.js` “Developing” chip on `feat.developing` |
| Dashboard sidebar nav | `get_user_nav_page_developing_map` → `nav_page_developing` (`visit_allowed` per page) | SSR `data-fc-developing` + `feature_gate.js` pill injection |

Preview tabs and mobile menu link lists stay unbadged (link lists, not cards). Unmapped cards (mobile app, moderator, integrations/demo/docs guides) never badge.

Helpers: `get_user_nav_page_developing_map`, `get_user_nav_page_developing_state`, `is_page_developing_blocked`, `is_page_developing_preview_active`, `resolve_developing_page_key`, `gate_page_developing_preview`, `build_feature_denial_payload` / `build_developing_denial_payload` (developing branch — carries `visit_allowed` + `visit_href` via `developing_visit_allowed` / `developing_visit_href` and `DEVELOPING_PAGE_VISIT_ENDPOINTS`), `build_developing_visit_context`, `resolve_developing_mutation_page`, `developing_write_block_response` (published-matrix check first — no `User` lookup unless the page is WIP), `developing_visit_denial_response` (flash payload carries `visit_href` too), `get_landing_developing_pages`.

### 3e. Reviewer Preview (Meta app-review light OmniAds surface)

Matrix root key `reviewer_preview` (`{active: bool}`) — a top-level blob like `page_developing_preview`, sanitized on merge/save, read only from the **published** matrix so drafts stay inert. Admin Tab **③e Reviewer Preview** → toggle → Save Draft → **Publish Live**.

| Layer | Behavior |
|-------|----------|
| Gate | `is_reviewer_preview_user(user)` (`app/utils/meta_reviewer.py`) = session resolves to env `META_REVIEWER_EMAIL` account **and** `is_reviewer_preview_active()` — both must hold |
| Route | `GET /ai_ads_control` early-returns `ai_ads_control_light.html` **before** `_guard_feature_page`, so the Basic plan lock never redirects the reviewer; flag off → unchanged plan-gate behavior |
| Surface | Standalone SSR template — no `ai_ads_control.js`, no shared partials; Connect CTA + last-7d KPI + top-5 pending recommendations read from DB only (`serialize_connection`, `aggregate_dashboard`, `MetaAdsAiRecommendation`) because `/api/ads/*` keys stay Basic=off; `Cache-Control: no-store` |
| Merchants | Unchanged — Basic keeps the full interface incl. locked-card upgrade previews; no matrix plan row touched |

Helpers: `get_reviewer_preview_config`, `is_reviewer_preview_active` (published-matrix read), `is_reviewer_preview_user`.

---

## 4. File Map

| File | Role |
|------|------|
| `templates/admin_system_control.html` | 13-tab admin UI (③d Developing Preview, ③e Reviewer Preview) |
| `templates/ai_ads_control_light.html` | Reviewer light OmniAds surface (standalone SSR — no `ai_ads_control.js`) |
| `templates/admin_users.html` | Link → System Feature Control |
| `templates/ai_ads_control.html` | OmniAds user dashboard (8 tabs) |
| `templates/base.html` | Visit banner `#fcVisitDevelopingBanner` + `#fcDevelopingPreviewModal` + `#fc-visit-developing` payload |
| `templates/landing.html` | Always-hidden `.landing-dev-badge` on module/hub/power-hook cards |
| `templates/marketing/pricing.html`, `templates/marketing/page.html` | Pricing bullet + guide hero “Developing” chips |
| `static/js/ai_ads_control.js` | OmniAds frontend + Socket listeners |
| `static/js/feature_gate.js` | Lock/developing modals, once-per-session visit popup, nav badge injection |
| `static/js/landing.js` | `/api/landing-plans` poll + `syncDevelopingBadges` in-place toggle |
| `static/js/pricing_live_sync.js` | Pricing bullet re-render + “Developing” chip on `feat.developing` |
| `app/routes/admin.py` | Page + matrix/ledger/teaser/push APIs |
| `app/routes/api_ads.py` | OmniAds REST + OAuth callback |
| `app/routes/frontend.py` | `_guard_feature_page` (plan lock → visit flag) + `/ai_ads_control` + `/api/landing-plans` |
| `app/http_security.py` | `before_request` chain — `_developing_visit_write_guard` after `_global_csrf_guard` |
| `app/services/feature_control_service.py` | Single brain (matrix + quotas) |
| `app/services/feature_control_access.py` | Denial payloads, visit context, nav state, `developing_write_block_response` |
| `app/services/feature_control_matrix.py` | Matrix schema/seed + `DEVELOPING_PREVIEW_API_PAGE_MAP`, `DEVELOPING_VISIT_MUTATION_PATHS`/`EXCLUDE` |
| `app/services/feature_control_landing.py` | Pricing bullet builder + `developing` flags (`_developing_active_pages`) |
| `app/services/owner_verify_service.py` | `verify_owner_password` — owner re-auth for wallet-covered credit buys |
| `app/utils/meta_reviewer.py` | `is_reviewer_email` / `is_reviewer_preview_user` (env reviewer + published flag) |
| `app/services/landing_service.py` | Landing snapshot + `LANDING_MODULE_PAGE_MAP` badge source |
| `app/services/marketing_pages_service.py` | Guide pages + `MARKETING_SLUG_PAGE_MAP` hub/hero badges |
| `app/services/ads_credit_service.py` | Ads AI credit wallet + packs |
| `app/services/meta_ads_service.py` | Meta OAuth, insights, connections |
| `app/services/ads_ai_service.py` | Gemini scan + angle generation |
| `app/services/ads_catalog_service.py` | Meta Commerce catalog sync |
| `app/services/ads_automation_service.py` | Approve/reject recommendations |
| `app/models/ads_models.py` | MetaAdsConnection, recommendations, logs |
| `app/models/admin_models.py` | JSONB columns + `package_matrix` compat |
| `app/tasks/celery_tasks.py` | `sync_ads_*`, `run_ads_ai_scan_task`, etc. |
| `migrations/versions/g7h8i9j0k1l2_*.py` | Feature control columns |
| `scripts/setup_feature_control_db.py` | One-time column add + seed + publish |

---

## 5. Function Reference

### Matrix lifecycle
- `seed_default_matrix()`, `get_feature_matrix()`, `save_feature_matrix()`, `publish_feature_matrix()`

### Resolution & quotas
- `get_effective_plan()`, `resolve_feature_rule()`, `is_feature_enabled()`, `check_quota()`
- `get_quota_status()`, `format_limit_denial_message()`, `format_limit_warning_message()`
- `get_feature_usage_count()`, `increment_feature_usage()`, `get_limit_value()`

### Domain helpers
- `get_studio_image_limit()`, `get_studio_image_quality()`, `api.medium.studio_image` (image-only; video keys removed)
- `get_pro_voice_daily_limit()`, `resolve_voice_tier()`, `record_premium_voice_usage()`
- `get_shop_limits_for_user()`, `get_shop_limit_message()`, `get_storage_limit_mb()`
- `get_media_limits_for_user()`, `get_broadcast_config()`

### OmniAds credit wallet (`ads_credit_service.py`)
- `get_balance()`, `credit_preview()`, `can_afford()`, `deduct_credits()`
- `buy_credits_from_wallet()`, `initiate_credits_payment()`
- `ADS_CREDIT_COSTS` — `ai_scan:5`, `angle_generate:2`, `catalog_sync:1`
- `ADS_CREDIT_PACKAGES` — 50/200/500 cr at ৳99/349/799

### Enforcement gates
- `check_webhook_receive_allowed()` → `celery_tasks.py` (zero-cost Meta webhook router gate)
- `check_webhook_ai_allowed()`, `record_webhook_ai_usage()` → `meta_service.py`
- `check_broadcast_allowed()`, `record_broadcast_usage()` → `api_inbox.py`
- `check_platform_connection_allowed()` → `api_social.py` (FB/IG/YT/TikTok/**WhatsApp**/Woo)
- `_guard_feature_page()`, `_feature_denied()`, `_quota_denied()` → `frontend.py` / `api_ads.py`
- `developing_write_block_response()` → `http_security.py` `before_request` (visit-mode write block on mapped mutation paths)
- `resolve_developing_mutation_page()` → request path → owning `page.*` via `DEVELOPING_VISIT_MUTATION_PATHS` (boundary-aware longest-prefix, `EXCLUDE` wins)
- `build_developing_visit_context()` / `developing_visit_denial_response()` → visit banner+modal payload / 403-or-flash denial
- `get_user_nav_page_developing_map()` → sidebar “Developing” state incl. `visit_allowed`
- `get_reviewer_preview_config()` / `is_reviewer_preview_active()` → published `reviewer_preview` blob (③e)
- `is_reviewer_preview_user()` → `meta_reviewer.py` (env email AND published flag)
- `verify_owner_password()` → `owner_verify_service.py` — 403 `requires_password` precondition on wallet-covered credit buys (before payment CSRF/idempotency)
- `get_user_quota_snapshot()` → `/api/feature-control/quota-snapshot` + `studio.html` limits UI

### Campaigns
- `apply_plan_teaser()`, `set_user_override()`, `clear_user_override()`
- `get_cost_ledger_summary()` → ledger tab (includes `ads_ai_credits` per user)

---

## 6. API Endpoints

### Admin feature control

| Method | Route | Purpose |
|--------|-------|---------|
| GET | `/admin/system-control` | HTML page |
| GET/POST | `/api/admin/feature-control/matrix` | Load/save draft |
| POST | `/api/admin/feature-control/publish` | Publish live |
| GET | `/api/admin/feature-control/ledger` | Cost ledger |
| POST | `/api/admin/feature-control/override` | Custom user rule |
| GET | `/api/admin/feature-control/users` | User dropdown |
| POST | `/api/admin/trigger-teaser` | Plan teaser campaign |
| POST | `/api/admin/push-update` | Push notification to all |

### OmniAds (`api_ads.py`)

| Method | Route | Gates |
|--------|-------|-------|
| GET | `/ai_ads_control` | page guard |
| GET | `/api/ads/status` | page + credits preview |
| GET | `/api/ads/connect-url` | `platform.meta_ads` + WIP block (action GET) |
| GET | `/ads-meta-callback` | OAuth (session) + WIP block (write) |
| POST | `/api/ads/select-account` | account limit |
| POST | `/api/ads/sync` | `api.medium.ads_insights` quota |
| POST | `/api/ads/ai-scan` | credits (deduct in worker) |
| POST | `/api/ads/generate-angles` | quota + 2 cr |
| POST | `/api/ads/catalogs/sync` | quota + 1 cr |
| POST | `/api/ads/recommendations/:id/approve` | `api.high.ads_automation` |
| GET | `/api/ads/credits` | credit preview |
| POST | `/api/ads/credits/buy` | wallet → cr; `confirm_password` required (owner re-auth) |
| POST | `/api/ads/credits/recharge` | wallet-covered branch → `confirm_password`; shortfall → payment gateway |

### Socket events (OmniAds)

| Event | When |
|-------|------|
| `ads_sync_complete` | Insights sync finished |
| `ads_recommendation_new` | AI scan produced a recommendation |
| `ads_credits_updated` | Balance changed after deduct/buy |
| `ads_credits_insufficient` | Scan blocked — low balance |
| `ads_action_executed` | Automation action completed |
| `ads_catalog_synced` | Catalog items refreshed |

---

## 7. Enforcement Status

| Module | Status | Entry point |
|--------|--------|-------------|
| Studio daily images | ✅ | `get_quota_status` + `limit_warning` |
| Studio monthly videos | ✅ | `get_quota_status` |
| Pro voice (TTS) | ✅ | `resolve_voice_tier` + Redis quota |
| Studio Replicate model | ✅ | `get_studio_image_model()` |
| Media upload MB | ✅ | `get_media_limits_for_user()` |
| Storage MB | ✅ | `get_storage_limit_mb()` |
| Shop limits | ✅ | `get_shop_limits_for_user()` + messages |
| Page route blocking | ✅ | `_guard_feature_page()` |
| **Developing Preview (WIP)** | ✅ | Matrix `page_developing_preview` · Admin **③d** · Publish Live · “Developing” badges (nav/landing/pricing/guides) · read-only visit mode (plan-eligible) · write guard · bypass master or custom `bypass_developing` |
| **Reviewer Preview** | ✅ | Matrix `reviewer_preview` · Admin **③e** · Publish Live · env `META_REVIEWER_EMAIL` account gets light `/ai_ads_control` (Connect + KPI + advisor basics) — inert until published |
| Webhook receive (zero-cost) | ✅ | `check_webhook_receive_allowed()` in Celery router |
| Webhook AI | ✅ | `meta_service` |
| Broadcast quota | ✅ | `api_inbox` |
| Platform connections | ✅ | `api_social` (incl. WhatsApp connect gate) |
| Exclusive social verify (FB/IG/YT/TT) | ✅ | Matrix defaults limit **1 verified**/platform; count ignores locked/retired; WA untouched |
| Teaser + push | ✅ | admin routes + tab ⑪/⑬ |
| Strict cost control | ✅ | broadcast config |
| **OmniAds page** | ✅ | `page.ai_ads_control` |
| **OmniAds Meta connect** | ✅ | `platform.meta_ads` lifetime limit |
| **OmniAds insights sync** | ✅ | `api.medium.ads_insights` (free, quota only) |
| **OmniAds AI scan** | ✅ | 5 cr wallet + Celery |
| **OmniAds angles** | ✅ | quota + 2 cr |
| **OmniAds catalog sync** | ✅ | quota + 1 cr |
| **OmniAds automation** | ✅ | `api.high.ads_automation` (Pro) |
| **Ads credit wallet** | ✅ | `ads_credit_service` + Redis lock |
| **Ads credit badge UI** | ✅ | `#ads-credits-badge` in header |
| Studio credit wallet | 🔶 | `studio_credit_service` + matrix flag (flag-gated) |
| Studio UI plan limits | ✅ | `studio.html` reads published matrix snapshot (no hardcoded PLAN_LIMITS) |

### Default OmniAds matrix (seed)

| Feature | Basic | Advance | Pro |
|---------|-------|---------|-----|
| `page.ai_ads_control` | off | on | on |
| `platform.meta_ads` | 0 | 1 account | 3 accounts |
| `api.medium.ads_insights` | 0/day | 5/day | unlimited |
| `api.low.ads_copy_generate` | 0/day | 20/day | 200/day |
| `api.medium.ads_catalog_sync` | 0/day | 3/day | 20/day |
| `api.high.ads_automation` | off | off | 50/day |

---

## 8. Phase 3 — Partial (Sprint A closed)

| # | Mission | Status | Notes |
|---|---------|--------|-------|
| 1 | **Studio credit wallet** | 🔶 | `studio_credit_service` live — flag-gated (`studio_credits_enforced`) |
| 2 | **Nightly cost ledger job** | ✅ | `tasks.nightly_feature_ledger_task` + Redis cache |
| 3 | **Ledger CSV export** | ✅ | `GET /api/admin/feature-control/ledger/export` |
| 4 | **Socket feature unlock** | 🔶 | `feature_matrix_published` emit live; instant unlock UX incomplete |
| 5 | **Frontend quota badges** | ✅ | `/api/feature-control/quota-snapshot` + `feature_quota_badge.js` (Sprint A: gemini define-order bug fixed) |
| 6 | **Relational plan tables** | ⏳ | Optional future — JSONB matrix remains source of truth |
| 7 | **A/B teaser analytics** | 🔶 | `feature_teaser_events` + conversion log — not full A/B campaign |
| 8 | **Moderator limits** | ✅ | `account.max_moderators` in matrix + `auth.py` |

### Sprint A (2026-08-28) — closed

| Fix | Status |
|-----|--------|
| Quota snapshot `gemini_lite`/`gemini_full` define-before-use | ✅ |
| WhatsApp connect gate on `/api/save-meta-token` | ✅ |
| `webhook.meta.receive` gate in Celery webhook router | ✅ |
| `studio.html` hardcoded `PLAN_LIMITS` removed → matrix snapshot | ✅ |
| Docs `docs/` ↔ `static/docs/` Phase 3 status aligned | ✅ |

**Enable Studio wallet:** One resolver — `is_studio_credits_enforced()` in `feature_control_service.py`:
1. Env `STUDIO_CREDITS_ENFORCED=true|false` (hard override)
2. Else matrix `broadcast.studio_credits_enforced` via **⑩c Credits Hub** toggle → **Publish Live**
3. Quota snapshot includes `studio_credits_status` with active source

**Still open (Sprint D+):** dynamic catalog UI, Live Users tab.

### Sprint C (2026-08-28) — closed

| Fix | Status |
|-----|--------|
| `ShopPlanLimits` write path removed — matrix-only enforcement | ✅ |
| Legacy `/api/admin/shop-plan-limits` POST → 410; GET read-only from matrix | ✅ |
| `broadcast_config.json` export-only on publish (never read) | ✅ |
| Legacy `/api/admin/update-broadcast-config` → redirect System Control | ✅ |
| `PLAN_MEDIA_LIMITS` removed — matrix `media_limits` only | ✅ |
| Studio credits single resolver + `studio_credits_status` in snapshot | ✅ |

### Sprint B (2026-08-28) — closed

| Fix | Status |
|-----|--------|
| Inbox keys: `inbox.handover`, `inbox.saved_replies`, `inbox.broadcast_from_inbox` + route gates | ✅ |
| `/api/generate` + `/api/chat` daily quota (`gate_api_feature` + `record_api_feature_usage`) | ✅ |
| Blocked pages hidden from sidebar nav (`nav_page_flags`) | ✅ |
| Woo sync min interval (`platform.woo_sync_interval`) on `/api/woo/get-products` | ✅ |
| Own vs system WABA (`platform.whatsapp_own_waba` / `platform.whatsapp_system_waba`) | ✅ |

---

## 9. Database Migration

```bash
# Windows PowerShell
$env:PYTHONIOENCODING='utf-8'
flask db upgrade

# Or one-time setup (columns + seed + publish):
python scripts/setup_feature_control_db.py
```

Columns on `admin_settings`:
- `feature_control_matrix` (JSONB)
- `feature_control_version` (Integer)
- `feature_control_published_at` (DateTime)
- `strict_cost_control` (Boolean)

OmniAds also uses:
- `user_wallets.ads_ai_credits` (Integer)
- `meta_ads_connections`, `meta_ads_ai_recommendations`, `meta_ads_action_logs` (`ads_models.py`)

---

## 10. Admin Workflow Quick Reference

1. **Edit limits** → `/admin/system-control` → change matrix → **Save Draft** → **Publish Live**
2. **Teaser** → Tab ⑪ → select plan + feature + days → Launch
3. **Grant Ads credits** → `/admin/users` → wallet type `ads_ai_credits`
4. **Verify enforcement** → hit API as test user → expect denial/warning before limit cross
5. **Verify OmniAds** → `/ai_ads_control` as Advance user → sync (free) → scan deducts 5 cr
6. **Ledger** → Tab ⑫ → review API cost vs revenue per plan (includes `ads_ai_credits`)
7. **Verify Developing Preview** → Tab ③d → publish a page WIP → “Developing” on nav + landing/pricing/guide; plan-eligible visit = banner + once-per-session modal; page-owned POST → 403 `developing_preview`
8. **Verify Reviewer Preview** → Tab ③e → toggle on → Publish Live → log in as the env `META_REVIEWER_EMAIL` account → `/ai_ads_control` shows the light surface; flag off restores the plan-gated page

### Exclusive social verify — Publish Live checklist (FB / IG / YT / TikTok)

Code seed defaults (`_FEATURE_RULE_OVERRIDES`): `platform.facebook`, `platform.instagram`, `platform.youtube`, `platform.tiktok` = **limit 1** (lifetime) on Basic / Advance / Pro / Custom. Quota counts **verified** connections only; locked preview rows do not consume a second slot. WhatsApp (`platform.whatsapp*`) and WooCommerce keep the generic category platform defaults — do not change them for this product rule.

**After deploy:** Admin → System Control → confirm those four keys are **1** on every plan → **Save Draft** → **Publish Live**. Git deploy alone does not update the published Redis matrix. Merge/save/publish also clamps draft rows that still match legacy category values (Advance=3, Pro=10, Custom unlimited).

### Publish → public pricing sync (not a marketing CMS)

```
Admin System Control → Save Draft → Publish Live (Redis + version bump)
  → GET /api/landing-plans
  → landing.js / pricing_live_sync.js applySnapshot()
  → #pricing cards + stats + matrix version only
```

| Source | `/` (#pricing) | `/pricing` | Marketing guides (`/ai-commerce` …) |
|--------|----------------|------------|-------------------------------------|
| Plan price / cycle / storage | Yes (~45s poll) | Yes (~45s poll) | No |
| Feature enable/limit (mapped keys in `_build_landing_plan_features`) | Yes — pricing bullets | Yes — pricing bullets | No |
| Pricing card copy overrides (`pricing_bullets` text/tag — Plans tab "Pricing card copy" editor) | Yes — pricing bullets | Yes — pricing bullets | No |
| “Developing” WIP badge (`page_developing_preview`) | Yes — module/hub cards + pricing bullets | Yes — pricing bullets | Yes — guide hero pill + hub card (`MARKETING_SLUG_PAGE_MAP`) |
| Core/extra modules, previews, hero copy | No — `landing_service.py` (only the `developing` badge syncs) | — | — |
| Guide page content | No | — | `marketing_pages_service.py` |

- App plan gates (Studio lock, quotas, etc.) update on Publish Live for in-app UI — separate from marketing modules.
- Full admin CMS for landing/marketing copy is **not** implemented; edit code locally → push → live pull.

---

## 11. OmniAds Credit Packages

| Pack ID | Credits | Price (BDT) | Label |
|---------|---------|-------------|-------|
| `ads_50` | 50 | ৳99 | Starter 50 |
| `ads_200` | 200 | ৳349 | Growth 200 |
| `ads_500` | 500 | ৳799 | Scale 500 |

Buy path: main wallet balance → instant cr **or** payment gateway (`purpose: ads_ai_credits`) when balance short.

Pack fields extended (badge/bonus/sort + coverage preview) — schema in §12.

---

## 12. Unified buy-credit pack schema (credit marketplace)

One pack shape drives every purchased pool
(CHG-20261225-buy-credit-marketplace). Admin edits packs in Credits Hub →
**Publish Live**; the `credit_costs` blob is the only price/pack source — no
app-side price hardcode.

```text
credit_costs.<list>[] top-level keys:
  wa_packages · meta_packages · studio_packages · ads_packages

per pack:
  {id, credits, price_bdt, price_usd, label,
   badge: 'popular' | 'best_value' | '',
   bonus_credits: int,   # purchased pool only — never a gift bucket
   sort: int}
```

`_sanitize_package_list` pins ids to the seed ids (unknown ids drop — admin
edits fields, never adds/removes packs) and coerces the extended fields with
backward-compatible defaults — old published blobs resolve without a Publish.

`wa_packages` seed (publish-overridable):

| id | credits | price_bdt | label |
|----|---------|-----------|-------|
| `wa_100` | 100 | 350 | স্টার্টার ১০০ |
| `wa_500` | 500 | 1600 | গ্রোথ ৫০০ |
| `wa_2000` | 2000 | 5600 | স্কেল ২০০০ |

### Computed equivalence — `credit_coverage(pkg, wallet, rate=None)`

Service returns numbers only; `app_i18n` renders the strings
(`{unit, coverage, coverage_max, per_unit_bdt, per_credit_bdt,
secondary_unit, secondary_coverage, free}`).

| wallet | headline | per-unit | edges |
|--------|----------|----------|-------|
| `wa` / `meta` | `coverage` = credits ÷ `wa_cost_per_msg` / `meta_cost_per_msg` messages | `per_unit_bdt` = price ÷ coverage (৳/msg) | `rate=` overrides the pool rate (WA custom-category quote); cost 0 → `free: True`; cost None → `coverage: None` |
| `studio` | `coverage`–`coverage_max` range over **live** action costs (dormant `photo_*`/`screenshot_order` excluded) | `per_credit_bdt` (৳/cr) | single live action → single number |
| `ads` | `coverage` = credits ÷ `ai_scan`; `secondary_*` = credits ÷ `angle_generate` | `per_credit_bdt` | — |

The WA custom-amount tab quotes the same resolver with `rate=` set to the
chosen message-category rate.

### Buy endpoints

| Pool | Pack buy | Custom amount |
|------|----------|---------------|
| WA | `POST /api/wallet/buy-wa-package` → `purchase_wa_package` | `POST /api/wallet/buy-wa-credits` → `purchase_wa_credits` (flat `wa_buy_rate_bdt`) |
| Meta | `POST /api/wallet/buy-meta-package` → `purchase_meta_package` | — |
| Studio | `POST /api/studio/credits/buy` → `ai_credit_service.buy_credits_from_wallet` | — |
| Ads | `POST /api/ads/credits/buy` → `ads_credit_service.buy_credits_from_wallet` | — |

All four buy paths honor `bonus_credits`: `credits_exchanged` = credits +
bonus, the bonus lands the **purchased** pool (gift buckets untouched —
gift-first drain order unchanged). Idempotency is the same NX-marker +
wallet row-lock + durable `PaymentHistory` stack as `purchase_meta_package` —
a replay returns the recorded result, never a double credit.
`PaymentHistory.description` = `{pool_label} · {label} (+{bonus} বোনাস)` —
the legacy `(SMS)` wording is gone.

Coverage echoes ride existing payloads (SSR `wa_packages`/`meta_packages`,
`credit_preview` package lists) — the number a merchant sees is derived from
the published blob, never from a free-text label.

### Admin Credits Hub

`wa_packages` grid plus badge/bonus/sort columns on every pool; a
merchant-preview column shows the computed equivalence before Publish;
"Spend rates" vs "Buy packs" group split; a WA pack-vs-custom rate **warn
chip** (warn-only — a pack priced worse than the flat rate is dead stock,
the admin decides).

**Drift risk:** `pkgCoverage()` in `admin_system_control.js` is a JS mirror
of server `credit_coverage` so draft values preview pre-Publish. If the
server resolver changes, update the mirror line-for-line — the admin preview
must equal the published echo.

---

*Last updated: 2026-12-26 · Phase 3 partial · Sprint A/B/C closed · CHG-20261025 developing visit mode · CHG-20261225 unified buy-credit pack schema*
