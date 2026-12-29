# fake risk register — standing-backlog scan fixture

## R1 — some entry

Body text that is not a backlog section.

## Standing backlog — migrated fixture

- [x] **landed item** — already applied; must not count.
- [ ] **event-trigger item** — waits on an upstream release.
  **Trigger: dependency ships.**
- [ ] **unlock-trigger item** — pre-authorized for the window.
  **Trigger: the next `integrity/UNLOCK` window** — batch it in.
- [ ] **owner-side item** *(owner)* — needs an owner decision, not code.

## Notes after the section

- [ ] this row is outside the section and must not count.
