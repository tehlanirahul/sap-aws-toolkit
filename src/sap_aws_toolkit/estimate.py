"""Rough monthly cost estimation with an illustrative price table.

Prices here are deliberately approximate, on-demand, Linux, and rounded.
They exist so an architect can sanity-check the shape of a bill in a
workshop. Always verify with the AWS Pricing Calculator (and your actual
discounts / Savings Plans) before quoting anyone a number.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

HOURS_PER_MONTH = 730

# Illustrative on-demand USD/hour. NOT a price list — see module docstring.
DEFAULT_PRICES: dict[str, float] = {
    "m6i.xlarge": 0.192,
    "m6i.2xlarge": 0.384,
    "m6i.4xlarge": 0.768,
    "c6i.8xlarge": 1.36,
    "c6i.16xlarge": 2.72,
    "r6i.2xlarge": 0.504,
    "r6i.4xlarge": 1.008,
    "r6i.8xlarge": 2.016,
    "r6i.16xlarge": 4.032,
    "x2iedn.16xlarge": 6.672,
}

# Illustrative USD per GiB-month by EBS type.
DEFAULT_STORAGE_PRICES: dict[str, float] = {
    "gp3": 0.08,
    "io2": 0.125,
}

PRICE_NOTE = (
    "> **Illustrative prices.** Built-in figures are rounded, approximate "
    "on-demand rates for workshop sanity-checks only. Verify with the AWS "
    "Pricing Calculator and your own discounts before quoting a number."
)


@dataclass(frozen=True)
class LineItem:
    """One estimated cost line."""

    description: str
    quantity: int
    monthly_usd: float


def load_price_overrides(path: str | Path) -> dict[str, float]:
    """Load instance price overrides from a JSON file {instance: usd/hour}."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("price override file must contain a JSON object")
    overrides: dict[str, float] = {}
    for key, value in data.items():
        overrides[str(key)] = float(value)
    return overrides


def estimate_instances(
    instances: list[str],
    prices: dict[str, float] | None = None,
) -> list[LineItem]:
    """Estimate monthly cost for a list of instance types (repeats allowed)."""
    table = {**DEFAULT_PRICES, **(prices or {})}
    counts: dict[str, int] = {}
    for instance in instances:
        if instance not in table:
            raise ValueError(
                f"unknown instance type {instance!r}; "
                "add it via a price override file"
            )
        counts[instance] = counts.get(instance, 0) + 1
    return [
        LineItem(
            description=f"EC2 {instance} (on-demand, 24x7)",
            quantity=count,
            monthly_usd=round(table[instance] * HOURS_PER_MONTH * count, 2),
        )
        for instance, count in sorted(counts.items())
    ]


def estimate_storage(
    volumes: list[tuple[str, int]],
    prices: dict[str, float] | None = None,
) -> list[LineItem]:
    """Estimate monthly EBS cost for (volume_type, size_gib) pairs."""
    table = {**DEFAULT_STORAGE_PRICES, **(prices or {})}
    items: list[LineItem] = []
    for volume_type, size_gib in volumes:
        if volume_type not in table:
            raise ValueError(f"unknown volume type {volume_type!r}")
        if size_gib <= 0:
            raise ValueError("volume size must be positive")
        items.append(
            LineItem(
                description=f"EBS {volume_type} {size_gib} GiB",
                quantity=1,
                monthly_usd=round(table[volume_type] * size_gib, 2),
            )
        )
    return items


def render_estimate(items: list[LineItem]) -> str:
    """Render line items as a Markdown table with a total."""
    lines = ["# SAP on AWS — Rough Monthly Cost Estimate", "", PRICE_NOTE, ""]
    lines.append("| Item | Qty | Monthly (USD) |")
    lines.append("|---|---|---|")
    for item in items:
        lines.append(
            f"| {item.description} | {item.quantity} | {item.monthly_usd:,.2f} |"
        )
    total = round(sum(item.monthly_usd for item in items), 2)
    lines.append(f"| **Total** | | **{total:,.2f}** |")
    lines.append("")
    lines.append(
        "Excludes data transfer, backups/snapshots, load balancers, support "
        "plans, and any Savings Plans / Reserved Instance discounts."
    )
    lines.append("")
    return "\n".join(lines)
