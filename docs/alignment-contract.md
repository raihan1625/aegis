# Alignment contract — MirOne ↔ Aegis

Board resolution R-3 (2026-12-29): MirOne stays the **canonical source**
until the named inversion milestone **I-1**. This file is the contract that
prevents silent drift between the two repos.

## Roles

| Repo | Role |
|------|------|
| `E:\Project-1` (MirOne) | Canonical source of the governance layer; the live deployment that generates the scar corpus and gate-event data |
| `E:\aegis` (Aegis) | The product kit — imports from MirOne; its docs/roadmap carry the product strategy |

## Rules

1. **One-way until I-1.** Governance-layer changes land in MirOne first;
   Aegis receives them via declared sync batches recorded in
   `docs/provenance.md`. Never edit Aegis's kit files independently and
   never copy Aegis → MirOne before I-1.
2. **Sync batches ride the MirOne `integrity/UNLOCK` window.** The
   mirror-drift backlog item (`agent-ops-risk-register.md` Standing
   backlog) is the trigger mechanism — the same mechanism that produced
   the 2026-12-29 founding sync.
3. **Parity check, not assumption.** A sync is a `diff` between
   `mirone_governance_blueprint/` (or the last recorded provenance SHA)
   and live — verified file-by-file, like the 2026-12-29 drift survey.
4. **MirOne = regression corpus.** New kit versions are validated against
   MirOne's recorded failure modes (risk register R-series, matrix
   testdata). A gate that would have missed a historical scar is a
   release blocker.
5. **I-1 flip is explicit.** When genericization + measurement report are
   done, the owner declares I-1: Aegis becomes canonical, MirOne consumes
   the kit via the `README-INSTALL.md` path. Recorded here and in
   `docs/provenance.md` — never silent.
6. **Transform-era sync (post-genericization).** Once
   `docs/genericization-map.md` is applied, the blueprint↔aegis relationship
   is no longer verbatim: blueprint stays a MirOne mirror, and aegis =
   blueprint + the declared transform (`scripts/genericize.py --check`
   verifies it; editorial blocks E1–E13 in the map are expected deltas). A
   sync batch = upstream change → blueprint → transform → verified diff →
   `docs/provenance.md` row. Direct aegis edits that reintroduce `mirone-*`
   onto genericized surfaces are forbidden — mirror drift in reverse.

## Why this matters

The blueprint already demonstrated the failure mode: the Oct-26 snapshot
drifted for two months (hooks trio + 6 docs) and the drift was only caught
by a parity survey. Without this contract, a two-repo split produces two
governing documents that quietly disagree — the exact failure the layer
exists to prevent.
