resource "random_password" "db" {
  length  = 32
  special = false
}

resource "random_password" "django_secret_key" {
  length  = 50
  special = false
}

resource "aws_ssm_parameter" "db_password" {
  name  = "/applysmart/postgres-password"
  type  = "SecureString"
  value = random_password.db.result
}

resource "aws_ssm_parameter" "django_secret_key" {
  name  = "/applysmart/django-secret-key"
  type  = "SecureString"
  value = random_password.django_secret_key.result
}

resource "aws_db_subnet_group" "main" {
  name       = "applysmart"
  subnet_ids = aws_subnet.private[*].id
}

resource "aws_db_instance" "main" {
  identifier             = "applysmart"
  engine                 = "postgres"
  engine_version         = "18"
  instance_class         = "db.t4g.micro"
  allocated_storage      = 20
  storage_encrypted      = true
  db_name                = "applysmart"
  username               = "applysmart"
  password               = random_password.db.result
  db_subnet_group_name   = aws_db_subnet_group.main.name
  vpc_security_group_ids = [aws_security_group.db.id]
  publicly_accessible    = false
  # The stack is destroyed after every deploy, so there is nothing to back up.
  backup_retention_period = 0
  skip_final_snapshot     = true
}

resource "aws_s3_bucket" "resumes" {
  bucket_prefix = "applysmart-resumes-"
  force_destroy = true
}

resource "aws_s3_bucket_public_access_block" "resumes" {
  bucket                  = aws_s3_bucket.resumes.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_sqs_queue" "matching" {
  name = "applysmart-matching"
}
