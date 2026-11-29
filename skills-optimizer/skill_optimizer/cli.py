"""CLI for skill-optimizer."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from skill_optimizer import __version__
from skill_optimizer.apply_engine import apply_plan, rollback
from skill_optimizer.config import load_config
from skill_optimizer.pipeline import load_skills, run_audit, run_check, run_plan
from skill_optimizer.planner import plan_from_dict


def _configure_stdio() -> None:
    """UTF-8 stdout/stderr — иначе Windows cp1251/charmap рвёт markdown-отчёт."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(levelname)s %(name)s: %(message)s",
    )


def _shared_options() -> argparse.ArgumentParser:
    parent = argparse.ArgumentParser(add_help=False)
    parent.add_argument("-v", "--verbose", action="store_true", help="Debug logging")
    parent.add_argument("--config", type=Path, help="Path to YAML config")
    parent.add_argument(
        "--project-root",
        type=Path,
        default=None,
        help="Project root for project-scoped skill discovery (default: cwd)",
    )
    parent.add_argument(
        "--scope",
        action="append",
        choices=["user", "project", "builtin", "all"],
        help="Limit scopes (repeatable)",
    )
    parent.add_argument(
        "--platform",
        action="append",
        choices=["cursor", "claude", "codex", "agents", "all"],
        help="Limit platforms (repeatable)",
    )
    parent.add_argument(
        "--extra-root",
        action="append",
        type=Path,
        default=[],
        help="Extra skill root directory (repeatable)",
    )
    parent.add_argument(
        "--output",
        type=Path,
        default=Path("reports"),
        help="Output directory for reports (default: ./reports)",
    )
    parent.add_argument(
        "--min-severity",
        choices=["critical", "high", "medium", "low", "info"],
        default=None,
        help="Minimum severity for clustered recommendations (default: medium)",
    )
    parent.add_argument(
        "--no-mcp",
        action="store_true",
        help="Disable MCP discovery and MCP recommendations for this run",
    )
    return parent


def build_parser() -> argparse.ArgumentParser:
    shared = _shared_options()
    parser = argparse.ArgumentParser(
        prog="skills-optimizer",
        description="Audit, optimize, and safely maintain Agent Skills ecosystems",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    sub = parser.add_subparsers(dest="command", required=True)

    audit_p = sub.add_parser("audit", parents=[shared], help="Diagnose skills without applying changes")
    audit_p.add_argument(
        "--phase",
        choices=["static", "merge", "full"],
        default="static",
        help="static=deterministic pass + clusters; merge=include host semantic-findings.json",
    )
    audit_p.add_argument(
        "--semantic-findings",
        type=Path,
        default=None,
        help="Path to host-written semantic-findings.json (default: <output>/semantic-findings.json)",
    )

    plan_p = sub.add_parser("plan", parents=[shared], help="Build an optimization plan (read-only)")
    plan_p.add_argument(
        "--semantic-findings",
        type=Path,
        default=None,
        help="Path to host-written semantic-findings.json",
    )

    apply_p = sub.add_parser("apply", parents=[shared], help="Apply an approved optimization plan")
    apply_p.add_argument(
        "--plan",
        type=Path,
        required=True,
        help="Path to optimization-plan.json",
    )
    apply_p.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Preview diffs without writing (default)",
    )
    apply_p.add_argument(
        "--execute",
        action="store_true",
        help="Actually write changes (requires --confirm)",
    )
    apply_p.add_argument(
        "--confirm",
        action="store_true",
        help="Required confirmation for non-dry-run apply",
    )
    apply_p.add_argument(
        "--only",
        action="append",
        default=[],
        help="Apply only these recommendation_id values (repeatable)",
    )

    check_p = sub.add_parser(
        "check", parents=[shared], help="Validate a single skill directory or SKILL.md"
    )
    check_p.add_argument("skill_path", type=Path, help="Skill directory or SKILL.md path")

    rb = sub.add_parser("rollback", parents=[shared], help="Restore skills from a snapshot")
    rb.add_argument("snapshot_id", help="Snapshot id under .skill-optimizer/snapshots/")

    return parser


def _make_config(args: argparse.Namespace):
    scopes = None
    if args.scope:
        scopes = []
        for s in args.scope:
            if s == "all":
                scopes = ["user", "project", "builtin"]
                break
            scopes.append(s)
    platforms = None
    if args.platform:
        platforms = []
        for p in args.platform:
            if p == "all":
                platforms = ["cursor", "claude", "codex", "agents"]
                break
            platforms.append(p)
    return load_config(
        args.config,
        project_root=args.project_root or Path.cwd(),
        platforms=platforms,
        scopes=scopes,
        extra_skill_roots=list(args.extra_root or []),
        min_severity=getattr(args, "min_severity", None),
        mcp_enabled=not bool(getattr(args, "no_mcp", False)),
    )


def _print_chat_report(result: dict) -> None:
    """Печатает пользовательский отчёт в stdout (для чата хост-агента)."""
    report = result.get("report_md")
    if not report:
        return
    print(report)
    if not report.endswith("\n"):
        print()


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    _configure_logging(bool(getattr(args, "verbose", False)))
    cfg = _make_config(args)
    output = Path(args.output).resolve()

    try:
        if args.command == "audit":
            result = run_audit(
                cfg,
                output,
                phase=args.phase,
                semantic_findings_path=args.semantic_findings,
            )
            _print_chat_report(result)
            print(f"Phase: {result.get('phase', args.phase)}")
            if "clusters" in result:
                print(f"Clusters for host review: {len(result['clusters'])}")
            print(f"Artifacts: {output}")
            return 0

        if args.command == "plan":
            result = run_plan(
                cfg,
                output,
                semantic_findings_path=getattr(args, "semantic_findings", None),
            )
            _print_chat_report(result)
            print(f"Artifacts: {output}")
            return 0

        if args.command == "check":
            result = run_check(cfg, args.skill_path, output)
            _print_chat_report(result)
            print(f"Checked: {result['skill'].name}")
            print(f"Structural issues: {len(result['skill'].structural_issues)}")
            print(f"Artifacts: {output}")
            return 0 if not result["skill"].structural_issues else 1

        if args.command == "apply":
            plan_data = json.loads(Path(args.plan).read_text(encoding="utf-8"))
            plan = plan_from_dict(plan_data)
            skills = load_skills(cfg)
            dry_run = not bool(args.execute)
            result = apply_plan(
                plan,
                skills,
                cfg,
                dry_run=dry_run,
                confirm=bool(args.confirm),
                recommendation_ids=list(args.only) or None,
            )
            print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
            output.mkdir(parents=True, exist_ok=True)
            (output / "execution-manifest.json").write_text(
                json.dumps(result.to_dict(), indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            return 0 if result.ok else 2

        if args.command == "rollback":
            result = rollback(args.snapshot_id, cfg)
            print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
            return 0 if result.ok else 2

        parser.error(f"Unknown command {args.command}")
        return 2
    except Exception as exc:
        logging.getLogger(__name__).error("%s", exc)
        if getattr(args, "verbose", False):
            raise
        return 1


if __name__ == "__main__":
    sys.exit(main())
