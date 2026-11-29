"""Discovery for Cursor MCP server configuration."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from skill_optimizer.config import OptimizerConfig
from skill_optimizer.models import McpServerRecord, Origin, Platform, Scope
from skill_optimizer.textutil import sha256_text


def discover_mcp_servers(cfg: OptimizerConfig) -> list[McpServerRecord]:
    if not cfg.mcp.get("enabled", True):
        return []
    platforms = set(cfg.mcp.get("platforms", ["cursor"]))
    if "cursor" not in platforms and "all" not in platforms:
        return []

    roots = cfg.mcp.get("roots", {})
    user_path = _expand_root(str(roots.get("cursor_user", "{home}/.cursor/mcp.json")), cfg)
    project_path = _expand_root(str(roots.get("cursor_project", "{project}/.cursor/mcp.json")), cfg)
    records: list[McpServerRecord] = []
    records.extend(_read_mcp_file(user_path, Scope.USER))
    records.extend(_read_mcp_file(project_path, Scope.PROJECT))
    return records


def _expand_root(template: str, cfg: OptimizerConfig) -> Path:
    rendered = template.replace("{home}", str(cfg.home)).replace("{project}", str(cfg.project_root))
    return Path(rendered).resolve()


def _read_mcp_file(path: Path, scope: Scope) -> list[McpServerRecord]:
    if not path.exists() or not path.is_file():
        return []
    try:
        raw_text = path.read_text(encoding="utf-8-sig")
        payload = json.loads(raw_text)
    except (OSError, json.JSONDecodeError):
        return []
    servers = payload.get("mcpServers")
    if not isinstance(servers, dict):
        return []

    records: list[McpServerRecord] = []
    file_hash = sha256_text(raw_text)
    for name, value in servers.items():
        if not isinstance(value, dict):
            continue
        command = value.get("command")
        args = value.get("args")
        url = value.get("url")
        env = value.get("env")
        normalized_args = [str(x) for x in args] if isinstance(args, list) else []
        env_keys = sorted([str(k) for k in env.keys()]) if isinstance(env, dict) else []
        entry_hash = sha256_text(
            json.dumps(
                {
                    "name": name,
                    "command": command if isinstance(command, str) else None,
                    "args": normalized_args,
                    "url": url if isinstance(url, str) else None,
                    "env_keys": env_keys,
                    "disabled": bool(value.get("disabled", False)),
                },
                sort_keys=True,
                ensure_ascii=False,
            )
        )
        records.append(
            McpServerRecord(
                mcp_id=f"mcp:cursor:{scope.value}:{name}",
                name=str(name),
                platform=Platform.CURSOR,
                scope=scope,
                origin=Origin.LOCAL,
                config_path=path,
                editable=True,
                enabled=not bool(value.get("disabled", False)),
                transport="url" if isinstance(url, str) and url.strip() else "stdio",
                command=command if isinstance(command, str) else None,
                args=normalized_args,
                url=url if isinstance(url, str) else None,
                env_keys=env_keys,
                entry_sha256=entry_hash,
                file_sha256=file_hash,
                structural_issues=[],
            )
        )
    return records
