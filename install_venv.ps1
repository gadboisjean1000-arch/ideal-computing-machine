<#
.SYNOPSIS
    Installation fail-closed de l'environnement Python Supela-K3-Omega (.venv_pca) avec uv-first.
.DESCRIPTION
    Adapte pour Python 3.11 / 3.13 / 3.15 sous Windows :
    - Utilise `uv` par defaut (ou repli `pip` via -UsePip) sur l'ensemble de Supela (pyproject.toml).
    - Pointage canonique vers GitHub `main` via -FromGitHubMain (sans identifiant en clair).
    - Separe le socle scientifique avec wheels cp315 (sans h5py par defaut).
    - Isole h5py derriere -IncludeH5py / -UseNightlyH5py (--only-binary=:all:) pour eviter l'echec hdf5.dll.
    - Isole mistralai derriere -IncludeMistral et pyEOF (rpy2) derriere -IncludePyEOF.
    - Propage SSL_CERT_FILE vers PIP_CERT et active UV_NATIVE_TLS=true.
#>
[CmdletBinding()]
param(
    [string]$PythonExe = "python",
    [string]$VenvPath = ".venv_pca",
    [switch]$IncludeH5py,
    [switch]$UseNightlyH5py,
    [switch]$IncludePyEOF,
    [switch]$IncludeMistral,
    [switch]$SkipPipUpgrade,
    [switch]$UsePip,
    [switch]$RequireUv,
    [switch]$FromGitHubMain,
    [string]$GitHubMainSpec = "git+https://github.com/gadboisjean1000-arch/supela-k3-workspace.git@main"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Assert-LastExitCode {
    param([string]$StepName)
    if ($LASTEXITCODE -ne 0) {
        Write-Error ("FAIL_CLOSED: echec a l'etape '{0}' (code={1})." -f $StepName, $LASTEXITCODE)
        exit 1
    }
}

function Test-UrlHasPlaintextCredentials {
    param([string]$Url)
    if ([string]::IsNullOrWhiteSpace($Url)) {
        return $false
    }
    $trimmed = $Url.Trim()
    $withoutGitPrefix = $trimmed -replace '^git\+', ''
    $parsed = $null
    if ([System.Uri]::TryCreate($withoutGitPrefix, [System.UriKind]::Absolute, [ref]$parsed)) {
        if (-not [string]::IsNullOrEmpty($parsed.UserInfo)) {
            return $true
        }
    }
    if ($withoutGitPrefix -match '^[a-zA-Z][a-zA-Z0-9+.-]*://[^/@]+@') {
        return $true
    }
    return $false
}

# Garde-fou fail-closed sur GitHubMainSpec (zero identifiant en clair)
if (-not [string]::IsNullOrWhiteSpace($GitHubMainSpec)) {
    if (Test-UrlHasPlaintextCredentials -Url $GitHubMainSpec) {
        Write-Error "FAIL_CLOSED: identifiants en clair interdits dans -GitHubMainSpec."
        exit 1
    }
    $cleanSpec = $GitHubMainSpec.Trim()
    if ($FromGitHubMain -and ($cleanSpec -notmatch '^(git\+)?https://')) {
        Write-Error "FAIL_CLOSED: -GitHubMainSpec doit utiliser HTTPS (git+https://... ou https://...)."
        exit 1
    }
}
elseif ($FromGitHubMain) {
    Write-Error "FAIL_CLOSED: -GitHubMainSpec ne peut pas etre vide avec -FromGitHubMain."
    exit 1
}

# Propager le certificat proxy d'entreprise vers pip/uv si defini
if (-not [string]::IsNullOrWhiteSpace($env:SSL_CERT_FILE)) {
    if (Test-Path -LiteralPath $env:SSL_CERT_FILE) {
        $env:PIP_CERT = $env:SSL_CERT_FILE
        Write-Host ("PIP_CERT / SSL_CERT_FILE configure : {0}" -f $env:SSL_CERT_FILE)
    }
    else {
        Write-Error ("FAIL_CLOSED: SSL_CERT_FILE pointe vers un fichier introuvable : {0}" -f $env:SSL_CERT_FILE)
        exit 1
    }
}

$uvCmd = Get-Command uv -ErrorAction SilentlyContinue
if ($RequireUv -and ($null -eq $uvCmd)) {
    Write-Error "FAIL_CLOSED: uv introuvable dans le PATH alors que -RequireUv est actif."
    exit 1
}

$usingUv = (-not $UsePip) -and ($null -ne $uvCmd)
$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$pyprojectPath = Join-Path $repoRoot "pyproject.toml"
$hasPyproject = Test-Path -LiteralPath $pyprojectPath

$corePackages = @(
    "numpy",
    "pandas",
    "scipy",
    "scikit-learn",
    "matplotlib",
    "xarray",
    "pytest"
)

if ($usingUv) {
    $env:UV_NATIVE_TLS = "true"
    Write-Host ("1. Creation de l'environnement virtuel {0} via uv (--python {1}) ..." -f $VenvPath, $PythonExe)
    & $uvCmd.Source venv $VenvPath --python $PythonExe
    Assert-LastExitCode -StepName "creation venv via uv"
}
else {
    Write-Host ("1. Creation de l'environnement virtuel {0} avec {1} (mode pip) ..." -f $VenvPath, $PythonExe)
    & $PythonExe -m venv $VenvPath
    Assert-LastExitCode -StepName "creation venv"
}

$venvPython = Join-Path (Join-Path $VenvPath "Scripts") "python.exe"
if (-not (Test-Path -LiteralPath $venvPython)) {
    Write-Error ("FAIL_CLOSED: interpreteur introuvable dans {0}" -f $venvPython)
    exit 1
}

if (-not $usingUv -and (-not $SkipPipUpgrade)) {
    Write-Host "2. Mise a niveau de pip ..."
    & $venvPython -m pip install --upgrade pip
    Assert-LastExitCode -StepName "upgrade pip"
}
else {
    Write-Host "2. Mise a niveau de pip ignoree (mode uv ou -SkipPipUpgrade)."
}

Write-Host "3. Installation du socle Supela-K3-Omega (sans h5py par defaut) ..."
if ($usingUv) {
    if ($FromGitHubMain) {
        & $uvCmd.Source pip install --python $venvPython $GitHubMainSpec pytest
    }
    elseif ($hasPyproject) {
        & $uvCmd.Source pip install --python $venvPython -e "$repoRoot[dev]"
    }
    else {
        & $uvCmd.Source pip install --python $venvPython @corePackages
    }
    Assert-LastExitCode -StepName "installation socle Supela via uv"
}
else {
    if ($FromGitHubMain) {
        & $venvPython -m pip install $GitHubMainSpec pytest
    }
    elseif ($hasPyproject) {
        & $venvPython -m pip install -e "$repoRoot[dev]"
    }
    else {
        & $venvPython -m pip install @corePackages
    }
    Assert-LastExitCode -StepName "installation socle scientifique"
}

if ($IncludeH5py -or $UseNightlyH5py) {
    Write-Host "4. Installation optionnelle de h5py (mode binaire strict --only-binary=:all:) ..."
    if ($usingUv) {
        if ($UseNightlyH5py) {
            & $uvCmd.Source pip install --python $venvPython --only-binary=:all: --index-url https://pypi.anaconda.org/scientific-python-nightly-wheels/simple/ h5py
        }
        else {
            & $uvCmd.Source pip install --python $venvPython --only-binary=:all: h5py
        }
    }
    else {
        if ($UseNightlyH5py) {
            & $venvPython -m pip install --only-binary=:all: --index-url https://pypi.anaconda.org/scientific-python-nightly-wheels/simple/ h5py
        }
        else {
            & $venvPython -m pip install --only-binary=:all: h5py
        }
    }
    if ($LASTEXITCODE -ne 0) {
        Write-Error "FAIL_CLOSED: aucun wheel binaire h5py disponible pour cet interpreteur. Utilisez Python 3.13, conda-forge (xarray h5py netcdf4), ou -UseNightlyH5py."
        exit 1
    }
}
else {
    Write-Host "4. Note : h5py ignore par defaut (data/temperature.nc est en NetCDF-3 CDF-2, lisible via xarray + scipy)."
    Write-Host "   Pour HDF5/NetCDF-4, relancez avec -IncludeH5py (Python <=3.13) ou -UseNightlyH5py (cp315)."
}

if ($IncludeMistral) {
    Write-Host "5a. Installation optionnelle du SDK Mistral (mistralai) ..."
    if ($usingUv) {
        & $uvCmd.Source pip install --python $venvPython mistralai
    }
    else {
        & $venvPython -m pip install mistralai
    }
    Assert-LastExitCode -StepName "installation mistralai"
}

if ($IncludePyEOF) {
    Write-Host "5b. Installation optionnelle de pyEOF (mode ABI pour rpy2) ..."
    $env:RPY2_CFFI_MODE = "ABI"
    if ($usingUv) {
        & $uvCmd.Source pip install --python $venvPython pyEOF
    }
    else {
        & $venvPython -m pip install pyEOF
    }
    Assert-LastExitCode -StepName "installation pyEOF"
}

Write-Host "6. Verification post-installation Supela ..."
$verifyCode = @'
import importlib
import pathlib
import numpy
import pandas
import scipy
import sklearn
import matplotlib
import xarray as xr

print("Imports OK:", numpy.__name__, pandas.__name__, scipy.__name__, sklearn.__name__, matplotlib.__name__, xr.__name__)
for mod_name in ("core", "plus_core", "supela_config", "supela_bench", "supela_cert", "supela_omega"):
    if pathlib.Path(mod_name).is_dir():
        importlib.import_module(mod_name)
        print("Supela module OK:", mod_name)
nc = pathlib.Path("data/temperature.nc")
if nc.is_file():
    ds = xr.open_dataset(nc, engine="scipy")
    print("NetCDF-3 scipy OK:", list(ds.data_vars))
    ds.close()
'@
& $venvPython -c $verifyCode
Assert-LastExitCode -StepName "verification imports Supela et NetCDF-3"

Write-Host "Environnement pret."
Write-Host ("Activation : .\\{0}\\Scripts\\Activate.ps1" -f $VenvPath)
Write-Host "Commande EOF/PCA :"
Write-Host "    python run_eof_pca_netcdf.py --file data/temperature.nc --variable temperature --n_modes 5 --apply_varimax true"
exit 0
