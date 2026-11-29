# Terraform

This folder builds the ApplySmart environment on AWS that ADR-0009 describes. It creates the network, the security groups, the PostgreSQL database, the private resume bucket, the matching queue and two secrets in SSM Parameter Store. It does not yet create the load balancer, ECS, ECR or CloudFront, so nothing here serves the app.

| File | What it creates |
|---|---|
| `main.tf` | The AWS provider, pinned to the project account in us-east-2 |
| `network.tf` | The VPC, two public and two private subnets, and the security groups for the load balancer, the tasks and the database |
| `data.tf` | RDS PostgreSQL 18, the database password and Django secret key in SSM, the resume bucket and the SQS queue |

## Prerequisites

- Terraform 1.10 or later and AWS CLI v2.
- An AWS CLI profile named `applysmart`, signed in to the project account with `aws login --profile applysmart --region us-east-2`. The provider accepts only the project account, so a profile for any other account fails before anything is created.

## Check, create and destroy

Run these from this folder:

```bash
terraform init
terraform plan
terraform apply
terraform destroy
```

`terraform plan` lists what will be created without creating it. Run `terraform destroy` the same day as `terraform apply`, because the database bills by the hour while it exists.

## Known limitations

- The state file, `terraform.tfstate`, stays in this folder and is never committed. It holds the database password. Only the person who holds it can change or destroy the environment, and deleting it while resources exist means removing them by hand in the AWS console.
- The database is created empty and is deleted with everything else, so no data survives a destroy.
