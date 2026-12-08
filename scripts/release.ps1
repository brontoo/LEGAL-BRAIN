#Requires -Version 5.1
<#
.SYNOPSIS
    LEGAL BRAIN release pipeline: commit -> push main -> Vercel prod -> Fly build/release -> live checks.

.DESCRIPTION
    ASCII-only on purpose: Windows PowerShell 5.1 reads BOM-less scripts as ANSI,
    and non-ASCII comments corrupt the parse. Keep this file plain ASCII.

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File scripts/release.ps1 -Message "fix: ..."
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Message,
    [switch]$SkipVercel,
    [switch]$SkipFly,
    [switch]$AllowEmpty,
    [int]$FlyWaitSeconds = 600
)

$ErrorActionPreference = 'Continue'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$frontend = Join-Path $repo 'frontend'
$scope = 'elavukatoo-7058s-projects'
$domain = 'https://legal-brain-six.vercel.app'
$apiHost = 'https://legal-brain-preview-api.fly.dev'
$flyConfig = 'fly.preview.toml'
$flyApp = 'legal-brain-preview-api'
$env:Path = "$env:USERPROFILE\.fly\bin;$env:Path"
$env:NO_COLOR = '1'

function Step([string]$text) { Write-Host "`n=== $text ===" -ForegroundColor Cyan }
function Ok([string]$text) { Write-Host "  [OK] $text" -ForegroundColor Green }
function Fail([string]$text) { throw $text }

function Wait-Health([string]$url, [int]$attempts = 40) {
    for ($i = 1; $i -le $attempts; $i++) {
        try {
            $r = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 20
            if ($r.StatusCode -eq 200) { return $r }
        } catch { }
        Start-Sleep -Seconds 3
    }
    Fail "Live health check failed: $url"
}

Push-Location $repo
try {
    Step '1/6 Git preflight and commit'
    $branch = (git rev-parse --abbrev-ref HEAD | Out-String).Trim()
    if ($branch -ne 'main') { Fail "Current branch is '$branch', expected main" }

    $dirty = (git status --porcelain | Out-String).Trim()
    if (-not $dirty -and -not $AllowEmpty) { Fail 'No changes to commit (use -AllowEmpty to re-deploy)' }

    $previousSha = (git rev-parse --short HEAD | Out-String).Trim()

    if ($dirty) {
        git add -A 2>&1 | Out-Null
        $commitOut = git commit -m $Message 2>&1 | Out-String
        if ($LASTEXITCODE -ne 0) { Write-Host $commitOut; Fail 'git commit failed' }
        Ok 'Commit created'
    }

    $sha = (git rev-parse --short HEAD | Out-String).Trim()
    Ok "HEAD = $sha (previous $previousSha)"

    Step '2/6 GitHub: push main'
    $pushOut = git push origin main 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0) { Write-Host $pushOut; Fail 'git push failed' }
    Ok "origin/main = $sha"

    $vercelUrl = $null
    $vercelId = $null
    if (-not $SkipVercel) {
        Step '3/6 Vercel: production deploy'
        # Link at the repo root: the project Root Directory is already "frontend",
        # so deploying from inside frontend would resolve to frontend/frontend.
        Push-Location $repo
        try {
            $out = vercel deploy --prod --yes --scope $scope 2>&1 | Out-String
            if ($LASTEXITCODE -ne 0) { Write-Host $out; Fail 'Vercel deploy failed' }
            $matches = [regex]::Matches($out, 'https://[A-Za-z0-9._-]+\.vercel\.app')
            if ($matches.Count -eq 0) { Write-Host $out; Fail 'Could not read deployment URL from Vercel output' }
            $vercelUrl = $matches[$matches.Count - 1].Value
            Ok "Deployed: $vercelUrl"

            # Production domain auto-assignment is disabled on this project, so a
            # production-target deployment is not aliased until it is promoted.
            $promoteOut = vercel promote $vercelUrl --yes --scope $scope 2>&1 | Out-String
            if ($LASTEXITCODE -ne 0) { Write-Host $promoteOut; Fail 'Vercel promote failed' }
            Ok 'Promoted to production'

            $inspect = vercel inspect $vercelUrl --scope $scope 2>&1 | Out-String
            $vercelId = ([regex]::Match($inspect, 'dpl_[A-Za-z0-9]+')).Value
            $alias = vercel inspect legal-brain-six.vercel.app --scope $scope 2>&1 | Out-String
            $aliasId = ([regex]::Match($alias, 'dpl_[A-Za-z0-9]+')).Value
            if (-not $vercelId -or $vercelId -ne $aliasId) {
                Fail "Primary domain still points elsewhere (alias=$aliasId, new=$vercelId)"
            }
            Ok "Primary domain now serves $vercelId"
        } finally { Pop-Location }
    }

    $flyImage = $null
    $previousFlyImage = $null
    if (-not $SkipFly) {
        $statusBefore = flyctl status -a $flyApp 2>&1 | Out-String
        $imageMatch = [regex]::Match($statusBefore, 'Image\s*[\u2502|]\s*(\S+)')
        if ($imageMatch.Success) {
            $previousFlyImage = $imageMatch.Groups[1].Value
            if ($previousFlyImage -notmatch '^registry\.fly\.io/') {
                $previousFlyImage = "registry.fly.io/$previousFlyImage"
            }
        }

        Step '4/6 Fly: build image only (production untouched)'
        $label = "release-$sha"
        $buildOut = flyctl deploy -c $flyConfig --remote-only --build-only --push --image-label $label --yes 2>&1 | Out-String
        if ($LASTEXITCODE -ne 0) { Write-Host $buildOut; Fail 'Fly image build failed' }
        $flyImage = "registry.fly.io/${flyApp}:$label"
        Ok "Image: $flyImage"

        Step '5/6 Fly: release image to the machine'
        $deployOut = flyctl deploy -c $flyConfig --image $flyImage --wait-timeout "${FlyWaitSeconds}s" --yes 2>&1 | Out-String
        if ($LASTEXITCODE -ne 0) { Write-Host $deployOut; Fail 'Fly release failed' }
        $status = flyctl status -a $flyApp 2>&1 | Out-String
        if ($status -notmatch [regex]::Escape($label)) { Write-Host $status; Fail "Machine is not running $label" }
        Ok "Machine runs $label"
    }

    Step '6/6 Live verification'
    $health = Wait-Health "$apiHost/health"
    Ok "API: $($health.Content.Trim())"
    $proxy = Wait-Health "$domain/api/health"
    Ok "Gateway: $($proxy.Content.Trim())"
    $landing = Invoke-WebRequest -Uri $domain -UseBasicParsing -TimeoutSec 30
    if ($landing.StatusCode -ne 200) { Fail 'Homepage did not return 200' }
    Ok 'Homepage 200'

    Write-Host "`n================ RELEASE REPORT ================" -ForegroundColor Yellow
    "commit           : $sha"
    "previous commit  : $previousSha"
    "vercel url       : $vercelUrl"
    "vercel id        : $vercelId"
    "fly image        : $flyImage"
    "previous fly img : $previousFlyImage"
    "api /health      : $($health.StatusCode)"
    "gateway /api/health : $($proxy.StatusCode)"
    "rollback backend : flyctl deploy -c $flyConfig --image $previousFlyImage"
    Write-Host "===============================================" -ForegroundColor Yellow
    exit 0
}
finally {
    Pop-Location
}
