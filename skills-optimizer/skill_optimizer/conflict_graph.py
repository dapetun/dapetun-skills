"""Conflict / relationship graph construction."""

from __future__ import annotations

import logging
from typing import Any

from skill_optimizer.config import OptimizerConfig
from skill_optimizer.models import Finding, GraphEdge, McpServerRecord, RelationType, SkillRecord, severity_rank

logger = logging.getLogger(__name__)


def build_conflict_graph(
    skills: list[SkillRecord],
    findings: list[Finding],
    cfg: OptimizerConfig,
    *,
    mcp_records: list[McpServerRecord] | None = None,
) -> dict[str, Any]:
    weights = cfg.weights
    edges: list[GraphEdge] = []
    mcp_records = mcp_records or []
    for finding in findings:
        members = list(finding.skill_ids) + list(finding.mcp_ids)
        if len(members) < 2:
            # Structural single-node findings become self-edges for reporting.
            if members:
                edges.append(
                    GraphEdge(
                        source=members[0],
                        target=members[0],
                        relation=finding.relation,
                        weight=_edge_weight(finding, weights),
                        finding_id=finding.finding_id,
                        evidence=finding.evidence,
                    )
                )
            continue
        # Fully connect members for multi-skill findings
        for i, src in enumerate(members):
            for tgt in members[i + 1 :]:
                edges.append(
                    GraphEdge(
                        source=src,
                        target=tgt,
                        relation=finding.relation,
                        weight=_edge_weight(finding, weights),
                        finding_id=finding.finding_id,
                        evidence=finding.evidence,
                    )
                )

    nodes = [
        {
            "skill_id": s.skill_id,
            "name": s.name,
            "platform": s.platform.value,
            "scope": s.scope.value,
            "editable": s.editable,
            "path": str(s.path),
        }
        for s in skills
    ]
    nodes.extend(
        {
            "skill_id": m.mcp_id,
            "name": m.name,
            "platform": m.platform.value,
            "scope": m.scope.value,
            "editable": m.editable,
            "path": str(m.config_path),
            "kind": "mcp",
        }
        for m in mcp_records
    )
    prioritized = sorted(
        findings,
        key=lambda f: (-severity_rank(f.severity), -f.confidence, f.finding_id),
    )
    graph = {
        "nodes": nodes,
        "edges": [e.to_dict() for e in edges],
        "stats": {
            "node_count": len(nodes),
            "edge_count": len(edges),
            "finding_count": len(findings),
            "by_relation": _count_relations(findings),
        },
        "prioritized_finding_ids": [f.finding_id for f in prioritized],
    }
    logger.info(
        "Conflict graph: %d nodes, %d edges, %d findings",
        len(nodes),
        len(edges),
        len(findings),
    )
    return graph


def _edge_weight(finding: Finding, weights: dict[str, float]) -> float:
    mapping = {
        RelationType.DUPLICATE: weights.get("exact_duplicate", 1.0),
        RelationType.CONFLICTS: weights.get("conflict", 0.9),
        RelationType.OVERLAPS: weights.get("overlap", 0.7),
        RelationType.SHADOWS: weights.get("shadow", 0.65),
        RelationType.POTENTIAL_MERGE: weights.get("merge_candidate", 0.55),
        RelationType.COMPLEMENTS: weights.get("complement", 0.2),
        RelationType.DEPENDS_ON: 0.4,
    }
    base = mapping.get(finding.relation, 0.5)
    return base * finding.confidence


def _count_relations(findings: list[Finding]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for finding in findings:
        key = finding.relation.value
        counts[key] = counts.get(key, 0) + 1
    return counts
