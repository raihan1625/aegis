---
name: aegis-live-incident
description: >-
  Live example-app incident triage: allowlisted terminal only (pm2/logs/health/git),
  then Evidence Pack + Local fix plan. Use on /var/www/example-app when the owner
  says incident, live check, analyze, dekho, issue, bug, log, or logs — not for
  code edits.
allowed-tools:
  - read
  - grep
  - glob
  - exec
permissions:
  deny:
    - write
    - edit
    - notebook_edit
---

# example-app live incident (terminal → Local plan)

## Confirm machine

Workspace or SSH must be Live (`/var/www/example-app`). If path is `E:\example-app`, do not pretend this is Live — use Local health only or ask the owner to open the Live window.

## Do

1. **MODE:** Agent or Plan with terminal OK; **PROCEED=no** for tracked writes.
2. Run only **allowlisted** commands as user `example-app` (see `docs/cursorrules-live-ops.md` § Live incident). Never root-shell `pm2`.
3. Collect symptom + signal (log lines, `/health`, pm2 status, queue depth if documented). Do not paste `.env`, tokens, or full secrets into chat.
4. Fill **full** Evidence Pack from `docs/evidence-pack-template.md` (Live incidents are rarely class S). **Approver** blank until owner names a person (`docs/domain-ownership.md`).
5. End with **Local handoff**: Local files list + copy-paste `NEXT CHAT` for Local `proceed` — then **STOP**.
6. Redeploy only if owner names full `APPROVED_SHA` (use `aegis-live-redeploy` skill).

## Do not

- Edit tracked files under `/var/www/example-app`.
- `git commit` / `git push` / `flask db migrate` / `npm run build:css`.
- Live code patch, ad-hoc SQL, or payment apply scripts unless the owner explicitly scopes a documented ops script.
- `@.env` or dump secrets.

## Source of truth

- `docs/cursorrules-live-ops.md` (allowlist + copy-paste prompt)
- `.cursor/rules/aegis-agent-security.mdc`
- `.cursor/rules/aegis-short-command.mdc`
- Packet: `docs/evidence-pack-template.md` / skill `aegis-evidence-pack`
