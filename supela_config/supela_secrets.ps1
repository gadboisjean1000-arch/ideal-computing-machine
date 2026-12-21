<#
.SYNOPSIS
    Gestion et rotation Zero-Trust de la cle API Mistral sous Supela-K3-Omega.
.DESCRIPTION
    - Aucun parametre en clair pour la cle API (saisie masquee via Read-Host -AsSecureString).
    - Coffre chiffre Windows DPAPI (Export-Clixml / Import-Clixml) stocke strictement hors depot Git.
    - Detection de variables persistantes en clair (User / Machine), purge locale et purge d'historique PSReadLine.
    - Respecte VALIDATEURS.md (observed / inferred / not_demonstrated) et la cloture k3_sha256.
#>
[CmdletBinding()]
param(
    [ValidateSet("Status", "Set", "Load", "Rotate", "RevokeLocal")]
    [string]$Action = "Status",
    [string]$VaultPath = "",
    [switch]$PurgeHistory,
    [switch]$OpenConsole,
    [switch]$Apply
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Continue"

function Test-PathSafe {
    param([string]$LiteralPath)
    if ([string]::IsNullOrWhiteSpace($LiteralPath)) {
        return $false
    }
    try {
        return (Test-Path -LiteralPath $LiteralPath -ErrorAction Stop)
    }
    catch {
        return $false
    }
}

function Get-Sha256HexFromString {
    param([string]$Text)
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($Text)
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try {
        $hashBytes = $sha.ComputeHash($bytes)
        return ([System.BitConverter]::ToString($hashBytes) -replace '-', '').ToLowerInvariant()
    }
    finally {
        $sha.Dispose()
    }
}

function Get-PlaintextFromSecureString {
    param([System.Security.SecureString]$SecureValue)
    $cred = New-Object System.Net.NetworkCredential("", $SecureValue)
    return $cred.Password
}

function Invoke-LocalRevokeAndPurge {
    param(
        [string]$TargetVaultPath,
        [switch]$DoPurgeHistory,
        [switch]$Execute
    )
    $planned = New-Object System.Collections.Generic.List[string]
    $done = New-Object System.Collections.Generic.List[string]

    $hasProcess = -not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable("MISTRAL_API_KEY", "Process"))
    $hasUser = -not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable("MISTRAL_API_KEY", "User"))
    $vaultExists = Test-PathSafe -LiteralPath $TargetVaultPath

    if ($hasProcess) { $planned.Add("Effacer MISTRAL_API_KEY de la session courante (Process)") }
    if ($hasUser) { $planned.Add("Supprimer MISTRAL_API_KEY persistante (User)") }
    if ($vaultExists) { $planned.Add("Supprimer le coffre DPAPI : $TargetVaultPath") }
    if ($DoPurgeHistory) { $planned.Add("Filtrer l'historique PSReadLine (lignes MISTRAL_API_KEY / jetons)") }

    if ($Execute) {
        if ($hasProcess) {
            Remove-Item Env:\MISTRAL_API_KEY -ErrorAction SilentlyContinue
            $done.Add("MISTRAL_API_KEY effacee de la session courante")
        }
        if ($hasUser) {
            [Environment]::SetEnvironmentVariable("MISTRAL_API_KEY", $null, "User")
            $done.Add("MISTRAL_API_KEY supprimee des variables User")
        }
        if ($vaultExists) {
            Remove-Item -LiteralPath $TargetVaultPath -Force -ErrorAction SilentlyContinue
            $done.Add("Coffre DPAPI supprime")
        }
        if ($DoPurgeHistory) {
            $histCmd = Get-Command Get-PSReadLineOption -ErrorAction SilentlyContinue
            if ($null -ne $histCmd) {
                $histPath = (Get-PSReadLineOption).HistorySavePath
                if (Test-PathSafe -LiteralPath $histPath) {
                    $lines = @(Get-Content -LiteralPath $histPath -ErrorAction SilentlyContinue)
                    $kept = New-Object System.Collections.Generic.List[string]
                    $removedCount = 0
                    foreach ($line in $lines) {
                        if ($line -match 'MISTRAL_API_KEY' -or ($line -match 'MISTRAL' -and $line -match '[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}|[A-Za-z0-9_-]{28,}')) {
                            $removedCount++
                        }
                        else {
                            $kept.Add($line)
                        }
                    }
                    if ($removedCount -gt 0) {
                        $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
                        [System.IO.File]::WriteAllLines($histPath, $kept.ToArray(), $utf8NoBom)
                    }
                    $done.Add(("Historique PSReadLine filtre ({0} ligne(s) retiree(s))" -f $removedCount))
                }
            }
        }
    }

    return [ordered]@{
        planned = @($planned)
        done = @($done)
    }
}

function Save-MaskedMistralApiKey {
    param([string]$TargetVaultPath)
    $sec = Read-Host "Nouvelle cle API Mistral (saisie masquee)" -AsSecureString
    $plain = Get-PlaintextFromSecureString -SecureValue $sec
    if ([string]::IsNullOrWhiteSpace($plain)) {
        Write-Error "FAIL_CLOSED: cle API vide refusee."
        exit 1
    }
    if ($plain.Trim().ToUpperInvariant() -in @("YOUR_API_KEY", "REPLACE_ME", "CHANGEME")) {
        Write-Error "FAIL_CLOSED: valeur placeholder refusee."
        exit 1
    }
    $vaultDir = Split-Path -Parent $TargetVaultPath
    if (-not (Test-PathSafe -LiteralPath $vaultDir)) {
        New-Item -ItemType Directory -Path $vaultDir -Force | Out-Null
    }
    $sec | Export-Clixml -Path $TargetVaultPath -Force
    $env:MISTRAL_API_KEY = $plain.Trim()
}

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$repoRoot = Split-Path -Parent $scriptDir

if ([string]::IsNullOrWhiteSpace($VaultPath)) {
    if (-not [string]::IsNullOrWhiteSpace($env:LOCALAPPDATA)) {
        $VaultPath = Join-Path (Join-Path $env:LOCALAPPDATA "Supela") "mistral_api_key.dpapi.xml"
    }
    else {
        $VaultPath = Join-Path (Join-Path $HOME ".vibe") "mistral_api_key.dpapi.xml"
    }
}

# Garde-fou fail-closed : le coffre DPAPI ne doit jamais resider dans le depot Git
$fullRepoNorm = [System.IO.Path]::GetFullPath($repoRoot).TrimEnd('\', '/')
$fullVaultNorm = [System.IO.Path]::GetFullPath($VaultPath).TrimEnd('\', '/')
$sep = [System.IO.Path]::DirectorySeparatorChar
if ($fullVaultNorm.Equals($fullRepoNorm, [System.StringComparison]::OrdinalIgnoreCase) -or
    $fullVaultNorm.StartsWith(($fullRepoNorm + $sep), [System.StringComparison]::OrdinalIgnoreCase)) {
    Write-Error "FAIL_CLOSED: le coffre DPAPI ne doit jamais etre stocke dans le depot Git ($fullVaultNorm)."
    exit 1
}

$inProcess = -not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable("MISTRAL_API_KEY", "Process"))
$inUser = -not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable("MISTRAL_API_KEY", "User"))
$inMachine = -not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable("MISTRAL_API_KEY", "Machine"))
$vaultExists = Test-PathSafe -LiteralPath $VaultPath

$actionsPlanned = New-Object System.Collections.Generic.List[string]
$actionsApplied = New-Object System.Collections.Generic.List[string]
$inferred = New-Object System.Collections.Generic.List[string]
$notDemonstrated = New-Object System.Collections.Generic.List[string]
$notDemonstrated.Add("La revocation cote serveur sur https://console.mistral.ai/api-keys/ doit etre executee manuellement par l'utilisateur authentifie.")

Write-Host ("=== [Supela Secrets] Action={0} ===" -f $Action)
Write-Host ("  Session (Process) MISTRAL_API_KEY present : {0}" -f $inProcess)
Write-Host ("  Persistant (User / Machine) en clair      : User={0} / Machine={1}" -f $inUser, $inMachine)
Write-Host ("  Coffre DPAPI hors depot present           : {0}" -f $vaultExists)

if ($inUser -or $inMachine) {
    Write-Warning "  ALERTE Zero-Trust : MISTRAL_API_KEY est definie en variable persistante en clair. Utilisez -Action RevokeLocal -Apply."
}

switch ($Action) {
    "Status" {
        $inferred.Add("Inspection Zero-Trust executee sans exposer ni modifier les secrets.")
    }
    "Set" {
        $actionsPlanned.Add("Saisie masquee + chiffrement DPAPI dans $VaultPath + chargement en session courante")
        if ($Apply) {
            Save-MaskedMistralApiKey -TargetVaultPath $VaultPath
            $actionsApplied.Add("Nouvelle cle chiffree via DPAPI et chargee dans `$env:MISTRAL_API_KEY (session courante)")
            $inferred.Add("La nouvelle cle est protegee au repos par DPAPI Windows pour l'utilisateur courant.")
        }
        else {
            Write-Host "  (Mode apercu : ajoutez -Apply pour saisir la cle de facon masquee)"
        }
    }
    "Load" {
        if (-not $vaultExists) {
            Write-Error "FAIL_CLOSED: coffre DPAPI introuvable a $VaultPath. Executez d'abord -Action Set -Apply."
            exit 1
        }
        $secLoaded = Import-Clixml -Path $VaultPath
        if (-not ($secLoaded -is [System.Security.SecureString])) {
            Write-Error "FAIL_CLOSED: le coffre DPAPI ne contient pas un objet SecureString valide."
            exit 1
        }
        $env:MISTRAL_API_KEY = Get-PlaintextFromSecureString -SecureValue $secLoaded
        $actionsApplied.Add("Coffre DPAPI dechiffre en memoire dans `$env:MISTRAL_API_KEY (session courante uniquement)")
        $inferred.Add("La cle est disponible pour la session courante sans variable persistante en clair.")
    }
    "RevokeLocal" {
        $rev = Invoke-LocalRevokeAndPurge -TargetVaultPath $VaultPath -DoPurgeHistory:$PurgeHistory -Execute:$Apply
        foreach ($p in $rev["planned"]) { $actionsPlanned.Add($p) }
        foreach ($d in $rev["done"]) { $actionsApplied.Add($d) }
        if (-not $Apply) {
            Write-Host "  (Mode apercu : ajoutez -Apply pour executer la purge locale)"
        }
    }
    "Rotate" {
        $actionsPlanned.Add("1. Revoquer l'ancienne cle sur https://console.mistral.ai/api-keys/")
        $rev = Invoke-LocalRevokeAndPurge -TargetVaultPath $VaultPath -DoPurgeHistory:$PurgeHistory -Execute:$Apply
        foreach ($p in $rev["planned"]) { $actionsPlanned.Add($p) }
        foreach ($d in $rev["done"]) { $actionsApplied.Add($d) }
        $actionsPlanned.Add("3. Enregistrer la nouvelle cle masquee dans le coffre DPAPI ($VaultPath)")
        if ($Apply) {
            if ($OpenConsole) {
                Start-Process "https://console.mistral.ai/api-keys/"
                $actionsApplied.Add("Ouverture navigateur vers https://console.mistral.ai/api-keys/")
            }
            Save-MaskedMistralApiKey -TargetVaultPath $VaultPath
            $actionsApplied.Add("Nouvelle cle enregistree dans le coffre DPAPI et chargee en session")
            $inferred.Add("Rotation locale completee ; confirmez la revocation de l'ancienne cle sur console.mistral.ai.")
        }
        else {
            Write-Host "  (Mode apercu : ajoutez -Apply [-PurgeHistory] [-OpenConsole] pour lancer la rotation)"
        }
    }
}

$observed = [ordered]@{
    action = $Action
    vault_path_outside_repo = $true
    env_process_present = (-not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable("MISTRAL_API_KEY", "Process")))
    env_user_present = (-not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable("MISTRAL_API_KEY", "User")))
    env_machine_present = (-not [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable("MISTRAL_API_KEY", "Machine")))
    vault_exists = (Test-PathSafe -LiteralPath $VaultPath)
    actions_planned = @($actionsPlanned)
    actions_applied = @($actionsApplied)
}

$summary = [ordered]@{
    framework = "Supela-K3-Omega"
    observed = $observed
    inferred = @($inferred)
    not_demonstrated = @($notDemonstrated)
}
$k3Sha = Get-Sha256HexFromString -Text ($summary | ConvertTo-Json -Depth 6)
Write-Host ("=== [Cloture Supela Secrets] k3_sha256={0} ===" -f $k3Sha)
exit 0
