<#
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      start.ps1
Purpose:     Prepare the local environment and launch NutriSpoke.

Description:
    Checks Python, downloads portable Node.js when needed, installs dependencies,
    prepares local environment configuration, and starts the production Reflex
    server with logging.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
#>

$ErrorActionPreference = 'Stop'
Set-Location (Join-Path $PSScriptRoot '..')

function Save-NodeDownload {
    <#
    .SYNOPSIS
        Download a Node.js release file with a bounded timeout.
    .PARAMETER Uri
        Official HTTPS release-file URL.
    .PARAMETER Destination
        Local file that receives the downloaded content.
    #>
    param([string]$Uri, [string]$Destination)

    if (Get-Command curl.exe -CommandType Application -ErrorAction SilentlyContinue) {
        & curl.exe --fail --location --silent --show-error --connect-timeout 20 --max-time 300 $Uri --output $Destination
        if ($LASTEXITCODE -ne 0) { throw "Download failed: $Uri" }
    }
    else {
        $ProgressPreference = 'SilentlyContinue'
        Invoke-WebRequest -Uri $Uri -OutFile $Destination -UseBasicParsing -TimeoutSec 300
    }
}

function Initialize-Node {
    <#
    .SYNOPSIS
        Use installed Node.js or prepare a reusable portable LTS copy.
    .DESCRIPTION
        Downloads an official Windows ZIP and verifies its SHA-256 checksum.
        Stores Node.js and npm under Application/.tools and updates PATH only
        for this launcher process and its children. No administrator is needed.
    #>
    $installedNode = Get-Command node -CommandType Application -ErrorAction SilentlyContinue
    if ($installedNode) {
        return
    }

    $machineArchitecture = $env:PROCESSOR_ARCHITEW6432
    if (-not $machineArchitecture) { $machineArchitecture = $env:PROCESSOR_ARCHITECTURE }
    $nodeArchitecture = switch ($machineArchitecture) {
        'AMD64' { 'x64' }
        'ARM64' { 'arm64' }
        default { throw "Portable Node.js requires 64-bit Windows (detected: $machineArchitecture)." }
    }

    # Pin the portable fallback to a published LTS release for repeatable startup.
    $nodeVersion = 'v26.13.1'
    $nodePackage = "node-$nodeVersion-win-$nodeArchitecture"
    $toolsDirectory = Join-Path (Get-Location) '.tools'
    $nodeDirectory = Join-Path $toolsDirectory $nodePackage
    $portableNode = Join-Path $nodeDirectory 'node.exe'
    $portableNpm = Join-Path $nodeDirectory 'npm.cmd'
    $completeMarker = Join-Path $nodeDirectory '.install-complete'

    if (-not ((Test-Path -LiteralPath $portableNode) -and
              (Test-Path -LiteralPath $portableNpm) -and
              (Test-Path -LiteralPath $completeMarker))) {
        New-Item -ItemType Directory -Path $toolsDirectory -Force | Out-Null
        $archiveName = "$nodePackage.zip"
        $archivePath = Join-Path $toolsDirectory ("node-download-" + [guid]::NewGuid().ToString('N') + '.zip')
        $checksumPath = "$archivePath.sha256"
        $downloadRoot = "https://nodejs.org/dist/$nodeVersion"
        Write-Host "Downloading portable Node.js $nodeVersion ($nodeArchitecture)..."
        try {
            [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
            Save-NodeDownload -Uri "$downloadRoot/SHASUMS256.txt" -Destination $checksumPath
            $checksumLine = @(Get-Content -LiteralPath $checksumPath | Where-Object {
                $_ -match ('^[0-9a-fA-F]{64}\s+\*?' + [regex]::Escape($archiveName) + '$')
            })
            if ($checksumLine.Count -ne 1) { throw 'The official Node.js checksum could not be found.' }
            $expectedHash = ($checksumLine[0] -split '\s+')[0]
            Save-NodeDownload -Uri "$downloadRoot/$archiveName" -Destination $archivePath
            if ((Get-FileHash -LiteralPath $archivePath -Algorithm SHA256).Hash -ne $expectedHash) {
                throw 'The Node.js download failed its SHA-256 checksum verification.'
            }
            Expand-Archive -LiteralPath $archivePath -DestinationPath $toolsDirectory -Force
            if (-not ((Test-Path -LiteralPath $portableNode) -and (Test-Path -LiteralPath $portableNpm))) {
                throw 'The Node.js archive did not contain the expected node.exe and npm.cmd files.'
            }
            New-Item -ItemType File -Path $completeMarker -Force | Out-Null
        }
        catch {
            throw "Could not prepare portable Node.js. Check your internet connection and retry. $($_.Exception.Message)"
        }
        finally {
            if (Test-Path -LiteralPath $archivePath) { Remove-Item -LiteralPath $archivePath -Force }
            if (Test-Path -LiteralPath $checksumPath) { Remove-Item -LiteralPath $checksumPath -Force }
        }
    }

    $env:Path = "$nodeDirectory;$env:Path"
    Write-Host "Using portable Node.js from $nodeDirectory"
}

try {
    Initialize-Node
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
