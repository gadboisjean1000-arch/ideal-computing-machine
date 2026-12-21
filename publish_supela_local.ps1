<#
.SYNOPSIS
    Publication locale securisee Supela-K3-Omega (Windows PowerShell).
    Mode -DryRun par defaut : aucune ecriture ni push sans -Apply.
    Mode non-destructif uniquement (non-force) et verifie la cible supela-k3-workspace.git.
#>
[CmdletBinding()]
param(
    [switch]$Apply,
    [string]$ExportTo = "",
    [string]$Branch = "feat/supela-local-omega-unification",
    [string]$CommitMessage = "feat(supela): unify uv, certifiability, 0-cost network stack and supela_omega"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = $PSScriptRoot
Set-Location $RepoRoot

if ($Branch -match '[\s;&|`$<>]' -or [string]::IsNullOrWhiteSpace($Branch)) {
    Write-Error "FAIL_CLOSED: Nom de branche invalide."
    exit 1
}
if ($Branch.ToLowerInvariant() -in @("main", "master")) {
    Write-Error "FAIL_CLOSED: Push direct vers branche protegee main/master interdit ; utilisez une branche de fonctionnalite + Pull Request."
    exit 1
}

$Remotes = (& git remote -v 2>&1) -join "`n"
if ($Remotes -notmatch 'supela-k3-workspace\.git') {
    Write-Error "FAIL_CLOSED: Ce script doit etre lance dans supela-k3-workspace.git (remote detecte: $Remotes)"
    exit 1
}

$AllowlistedPaths = @(
    ".gitattributes",
    ".gitignore",
    ".markdownlint.json",
    ".markdownlintignore",
    ".github/workflows/validation.yml",
    ".serena/project.yml",
    ".serena/memories",
    "BINDER.md",
    "CITATION.cff",
    ".zenodo.json",
    "install_venv.ps1",
    "publish_supela_local.ps1",
    "pyproject.toml",
    "plus_core/INTEGRITY.json",
    "supela_bench",
    "supela_cert",
    "supela_config",
    "supela_omega",
    "tests/test_document_maitre.py",
    "tests/test_supela_bench.py",
    "tests/test_supela_cert.py",
    "tests/test_supela_config.py",
    "tests/test_supela_omega.py",
    "tests/test_supela_premium.py",
    "tests/test_supela_serena.py",
    "tests/test_supela_zenodo.py"
)

Write-Host "Mode: $(if ($Apply) { 'APPLY' } else { 'DRY_RUN' })"
Write-Host "Depot: $RepoRoot"
Write-Host "Branche cible distante (non-force): origin refs/heads/$Branch"

$TargetDir = $RepoRoot
if (-not [string]::IsNullOrWhiteSpace($ExportTo)) {
    $TargetDir = $ExportTo
    if (-not $Apply) {
        Write-Host "[DRY-RUN] Copie propre planifiee hors Documents vers '$TargetDir' (excluant .venv*, __pycache__, CHROMEWEBSTORE.md, archive et fichier parasite)."
        Write-Host "[DRY-RUN] Commandes Git planifiees dans '$TargetDir':"
        Write-Host "  git rm -r --cached .venv_pca"
        Write-Host "  git rm --cached tests/__pycache__/test_document_maitre.cpython-311-pytest-9.1.1.pyc"
        Write-Host "  python -m supela_cert.k3_audit --strict-git-index"
        Write-Host "  git add <18 chemins Supela autorises>"
        Write-Host "  git commit -m `"$CommitMessage`""
        Write-Host "  git push -u origin `"HEAD:refs/heads/$Branch`""
        exit 0
    }
    Write-Host "Copie propre vers '$TargetDir' via robocopy..."
    New-Item -ItemType Directory -Force -Path $TargetDir | Out-Null
    & robocopy $RepoRoot $TargetDir /E /XD .venv .venv_pca .venv_pyEOF __pycache__ (Join-Path $RepoRoot ".serena\cache") (Join-Path $RepoRoot ".serena\logs") /XF CHROMEWEBSTORE.md Document_Maitre_v1.0_archive.md "``)" /NFL /NDL /NJH /NJS | Out-Null
    if ($LASTEXITCODE -ge 8) {
        Write-Error "FAIL_CLOSED: robocopy a echoue avec code $LASTEXITCODE"
        exit 1
    }
    Set-Location $TargetDir
}

if (-not $Apply) {
    Write-Host "[DRY-RUN] Aucune modification Git effectuee."
    Write-Host "[DRY-RUN] Verification rapide de supela_cert.k3_audit (hors --strict-git-index)..."
    & python -m supela_cert.k3_audit | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Write-Error "FAIL_CLOSED: supela_cert.k3_audit a echoue ($LASTEXITCODE)"
        exit $LASTEXITCODE
    }
    Write-Host "[DRY-RUN] k3_audit PASS. Relancez dans votre PowerShell avec -Apply (ou -Apply -ExportTo C:\dev\supela-k3-workspace si Documents est bloque par Defender)."
    exit 0
}

# Verification fail-closed d'ecriture dans .git sous -Apply
$LockProbe = Join-Path $TargetDir ".git\.supela_write_probe.tmp"
try {
    [System.IO.File]::WriteAllText($LockProbe, "probe")
    Remove-Item -LiteralPath $LockProbe -Force
}
catch {
    Write-Error @"
FAIL_CLOSED: Impossible d'ecrire dans '$TargetDir\.git' ($($_.Exception.Message)).
Cause probable: Protection contre les ransomwares (Controlled Folder Access) sur Documents.
Solutions:
  1) Autoriser git.exe dans Securite Windows -> Controlled Folder Access, OU
  2) Relancer: .\publish_supela_local.ps1 -Apply -ExportTo C:\dev\supela-k3-workspace
"@
    exit 1
}

$TrackedVenv = & git ls-files .venv_pca
if ($TrackedVenv) {
    & git rm -r --cached -q .venv_pca
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

$TrackedPyc = & git ls-files "tests/__pycache__/test_document_maitre.cpython-311-pytest-9.1.1.pyc"
if ($TrackedPyc) {
    & git rm --cached -q "tests/__pycache__/test_document_maitre.cpython-311-pytest-9.1.1.pyc"
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

& python -m supela_cert.k3_audit --strict-git-index
if ($LASTEXITCODE -ne 0) {
    Write-Error "FAIL_CLOSED: supela_cert.k3_audit --strict-git-index a echoue ($LASTEXITCODE)"
    exit $LASTEXITCODE
}

& git add -- @AllowlistedPaths
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& git commit -m $CommitMessage
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

& git push -u origin "HEAD:refs/heads/$Branch"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "Publication locale terminee avec succes sur origin/refs/heads/$Branch (sans --force)."
