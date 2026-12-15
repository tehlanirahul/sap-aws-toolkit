# SAP on AWS — Landscape Architecture Plan

- **Region:** ca-central-1
- **Systems:** DEV, QA, PRD
- **Production sizing basis:** 45,000 SAPS (supplied)
- **High availability:** yes
- **Disaster recovery:** yes

> **Heuristic starting point.** Instance and storage suggestions below are rule-of-thumb bands for early architecture discussions. Validate every landscape against SAP Quick Sizer, the SAP HANA hardware directory, and the current list of SAP-certified EC2 instance types before committing to a design.

## Compute — instance recommendations per system

| System | Tier | Example instance | vCPU | Memory (GiB) | Notes |
|---|---|---|---|---|---|
| DEV | Application | m6i.2xlarge | 8 | 32 | General-purpose/compute family; scale out with additional application servers behind an internal load balancer. |
| DEV | Database (HANA) | r6i.4xlarge | 16 | 128 | Memory-optimised family; HANA is memory-resident, so size for data footprint plus growth, then check certification. |
| QA | Application | m6i.2xlarge | 8 | 32 | General-purpose/compute family; scale out with additional application servers behind an internal load balancer. |
| QA | Database (HANA) | r6i.4xlarge | 16 | 128 | Memory-optimised family; HANA is memory-resident, so size for data footprint plus growth, then check certification. |
| PRD | Application | m6i.4xlarge | 16 | 64 | General-purpose/compute family; scale out with additional application servers behind an internal load balancer. |
| PRD | Database (HANA) | r6i.8xlarge | 32 | 256 | Memory-optimised family; HANA is memory-resident, so size for data footprint plus growth, then check certification. |

Non-production systems are scaled down heuristically (QA ~50%, DEV ~25% of production). Confirm each system against its own Quick Sizer result — data volume, not user count, usually drives HANA memory.

## Storage layout (production database host)

| Mount | EBS type | Size (GiB) | Notes |
|---|---|---|---|
| /hana/data | io2 | 384 | Provisioned IOPS; stripe across volumes if throughput requires. |
| /hana/log | io2 | 128 | Low-latency writes matter most here; keep separate from data. |
| /hana/shared | gp3 | 128 | Shared filesystem content; consider EFS for multi-host access. |
| /usr/sap | gp3 | 50 | SAP binaries and local instance directories. |
| swap | gp3 | 64 | Modest swap per SAP guidance for HANA hosts. |

- Encrypt every volume with KMS (customer-managed key per landscape).
- Enable EBS-optimised instances and check baseline bandwidth.
- Separate data and log volumes so log writes never queue behind data I/O.

## Network layout

- One VPC in ca-central-1, DNS hostnames enabled.
- Private subnets in at least two Availability Zones for app and DB tiers;
  no public IPs on SAP hosts.
- A small public subnet tier only if a NAT gateway or bastion pattern needs it;
  prefer AWS Systems Manager Session Manager over bastions.
- Connectivity to corporate network via Direct Connect (preferred) or
  site-to-site VPN; route only the required prefixes.

### Security groups (summary)

| Group | Inbound | Source |
|---|---|---|
| sap-app | SAP GUI / dispatcher ports (32xx, 33xx) | Corporate / client subnets |
| sap-app | HTTP(S) for Fiori / Web Dispatcher (80/443) | Load balancer only |
| sap-db | HANA SQL (3xx13/3xx15) | sap-app group only |
| sap-db | HANA system replication (3xx01–3xx07) | Peer DB host only |
| sap-admin | SSH/RDP | Session Manager / admin range only |

Replace `xx` with your instance numbers and tighten every rule to the
narrowest source that works.

## High availability and disaster recovery

- **HA (multi-AZ):** HANA system replication (sync) between AZs with
  automated failover via a cluster manager (e.g. Pacemaker).
- Application servers in both AZs behind an internal load balancer;
  enqueue replication server for the central services.
- Virtual IPs via overlay IP / route-table updates on failover — test
  the failover end-to-end, including DNS and client reconnects.
- **DR (cross-region):** asynchronous HANA system replication or
  log shipping to a pilot-light region; keep AMIs and IaC ready to
  scale the DR side up. Define RTO/RPO explicitly and rehearse.

## Backup strategy

- HANA backups (data + log) to S3 via Backint/agent, or EBS snapshots
  coordinated with HANA savepoints.
- AWS Backup plans for EBS volumes: daily snapshots, 35-day retention
  as a starting point; weekly copy to a second region if DR is in scope.
- Tag every resource (`sap-system`, `sap-tier`, `environment`) so backup
  policies and cost reports select resources automatically.
- **Test restores** on a schedule — an untested backup is a hope, not a plan.

## Operations checklist

- [ ] Infrastructure as code (Terraform/CloudFormation) for every resource; no console-built snowflakes.
- [ ] CloudWatch alarms: CPU, memory (via agent), disk latency/queue, HANA replication lag.
- [ ] SAP Host Agent and AWS Data Provider for SAP installed for supportability.
- [ ] Patching windows and kernel/OS maintenance runbook agreed with the business.
- [ ] Cost allocation tags + monthly review of idle non-production systems (schedule stop/start).
- [ ] Runbooks: failover, restore, certificate renewal, user unlock escalation.
