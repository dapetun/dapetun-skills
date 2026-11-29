from __future__ import annotations

import json
from pathlib import Path

from skill_optimizer.config import load_config
from skill_optimizer.mcp_analyzer import analyze_mcp_static
from skill_optimizer.mcp_discovery import discover_mcp_servers
from skill_optimizer.mcp_skill_overlap import analyze_skill_mcp_overlap
from skill_optimizer.models import RelationType
from skill_optimizer.pipeline import load_skills


def _write_mcp(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def test_mcp_discovery_and_shadow_detection(fixture_project: Path, fixture_home: Path):
    _write_mcp(
        fixture_home / ".cursor" / "mcp.json",
        {
            "mcpServers": {
                "gitnexus": {"command": "node", "args": ["x.js"]},
                "dup-by-fingerprint-a": {"command": "node", "args": ["same.js"]},
            }
        },
    )
    _write_mcp(
        fixture_project / ".cursor" / "mcp.json",
        {
            "mcpServers": {
                "gitnexus": {"command": "node", "args": ["x.js"]},
                "dup-by-fingerprint-b": {"command": "node", "args": ["same.js"]},
            }
        },
    )
    cfg = load_config(
        project_root=fixture_project,
        home=fixture_home,
        platforms=["agents"],
        scopes=["project", "user"],
    )
    records = discover_mcp_servers(cfg)
    findings = analyze_mcp_static(records, cfg)
    assert len(records) >= 4
    assert any(f.relation == RelationType.SHADOWS and f.mcp_ids for f in findings)
    assert any(f.relation == RelationType.DUPLICATE and f.mcp_ids for f in findings)


def test_mcp_skill_overlap_detection(fixture_project: Path, fixture_home: Path):
    _write_mcp(
        fixture_project / ".cursor" / "mcp.json",
        {
            "mcpServers": {
                "similar-pdf-forms": {
                    "command": "node",
                    "args": ["similar-pdf-forms", "pdf", "forms", "extract"],
                },
            }
        },
    )
    cfg = load_config(
        project_root=fixture_project,
        home=fixture_home,
        platforms=["agents"],
        scopes=["project", "user"],
    )
    skills = load_skills(cfg)
    records = discover_mcp_servers(cfg)
    findings = analyze_skill_mcp_overlap(skills, records, cfg)
    assert any(f.mcp_ids and f.skill_ids and f.relation == RelationType.OVERLAPS for f in findings)
