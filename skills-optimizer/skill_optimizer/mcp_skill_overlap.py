"""Heuristics for skill to MCP overlap detection."""

from __future__ import annotations

from skill_optimizer.config import OptimizerConfig
from skill_optimizer.models import Evidence, Finding, McpServerRecord, RelationType, Severity, SkillRecord
from skill_optimizer.textutil import jaccard, token_set


def analyze_skill_mcp_overlap(
    skills: list[SkillRecord],
    mcp_records: list[McpServerRecord],
    cfg: OptimizerConfig,
) -> list[Finding]:
    threshold = float(cfg.mcp.get("thresholds", {}).get("skill_overlap_jaccard", 0.45))
    findings: list[Finding] = []
    for skill in skills:
        skill_focus = token_set(" ".join([skill.name.replace("-", " "), *skill.triggers, *skill.capabilities[:8]]))
        skill_name = skill.name.lower()
        for record in mcp_records:
            mcp_focus = token_set(
                " ".join(
                    [
                        record.name.replace("-", " "),
                        record.command or "",
                        " ".join(a.replace("-", " ") for a in record.args),
                        record.url or "",
                    ]
                )
            )
            score = jaccard(skill_focus, mcp_focus)
            name_hit = (
                skill_name == record.name.lower()
                or skill_name in " ".join(record.args).lower()
                or record.name.lower() in skill_name
                or skill_name in record.name.lower()
            )
            if name_hit:
                score = max(score, 0.9)
            if score < threshold:
                continue
            findings.append(
                Finding(
                    finding_id=f"mcp-overlap-{skill.content_sha256[:6]}-{record.entry_sha256[:6]}",
                    relation=RelationType.OVERLAPS,
                    severity=Severity.MEDIUM,
                    confidence=min(0.95, 0.5 + score / 2),
                    skill_ids=[skill.skill_id],
                    mcp_ids=[record.mcp_id],
                    title=f"Skill/MCP overlap: {skill.name} <-> {record.name}",
                    summary="Skill vocabulary strongly overlaps with MCP server purpose/launch hints.",
                    evidence=[
                        Evidence(
                            kind="skill_mcp_jaccard",
                            detail="Token/name overlap between skill metadata and MCP entry",
                            files=[str(skill.skill_md_path), str(record.config_path)],
                            metrics={"jaccard": round(score, 4), "name_hit": int(name_hit)},
                        )
                    ],
                    false_positive_risk="medium",
                )
            )
    return findings
