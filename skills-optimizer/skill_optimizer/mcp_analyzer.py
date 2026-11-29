"""Static analyzer for MCP server records."""

from __future__ import annotations

from pathlib import Path
import re

from skill_optimizer.config import OptimizerConfig
from skill_optimizer.models import Evidence, Finding, McpServerRecord, RelationType, Severity
from skill_optimizer.textutil import sha256_text

_SECRET_KEY_RE = re.compile(r"(token|secret|password|api[_-]?key|auth)", re.IGNORECASE)


def analyze_mcp_static(records: list[McpServerRecord], cfg: OptimizerConfig) -> list[Finding]:
    findings: list[Finding] = []
    findings.extend(_scope_shadows(records))
    findings.extend(_launch_duplicates(records))
    findings.extend(_structural_findings(records))
    findings.extend(_secret_env_findings(records))
    return findings


def launch_fingerprint(record: McpServerRecord) -> str:
    return sha256_text(
        "|".join(
            [
                record.transport,
                record.command or "",
                " ".join(record.args),
                record.url or "",
            ]
        )
    )


def _scope_shadows(records: list[McpServerRecord]) -> list[Finding]:
    by_name: dict[str, list[McpServerRecord]] = {}
    for record in records:
        by_name.setdefault(record.name, []).append(record)
    findings: list[Finding] = []
    for name, group in by_name.items():
        scopes = {g.scope.value for g in group}
        if not {"user", "project"} <= scopes:
            continue
        findings.append(
            Finding(
                finding_id=f"mcp-shadow-{name}",
                relation=RelationType.SHADOWS,
                severity=Severity.HIGH,
                confidence=0.95,
                skill_ids=[],
                mcp_ids=[g.mcp_id for g in group],
                title=f"MCP scope shadow for {name}",
                summary="Server exists in both user and project mcp.json; one may hide the other.",
                evidence=[
                    Evidence(
                        kind="scope_shadow",
                        detail="Same MCP server key in user and project scope",
                        files=[str(g.config_path) for g in group],
                    )
                ],
            )
        )
    return findings


def _launch_duplicates(records: list[McpServerRecord]) -> list[Finding]:
    by_fp: dict[str, list[McpServerRecord]] = {}
    for record in records:
        by_fp.setdefault(launch_fingerprint(record), []).append(record)
    findings: list[Finding] = []
    for fp, group in by_fp.items():
        if len(group) < 2:
            continue
        findings.append(
            Finding(
                finding_id=f"mcp-dup-{fp[:12]}",
                relation=RelationType.DUPLICATE,
                severity=Severity.MEDIUM,
                confidence=0.9,
                skill_ids=[],
                mcp_ids=[g.mcp_id for g in group],
                title="Duplicate MCP launch configuration",
                summary="Multiple MCP entries resolve to the same launch fingerprint.",
                evidence=[
                    Evidence(
                        kind="launch_fingerprint",
                        detail=fp,
                        files=[str(g.config_path) for g in group],
                        metrics={"count": len(group)},
                    )
                ],
            )
        )
    return findings


def _structural_findings(records: list[McpServerRecord]) -> list[Finding]:
    findings: list[Finding] = []
    for record in records:
        issues: list[str] = []
        if not record.command and not record.url:
            issues.append("missing transport: neither command nor url is set")
        if record.command and _looks_like_path(record.command):
            cmd_path = Path(record.command).expanduser()
            if not cmd_path.exists():
                issues.append(f"command path does not exist: {record.command}")
        if not record.enabled:
            issues.append("server is disabled")
        if not issues:
            continue
        severity = Severity.HIGH if any("does not exist" in x for x in issues) else Severity.LOW
        findings.append(
            Finding(
                finding_id=f"mcp-struct-{record.entry_sha256[:12]}",
                relation=RelationType.CONFLICTS,
                severity=severity,
                confidence=0.85,
                skill_ids=[],
                mcp_ids=[record.mcp_id],
                title=f"MCP structural issues in {record.name}",
                summary="; ".join(issues),
                evidence=[
                    Evidence(kind="mcp_structure", detail=issue, files=[str(record.config_path)])
                    for issue in issues
                ],
            )
        )
    return findings


def _secret_env_findings(records: list[McpServerRecord]) -> list[Finding]:
    findings: list[Finding] = []
    for record in records:
        flagged = [key for key in record.env_keys if _SECRET_KEY_RE.search(key)]
        if not flagged:
            continue
        findings.append(
            Finding(
                finding_id=f"mcp-secret-{record.entry_sha256[:12]}",
                relation=RelationType.CONFLICTS,
                severity=Severity.MEDIUM,
                confidence=0.8,
                skill_ids=[],
                mcp_ids=[record.mcp_id],
                title=f"Potential secret-like MCP env keys in {record.name}",
                summary="MCP entry includes env keys that look secret-like.",
                evidence=[
                    Evidence(
                        kind="secret_env_keys",
                        detail="keys: " + ", ".join(flagged),
                        files=[str(record.config_path)],
                    )
                ],
                false_positive_risk="medium",
            )
        )
    return findings


def _looks_like_path(command: str) -> bool:
    c = command.strip()
    if c.startswith((".", "/", "~")):
        return True
    return bool(re.match(r"^[A-Za-z]:\\", c))
