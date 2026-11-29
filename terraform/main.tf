terraform {
  required_version = ">= 1.10"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}

provider "aws" {
  region  = "us-east-2"
  profile = "applysmart"
  # Refuses to run if the profile ever points at another account.
  allowed_account_ids = ["347076821410"]

  default_tags {
    tags = { Project = "applysmart" }
  }
}

data "aws_availability_zones" "available" {
  state = "available"
}

data "aws_region" "current" {}
