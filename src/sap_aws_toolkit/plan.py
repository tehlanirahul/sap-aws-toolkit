"""Generate a Markdown architecture plan for an SAP landscape on AWS."""

from __future__ import annotations

from dataclasses import dataclass, field

from .sizing import recommend_storage, recommend_tiers, saps_from_users

DISCLAIMER = (
    "> **Heuristic starting point.** Instance and storage suggestions below "
    "are rule-of-thumb bands for early architecture discussions. Validate "
    "every landscape against SAP Quick Sizer, the SAP HANA hardware "
    "directory, and the current list of SAP-certified EC2 instance types "
    "before committing to a design."
)


@dataclass
class LandscapeRequest:
    """Parameters describing the landscape to plan."""

    systems: list[str] = field(default_factory=lambda: ["DEV", "QA", "PRD"])
    saps: int | None = None
    users: int | None = None
    ha: bool = True
    dr: bool = False
    region: str = "ca-central-1"

    def resolved_saps(self) -> int:
        """Return the SAPS target, deriving it from users when needed."""
        if self.saps is not None:
            if self.saps <= 0:
                raise ValueError("saps must be a positive integer")
            return self.saps
        if self.users is not None:
            return saps_from_users(self.users)
        raise ValueError("provide either saps or users")


def _system_scale(system: str) -> float:
    """Relative size of a system versus production (heuristic)."""
    name = system.upper()
    if name in {"PRD", "PROD", "P"}:
        return 1.0
    if name in {"QA", "QAS", "TST", "TEST"}:
        return 0.5
    if name in {"DEV", "D"}:
        return 0.25
    if name in {"SBX", "SANDBOX"}:
        return 0.15
    return 0.5


def build_plan(request: LandscapeRequest) -> str:
    """Render the full Markdown architecture plan."""
    if not request.systems:
        raise ValueError("at least one system is required")
    prd_saps = request.resolved_saps()
    lines: list[str] = []
    add = lines.append

    add("# SAP on AWS — Landscape Architecture Plan")
    add("")
    add(f"- **Region:** {request.region}")
    add(f"- **Systems:** {', '.join(request.systems)}")
    basis = (
        f"{request.saps:,} SAPS (supplied)"
        if request.saps is not None
        else f"~{prd_saps:,} SAPS (estimated from {request.users:,} users)"
    )
    add(f"- **Production sizing basis:** {basis}")
    add(f"- **High availability:** {'yes' if request.ha else 'no'}")
    add(f"- **Disaster recovery:** {'yes' if request.dr else 'no'}")
    add("")
    add(DISCLAIMER)
    add("")

    add("## Compute — instance recommendations per system")
    add("")
    add("| System | Tier | Example instance | vCPU | Memory (GiB) | Notes |")
    add("|---|---|---|---|---|---|")
    db_memory_prd = 0
    for system in request.systems:
        scale = _system_scale(system)
        system_saps = max(1_000, int(prd_saps * scale))
        for rec in recommend_tiers(system_saps):
            if scale == 1.0 and rec.tier.startswith("Database"):
                db_memory_prd = rec.memory_gib
            add(
                f"| {system} | {rec.tier} | {rec.example_instance} | "
                f"{rec.vcpus} | {rec.memory_gib} | {rec.rationale} |"
            )
    if db_memory_prd == 0:  # no production-named system; use the largest
        db_memory_prd = recommend_tiers(prd_saps)[1].memory_gib
    add("")
    add(
        "Non-production systems are scaled down heuristically "
        "(QA ~50%, DEV ~25% of production). Confirm each system against "
        "its own Quick Sizer result — data volume, not user count, usually "
        "drives HANA memory."
    )
    add("")

    add("## Storage layout (production database host)")
    add("")
    add("| Mount | EBS type | Size (GiB) | Notes |")
    add("|---|---|---|---|")
    for vol in recommend_storage(db_memory_prd):
        add(f"| {vol.mount} | {vol.volume_type} | {vol.size_gib} | {vol.notes} |")
    add("")
    add(
        "- Encrypt every volume with KMS (customer-managed key per landscape)."
    )
    add("- Enable EBS-optimised instances and check baseline bandwidth.")
    add("- Separate data and log volumes so log writes never queue behind data I/O.")
    add("")

    add("## Network layout")
    add("")
    add(f"- One VPC in {request.region}, DNS hostnames enabled.")
    add("- Private subnets in at least two Availability Zones for app and DB tiers;")
    add("  no public IPs on SAP hosts.")
    add("- A small public subnet tier only if a NAT gateway or bastion pattern needs it;")
    add("  prefer AWS Systems Manager Session Manager over bastions.")
    add("- Connectivity to corporate network via Direct Connect (preferred) or")
    add("  site-to-site VPN; route only the required prefixes.")
    add("")
    add("### Security groups (summary)")
    add("")
    add("| Group | Inbound | Source |")
    add("|---|---|---|")
    add("| sap-app | SAP GUI / dispatcher ports (32xx, 33xx) | Corporate / client subnets |")
    add("| sap-app | HTTP(S) for Fiori / Web Dispatcher (80/443) | Load balancer only |")
    add("| sap-db | HANA SQL (3xx13/3xx15) | sap-app group only |")
    add("| sap-db | HANA system replication (3xx01–3xx07) | Peer DB host only |")
    add("| sap-admin | SSH/RDP | Session Manager / admin range only |")
    add("")
    add("Replace `xx` with your instance numbers and tighten every rule to the")
    add("narrowest source that works.")
    add("")

    add("## High availability and disaster recovery")
    add("")
    if request.ha:
        add("- **HA (multi-AZ):** HANA system replication (sync) between AZs with")
        add("  automated failover via a cluster manager (e.g. Pacemaker).")
        add("- Application servers in both AZs behind an internal load balancer;")
        add("  enqueue replication server for the central services.")
        add("- Virtual IPs via overlay IP / route-table updates on failover — test")
        add("  the failover end-to-end, including DNS and client reconnects.")
    else:
        add("- **No HA requested:** single-AZ deployment. Accept that an AZ event")
        add("  means restore-from-backup recovery time; revisit for production.")
    if request.dr:
        add("- **DR (cross-region):** asynchronous HANA system replication or")
        add("  log shipping to a pilot-light region; keep AMIs and IaC ready to")
        add("  scale the DR side up. Define RTO/RPO explicitly and rehearse.")
    else:
        add("- **No DR requested:** recovery depends on backups in-region; consider")
        add("  cross-region snapshot copies as a cheap first step.")
    add("")

    add("## Backup strategy")
    add("")
    add("- HANA backups (data + log) to S3 via Backint/agent, or EBS snapshots")
    add("  coordinated with HANA savepoints.")
    add("- AWS Backup plans for EBS volumes: daily snapshots, 35-day retention")
    add("  as a starting point; weekly copy to a second region if DR is in scope.")
    add("- Tag every resource (`sap-system`, `sap-tier`, `environment`) so backup")
    add("  policies and cost reports select resources automatically.")
    add("- **Test restores** on a schedule — an untested backup is a hope, not a plan.")
    add("")

    add("## Operations checklist")
    add("")
    for item in [
        "Infrastructure as code (Terraform/CloudFormation) for every resource; no console-built snowflakes.",
        "CloudWatch alarms: CPU, memory (via agent), disk latency/queue, HANA replication lag.",
        "SAP Host Agent and AWS Data Provider for SAP installed for supportability.",
        "Patching windows and kernel/OS maintenance runbook agreed with the business.",
        "Cost allocation tags + monthly review of idle non-production systems (schedule stop/start).",
        "Runbooks: failover, restore, certificate renewal, user unlock escalation.",
    ]:
        add(f"- [ ] {item}")
    add("")
    return "\n".join(lines)
