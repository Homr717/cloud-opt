# Cloudopt

Cloudopt is a self-hosted, read-only cloud cost optimizer. Its initial AWS collector checks for unattached EBS volumes, low-CPU running instances, and unassociated Elastic IP addresses.

## Quickstart

Requires Python 3.11 or newer.

```bash
pip install -e ".[dev]"
cloudopt audit --provider aws --region us-east-1 --mock
cloudopt audit --provider aws --region us-east-1 --mock --output report.json
```

Mock mode uses sample findings and makes no AWS calls. A real audit uses only the read-only API actions below.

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
        "cloudwatch:GetMetricStatistics"
      ],
      "Resource": "*"
    }
  ]
}
```

## Docker

```bash
docker build -t cloudopt .
docker run --rm cloudopt audit --provider aws --region us-east-1 --mock
```

For a real audit, provide AWS credentials to the container through your normal secure runtime configuration. The collector only makes `describe_*` and `get_*` calls.
