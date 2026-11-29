# Reference routes (cheat sheet)

Use when YAML configs are unavailable. Prefer `config/routes.yaml` when present.

## Doctrine (v2 — Cursor + Qwen MCP)

**Grok 4.7 (effort=high, not Fast) dispatches.**  
**Composer 2.5 standard** = local Cursor executor / thin shell.  
**Qwen Plus MCP** (`cursor-qwen-orchestrator`) = heavy executor.  
Third-party Cursor prepaid models are never in the matrix. Fast / 500k only if asked.  
On warn/exhausted: Composer shell + Qwen MCP automatically (no HITL; stay in Cursor IDE).

| роль | Typical chat model | исполнитель |
| --- | --- | --- |
| план | Grok 4.7 effort=high | (chooses) |
| код | Composer shell or Grok | composer \| qwen |
| анализ | Grok (or Composer shell if exhausted) | composer \| qwen |

## [route] machine fields (v2)

```text
[route] project=… tier=… model=… mode=… pool=… budget=… shape=… роль=<план|код|анализ> исполнитель=<composer|qwen> qwen_model=<id|auto|->
```

| Field | Values |
| --- | --- |
| pool | `cursor` \| `qwen` \| `paid` |
| budget | `ok` \| `warn` \| `exhausted` \| `unknown` |
| shape | `none` \| `mapper` \| `specialist` \| `pipeline` \| `hybrid` |
| роль | `план` \| `код` \| `анализ` |
| исполнитель | `composer` \| `qwen` |
| qwen_model | concrete id from `qwen_health`, `auto`, or `-` |

### plan_shapes fallback (if YAML missing)

| Tier | shape |
| --- | --- |
| parallel_roles | specialist |
| refactor_architecture | pipeline |
| long_agent | hybrid |
| all others | none |

Splitter hint only — **never spawn**.

### Default executor template

| Tier / work | Executor |
| --- | --- |
| quick_edit, default_code, cursor_meta | composer |
| research_docs, science_stats, paper, long_agent | qwen |
| warn / exhausted / eco | qwen (Composer = shell) |

Dispatcher may deviate; explain in `почему`.

### Qwen MCP tools

`qwen_health`, `qwen_run`, `qwen_session_*`, `qwen_run_parallel`  
Server: `cursor-qwen-orchestrator`. Call `qwen_health` before inventing model ids.

## Severity order

`science_stats` > `refactor_architecture` > `long_agent` > `parallel_roles` > `paper` > `frontend_design` > `docs_office` > `research_docs` > `cursor_meta` > `default_code` > `quick_edit`

## Modes

| Mode | Behavior |
| --- | --- |
| eco | Composer shell + prefer Qwen MCP |
| balance | Grok dispatches; Composer tiny; Qwen heavy |
| max | Grok effort=high on hard work; still no Fast / no third-party |

## HITL

Only for third-party Cursor prepaid pins. **Not** for Qwen Plus MCP.
