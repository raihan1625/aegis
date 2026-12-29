# Disproof strategy — Scope 1

The claim this project is built to disprove: **"Cognition (or any agent
vendor) can build this layer internally with bigger resources."**

At code level the claim is true — hooks, gates, rules are weeks of work for
a strong team. The project's architecture therefore makes the product
**the data and methodology**, with code as the carrier.

## The three un-copyable assets

| Asset | Why an internal version lacks it |
|-------|----------------------------------|
| Time-in-production scar catalog (risk register R1–R25+, growing) | Failure knowledge is a product of elapsed time under real load — a team can design gates but cannot know *which* gates without the failures |
| Cross-runtime neutrality (Cursor + Devin adapters, one `decide()` core) | A vendor's internal governance is first-party and single-runtime — a self-audit. A neutral third-party layer is structurally more credible to enterprise buyers, like external audit vs internal review |
| Living reference deployments (two stacks) | A merchant-facing SaaS (Python/Flask) running governed agents for ~7 months, **plus** a live WooCommerce storefront theme (PHP) governed by the same contract method — portability demonstrated, not just claimed |

## Product principles (disproof-first)

1. **Every claim carries a falsifiable artifact** — gate-events ledger,
   matrix testdata, registry cases. A rival must be measured against ours,
   and they have published no equivalent measurement.
2. **Portability is the headline.** "Governance for Devin AND Cursor AND
   any hook-capable runtime" — a vendor-internal version will never run on
   a competitor's runtime; ours does.
3. **Falsifiable publication cadence** — versioned releases + measurement
   reports. Head-start timestamps cannot be retroactively manufactured.
4. **Distribution is the hedge.** If the vendor ships first-party
   governance, distribution could crush an external kit — so the
   Marketplace/plugin listing is a *required* leg, not optional: already
   installed beats newly bundled.

## Honest limits

- The claim is only weakened, never killed — a vendor with real customers
  will eventually accumulate equivalent scars. The strategy buys position,
  not permanence.
- The measurement report (deferred: ≥30d gate-events data) is what turns
  "we believe this helps" into "here is the defect-escape delta" — the
  disproof is incomplete until that report exists.
