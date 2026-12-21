#Requires -Version 5.1
<#
.SYNOPSIS
    Portique pre-commit souverain Supela (0$ PMU) : S1-S6 + A12 + RC5.
#>
param([string]$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')))

$ErrorActionPreference = 'Stop'
Set-Location $RepoRoot

Write-Host "[PRE-COMMIT] 1/3 Audit secrets & taille (S1-S6)..." -ForegroundColor Cyan
python (Join-Path $RepoRoot 'tools\audit_secrets_pre_commit.py')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[PRE-COMMIT] 2/3 Verification A12..." -ForegroundColor Cyan
& (Join-Path $RepoRoot 'tools\verify-a12.ps1') -RepoRoot $RepoRoot
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[PRE-COMMIT] 3/3 Integrite SHA-256 RC5..." -ForegroundColor Cyan
python (Join-Path $RepoRoot 'freeze_manifest_rc5.py') --verify
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[PRE-COMMIT] CONFORME (S1-S6 + A12 + RC5)" -ForegroundColor Green
exit 0
