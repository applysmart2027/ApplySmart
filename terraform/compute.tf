resource "aws_ecr_repository" "backend" {
  name         = "applysmart-backend"
  force_delete = true
}

resource "aws_cloudwatch_log_group" "backend" {
  name              = "/applysmart/backend"
  retention_in_days = 3
}

resource "aws_ecs_cluster" "main" {
  name = "applysmart"
}

data "aws_iam_policy_document" "ecs_tasks_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
  }
}

# Lets ECS pull the image, write logs and read the two secrets at task start.
resource "aws_iam_role" "execution" {
  name               = "applysmart-execution"
  assume_role_policy = data.aws_iam_policy_document.ecs_tasks_assume.json
}

resource "aws_iam_role_policy_attachment" "execution" {
  role       = aws_iam_role.execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

resource "aws_iam_role_policy" "execution_secrets" {
  role = aws_iam_role.execution.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "ssm:GetParameters"
      Resource = [aws_ssm_parameter.db_password.arn, aws_ssm_parameter.django_secret_key.arn]
    }]
  })
}

resource "aws_ecs_task_definition" "backend" {
  family                   = "applysmart-backend"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 256
  memory                   = 512
  execution_role_arn       = aws_iam_role.execution.arn

  container_definitions = jsonencode([{
    name      = "backend"
    image     = "${aws_ecr_repository.backend.repository_url}:latest"
    essential = true
    # Migrates and seeds like compose.yaml (both are safe to rerun), then runs gunicorn.
    # The matching worker is a thread inside each gunicorn process, so it needs no service of its own.
    command      = ["sh", "-c", "python manage.py migrate && python manage.py seed_students && exec gunicorn applysmart.wsgi --bind 0.0.0.0:8000 --workers 2 --access-logfile -"]
    portMappings = [{ containerPort = 8000 }]
    environment = [
      { name = "POSTGRES_HOST", value = aws_db_instance.main.address },
      { name = "POSTGRES_DB", value = aws_db_instance.main.db_name },
      { name = "POSTGRES_USER", value = aws_db_instance.main.username },
      # Health checks reach the task by its IP, so no fixed host name fits.
      # Only CloudFront can reach the load balancer, which limits what this allows.
      { name = "DJANGO_ALLOWED_HOSTS", value = "*" },
      { name = "DJANGO_CSRF_TRUSTED_ORIGINS", value = "https://${aws_cloudfront_distribution.main.domain_name}" },
      { name = "DJANGO_SECURE_COOKIES", value = "1" },
    ]
    secrets = [
      { name = "POSTGRES_PASSWORD", valueFrom = aws_ssm_parameter.db_password.arn },
      { name = "DJANGO_SECRET_KEY", valueFrom = aws_ssm_parameter.django_secret_key.arn },
    ]
    logConfiguration = {
      logDriver = "awslogs"
      options = {
        awslogs-group         = aws_cloudwatch_log_group.backend.name
        awslogs-region        = data.aws_region.current.region
        awslogs-stream-prefix = "backend"
      }
    }
  }])
}

resource "aws_lb" "main" {
  name               = "applysmart"
  load_balancer_type = "application"
  security_groups    = [aws_security_group.alb.id]
  subnets            = aws_subnet.public[*].id
}

resource "aws_lb_target_group" "backend" {
  name                 = "applysmart-backend"
  port                 = 8000
  protocol             = "HTTP"
  target_type          = "ip"
  vpc_id               = aws_vpc.main.id
  deregistration_delay = 10

  health_check {
    path    = "/api/health/"
    matcher = "200"
  }
}

resource "aws_lb_listener" "http" {
  load_balancer_arn = aws_lb.main.arn
  port              = 80
  protocol          = "HTTP"

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.backend.arn
  }
}

resource "aws_ecs_service" "backend" {
  name            = "applysmart-backend"
  cluster         = aws_ecs_cluster.main.id
  task_definition = aws_ecs_task_definition.backend.arn
  desired_count   = 1
  launch_type     = "FARGATE"

  network_configuration {
    subnets          = aws_subnet.public[*].id
    security_groups  = [aws_security_group.tasks.id]
    assign_public_ip = true
  }

  load_balancer {
    target_group_arn = aws_lb_target_group.backend.arn
    container_name   = "backend"
    container_port   = 8000
  }

  depends_on = [aws_lb_listener.http]
}
