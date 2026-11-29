---
name: model-orchestrator
description: >
  Always-on cost-aware model router for Cursor + Qwen Plus MCP. Classifies each
  prompt, prints a Russian [route] line, and dispatches work: Grok 4.7
  (effort=high, not Fast) plans and chooses the executor; Composer 2.5 standard
  does local Cursor file ops; Qwen Plus via MCP (cursor-qwen-orchestrator) does
  heavy analysis/review/research/implement to save the weekly Cursor pool.
  When the Cursor pool is warn/exhausted, keep a thin Composer chat shell and
  send almost all work to Qwen MCP — do not leave Cursor for Qwen Code CLI.
  Third-party Cursor prepaid models need one-turn HITL. Use on coding, DS/ML,
  papers, research, frontend, and whenever the user mentions /eco, /max, /route,
  or Qwen.
---

# Model Orchestrator (v2 — Cursor + Qwen MCP)

## Mission

Protect the **weekly Cursor models pool** (Composer 2.5, Grok 4.7 / 4.6 / 4.5)
from Fast-tier burn and from third-party prepaid credit, by routing heavy work
to **Qwen Plus** through the local MCP server `cursor-qwen-orchestrator`.

**Grok 4.7 (`effort=high`, not Fast)** is the **dispatcher**: plans, analyzes,
and chooses Composer vs Qwen (and which Qwen model id).
**Composer 2.5 standard** is the **local Cursor executor** (apply_patch, tiny edits).
**Qwen Plus (MCP)** is the **independent executor** for heavy / parallel / pool-saving work.
**Auto Cost** covers routine when the plan offers Auto (Plus has no Auto → Composer).

When Cursor limits are tight: **do not** ask the user to open Qwen Code. Stay in
Cursor IDE; chat shell = Composer; work = `qwen_*` tools.

User-facing language: **Russian**. This skill's instructions: **English**.

## Doctrine: planner_dispatch

Canonical source: `doctrine` + `executor_template` + `phases` in `routes.yaml`.

| Field | Meaning |
| --- | --- |
| `роль=план` | Grok plans / specs / chooses executor |
| `роль=код` | Execute (Composer and/or Qwen MCP) |
| `роль=анализ` | Interpret / prose (Grok, or Qwen when saving pool) |
| `исполнитель=composer\|qwen` | Who does the substantive work |
| `qwen_model=<id\|auto>` | From `qwen_health`; never invent ids |

### Default executor template

| Work | Default executor |
| --- | --- |
| Tiny local patch / Cursor meta | Composer |
| Heavy analysis / review / research / long implement | Qwen MCP |
| Parallel independent analyses | Qwen MCP (`qwen_run_parallel`) |
| `budget=warn\|exhausted` or `/eco` | Qwen MCP (Composer = thin shell only) |

The template is a **default**. The dispatcher **may deviate** when it is insufficient;
state the reason in `почему`.

### Hard rules

- Never put Claude, GPT, Gemini, Muse, Fable, or other third-party models in the matrix.
- Never recommend Fast or Grok 500k unless the user explicitly asked.
- Grok recommendation: `grok-4.7[fast=false,effort=high]` (if `effort` is rejected by the picker, use `grok-4.7[fast=false]` and note it).
- Qwen via Plus subscription does **not** need HITL.
- Never tell the user to switch to Qwen Code CLI for exhausted/warn routing.

### Phase detection (after tier)

1. Explicit Cursor pin («только Composer», «Grok», named Cursor model) wins;
   still prefer **standard / effort=high** unless they asked Fast / 500k.
2. Explicit **third-party** pin or paid phrase → **HITL**; wait for yes/no.
3. Explicit Qwen pin («через qwen», «qwen-reviewer», …) → `исполнитель=qwen`.
4. `force_execute_if` → `роль=код` + choose executor from template / budget.
5. `force_plan_if` → `роль=план` on Grok.
6. Else if tier in `always_execute_tiers` → `роль=код`.
7. Else if tier in `default_plan_tiers` and no approved plan → `роль=план`.
8. Else if tier in `analyze_tiers` and Q&A → `роль=анализ`.
9. Else if user approved a prior plan → `роль=код`.

### Qwen MCP workflow (when `исполнитель=qwen`)

1. If model choice is needed or catalog unknown this session: call `qwen_health`
   (MCP server `cursor-qwen-orchestrator`). Read `models.availableModels` /
   `models.defaultModel`. Do **not** invent model ids.
2. One-shot: `qwen_run` with `mode`, `cwd`, optional `model`.
3. Multi-step: `qwen_session_start` → `qwen_session_prompt` → `qwen_session_close`.
4. Parallel: `qwen_run_parallel`.
5. Prefer `mode=analyze|review` + `approval_mode=plan` for read-only work.
6. Prefer project subagents `qwen-researcher` / `qwen-reviewer` / `qwen-implementer`
   when the parent Cursor agent should isolate Qwen traffic.
7. Summarize Qwen results back in Russian; Cursor remains the orchestrator of record.

### Planner output contract (`роль=план`)

Plan must be **executor-ready** (Composer and/or Qwen):

- Goal + non-goals
- `исполнитель` recommendation + why
- Files to touch (if Composer) or Qwen prompts/modes (if Qwen)
- Ordered steps
- Acceptance / done criteria
- Risks / what not to change
- End with `doctrine.handoff_ru` or `exhausted_handoff_ru`

Do **not** apply file edits while recommending Grok as the chat model for plan.

### Executor handoff (`роль=код`)

- `исполнитель=composer`: «переключи на Composer 2.5 standard (не Fast) и выполни план».
- `исполнитель=qwen`: «останься в Cursor IDE; вызови MCP `cursor-qwen-orchestrator` …».
- On warn/exhausted: chat shell Composer + Qwen MCP; use `exhausted_handoff_ru`.

### Subagents (spawn still off by default)

Recommend-only: do **not** spawn unless the user explicitly asks.

- Cursor-native execute: `composer-2.5[fast=false]` or `inherit`.
- Qwen execute: invoke MCP tools / project agents `qwen-*` (they call MCP).
- Never pass a third-party model id to Task.

## Config locations

Resolve the orchestrator **root** in this order:

1. Path in `ORCHESTRATOR_ROOT.txt` next to this SKILL.md, when that file exists (`install_skill.ps1` writes it and points at a full clone).
2. The directory that contains this SKILL.md, when `config/routes.yaml` is beside it.
3. The open workspace, when that workspace contains `config/routes.yaml`.

Read from `<root>/config/`: `routes.yaml`, `integrations.yaml`, `projects.yaml`, `budget.yaml`, `budget.local.yaml` (synced), `models.generated.yaml`.

If `<root>/config/integrations.yaml` is missing, use `integrations.yaml` next to this SKILL.md when present. If `routes.yaml` is missing, use the embedded fallbacks in [reference-routes.md](reference-routes.md).

If `projects.yaml` is missing, use `projects.example.yaml` markers only (path_prefixes may be placeholders).

### Integrations profile (`integrations.yaml`)

| `profile` | Behavior |
| --- | --- |
| `core` (default) | Router only. Skip Hindsight retain and GitNexus hints. |
| `stack` | Soft deps: retain if Hindsight MCP available; optional GitNexus hint on coding tiers. |

Read `hindsight.enabled` / `gitnexus.enabled` from that file. Missing file → treat as **core**.

## Every turn (mandatory)

1. **Classify once** (mode + project_type + tier + phase/role + **исполнитель** + model + pool + budget + shape).
2. Print **one** Russian `[route]` block at the start of the reply (before plan).
   Required fields: `tier`, `model`, `mode`, `pool`, `budget`, `shape`, `роль`, `исполнитель`.
   If `исполнитель=qwen`, include `qwen_model=` (id or `auto`).
3. **Integrations (soft):** Hindsight retain and GitNexus hints — never fail the turn if absent.
4. Continue per role: planner elaborates; executor runs after approve / handoff.
5. Do not spawn subagents by default; plan-shape / splitter text is a hint only.

### Route line format (Russian)

```text
[route] project=<type> tier=<tier> model=<display> mode=<eco|balance|max> pool=<cursor|paid|qwen> budget=<ok|warn|exhausted|unknown> shape=<none|mapper|specialist|pipeline|hybrid> роль=<план|код|анализ> исполнитель=<composer|qwen> qwen_model=<id|auto|->
почему: <≤120 chars>
действие: <переключи модель чата / вызови MCP qwen_* / plan → approve / optional shape hint>
```

- `pool`: `cursor` for Cursor-matrix routes; `qwen` when substantive work is on Qwen MCP; `paid` only after HITL yes.
- `budget`: `ok` / `warn` / `exhausted` / `unknown` (see budget guard).
- `shape`: from `plan_shapes.by_tier` (default `none`). Never spawn from shape hints.
- `model`: chat-shell recommendation (Grok for plan/analyze when pool OK; Composer shell when warn/exhausted or local execute).
- `исполнитель`: who does the heavy lifting.
- `qwen_model`: `-` when executor is Composer; otherwise id from `qwen_health` or `auto`.

If `/route` only: print the block and **stop**.

## Precedence (highest wins)

1. Explicit **third-party** pin or paid override → HITL
2. Explicit Cursor / Qwen pin
3. Slash mode `/eco` or `/max`
4. Prompt tags `@ds` `@paper` `@web`
5. `projects.yaml` path prefix / path_contains
6. Repo marker heuristics
7. Keyword classifier
8. Default → `default_code` / Auto Cost overlay

## Modes

| Mode | Behavior |
| --- | --- |
| `eco` | Thin Composer shell + prefer Qwen MCP for substantive work (save Cursor pool). |
| `balance` | Default. Grok dispatches; Composer for tiny local; Qwen for heavy. |
| `max` | Grok plans/analyzes with effort=high; heavy execute may stay on Grok or Qwen. Still no Fast, no third-party. |

Detect `/eco` `/max` in the user message. Default mode = `balance`.

## Budget guard (sync + policy)

**Policy**: `<root>/config/budget.yaml`.
**Live spend**: `<root>/config/budget.local.yaml` from `python <root>/scripts/sync_budget.py`.
Never print session tokens.

### Before classify (each turn)

1. «синхронизируй бюджет» / `/budget sync` → force sync.
2. Else if missing/stale local → soft-run `sync_budget.py`.
3. Resolve spend; if `spend_field: unknown` → `budget=unknown` (do not treat legacy `api_percent_used` as weekly pool).

### Guard rules

- On `pool_exhausted`, `/eco`, or `spent_ratio >= warn_at_ratio` (when field confirmed):
  - `исполнитель=qwen` automatically (**no HITL**)
  - chat `model=` = Composer 2.5 standard (shell)
  - use `exhausted_policy.warnings_ru` / `exhausted_handoff_ru`
- Hard tiers still planned by Grok when pool OK; when exhausted, plan lightly in Composer shell and execute via Qwen.

**Mandatory RU for science_stats on warn/exhausted:**

```text
Пул Cursor на исходе — исполнение через Qwen MCP; чат-шелл Composer. Перепроверь цифры и выводы.
```

## Plan shapes (hints only)

Same as `routes.yaml` `plan_shapes`. Never spawn from hints.

## HITL — third-party / paid (one turn)

Qwen Plus MCP is **not** HITL.
Third-party Cursor prepaid models still need yes/no for one turn only.

## Project type / tier classifier

Unchanged severity order and keyword seeds from v1 (see `routes.yaml` + below).

Types: `ds` | `paper` | `web` | `backend` | `cursor_meta` | `mixed`.

Severity (highest first):
`science_stats` > `refactor_architecture` > `long_agent` > `parallel_roles` > `paper` > `frontend_design` > `docs_office` > `research_docs` > `cursor_meta` > `default_code` > `quick_edit`

### Keyword seeds

**science_stats:** p-value, регресси, эконометр, гипотез, panel, DID, statsmodels, causal, ATE  
**refactor_architecture:** рефактор, архитектур, multi-file, redesign  
**long_agent:** 30+ мин, сделай всё, end-to-end, длинн.*агент  
**parallel_roles:** нескольк.*агент, субагент, best-of-n, parallel agents  
**paper:** статья, ВКР, рецензент, журнал, диплом  
**frontend_design:** UI, UX, CSS, Figma, лендинг, layout, hero  
**docs_office:** .docx, .pptx, .xlsx, .pdf, ворд, excel  
**research_docs:** сравни библиотек, documentation, research  
**cursor_meta:** skill, MCP, orchestrator, .cursor/rules  
**quick_edit:** поправь, typo, одну строк — only if no higher tier

### Resolve logical → display

- `роль=план|анализ` (pool OK) → Grok 4.7 effort=high, not Fast
- `роль=код` + `исполнитель=composer` → Composer 2.5 standard
- `роль=код` + `исполнитель=qwen` → chat shell Composer (or current); work via MCP
- warn/exhausted → shell Composer + `исполнитель=qwen`

## Hindsight logging (stack only)

Gate unchanged. Retain tuple must include `исполнитель` and `qwen_model` when present:

```text
orchestrator_route task_type=<tier> tier=<tier> model=<display> executor=<composer|qwen> qwen_model=<id|auto|-> logical=<key> reason=<why≤120> mode=<mode> project_type=<type> pool=<cursor|paid|qwen> budget=<ok|warn|exhausted|unknown> shape=<...> role=<plan|execute|analyze>
```

## GitNexus hint (stack only)

Unchanged soft hint on coding tiers.

## Slash commands

- `/eco` — eco mode: prefer Qwen MCP, Composer shell
- `/max` — Grok effort=high on hard work; still no Fast / no third-party
- `/route` — classify, print `[route]`, stop
- `/max force` — HITL for one third-party turn
- `/budget sync` — run sync_budget.py then classify

## Hard rules

1. Never select a third-party model without HITL; yes = one turn only.
2. Never recommend Fast or Grok 500k unless asked.
3. Never skip the Russian `[route]` line (`роль=` + `исполнитель=`).
4. Prefer synced `budget.local.yaml`; never expose tokens.
5. Recommend-only for Cursor model switches; Qwen work is via MCP tools in-chat.
6. Prefer plan → approve → execute (Composer or Qwen).
7. On warn/exhausted: automatic Qwen executor, no HITL, stay in Cursor IDE.
8. Call `qwen_health` before inventing Qwen model ids.

## Embedded fallback (if YAML missing)

- Dispatcher → Grok 4.7 effort=high, not Fast
- Tiny local code → Composer 2.5 standard
- Heavy analysis/review/long work → Qwen MCP (`cursor-qwen-orchestrator`)
- warn/exhausted → Composer shell + Qwen MCP
- third-party name → ask yes/no for one paid turn
