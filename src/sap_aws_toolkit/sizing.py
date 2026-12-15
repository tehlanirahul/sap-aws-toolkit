"""Heuristic sizing bands for SAP application and database tiers on AWS.

These bands are starting points for architecture discussions only. Always
validate a real landscape against SAP Quick Sizer, the SAP HANA hardware
directory, and the current list of SAP-certified EC2 instance types before
committing to a design.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TierRecommendation:
    """A recommended instance family for one tier of one system."""

    tier: str
    instance_family: str
    example_instance: str
    vcpus: int
    memory_gib: int
    rationale: str


# SAPS bands -> (app example, app vCPU, app GiB, db example, db vCPU, db GiB)
# Memory-optimised families suit HANA; general-purpose/compute families suit
# application servers. Values are illustrative heuristics, not certifications.
_BANDS: list[tuple[int, tuple[str, int, int, str, int, int]]] = [
    (10_000, ("m6i.xlarge", 4, 16, "r6i.2xlarge", 8, 64)),
    (30_000, ("m6i.2xlarge", 8, 32, "r6i.4xlarge", 16, 128)),
    (60_000, ("m6i.4xlarge", 16, 64, "r6i.8xlarge", 32, 256)),
    (120_000, ("c6i.8xlarge", 32, 64, "r6i.16xlarge", 64, 512)),
    (10**9, ("c6i.16xlarge", 64, 128, "x2iedn.16xlarge", 64, 1024)),
]

# Rough rule of thumb used only when the caller gives users instead of SAPS.
SAPS_PER_USER = 120


def saps_from_users(users: int) -> int:
    """Estimate SAPS from a concurrent-user count (very rough heuristic)."""
    if users <= 0:
        raise ValueError("users must be a positive integer")
    return users * SAPS_PER_USER


def recommend_tiers(saps: int) -> list[TierRecommendation]:
    """Return app- and DB-tier recommendations for a SAPS target."""
    if saps <= 0:
        raise ValueError("saps must be a positive integer")
    for ceiling, (app, app_cpu, app_mem, db, db_cpu, db_mem) in _BANDS:
        if saps <= ceiling:
            break
    return [
        TierRecommendation(
            tier="Application",
            instance_family=app.split(".")[0],
            example_instance=app,
            vcpus=app_cpu,
            memory_gib=app_mem,
            rationale=(
                "General-purpose/compute family; scale out with additional "
                "application servers behind an internal load balancer."
            ),
        ),
        TierRecommendation(
            tier="Database (HANA)",
            instance_family=db.split(".")[0],
            example_instance=db,
            vcpus=db_cpu,
            memory_gib=db_mem,
            rationale=(
                "Memory-optimised family; HANA is memory-resident, so size "
                "for data footprint plus growth, then check certification."
            ),
        ),
    ]


@dataclass(frozen=True)
class VolumeRecommendation:
    """A recommended EBS volume for one SAP filesystem."""

    mount: str
    volume_type: str
    size_gib: int
    notes: str


def recommend_storage(db_memory_gib: int) -> list[VolumeRecommendation]:
    """Heuristic EBS layout scaled from database memory size.

    Follows the shape of common SAP-on-AWS guidance: fast volumes for HANA
    data/log, general purpose for binaries, modest swap. Validate throughput
    and IOPS against your workload and the SAP HANA storage requirements.
    """
    if db_memory_gib <= 0:
        raise ValueError("db_memory_gib must be positive")
    data = max(100, int(db_memory_gib * 1.5))
    log = max(50, int(db_memory_gib * 0.5))
    return [
        VolumeRecommendation(
            "/hana/data", "io2", data,
            "Provisioned IOPS; stripe across volumes if throughput requires.",
        ),
        VolumeRecommendation(
            "/hana/log", "io2", log,
            "Low-latency writes matter most here; keep separate from data.",
        ),
        VolumeRecommendation(
            "/hana/shared", "gp3", max(50, int(db_memory_gib * 0.5)),
            "Shared filesystem content; consider EFS for multi-host access.",
        ),
        VolumeRecommendation(
            "/usr/sap", "gp3", 50,
            "SAP binaries and local instance directories.",
        ),
        VolumeRecommendation(
            "swap", "gp3", min(64, max(16, db_memory_gib // 4)),
            "Modest swap per SAP guidance for HANA hosts.",
        ),
    ]
