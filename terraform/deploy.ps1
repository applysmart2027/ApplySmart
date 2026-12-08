# Builds the backend image and pushes it to ECR.
# Run it from this folder after terraform apply, signed in with: aws login --profile applysmart --region us-east-2
# The ECS service keeps retrying its task until the image exists, so it starts on its own after the push.

$ErrorActionPreference = 'Stop'
$AwsProfile = 'applysmart'
$Region = 'us-east-2'

# Stops the script when a command line tool fails, since PowerShell does not by itself.
function Assert-Success($step) {
    if ($LASTEXITCODE -ne 0) { throw "$step failed with exit code $LASTEXITCODE" }
}

$repository = terraform output -raw ecr_repository_url
Assert-Success 'Reading the ECR repository from Terraform'
$registry = $repository.Split('/')[0]

# Fargate runs x86 tasks, so the image is built for that platform on any machine.
docker build --platform linux/amd64 --tag "${repository}:latest" ../backend
Assert-Success 'Building the backend image'

# The ECR token is too large for the Windows credential store, so this login uses a
# throwaway Docker config folder that keeps it in a file, and deletes it after the push.
$dockerConfig = Join-Path ([System.IO.Path]::GetTempPath()) "applysmart-docker-$([guid]::NewGuid())"
New-Item -ItemType Directory -Path $dockerConfig | Out-Null
# An empty config makes Docker fall back to the Windows store, so it names the registry.
Set-Content -Path (Join-Path $dockerConfig 'config.json') -Value "{`"auths`": {`"$registry`": {}}}" -Encoding ascii
$previousDockerConfig = $env:DOCKER_CONFIG
$env:DOCKER_CONFIG = $dockerConfig
try {
    # The pipe runs in cmd, because Windows PowerShell 5.1 changes the token's bytes when it
    # pipes between programs, and ECR then answers the login with 400 Bad Request.
    cmd /c "aws ecr get-login-password --profile $AwsProfile --region $Region | docker login --username AWS --password-stdin $registry"
    Assert-Success 'Signing Docker in to ECR'

    docker push "${repository}:latest"
    Assert-Success 'Pushing the backend image'
}
finally {
    $env:DOCKER_CONFIG = $previousDockerConfig
    Remove-Item -Recurse -Force $dockerConfig
}

Write-Host "Pushed ${repository}:latest"
