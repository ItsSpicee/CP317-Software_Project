$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')

try {
    if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
        throw 'Node.js is required. Install Node.js LTS, then reopen this launcher.'
    }
    & node --version
    if ($LASTEXITCODE -ne 0) { throw 'Node.js could not run.' }

    $venvPython = Join-Path (Get-Location) '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $venvPython)) {
        $pythonCommand = Get-Command py -ErrorAction SilentlyContinue
        $pythonArguments = @('-3')
        if (-not $pythonCommand) {
            $pythonCommand = Get-Command python -ErrorAction SilentlyContinue
            $pythonArguments = @()
        }
        if (-not $pythonCommand) {
            throw 'Python 3.10 or newer is required. Install Python with the Python launcher or Add to PATH enabled.'
        }
        & $pythonCommand.Source @pythonArguments -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'
        if ($LASTEXITCODE -ne 0) { throw 'Python 3.10 or newer is required.' }
        Write-Host 'Creating the local Python environment...'
        & $pythonCommand.Source @pythonArguments -m venv .venv
        if ($LASTEXITCODE -ne 0) { throw 'Could not create the virtual environment.' }
    }

    Write-Host 'Checking and installing required packages...'
    & $venvPython -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Package installation failed. Check your internet connection and the error above, then retry.' }

    if (-not (Test-Path -LiteralPath '.env\variables.env')) {
        New-Item -ItemType Directory -Path '.env' -Force | Out-Null
        Copy-Item -LiteralPath '.env.example' -Destination '.env\variables.env'
        Write-Host 'Created Application\.env\variables.env from Application\.env.example.'
    }
    if (-not (Select-String -LiteralPath '.env\variables.env' -Pattern '^\s*GEMINI_API_KEY\s*=\s*\S+' -Quiet)) {
        Write-Host 'AI generation needs an API key. Paste it after GEMINI_API_KEY= in Application\.env\variables.env.' -ForegroundColor Yellow
        Write-Host 'You can still open the app without a key.'
    }

    Write-Host 'Starting NutriSpoke. The first frontend build may take several minutes.'
    Write-Host 'Open the localhost URL printed below when startup finishes.'
    Write-Host 'Keep this window open while using the app. Press Ctrl+C to stop.'
    Write-Host 'Startup output is also saved to Application\reflex.log.'
    & $venvPython -m reflex run --env prod --single-port 2>&1 | Tee-Object -FilePath reflex.log
    if ($LASTEXITCODE -ne 0) { throw 'NutriSpoke stopped with an error. See reflex.log for details.' }
}
catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}
