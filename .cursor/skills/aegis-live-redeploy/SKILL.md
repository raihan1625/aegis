---
name: aegis-live-redeploy
description: >-
  Live example-app redeploy and PM2 ops as user example-app only. Use when the owner
  says redeploy, deploy, pull, health, pm2, log, or logs on Live
  (/var/www/example-app).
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
triggers:
  - user
---

# example-app live redeploy

## Do

1. Confirm workspace or SSH context is Live (`/var/www/example-app`). No tracked file edits.
2. **Redeploy** only when the owner names the full SHA on `origin/main`:

```bash
sudo -u example-app -i
cd /var/www/example-app
APPROVED_SHA=<full commit SHA on origin/main> bash scripts/redeploy.sh
```

3. Backup override only with owner-supplied non-empty `DEPLOY_EXCEPTION_REASON` and a future `DEPLOY_EXCEPTION_UNTIL` (UTC ISO-8601).
4. **health** / **pm2** / **logs**: run as `example-app` (`sudo -u example-app pm2 …` or `sudo -u example-app -i`). Never root-shell `pm2`.
5. Bugs / log triage → skill `aegis-live-incident` (allowlisted terminal → Evidence Pack + Local handoff), not a Live patch.

## Do not

- `git commit` / `git push` / `flask db migrate` / `npm run build:css` on Live.
- Dump `.env` or secrets into chat.

## Source of truth

- `.cursor/rules/redeploy-discipline.mdc`
- `.cursor/rules/aegis-agent-security.mdc`
- `docs/cursorrules-live-ops.md`
