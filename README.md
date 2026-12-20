# Quenvir

Quenvir is a self-hosted, read-only cloud cost optimizer. Its initial AWS collector checks for unattached EBS volumes, low-CPU running instances, and unassociated Elastic IP addresses.

## Quickstart

Requires Python 3.11 or newer.

```bash
pip install -e ".[dev]"
quenvir audit --provider aws --region us-east-1 --mock
quenvir audit --provider aws --region us-east-1 --mock --output report.json
quenvir analyze --provider aws --region us-east-1 --mock
quenvir full-report --provider aws --region us-east-1 --mock
quenvir full-report --provider aws --region us-east-1 --mock --markdown demo_report.md
```

Mock mode uses sample findings and metrics and makes no AWS calls. A live audit and analysis use read-only AWS APIs. Live cost forecasting and anomaly detection need at least 3 daily Cost Explorer data points; right-sizing uses CloudWatch CPU averages and maxima. Spot eligibility requires workload resilience metadata and is left empty for live AWS collection because that metadata cannot be inferred from CPU metrics.

## AWS IAM policy

Attach this minimal policy to the identity used for a real audit. Scope it to the regions and resources appropriate for your account.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "ec2:DescribeVolumes",
        "ec2:DescribeInstances",
        "ec2:DescribeAddresses",
        "cloudwatch:GetMetricStatistics",
        "ce:GetCostAndUsage"
      ],
      "Resource": "*"
    }
  ]
}
```

## Why Self-Hosted?

- **No Quenvir data plane.** No inventory or billing data is sent to a Quenvir-operated service; Quenvir reads AWS data directly through read-only AWS APIs in your environment.
- **Read-only access.** The collector uses describe and get APIs and needs no resource-changing permissions.
- **Small deployment footprint.** The Python 3.11 slim image installs only the application’s existing runtime dependencies.
- **Flat-rate friendly.** Run it on existing VPC compute with its attached role; there is no per-resource SaaS meter.

## Docker

```bash
docker build -t quenvir:0.1.0 .
docker run --rm quenvir:0.1.0 full-report --mock
```

For an in-VPC deployment, run the container on ECS, EKS, or EC2 with a task, pod, or instance role scoped to the read-only policy above. Avoid baking credentials into the image. The collector only makes read-only `describe_*` and `get_*` calls.

Use `full-report --markdown report.md` to create a portable executive summary in addition to the terminal report. Cost Explorer permission is needed for the live forecast; when it is unavailable, Quenvir explains which read-only permission to grant.

## Web Dashboard

The standalone React dashboard starts in Demo mode with realistic sample data matching `quenvir full-report --mock`. Use **Load Test Data** in the quickstart modal to restore that dataset at any time. Live mode accepts a locally generated combined report from `quenvir full-report --output report.json`; select or drop the JSON file into the browser dashboard. The file is validated and rendered entirely in your browser tab: it is not uploaded or sent to a server. **Export JSON** downloads the currently active report.

```bash
cd web && npm install && npm run dev
```
