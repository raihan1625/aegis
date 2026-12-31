# Security Policy

## Supported versions

| Version | Supported |
| ------- | --------- |
| `main` (latest release line) | Yes |
| Older tags / forks | No |

Only the current release line receives security fixes.

## Reporting a vulnerability

**Do not** open a public GitHub Issue for security problems.

Report privately through **GitHub Security Advisories**: on the repository page,
open **Security → Advisories → New draft security advisory** (or the "Report a
vulnerability" button when private vulnerability reporting is enabled). This
keeps the report out of public view and gives the maintainer a private channel
to coordinate a fix — no personal email address required.

Include:

- Description and impact
- Steps to reproduce
- Affected area (rules, hooks, skills, CI gates, docs, etc.)
- Proof-of-concept if available (no destructive testing)

## Scope

- This repository and the governance layer it ships (rules, hooks, skills,
  integrity manifest, install docs)
- **Out of scope:** automated scanning of a *deployment* running the kit
  without written permission, social engineering, denial-of-service, and
  vulnerabilities in a consumer's own application code (report those to the
  deployment's owner)

The honest claim boundary — which published bypass classes aegis covers,
mitigates, or leaves open — lives in `docs/threat-model.md`. Reports about
any class marked open there are still welcome; they are tracked residuals,
not unknowns.

## Safe testing

- Use a **local** development environment and test credentials only
- Do not access other users' data or any production `.env` / database

## What to expect

- Acknowledgment within **7 business days**
- We may ask for clarification; we will not share your report without consent
- Coordinated disclosure: please allow reasonable time to fix before public disclosure

## Secrets and credentials

If you accidentally exposed a secret in a report or PR, rotate it immediately
and tell us — do not paste live API keys, app secrets, or database URLs in
issues or chat.
