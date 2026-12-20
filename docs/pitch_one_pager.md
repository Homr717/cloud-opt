# Quenvir

## Read-only cloud cost intelligence, inside your VPC

Quenvir helps platform and FinOps teams identify avoidable cloud spend without sending inventory or billing data to a vendor-operated backend. It runs beside the workloads it analyzes and uses read-only AWS APIs.

### What it finds

- Unattached EBS volumes, idle EC2 instances, and unassociated Elastic IPs.
- Right-sizing candidates based on average and peak CPU with a safety margin.
- A 30-day OLS spend projection with a confidence band and z-score anomaly flags.
- Spot workload eligibility signals informed by interruption rates and workload resilience.

### Deployment and access

Quenvir is a small Python package and non-root Docker image. Attach a narrowly scoped IAM role in ECS, EKS, or EC2; no resource mutation permissions are required. Teams can run the mock demo without AWS access and export JSON or executive Markdown reports.

```bash
docker run --rm quenvir:0.1.0 full-report --mock
```

### Commercial fit

Self-hosted deployment fits teams that keep operational data within their AWS account and prefer predictable, flat-rate software pricing over per-resource metering. The buyer controls where the service runs, who can read reports, and how often scans execute.
