# Hook surface map — what aegis gates, where

Verified against `.devin/hooks.v1.json` + `.cursor/hooks.json` +
`.cursor/hooks/devin_adapter.py` (v0.2.3, 2026-12-31). The reviewer-facing
question this answers: **which agent tools hit which gate, and what is
deliberately NOT gated.**

## Devin runtime (`.devin/hooks.v1.json`)

### PreToolUse — six matchers

| Matcher (tool names) | Gate (`devin_adapter.py` kind) | What it checks |
|---|---|---|
| `exec` | `shell` | full `before_shell.decide` — secret-file ops, governance write-floor ops, live-write deny, bare-`pm2` rewrite (approvals may carry `updatedInput`), sibling-session busy-root ask |
| `read` `grep` `notebook_read` `find_file_by_name` `code_search` `mcp_read_resource` | `read` | `before_read_file.decide` — `.env`/credential-file read deny |
| `write` `edit` `apply_patch` `notebook_edit` | `baseline_pre` | `baseline_guard.decide_pre_tool_use` — TOP SECRET sealed deny (UNLOCK-absent), RESTRICTED ask, baseline-raise deny, quality floors |
| `write_to_process` | `stdin_scan` | stdin text routed through the **same** `before_shell.decide` command rules — stdin to a running shell is treated as a command |
| `run_subagent` `mcp_call_tool` | `scan` | serialized input scanned for secret-file refs (`.env*`, `*credentials*.json`) and live-DB names — **not** the full floor |
| `computer` `browser_tab` | `ungated_ask` | whole channel RESTRICTED → `ask` on every call (these tools bypass every path-based floor by design) |

### PostToolUse

| Matcher | Gate | What it does |
|---|---|---|
| `write` `edit` `apply_patch` `notebook_edit` | `baseline_after` | deny-by-revert floor (sealed writes that slipped are reverted) + restricted-op ledger |
| *(every tool)* | `scrub` | output secret scrub — secret values are redacted before the model sees tool output |

### Lifecycle

| Event | Gate | What it does |
|---|---|---|
| `SessionStart` `PostCompaction` `PostCompact` `ContextInput` | `session_context` | injects `[AEGIS SESSION CONTEXT]` ground truth (backlogs, UNLOCK state, anchors); writes/touches `.agent-session` beacon |
| `UserPromptSubmit` | `prompt` | secret-paste soft block — **fail-open by design** |

## Cursor runtime (`.cursor/hooks.json`)

`beforeShellExecution` → `before_shell.py` · `beforeReadFile` →
`before_read_file.py` · `beforeSubmitPrompt` → `before_submit_prompt.py`
(fail-open) · `preToolUse(Write|StrReplace)` → `baseline_guard.py pre` ·
`afterFileEdit` → `baseline_guard.py after`. Same floors, Cursor's event
names.

## Integrity + audit

- `integrity/manifest.sha256` — every gate file sha256-sealed; verified on
  every gated call (`_integrity_violation`); UNLOCK flag suspends while
  present.
- `integrity/gate-events.jsonl` — one line per **block/ask verdict only**
  (ts, kind, decision, tool, cwd — never reason text or tool input);
  ~2 MB rotation; logging is fail-open by design.

## Deliberately ungated (and why)

| Tool | Status | Reason |
|---|---|---|
| `webfetch`, `web_search` | **ungated — open residual** | network egress is open by default; a secret already in context could ride a fetched URL's params. Mitigations today: outbound scrub on tool output, `.env` read deny limits what reaches context. Tracked in the risk register. |
| `add_workspace_directory`, `request_scope` | ungated | both carry their own owner-approval dialog at the runtime layer — duplicating `ask` adds nothing |
| `browser_preview`, `read_page_content` | ungated | localhost preview / page-ref reads — no governed-surface side effect |
| `skill`, `todo_write`, `ask_user_question`, `get_output`, `read_subagent`, `kill_shell`, `mcp_list_tools`, `mcp_list_servers`, `close_browser_preview` | ungated | no governed-surface side effect; `get_output`/`read_subagent` output still passes the universal `scrub` PostToolUse |
| `computer`, `browser_tab` | `ask` only | path-based floors can't see GUI actions — whole-channel ask is the documented posture |

## Known limits of the map itself

- **Matcher whitelist staleness** — matchers name today's tool set; a
  *new* runtime tool ships ungated until added to `hooks.v1.json`.
  Mitigated 2026-12-31: the PostToolUse catch-all records every tool it
  sees (`integrity/seen-tools.txt`) and `session_context` screams
  `TOOL COVERAGE DRIFT` on any seen-but-ungated-undeclared name.
- **Subagent inheritance** — `run_subagent` is input-scanned. Probed
  2026-12-31: a spawned `devin -p` child session's exec + write sealed
  attempts were **both denied** by the floor (ledgered) — child sessions
  re-run the hooks on this runtime. In-process `run_subagent` untested
  (not exposed here); the durable floor is still the sealed deny on every
  write the child attempts.
- **Runtime coverage** — shipped hook points arm on **Devin CLI** and
  **Cursor**. Other agent runtimes get the rules layer (`.cursor/rules/`,
  `AGENTS.md`) but not the deterministic gates.
