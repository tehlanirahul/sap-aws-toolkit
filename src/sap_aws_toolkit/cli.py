"""Command-line interface for sap-aws-toolkit."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .checklist import build_checklist
from .estimate import (
    estimate_instances,
    estimate_storage,
    load_price_overrides,
    render_estimate,
)
from .plan import LandscapeRequest, build_plan
from .sizing import recommend_storage, recommend_tiers


def _emit(text: str, output: str | None) -> None:
    if output:
        Path(output).write_text(text, encoding="utf-8")
        print(f"Wrote {output}")
    else:
        print(text)


def _cmd_plan(args: argparse.Namespace) -> int:
    systems = [s.strip() for s in args.systems.split(",") if s.strip()]
    request = LandscapeRequest(
        systems=systems,
        saps=args.saps,
        users=args.users,
        ha=args.ha,
        dr=args.dr,
        region=args.region,
    )
    _emit(build_plan(request), args.output)
    return 0


def _cmd_checklist(args: argparse.Namespace) -> int:
    _emit(build_checklist(), args.output)
    return 0


def _cmd_estimate(args: argparse.Namespace) -> int:
    overrides = load_price_overrides(args.prices) if args.prices else None
    if args.instances:
        instances = [i.strip() for i in args.instances.split(",") if i.strip()]
    else:
        # Derive a simple PRD pair from the SAPS target.
        tiers = recommend_tiers(args.saps)
        instances = [tiers[0].example_instance, tiers[1].example_instance]
        if args.ha:
            instances.append(tiers[1].example_instance)  # standby DB
    items = estimate_instances(instances, overrides)
    if args.with_storage:
        db_memory = recommend_tiers(args.saps)[1].memory_gib
        volumes = [
            (v.volume_type, v.size_gib) for v in recommend_storage(db_memory)
        ]
        items += estimate_storage(volumes)
    _emit(render_estimate(items), args.output)
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser (kept separate for testability)."""
    parser = argparse.ArgumentParser(
        prog="sap-aws-toolkit",
        description="Plan SAP landscapes on AWS: architecture plans, "
        "readiness checklists, and rough cost estimates.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    plan = sub.add_parser("plan", help="generate a Markdown architecture plan")
    plan.add_argument("--systems", default="DEV,QA,PRD",
                      help="comma-separated system names (default DEV,QA,PRD)")
    sizing = plan.add_mutually_exclusive_group(required=True)
    sizing.add_argument("--saps", type=int, help="production SAPS target")
    sizing.add_argument("--users", type=int,
                        help="concurrent users (rough SAPS estimate)")
    plan.add_argument("--ha", action=argparse.BooleanOptionalAction, default=True,
                      help="high availability across AZs (default on)")
    plan.add_argument("--dr", action=argparse.BooleanOptionalAction, default=False,
                      help="cross-region disaster recovery (default off)")
    plan.add_argument("--region", default="ca-central-1")
    plan.add_argument("-o", "--output", help="write Markdown to this file")
    plan.set_defaults(func=_cmd_plan)

    checklist = sub.add_parser("checklist", help="emit a readiness checklist")
    checklist.add_argument("-o", "--output", help="write Markdown to this file")
    checklist.set_defaults(func=_cmd_checklist)

    estimate = sub.add_parser("estimate", help="rough monthly cost estimate")
    estimate.add_argument("--saps", type=int, default=30_000,
                          help="production SAPS target (default 30000)")
    estimate.add_argument("--instances",
                          help="comma-separated instance types, repeats allowed "
                          "(overrides --saps derivation)")
    estimate.add_argument("--ha", action=argparse.BooleanOptionalAction,
                          default=True,
                          help="include a standby DB instance (default on)")
    estimate.add_argument("--with-storage", action="store_true",
                          help="include heuristic EBS volumes for the DB host")
    estimate.add_argument("--prices",
                          help="JSON file of instance price overrides "
                          '{"instance.type": usd_per_hour}')
    estimate.add_argument("-o", "--output", help="write Markdown to this file")
    estimate.set_defaults(func=_cmd_estimate)

    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
