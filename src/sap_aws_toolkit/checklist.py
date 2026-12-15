"""Pre-go-live / migration-readiness checklist generation."""

from __future__ import annotations

SECTIONS: dict[str, list[str]] = {
    "Networking": [
        "VPC, subnets across at least two AZs, and route tables reviewed",
        "Direct Connect / VPN throughput and latency tested from user locations",
        "DNS records for SAP hostnames and virtual IPs resolve correctly",
        "Security group rules reviewed — no 0.0.0.0/0 on SAP or admin ports",
        "Load balancer health checks pass for application servers",
    ],
    "Security": [
        "IAM roles per tier with least-privilege policies; no long-lived access keys on hosts",
        "EBS volumes and S3 backup buckets encrypted with KMS customer-managed keys",
        "Secrets (DB passwords, certificates) in AWS Secrets Manager / Parameter Store",
        "Admin access via Systems Manager Session Manager; SSH/RDP closed to the internet",
        "CloudTrail enabled and logs shipped to a central account",
        "OS hardening baseline applied and vulnerability scan clean or risk-accepted",
    ],
    "Performance": [
        "Sizing validated against SAP Quick Sizer and certified instance list",
        "HANA data/log volume IOPS and throughput load-tested",
        "Network latency between app and DB tiers measured (same AZ placement checked)",
        "Batch job and peak-dialogue load test completed at production-like volume",
        "SAP EarlyWatch / workload analysis baseline captured",
    ],
    "Backup and restore": [
        "HANA data + log backups completing and monitored with alarms on failure",
        "Full restore rehearsed into an isolated account/VPC within RTO",
        "Point-in-time recovery tested to a named timestamp",
        "Backup retention and cross-region copy policy confirmed with the business",
    ],
    "Monitoring and operations": [
        "CloudWatch agent + SAP Host Agent + AWS Data Provider for SAP installed",
        "Alarms wired to the on-call rotation (CPU, memory, disk, replication lag)",
        "Log aggregation for OS, HANA, and application logs",
        "Runbooks published: failover, restore, patching, certificate renewal",
        "Cost allocation tags applied; budget alert set for the landscape",
    ],
    "Cutover": [
        "Cutover plan with timings, owners, and rollback decision point agreed",
        "Final data sync / delta replication method rehearsed",
        "Freeze window communicated to business users",
        "Post-go-live hypercare rota and escalation path confirmed",
        "Old landscape decommission criteria and date agreed",
    ],
}


def build_checklist(title: str = "SAP on AWS — Migration Readiness Checklist") -> str:
    """Render the checklist as Markdown with tick boxes."""
    lines = [f"# {title}", ""]
    for section, items in SECTIONS.items():
        lines.append(f"## {section}")
        lines.append("")
        lines.extend(f"- [ ] {item}" for item in items)
        lines.append("")
    return "\n".join(lines)
