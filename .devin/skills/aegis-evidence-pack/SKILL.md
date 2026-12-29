---
name: aegis-evidence-pack
description: >-
  Fill a Aegis Evidence Pack then stop (no code). Use when the owner says
  check, pack, dekho, issue, bug, chat, inbox, incident, or asks for a change
  packet before proceed. On Live, pair with aegis-live-incident for terminal.
allowed-tools:
  - read
  - grep
  - glob
permissions:
  deny:
    - write
    - edit
    - notebook_edit
---

# Aegis evidence pack

## Do

1. Detect machine from workspace path (`E:\example-app` Local vs `/var/www/example-app` Live).
2. On **Live**, if status/logs are missing, run allowlisted terminal first (skill `aegis-live-incident`) then fill the pack.
3. Open and fill **only** `docs/evidence-pack-template.md` (short block for class S non-elevated; full block otherwise). Live incidents default to the **full** block.
4. Elevated / L / XL: leave **Approver** blank until the owner names a person (`docs/domain-ownership.md`).
5. Output the filled packet (+ Local NEXT CHAT when on Live). **STOP** — no tracked edits, no Local implement, no Live patch.

## Do not

- Invent a second packet format or restate `.cursor/rules/` policy here.
- Treat Live `fix` / `patch` / `koro` as a write — pack + Local file list only.

## Source of truth

- Template: `docs/evidence-pack-template.md`
- Vocab / stop rules: `.cursor/rules/aegis-short-command.mdc`
- Seats: `docs/domain-ownership.md`
