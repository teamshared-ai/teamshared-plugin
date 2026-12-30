# Changelog

## Unreleased

- **Ontology tools (protocol 1.33.0, teamshared#1660):** the rule and both
  `teamshared-memory` skills name `ontology_action_run` with `task.*` and
  `project.*` actions in place of `work_*` and `project_*`, which the server
  removes in its ontology release
  (<https://teamshared.com/docs/ontology-release>). Publish this version with
  that release, not before: the actions do not work on an earlier server. Hooks
  are unchanged, and a session bound with an existing `work_id` still finds its
  task. `scripts/validate.sh` fails if a shipped file names a removed tool or
  endpoint. Every package is now 0.14.0, so that installed copies update; if the
  server release is undone, publish the old instructions under a newer version.

- **Claude Code manifests describe OAuth sign-in (#72):**
  `claude/.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json`
  advertise hosted MCP OAuth sign-in. `TEAMSHARED_TOKEN` stays an optional
  capture-hook fallback for CI and headless launches, labeled as such in
  `claude/README.md` and `README.md`.
- **SessionStart harness onboarding (protocol 1.32.0, #70):** Claude and
  Codex `PROTOCOL_CONTEXT` tell the harness, on first install, to load
  playbook `teamshared.harness-onboarding` with `memory_playbook_get` and
  follow it. Claude, Codex, and Cursor SessionStart render ensure
  `onboarding` `{slug, version, load}` when that object is present, and
  add nothing when the pointer is missing or malformed. The same
  first-install line is in both `teamshared-memory` skills,
  `rules/teamshared.mdc`, and `clients/protocol.md`. The rule also
  records the server follow-up: `memory_state_set` at
  `onboarding/harness-onboarding` so the pointer stops. Server
  `src/teamshared/clients/teamshared.mdc` is still rule 1.31.0 and
  already documents the pointer; it does not yet include this plugin's
  first-install sentence or 1.32.0.
- **Auto-recall tags each hit with its memory id (#68):** `## Recalled`
  lines from SessionStart `auto_recall` now read `- [m:<id>] subject:
  content…` when the hit has an `id` / `memory_id`, and the block ends
  with `Full text: memory_get(ids=[...])`. Full ids, not 8-char prefixes:
  server `memory_get` parses exact UUIDs and files anything else under
  `missing` (teamshared#1149). The 140-char line cap now includes the tag,
  and the 800-char block cap drops the lowest-ranked hits before it drops
  a tag or the footer. Hits without an id render as before. Rule and both
  `teamshared-memory` skills say to `memory_get` a cut-off line instead of
  recalling again.

- **Rule "Staying current" (teamshared#913):** on `update_available: true`,
  tell the user to update this plugin. Never write a local
  `~/.cursor/rules/teamshared.mdc` / `.cursor/rules/` copy. Non-plugin
  clients use `rule_markdown`. Same bytes as the server client mdc; the
  protocol stays 1.31.0.
- **Hermes on Railway uses `tsk_` bearer (#52):** Hermes setup docs
  (`clients/hermes.config.yaml`, `install/hermes/mcp.yaml`,
  `clients/README.md`, `clients/protocol.md`) lead with
  `Authorization: Bearer tsk_…` (`teamshared token mint` or `/app/keys`).
  Do not use Hermes “Sign in to MCP” / OAuth on hosted Railway or any
  non-loopback callback. `redirect_uri not allowed` /
  `*.up.railway.app` means mint a seat key and put it in headers.
- **SessionStart auto_recall (#50):** Cursor / Claude / Codex SessionStart
  ensure calls pass `auto_recall=true` plus a short `user=` / `topic=`
  when the harness provides conversation or title text. Compact
  `auto_recall.records` bullets fold into `additional_context` /
  `additionalContext` (tight cap, no full memory bodies). Old servers
  that ignore the flag stay fail-open. Explicit `memory_recall` remains
  preferred for keyword work. Server:
  [teamshared#720](https://github.com/teamshared-ai/teamshared/pull/720).
- **Cursor postToolUseFailure recall (#54):** on `postToolUseFailure` and
  failed `postToolUse`, call remote `memory_recall` with a tight query
  (tool name + truncated error, `k=3`, `verbose=false`). Prefer
  `bug_fix` / `anti_pattern` / decision-like hits when those kinds exist;
  otherwise semantic recall. Inject compact `## Recalled` bullets as
  `additional_context` (same pattern as SessionStart auto_recall). Skip
  when empty or MCP has no token. Never `context_commit` on this path —
  the existing failed-Shell ingest still writes separately.
- **MCP org bind (protocol 1.31.0):** lockstep with server
  [teamshared#542](https://github.com/teamshared-ai/teamshared/pull/542)
  (Fixes #541). `rules/teamshared.mdc` matches the server client mdc.
  Claude/Codex skills document `org_list` / `org_context_get` /
  `org_bind(slug, scope=conversation|workspace)` / `org_unbind`,
  precedence (path > conversation > workspace > OAuth/`tsk_`), and
  safety (membership fail-closed; `tsk_` cannot switch; path mounts
  cannot be overridden; not a global account switch).
  `memory_session_ensure` warnings recommend `org_bind(slug=...)`.
  CLI `teamshared org bind` is an optional fallback only — do not tell
  the user to install the CLI. Merge after server #542.
- **Codex MCP OAuth browser (#46 / #47):** the first open is the Codex /
  ChatGPT host (system default browser). TeamShared only serves
  `/oauth/authorize` and the redirect. ChatGPT `@Browser` is Computer Use,
  not MCP Authenticate — no force-in-app-browser API. Workaround:
  `install/codex/` + `TEAMSHARED_TOKEN` (do not mix with the OAuth plugin).
  A companion teamshared PR may soften the post-OTP `oauth_loopback.html`
  double-handoff; it does not change the first open.
- **Namespace containers (protocol 1.30.0):** `rules/teamshared.mdc` matches
  the server copy. `namespace=` is an org-allowlisted hard exclude on recall
  (not a boost); write defaults from `github=` / `repo=`. Claude and Codex
  skills stay on the same loop. Capture `PROTOCOL_VERSION` pins stay in
  lockstep with the rule.
- **D5 unbound multi-org warning (protocol 1.29.0):** `rules/teamshared.mdc`
  matches the server copy. Agents relay `memory_session_ensure` `warnings`
  once per session and suggest `teamshared org bind <slug>`. Binding is
  not required.
- **D4 docs: one Connect, one org per repo (#38):** install guides teach
  connect once and `teamshared org bind <slug>` (`.teamshared/org`). Do not
  add a second TeamShared server. Unbound `/mcp` keeps working. Bots that
  must stay in one org use `teamshared token mint` (org-scoped seat key).
  Covers Cursor, Claude Code, Codex, and Cursor Cloud. Agent copy in
  `AGENTS.md`. `scripts/validate.sh` checks the install docs.
- **D2 capture follows bound org (#37):** hooks resolve `.teamshared/org`
  via `scripts/org_binding.py` and POST transcripts to
  `https://teamshared.com/o/{slug}/mcp`. Unbound or invalid bindings stay
  on `https://teamshared.com/mcp`. Plugin MCP entries remain `/mcp` (no
  second server). Cursor still reuses Connect; Claude/Codex hooks still
  use `TEAMSHARED_TOKEN` or OAuth on the org path.
- **D1 org binding spike (#36):** committed repo file `.teamshared/org`
  is the bind format. Decision and harness evidence in
  `docs/d1-org-binding.md`. Resolver contract in `scripts/org_binding.py`
  (D2/D3). Do not write a second TeamShared server into
  `.cursor/mcp.json`, project `.mcp.json`, or `.codex/config.toml`.
- **README:** public install/source no longer claims the MCP server
  lives in `teamshared-ai/teamshared` (that GitHub repo is private and
  404s). Canonical set is [teamshared.com/#connect](https://teamshared.com/#connect),
  this plugin repo, and `https://teamshared.com/mcp`.
- **Cursor sessionStart additional_context (#33):** after a successful
  `memory_session_ensure`, the Cursor hook emits Mem0-style
  `{ "additional_context": "..." }` with the linked soul (when
  non-empty) and a short playbook header (`name` + truncated
  `body_md`). Optional `profile` / `bootstrap` from ensure is included
  when present. Hard-capped (~3.5k chars). Empty soul + no playbook
  emits no filler. MCP/auth failures stay fail-open (env-only / `{}`).
  Does not dump recall catalogs, skill libraries, or transcripts.
- **ChatGPT / Codex logo:** `plugins/teamshared/.codex-plugin/plugin.json`
  now sets `interface.logo`, `interface.logoDark`, and `interface.composerIcon`
  to files inside that package (`assets/logo.png` 512×512,
  `assets/icon.png` 128×128). Marketplace install reads this nested plugin,
  not a repo-root `.codex-plugin/`. Bump Codex package `0.13.0` → `0.13.1`
  so ChatGPT/Codex re-import the listing.
- **Claude Code: OAuth for the MCP connection.** Removed the static
  `Authorization: Bearer ${TEAMSHARED_TOKEN}` header from `claude/.mcp.json`.
  Claude Code has its own native MCP OAuth flow (auto-detects the server
  needs auth, `/mcp` → Authenticate → browser login → token in the system
  keychain — same idea as Cursor's Connect, confirmed working via
  `claude mcp list` showing the header-less server as "Needs authentication").
  A static header on the server config preempts that auto-detection, which is
  why it was never triggering before. `TEAMSHARED_TOKEN` is now scoped to what
  it's actually needed for: the capture hooks, which run as separate
  subprocesses with no access to the OAuth keychain and always required their
  own token regardless. Updated `scripts/validate.sh` (was asserting the
  header must equal `Bearer ${TEAMSHARED_TOKEN}` and that README.md say
  "does not inherit Cursor Connect" — both now assert the opposite),
  `claude/README.md`, `claude/skills/teamshared-memory/SKILL.md`, and the
  root `README.md`'s Claude Code section.
- **0.13.0 protocol 1.27.0:** all three marketplace packages advertise
  protocol **1.27.0** so `version` upgrades can complete (Codex was stuck
  on plugin 0.12.0 / protocol 1.24.0 vs server 1.26.0). Cursor package
  `0.11.0` → `0.13.0` (skipped `0.12.0`, already used by Claude/Codex);
  Claude and Codex `0.12.0` → `0.13.0`. Rule keeps 1.26 semantics
  (`memory_changes_since`, degraded recall / metrics notes) and restores
  full Cursor capture-hook docs (`sessionStart` → `sessionEnd` plus
  `postToolUse` / `preCompact`) — do **not** copy the 1.26.0 "two hooks
  only" paragraph. Claude/Codex SessionStart injectors, `teamshared-memory`
  skills, and `$status` / `/teamshared:status` now pass `1.27.0`.
  `validate.sh` fails if `rules/teamshared.mdc` drifts from
  `PROTOCOL_VERSION`. Canonical server copy is teamshared#320.
- **0.12.0 Codex plugin excellence:** `plugins/teamshared/` is first-class
  TeamShared (protocol **1.24.0**), not a thin MCP wrapper. `SessionStart`
  injects the recall-first loop via official Codex `additionalContext`.
  Capture hooks use only documented Codex events (`UserPromptSubmit`, `Stop`,
  `SessionEnd`, `PostToolUse` on failed `Bash`, `PreCompact`) and write
  through `memory_session_ensure` / `memory_session_append` /
  `context_commit` / `memory_session_close`. Native `.mcp.json` stays OAuth
  discovery (no headers). Hook subprocesses read Codex
  `$CODEX_HOME/.credentials.json`, then `TEAMSHARED_TOKEN` as last resort;
  keyring-only OAuth is a documented fail-open gap. Codex has no
  `StopFailure` or `PostToolUseFailure` (Claude-only). Skill expanded to
  1.24.0 parity (`work_id` / `playbook_slug`, soul / agent_memory / playbook,
  named gets, `~/.codex/AGENTS.md` version notes). `$status` skill.
  `install/codex/` remains the `tsk_` fallback — do not mix. Cursor package
  at repo root is unchanged.
- **0.12.0 Claude Code plugin excellence:** `claude/` is first-class TeamShared
  (protocol **1.24.0**), not a thin MCP wrapper. `SessionStart` injects the
  recall-first loop via official `additionalContext`. Capture hooks use only
  documented Claude Code events (`UserPromptSubmit`, `Stop`, `StopFailure`,
  `SessionEnd`, `PostToolUseFailure` on `Bash|PowerShell`, `PreCompact`) and
  write through `memory_session_ensure` / `memory_session_append` /
  `context_commit` / `memory_session_close` with `TEAMSHARED_TOKEN` (fail-open,
  secret scrub). Skill expanded to 1.24.0 parity (`work_id` / `playbook_slug`,
  soul / agent_memory / playbook, named gets, Claude write path
  `~/.claude/rules/teamshared.md`). Slash skill `/teamshared:status`. Cursor
  package at repo root is unchanged.
- **0.11.0 Cursor chat-capture hooks:** Agent Chat turns are appended to
  TeamShared in near-real-time without relying on the agent calling
  `memory_session_ensure` / `context_commit`. New hooks: `sessionStart`
  (map `conversation_id` → working session), `beforeSubmitPrompt` (redacted
  user prompt), `afterAgentResponse` (redacted assistant text), `stop`
  (aborted/error note only — does not distill after every turn), and
  `sessionEnd` (close + distill). Existing `postToolUse` + `preCompact`
  behavior is unchanged. Ingest still uses hosted MCP
  (`memory_session_ensure` + `memory_session_append` / `context_commit` /
  `memory_session_close`) with the Cursor Connect token. Fail-open, secret
  scrubbing, no `tsk_` in `mcp.json`. Cloud agents may skip
  `sessionStart` / `sessionEnd`; prompt/response hooks still capture turns.
- **clients/protocol.md:** github scope example is now
  `teamshared-ai/teamshared` (was `xhad/teamshared`). Historical
  changelog copy-from lines and the `io.github.xhad/teamshared`
  registry listing are unchanged.
- **README:** historical note — an earlier live pointer named
  `teamshared-ai/teamshared` after the `xhad/teamshared` transfer.
  That checkout is private (public 404). Public install/source is
  `#connect` and this plugin repo; remote MCP is
  `https://teamshared.com/mcp`. Historical changelog copy-from lines
  and the `io.github.xhad/teamshared` registry listing are unchanged.
- **Native Codex marketplace plugin:** `.agents/plugins/marketplace.json`
  catalogs `plugins/teamshared/` for
  `codex plugin marketplace add teamshared-ai/teamshared-plugin` and
  `codex plugin add teamshared@teamshared`. The package registers the hosted
  streamable HTTP MCP through OAuth discovery and adds an implicitly invokable
  `teamshared-memory` recall/commit workflow. No token, custom header, or
  Cursor hook is included. The existing `install/codex/` TOML path remains the
  manual `TEAMSHARED_TOKEN` alternative.
- **Claude Code marketplace plugin:** `.claude-plugin/marketplace.json`
  catalogs `claude/` so users can
  `/plugin marketplace add teamshared-ai/teamshared-plugin` then
  `/plugin install teamshared@teamshared`. Registers remote MCP
  `https://teamshared.com/mcp` with `Authorization: Bearer ${TEAMSHARED_TOKEN}`
  (`tsk_` minted at `/app/keys`; never committed). Thin
  `skills/teamshared-memory` pointer; no Cursor hooks in the Claude package.
  Cursor Connect path unchanged.
- **Codex install package:** first-class `install/codex/` with `codex mcp add`
  and project-local `.codex/config.toml` merge. Auth is `TEAMSHARED_TOKEN`
  (`tsk_`, mint at `/app/keys`) via `bearer_token_env_var` →
  `Authorization: Bearer`. Cursor `mcp.json` stays URL-only.
- **Rule 1.22.0:** copy the canonical memory rule from `xhad/teamshared`
  (live server `c98c737`, 1.22.0 after #110 / squash `b05b0f2`). Adds
  identity get-by-name routing (named playbook/skill/entity →
  `memory_playbook_get` / `memory_skill_get` / `memory_entity_view`, not
  recall; `soul` + `agent_memory`; `memory_agent_get`). No mcp.json,
  hooks, or marketplace submit changes.
- **Rule 1.19.0:** copy the canonical memory rule from `xhad/teamshared`
  (`7b524d5`, after #85). Adds Campaign CRM (Person / Organization /
  campaign-as-Project, `gtm-outreach`, `kind=outreach`). No mcp.json,
  hooks, or marketplace submit changes.
- **0.10.0 Cursor hooks:** two hooks only — `postToolUse` (failed)
  test/lint/shell → short episodic fact: command + error tail, secrets
  stripped) and `preCompact` (short session summary). Both append through
  `memory_session_ensure` + `context_commit` on the existing Connect
  session. No `tsk_` in `mcp.json`. Still no skills, agents, or commands.
- **cursor.directory copy:** install path is Add marketplace → this GitHub
  URL → `/add-plugin teamshared` → Settings → Tools & MCP → Connect. Cloud /
  Grok inherit. Listing paste block does not mention `mcp_auth` or `tsk_`.
- **Author:** `author.name` is **Loreum Labs Ltd** in `plugin.json` and
  `.cursor-plugin/plugin.json` (matches marketplace owner). `validate.sh`
  now asserts that name.
- **Setup story:** Cloud and Grok Bot inherit account-level Cursor Connect
  (Settings → Tools & MCP → teamshared → Connect). Do not treat `mcp_auth` as
  the primary path. Plugin `mcp.json` stays URL-only. Durable backup: one org
  `tsk_` on the MCP headers.
- **Rule 1.17.0:** same Connect inheritance copy; drop headless `mcp_auth` as
  the default auth path.

## 0.9.2 — 2026-08-18

- **Rule 1.15.0:** always-on protocol is a ~130-line fetch/store loop
  (`ensure(user=)` → keyword `memory_recall` → `context_commit` with `facts[]`
  and `close=true`). Dropped the duplicated tool encyclopedia / Quick chooser;
  routing stays on `memory_tools_catalog(need=...)`. Store table still names
  `file_upload_request` and `project_*`.

## 0.9.1 — 2026-08-15

- **Plugin logo:** `plugin.json` now uses the committed relative path
  `assets/logo.png` (512×512), matching `marketplace.json` and first-party
  Cursor plugins. The previous absolute URL (`https://teamshared.com/assets/logo.png`)
  500s, so Cursor had nothing to paint on tool turns.

## 0.9.0 — 2026-08-13

- **License / author:** Agentic Labs Ltd (copyright and plugin/marketplace author).
- **Slim plugin:** MCP tools + recall rule only. Removed skills, slash
  commands, the continual-learning stop hook, and the AGENTS.md updater agent.
  Cursor auto-discovers those folders, so they are gone from the bundle.

## 0.8.0 — 2026-08-13

- **Cursor plugin contract:** `mcp.json` registers `https://teamshared.com/mcp`
  (URL only; Cursor OAuth Connect, no bearer headers). Manifest `name` is
  kebab-case `teamshared`. `plugin.json` points `rules` at `teamshared.mdc` so
  the stale markdown twin is not also injected.
- **Commands:** `/teamshared-connect`, `/teamshared-recall`,
  `/teamshared-remember`, `/teamshared-think`, `/teamshared-probe`.
- **Onboarding:** install the plugin, then **Connect** — do not paste a URL or
  `tsk_*` token into `~/.cursor/mcp.json`.

## Unreleased

- **Own repo:** plugin lives at [`teamshared-ai/teamshared-plugin`](https://github.com/teamshared-ai/teamshared-plugin)
  (this repository; moved from `xhad/teamshared-cursor`). Add marketplace
  `https://github.com/teamshared-ai/teamshared-plugin`, then `/add-plugin teamshared`.
  The MCP server was historically `xhad/teamshared` (private checkout;
  public install is [teamshared.com/#connect](https://teamshared.com/#connect)).
- **Folder marketplace:** `.cursor-plugin/marketplace.json` with `"source": "./"`
  so Cursor **Add plugins from folder** accepts this repo root.
- **Rule 1.14.0:** every-turn `memory_session_ensure(..., user=request)` (no
  separate append); `memory_tools_catalog(need=...)` is the conversation
  router; Quick chooser covers projects and ontology.
- **Landing + onboarding:** public `/` restyled; curl `install.sh` retired
  (`/install` → `/#connect`; `.sh` routes return 410). Cursor connects via
  MCP OAuth in Settings, not inline `mcp.json`.
- **MCP OAuth (Cursor):** Connect uses browser email/OTP
  (same as `/app`). `tsk_*` API keys remain for CI and other harnesses.
  Migration: `042_mcp_oauth.sql`. Rule **1.13.0**.
- **Rule 1.9.0:** private per-person **soul** memory (org + account scoped).
  Tiny compressed identity block returned on `memory_session_ensure` and
  injected by `context_prepare` / the LLM gateway. Tools: `memory_soul_get`,
  `memory_soul_set`. Preferences absorb into the soul. API keys must be minted
  from the console while signed in so `created_by` links to the human account.
  Migration: `034_soul.sql`.

## 0.5.0 — 2026-07-11

- **Server 0.5.0:** `memory_session_ensure` and `context_commit` for one-call
  session bootstrap and turn-end logging; self-healing `memory_session_append`;
  compression middleware fix; `work_list(mine=true)` for agents; FTS recall
  score normalization; graph neighbor dedup; tool param aliases; optional chat
  gateway; migration 033 (`memory:delete` for agent tokens); API key page
  install URL pinned to `teamshared.com`.
- **Rule 1.8.0:** session logging now uses `memory_session_ensure` and
  `context_commit`; `memory_session_append` self-heals expired sessions
  (`reopened: true`).
- **Rule 1.7.1:** align governance guidance with the active-write implementation;
  remove references to retired approvals and capture-consent console surfaces.

## Unreleased

## 0.7.0 — 2026-06-29

- **Rule 1.7.0:** retrieval playbook — durable default scope (exclude working),
  keyword-anchor-then-broaden queries, recall-before-think for entity/competitor
  questions, no `[tool]` appends for teamshared MCP calls, dense summary guidance
  on `memory_remember`.
- **Server:** `DEFAULT_RECALL_SCOPES` and `memory_think` default recall omit
  working; MCP tool descriptions and server instructions updated to match.
- **Installer:** Pi coding agent harness (`pi`) — project-local `./.mcp.json`.

## 0.6.0 — 2026-06-25

- **Rule 1.6.0:** removed the agent-execution surface — cloud/background agent
  runs (`agent_run_*`), the workflow engine (`workflow_*`), and agent assignees
  (`assignee_agent`). Work items assign to **people** only; API keys are
  org-bound and carry a free-text attribution label. Dropped all "Cloud Agents"
  references.

## 0.5.0 — 2026-06-19

- **Install consolidation:** all curl-install templates live under `install/` in
  this plugin bundle; repo-root `install_assets/` removed. Server resolves assets
  via `teamshared.clients.install_assets` (aliases: rule → `rules/`, protocol →
  `clients/protocol.md`).
- **Rule 1.5.0:** context compression via MCP (`context_prepare`, `context_normalize`,
  `context_compress`, `context_retrieve`); MCP middleware auto-normalizes teamshared
  tool responses; removed Cursor compression hooks (`beforeSubmitPrompt`, `postToolUse`).
- **Rule 1.5.0:** `memory_think` + recall `explain`; skills vs playbooks decision
  tree; tiered every-turn checklist; approval matrix; graph autolink + Postgres
  fallback; slim tool reference (delegate to `memory_tools_catalog`); fix
  `work_create` active-immediately guidance; bundled rituals documented as skills.

## 0.4.0 — 2026-06-08

- **Rule 1.3.0:** log every chat via `memory_session_*` (open on first turn,
  append user/assistant each round, close on done/pivot). State key:
  `conversation/active-session`.
- Removed the Cursor `conversation-capture-stop` transcript hook; NL capture is
  agent-driven through MCP instead of `POST /sessions/turns`.
- Continual-learning stop hook unchanged.
- **Rule 1.4.0:** every-turn checklist (ordered steps), mid-thread pivot handling,
  append-failure recovery, always resolve `repo=`, consent clarification, aligned
  starter procedures.

## 0.3.0 — 2026-06-01

- Rule + skill now point teammates to the **web console** (`/app`) for human
  actions: self-service OTP sign-in, multi-tenant orgs (own org on first login,
  create/switch, add members), the browsable memory wiki, and managing agents,
  API keys, approvals, and consent.
- Onboarding (README + MARKETPLACE) updated: mint a bearer token from the console
  **API Keys** page (self-service) in addition to `/get-token` / invite links.
- `health` tool description corrected to reflect the full component set.

## 0.2.0 — 2026-05-28

- Unified `teamshared-memory` and continual-learning into one **teamshared** plugin.
- Continual-learning hook stores cadence + transcript index on teamshared (`/state` API).
- MCP server key standardized to `teamshared`.
- Rule file renamed to `teamshared.mdc`.

## 0.1.0

- Initial `teamshared-memory` plugin: MCP wiring, recall-first rule, client snippets.
