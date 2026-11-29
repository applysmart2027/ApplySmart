# Terraform

This folder builds the ApplySmart environment on AWS that ADR-0009 describes, in us-east-2. `terraform apply` creates everything and `terraform destroy` removes it. The app only answers once a backend image is in ECR and the React build is in the frontend bucket; until then pages return an error and `/api/` returns 503.

| File | What it creates |
|---|---|
| `main.tf` | The AWS provider, pinned to the project account in us-east-2 |
| `network.tf` | The VPC, two public and two private subnets, and the security groups for the load balancer, the tasks and the database |
| `data.tf` | RDS PostgreSQL 18, the database password and Django secret key in SSM, the resume bucket and the SQS queue |
| `compute.tf` | The ECR repository, the ECS cluster, the backend task and service, the load balancer and the log group |
| `delivery.tf` | The frontend bucket and the CloudFront distribution that serves it and forwards `/api/*` to the load balancer |
| `outputs.tf` | The app URL, the ECR repository URL, the frontend bucket name and the CloudFront distribution ID |

The backend task runs the migrations and creates the sample students each time it starts, as `compose.yaml` does locally.

## Prerequisites

- Terraform 1.10 or later and AWS CLI v2.
- An AWS CLI profile named `applysmart`, signed in to the project account with `aws login --profile applysmart --region us-east-2`. The provider accepts only the project account, so a profile for any other account fails before anything is created. The account allows regional services only in us-east-2.

## Check, create and destroy

Run these from this folder:

```bash
terraform init
terraform plan
terraform apply
terraform destroy
```

`terraform plan` lists what will be created without creating it. `terraform apply` takes about 15 to 25 minutes, mostly for RDS and CloudFront, and prints the outputs at the end. Run `terraform destroy` the same day, because the stack bills by the hour while it exists.

## Cost while running

These figures come from the [AWS Pricing Calculator estimate](https://calculator.aws/#/estimate?id=ef87ec8a9e6d19037ecee4f063862d433389ee73) for us-east-2, dated 2026-11-29. They are estimates, not measured bills. The monthly column assumes the stack runs all month (730 hours); each deploy only keeps it up for a few hours before `terraform destroy`.

| Resource | Per month | Per hour |
|---|---|---|
| Application Load Balancer | $16.44 | $0.023 |
| RDS PostgreSQL db.t4g.micro, Single-AZ, 20 GB gp2 | $13.98 | $0.019 |
| Public IPv4 addresses, three in use | $10.95 | $0.015 |
| One Fargate task, 0.25 vCPU and 0.5 GB | $9.01 | $0.012 |
| CloudWatch Logs (1 GB) and ECR (1 GB) | $0.60 | under $0.001 |
| CloudFront, S3, SQS and SSM at demo traffic | within the free tier | $0 |
| Total | $50.98 | about $0.07, or $1.70 a day |

## Known limitations

- The state file, `terraform.tfstate`, stays in this folder and is never committed. It holds the database password. Only the person who holds it can change or destroy the environment, and deleting it while resources exist means removing them by hand in the AWS console.
- The database is created empty and is deleted with everything else, so no data survives a destroy.
- CloudFront reaches the load balancer over HTTP; only the browser to CloudFront connection uses HTTPS.
- The backend does not read `DJANGO_CSRF_TRUSTED_ORIGINS` yet, so signing in on AWS fails Django's CSRF check until it does.
- The backend allows any host name, because load balancer health checks address the task by its IP. Only CloudFront can reach the load balancer.
