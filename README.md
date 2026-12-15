# sap-aws-toolkit

A small command-line toolkit for cloud architects planning **SAP landscapes
on AWS**. It turns the repetitive first-draft work of a landscape design —
sizing bands, storage layout, network sketch, HA/DR notes, backup strategy,
readiness checklist, ballpark cost — into Markdown you can paste into a
design document and refine.

No dependencies beyond the Python standard library.

## Install

```bash
git clone https://github.com/tehlanirahul/sap-aws-toolkit.git
cd sap-aws-toolkit
pip install .
```

Or run it straight from the source tree:

```bash
PYTHONPATH=src python -m sap_aws_toolkit.cli --help
```

## Usage

### Architecture plan

```bash
sap-aws-toolkit plan --systems DEV,QA,PRD --saps 45000 --ha --dr \
    --region ca-central-1 -o plan.md
```

Produces a Markdown plan covering:

- EC2 instance recommendations per system and tier (app vs. HANA database)
- EBS storage layout for `/hana/data`, `/hana/log`, `/hana/shared`,
  `/usr/sap`, and swap
- VPC/subnet layout and a security-group summary
- HA (multi-AZ) and DR (cross-region) pattern notes
- Backup strategy and an operations checklist

Don't know your SAPS? Estimate from users instead:

```bash
sap-aws-toolkit plan --users 350 --no-dr
```

### Readiness checklist

```bash
sap-aws-toolkit checklist -o checklist.md
```

A pre-go-live / migration-readiness checklist: networking, security
(IAM, KMS, security groups), performance, backup/restore testing,
monitoring, and cutover.

### Rough cost estimate

```bash
sap-aws-toolkit estimate --saps 45000 --with-storage
```

```text
# SAP on AWS — Rough Monthly Cost Estimate

| Item | Qty | Monthly (USD) |
|---|---|---|
| EC2 m6i.4xlarge (on-demand, 24x7) | 1 | 560.64 |
| EC2 r6i.8xlarge (on-demand, 24x7) | 2 | 2,943.36 |
| ... | | |
```

Or price an explicit instance list, with your own rates:

```bash
sap-aws-toolkit estimate --instances m6i.2xlarge,r6i.4xlarge,r6i.4xlarge \
    --prices examples/prices.json
```

## Disclaimer — read this

Sizing bands and prices in this tool are **heuristics for early
architecture discussions**, not SAP-certified configurations or quotes.

- Validate sizing against **SAP Quick Sizer**, the **SAP HANA hardware
  directory**, and the current list of **SAP-certified EC2 instance types**.
- Verify costs with the **AWS Pricing Calculator** and your actual
  discounts, Savings Plans, and regional pricing.

## Development

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

## License

MIT — see [LICENSE](LICENSE).
