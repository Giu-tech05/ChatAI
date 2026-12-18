$ErrorActionPreference = 'Stop'

$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$python = Join-Path $projectRoot 'backend\app\.venv\Scripts\python.exe'
$frontendDirectory = Join-Path $projectRoot 'frontend'

if (-not (Test-Path $python)) {
  throw 'Backend virtualenv not found. Create it with: python -m venv backend\app\.venv'
}

if (-not (Test-Path (Join-Path $frontendDirectory 'node_modules'))) {
  throw 'Frontend dependencies not found. Run npm ci from the frontend directory first.'
}

Push-Location $projectRoot
try {
  & $python 'scripts\check_git_safety.py'
  if ($LASTEXITCODE -ne 0) {
    throw 'Repository safety check failed.'
  }

  $previousPythonPath = $env:PYTHONPATH
  $env:PYTHONPATH = Join-Path $projectRoot 'backend\app\services'
  & $python -m pytest 'backend\tests' -q
  $testExitCode = $LASTEXITCODE
  $env:PYTHONPATH = $previousPythonPath
  if ($testExitCode -ne 0) {
    throw "Backend tests failed with exit code $testExitCode."
  }

  Push-Location $frontendDirectory
  try {
    npm run lint
    if ($LASTEXITCODE -ne 0) {
      throw 'Frontend lint failed.'
    }
    npm run build
    if ($LASTEXITCODE -ne 0) {
      throw 'Frontend build failed.'
    }
  }
  finally {
    Pop-Location
  }

  $previousPostgresPassword = $env:CHATIA_POSTGRES_PASSWORD
  $previousJwtSecret = $env:CHATIA_JWT_SECRET
  try {
    $env:CHATIA_POSTGRES_PASSWORD = 'ci-config-validation-only'
    $env:CHATIA_JWT_SECRET = 'ci-config-validation-only'
    docker compose config --quiet
    if ($LASTEXITCODE -ne 0) {
      throw 'Docker Compose validation failed.'
    }
  }
  finally {
    $env:CHATIA_POSTGRES_PASSWORD = $previousPostgresPassword
    $env:CHATIA_JWT_SECRET = $previousJwtSecret
  }
}
finally {
  Pop-Location
}

Write-Output 'All local CI checks passed.'
