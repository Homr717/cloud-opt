# Cloudopt

Cloudopt is a self-hosted, read-only cloud cost optimizer. Its initial AWS collector checks for unattached EBS volumes, low-CPU running instances, and unassociated Elastic IP addresses.

## Quickstart

Requires Python 3.11 or newer.

```bash
pip install -e ".[dev]"
cloudopt audit --provider aws --region us-east-1 --mock
cloudopt audit --provider aws --region us-east-1 --mock --output report.json
cloudopt analyze --provider aws --region us-east-1 --mock
cloudopt full-report --provider aws --region us-east-1 --mock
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

## Docker

```bash
docker build -t cloudopt:0.1.0 .
docker run --rm cloudopt:0.1.0 full-report --mock
```

For an in-VPC deployment, run the container on ECS, EKS, or EC2 with a task, pod, or instance role scoped to the read-only policy above. Avoid baking credentials into the image. The collector only makes read-only `describe_*` and `get_*` calls.
