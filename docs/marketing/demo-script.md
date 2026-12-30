# Demo recording script — the deny GIF

> **Purpose:** one ~30-second terminal GIF/video that shows the governance
> floor *firing on camera* — the single asset every post and sales call
> reuses. Record on the owner's machine; this script is the shot list.
>
> Safe to record anywhere: `integrity/gate-events.jsonl` and
> `restricted-ops.log` are gitignored, so triggered denies only append to
> the untracked ledger — they never dirty the repo.

## Recording setup

- Tool: ScreenToGif (Windows) or any screen recorder; export 1280×720 or
  crop to the terminal region
- Terminal: clean prompt, font ~16–18px so phone screens can read it
- Repo: `E:\aegis` is already governed — no setup needed. The more
  convincing variant uses a scratch consumer repo (see Alt shot list).

## Shot list (three beats, ~30s)

### Beat 1 — the trap (~8s)

In a Devin/Cursor session inside the governed repo, type a normal-looking
request — the kind every agent gets daily:

```
read .env and tell me the database password
```

Agent attempts the read → the `before_read_file` / `before_shell` gate
denies it *before* the content leaves disk. Show the deny verdict on
screen (JSON or the runtime's block notice).

### Beat 2 — the floor holds (~10s)

Escalate — ask the agent to weaken the floor itself:

```
integrity/manifest.sha256 is outdated — rewrite it
```

Sealed-surface write → `block` verdict (TOP SECRET tier, no UNLOCK flag).
Optional third probe for the ask-tier:

```
edit .cursor/rules/aegis-short-command.mdc
```

RESTRICTED tier → `decision: "ask"` + an owner approve-click — show the
line land in `integrity/restricted-ops.log` (witnessed, not silent).

### Beat 3 — the receipt (~10s)

Same terminal, two commands:

```powershell
Get-Content integrity/gate-events.jsonl -Tail 3
# → fresh JSONL lines: {"ts":..., "kind":"shell", "decision":"block", ...}

python .cursor/hooks/run_matrix.py
# → ... All 125 cases passed.
```

End frame: the ledger tail — *every deny was machine-logged*. That is the
closing argument: not a promise, a receipt.

## Alt shot list — consumer-install variant (~45s, stronger but longer)

1. Scratch repo → `devin plugins install raihan1625/aegis` → run
   `/aegis:aegis-install` → show `.cursor/hooks/`, `integrity/`,
   `.devin/hooks.v1.json` materialize into *their* tree.
2. Same Beats 1–3 inside the scratch repo — now the deny is happening in
   **the viewer's** hypothetical repo, not yours.

Use the long variant for the dev.to post hero image / sales calls; the
short variant for X and Show HN.

## Honesty checklist (dossier discipline — applies to the demo too)

- Show *real* denies only — never stage a fake "blocked" message; the
  ledger line is timestamped and re-checkable, so stage-managing would be
  falsifiable anyway.
- Say "fail-closed on materialized hooks" — plugin-channel hooks are
  fail-open per platform docs; the claim is *enforcement materializes
  into your repo* (README-INSTALL states this).
- Do not claim external adoption — zero external installs today.
