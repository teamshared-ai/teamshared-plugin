---
name: teamshared-memory
description: Recall-first TeamShared memory protocol 1.33.0 for Codex. Use on every turn when TeamShared MCP tools are available — memory_session_ensure, memory_recall, then context_commit — even when the user does not name TeamShared, memory, or this skill. Also use when searching or storing team memory, past work, preferences, playbooks, soul, or agent memory.
---

# TeamShared memory (Codex)

Names such as `task.create` are actions: run one with `ontology_action_run(action="task.create", parameters={...})`.

<!-- teamshared-rule-version: 1.33.0 -->

The `teamshared` MCP server is your durable brain across sessions and repos.
Authenticated identity sets write attribution; do not pass `agent` unless you
intentionally override it or narrow a read filter. This native Codex plugin
authenticates through **MCP OAuth discovery** (connect when Codex prompts).
The server publishes OAuth metadata, so `.mcp.json` stores no API keys or
headers. Do not call `mcp_auth` as the first hop — it is a last-resort
fallback after initialize when the host has no token. Never store tokens,
credentials, or login codes in TeamShared memory.

The separate `install/codex/` TOML path uses `TEAMSHARED_TOKEN` (`tsk_`
from `teamshared token mint` or https://teamshared.com/app/keys). Do **not**
install that fallback alongside this plugin (that adds a second TeamShared
server). When the user asks to bind or switch orgs, call `org_list` /
`org_context_get`, then `org_bind(slug=..., scope=conversation|workspace)`.
`org_unbind` clears the overlay. `teamshared org bind <slug>` is an
optional fallback. Unbound `/mcp` keeps working. Point humans at the
console (`/app`) for sign-in, wiki, people, and keys.

This skill is protocol **1.33.0** — the same fetch/store loop as
`rules/teamshared.mdc` in the teamshared-plugin repo, adapted for Codex
(OAuth MCP, `AGENTS.md` version notes, official Codex hooks). SessionStart
also injects the every-turn loop so recall/commit runs without the user
naming TeamShared.

Unsure which tool? Call `memory_tools_catalog(need="<intent>")` — do not scan
every MCP descriptor, and do not call `scope="memory", tier="core"` as the only
discovery path (that hides files and projects).

## Staying current

On the **first turn of a chat** (or when the user asks about teamshared
versions), call `version` with this skill's protocol version (`1.33.0`) as
`installed_rule_version`. Do not call `version` every turn. If
`update_available: true`, tell the user a newer protocol exists and that they
should upgrade this marketplace plugin. Codex has no Cursor `.mdc` or Claude
`rules/` auto-apply path — do **not** write Cursor `rule_markdown` into
`~/.cursor/rules/teamshared.mdc` or `~/.claude/rules/teamshared.md`. You may
add a short upgrade note to `~/.codex/AGENTS.md` (or the repo `AGENTS.md`)
and never invent a version.

## Every turn

Run in order:

1. **`memory_session_ensure(repo=..., topic=..., fresh=<first turn>, user=<request>)`**
   — recovers or rotates the session and appends the substantive user request.
   `fresh=true` only on the first turn of a new chat (or a clear mid-chat pivot).
   Bound work (named work id, or `agent_run_*` context) → pass `work_id=`; else
   a named playbook → `playbook_slug=`. Omit both when unbound — never dump the
   playbook catalog. Adopt non-empty `soul` (private human), `agent_memory`
   (org-shared Agent), and `playbook` `{name, description, body_md, slug}` from
   the ensure payload.
   On first install, load playbook teamshared.harness-onboarding with memory_playbook_get and follow it.
   `fresh=true` and unbound may return `onboarding` `{slug, version, load}` for `teamshared.harness-onboarding`: `memory_playbook_get` and follow it (supersedes start-of-task `memory_session_open`).
   Then `memory_state_set(repo=<slug>, key="onboarding/harness-onboarding", value={"version": <version>})` so the pointer stops.
2. **`memory_recall(...)`** for keyword search (architecture, debugging, past
   work). Named playbook/skill/entity → get-by-name, not recall. Resume handoff: `memory_changes_since(cursor=...)` for durable deltas (opaque cursor); still `memory_recall` for search.
   A recalled line cut off with `…` that matters → `memory_get(ids=[<id from its [m:…] tag>])`, not a new recall.
3. **Do the work.**
4. **`context_commit(summary=..., facts=[...], repo=..., github=..., close=<done?>)`**
   — last MCP call of the turn. `close=true` when the task is done or the user
   says goodbye (queues distillation). Adopt `reopened: true` session ids.

Do not append `[tool]` turns for teamshared MCP calls. After bulky Bash/Read
output, `context_normalize` and reason over the trimmed `output`. Do not
re-normalize teamshared MCP responses.

`ensure` / `recall` / `remember` / `context_commit` / `ontology_action_run` return
`org: {slug, name, kind}`, `bound`, and `bound_scope`. Switch orgs with
`org_list` / `org_context_get`, then `org_bind(slug=..., scope=conversation|workspace)`.
Conversation bind is this `Mcp-Session-Id` only (else `reason=no_session`).
Workspace bind is account + repo slug. `org_unbind` clears the overlay.
Precedence: path `/o/{slug}/mcp` > conversation > workspace > OAuth/`tsk_`
token default. Membership is fail-closed. `tsk_` seat keys cannot switch.
Path mounts cannot be overridden. This is not a global account switch.
If `memory_session_ensure` returns `warnings`, relay once and call
`org_bind(slug=...)`. Do not tell the user to install the TeamShared CLI.
`teamshared org bind <slug>` is an optional fallback. Do not require a bind.

## Fetch

Always pass `repo=` and `github=` (see **Code scope**). Default scope is durable
(semantic, episodic, procedural, skill, strategic, work) — **not** working.
`scope=["working"]` only when you need this chat's open session turns.

```text
memory_recall(
  query=<1-3 keyword tokens>,
  repo=<workspace-slug>,
  github=<owner/repo>,
  namespace=github:<owner/repo>,
  explain=true
)
```

1. Short keyword first (`"mex"`, `"Hivemind"`). If thin, broaden. Not a long conversational question.
2. Named playbook/skill/entity → `memory_playbook_get` / `memory_skill_get` / `memory_entity_view`.
3. Ground answers in hits; if empty, say so before answering from priors.
4. Prefer `metadata.matched_keyword: true`. `memory_think` only after hits, or
   for open strategic questions.

## Store

**Session (every turn):** `ensure(user=)` captures the request; `context_commit`
`summary` is a faithful assistant reply — not UI boilerplate. Truncate long
tool output. Never store secrets, tokens, or credentials.

This plugin also ships official Codex hooks
([hooks reference](https://developers.openai.com/codex/hooks)) that capture
the chat into TeamShared working memory (fail-open): `SessionStart` injects
this protocol and maps Codex `session_id` → `memory_session_ensure`;
`UserPromptSubmit` appends the redacted user prompt; `Stop` appends the
redacted assistant text (`last_assistant_message`); `SessionEnd` closes and
distills; `PostToolUse` (matcher `Bash`) writes a short episodic fact when
the command failed; `PreCompact` writes a short session summary. Codex has
**no** `StopFailure` or `PostToolUseFailure` events — those remain Claude-only.
Hooks store the transcript; you still recall first and may `context_commit`
curated facts. Do not re-append the same user/assistant text in the same turn.
Plugin hooks stay skipped until the user reviews and trusts them (`/hooks`).

**Durable `facts[]`** (still true next week; one dense paragraph; `subject` + 
tags). `[[Entity]]` wikilinks autolink. Code-scoped facts take `repo=` /
`github=` (boost) and optional `namespace=` (defaults from those args on write).

| Signal | `kind` |
|---|---|
| "I prefer / always / never …" | `preference` |
| Stable repo/org fact | `fact` |
| One-off event worth logging | `event` |
| Outreach send (mentions Person + Campaign) | `outreach` |
| Misc working note | `note` |

Do **not** put skills, playbooks, tasks, or strategic vision in `facts[]` /
`memory_remember`:

| Want | Tool |
|---|---|
| Atomic how-to | `memory_skill_set` |
| Composed flow (`tool_recipe.skills`) | `memory_playbook_set` |
| Assignable task / outreach beat | `task.*` (`project_id=` a campaign Project) |
| Person / campaign CRM | `account_brief` / `memory_entity_view` (`gtm-outreach`) |
| Another agent's profile | `memory_agent_get` (`slug` / `cursor_agent_id`) |
| Board / project | `project.*` |
| Spawn Cursor coding worker | `agent_run_start` (`github=owner/repo`) |
| Follow / status / cancel cloud agent | `agent_run_followup` / `_status` / `_cancel` |
| Large local file upload | `file_upload_request` |
| Other shared files | `file_*` (`work_id=` hangs a file on a task; `project_id=` on a project) |
| Vision / OKRs | `memory_strategic_*` |

`close=true` distills the session into durable memory.

## Campaign CRM

Use the seeded ontology. Do **not** invent Contact or Deal kinds. Gmail /
Telegram send skills live on the Grok Bot — do not ingest inbox into
TeamShared.

| Need | Use |
|---|---|
| Contact | `Person` (`memory_ontology_propose_entity`). Properties: email, name, telegram, role, stage |
| Company | `Organization`. `Person --works_at--> Organization` (`works_for` is an alias of `works_at`) |
| Campaign | `Project` (`status` = active / paused / done). People and bots `works_on` it |
| Beat | `task.create(..., project_id=<campaign>)`; `assigned_to` a Person or Agent |
| After send | `memory_remember(kind="outreach")` mentioning Person and Campaign |

Playbook `gtm-outreach`: `memory_entity_view` → draft + approval child;
human / Grok card sends. That Person view is the CRM record.

## Code scope

Resolve `repo=` every chat, not only git tasks:

1. Workspace slug — `git rev-parse --show-toplevel` (else the project root);
   strip leading `/`, replace `/` with `-`. Never use `owner/repo` as `repo=`
   (slashes are invalid).
2. GitHub — `gh repo view --json nameWithOwner` → `github=<owner/repo>` (stored
   as `github:<owner>/<repo>`). If an MCP call fails on `repo`, omit it and
   retry with `github=` and/or tags.

Reads are the shared brain (all agents) unless you pass `agent=` to narrow.
Writes attribute to the authenticated identity. `namespace=` (`github:owner/repo`,
`repo:slug`, or `project:name`) is an org-allowlisted container: omit on recall
for shared-org; set it to **exclude** other namespaces (not a boost). Invalid
or unknown slugs fail. First write creates the slug.

`memory_recall` may return hits **and** `degraded: true` when
`errors_by_pillar` is non-empty (a pillar timed out or was unavailable).
Treat that as partial — do not conclude "nothing known" from a thin result.
Error values are stable codes (`unavailable`, `timeout`, `permission_denied`),
not exception text. `GET /metrics` is unauthenticated and strips `org=` UUID
labels; use `health` for connectivity, not metrics as a tenant-debug scrape.

## Never

- `memory_forget` without an explicit user request
- `memory_session_open` after `memory_session_ensure` already returned a session_id
- `memory_remember` for skills, playbooks, tasks, or strategic vision
- Inventing Contact or Deal kinds — use Person / Organization / Project / WorkItem
- Appending `[tool]` turns for teamshared MCP calls
- Probing `TEAMSHARED_*` env vars in the shell — call `health`
- Storing secrets, tokens, credentials, or the `mcp_auth` login code
- Mixing this OAuth plugin with `install/codex/` (`TEAMSHARED_TOKEN`)
- Inventing Cursor or Claude hook names that Codex does not document
