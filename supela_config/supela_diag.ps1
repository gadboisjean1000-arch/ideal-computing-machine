<#
.SYNOPSIS
    Outillage de diagnostic et de configuration Supela-K3-Omega (Mistral Vibe / Proxy / TLS / Python 3.15).
.DESCRIPTION
    Structure tri-axiale :
      - VR-Terre (T)   : inventaire local certifie (PowerShell, Python, curl.exe, variables env, config Vibe, certificats, SHA-256).
      - VR-Mer (P(t))   : observation bornee du present (test reseau curl.exe / 407 / TLS, comptage redacte de vibe.logs).
      - VR-Ciel (C)     : projection coherente et fail-closed (apercu/application ~/.vibe/config.toml et variables utilisateur sans secret).
    Conforme a VALIDATEURS.md (observed / inferred / not_demonstrated) et a la Regle 4.
#>
[CmdletBinding()]
param(
    [string]$TargetUrl = "https://console.mistral.ai/api/",
    [string]$ProxyUrl = "",
    [string]$CaCertPath = "",
    [string]$CertFilter = "",
    [switch]$SkipNetwork,
    [switch]$SkipVibeLogs,
    [switch]$VerifyIntegrity,
    [switch]$GenerateVibeConfig,
    [switch]$ConfigureEnvProxy,
    [switch]$Apply,
    [string]$OutputJsonPath = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Continue"

function Test-UrlHasPlaintextCredentials {
    param([string]$Url)
    if ([string]::IsNullOrWhiteSpace($Url)) {
        return $false
    }
    $trimmed = $Url.Trim()
    $parsed = $null
    if ([System.Uri]::TryCreate($trimmed, [System.UriKind]::Absolute, [ref]$parsed)) {
        if (-not [string]::IsNullOrEmpty($parsed.UserInfo)) {
            return $true
        }
    }
    if ($trimmed -match '^[a-zA-Z][a-zA-Z0-9+.-]*://[^/@]+@') {
        return $true
    }
    return $false
}

function Test-SafeProxyUrl {
    param([string]$Url)
    if ([string]::IsNullOrWhiteSpace($Url)) {
        return $true
    }
    if (Test-UrlHasPlaintextCredentials -Url $Url) {
        return $false
    }
    $parsed = $null
    if (-not [System.Uri]::TryCreate($Url.Trim(), [System.UriKind]::Absolute, [ref]$parsed)) {
        return $false
    }
    $allowed = @("http", "https", "socks5", "socks5h")
    if ($allowed -notcontains $parsed.Scheme.ToLowerInvariant()) {
        return $false
    }
    if ([string]::IsNullOrWhiteSpace($parsed.Host)) {
        return $false
    }
    return $true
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

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$repoRoot = Split-Path -Parent $scriptDir

# --- Garde-fou fail-closed en entree ---
if (-not [string]::IsNullOrWhiteSpace($ProxyUrl)) {
    if (Test-UrlHasPlaintextCredentials -Url $ProxyUrl) {
        Write-Error "FAIL_CLOSED: identifiants en clair interdits dans l'URL proxy (-ProxyUrl)."
        exit 1
    }
    if (-not (Test-SafeProxyUrl -Url $ProxyUrl)) {
        Write-Error "FAIL_CLOSED: format d'URL proxy invalide (schemas autorises: http, https, socks5, socks5h)."
        exit 1
    }
}

$envCredentialWarnings = New-Object System.Collections.Generic.List[string]
foreach ($varName in @("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY")) {
    $val = [Environment]::GetEnvironmentVariable($varName)
    if (-not [string]::IsNullOrWhiteSpace($val)) {
        if (Test-UrlHasPlaintextCredentials -Url $val) {
            $envCredentialWarnings.Add($varName)
        }
    }
}

$observed = [ordered]@{}
$inferred = New-Object System.Collections.Generic.List[string]
$notDemonstrated = New-Object System.Collections.Generic.List[string]

# ===========================================================================
# AXE VR-TERRE (T) - Inventaire local certifie
# ===========================================================================
Write-Host "=== [VR-Terre] Inventaire local certifie ==="

$psVersionStr = $PSVersionTable.PSVersion.ToString()
$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
$pythonVersion = $null
if ($null -ne $pythonCmd) {
    $prevPyEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $pyLines = & $pythonCmd.Source --version 2>&1 | ForEach-Object { $_.ToString().Trim() }
    $ErrorActionPreference = $prevPyEap
    if ($LASTEXITCODE -eq 0) {
        $pyVerLine = $pyLines | Where-Object { $_ -match '^Python\s+\d' } | Select-Object -First 1
        if ($pyVerLine) {
            $pythonVersion = $pyVerLine
        }
        else {
            $pythonVersion = ($pyLines | Select-Object -Last 1)
        }
    }
}

$venvDirs = @(Get-ChildItem -Path $repoRoot -Directory -Filter ".venv*" -ErrorAction SilentlyContinue | ForEach-Object { $_.Name })

$curlCmd = Get-Command curl.exe -ErrorAction SilentlyContinue
$curlPath = $null
$curlTlsBackend = "Inconnu"
if ($null -ne $curlCmd) {
    $curlPath = $curlCmd.Source
    $curlVerOut = (& $curlPath -V 2>&1 | Out-String)
    if ($curlVerOut -match "Schannel") {
        $curlTlsBackend = "Schannel"
    }
    elseif ($curlVerOut -match "OpenSSL") {
        $curlTlsBackend = "OpenSSL"
    }
}

$envPresence = [ordered]@{}
foreach ($name in @("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY", "SSL_CERT_FILE", "SSL_CERT_DIR")) {
    $v = [Environment]::GetEnvironmentVariable($name)
    $envPresence[$name] = -not [string]::IsNullOrWhiteSpace($v)
}

$allProxyConflict = $envPresence["ALL_PROXY"] -and ($envPresence["HTTP_PROXY"] -or $envPresence["HTTPS_PROXY"])
$sslCertFileVal = [Environment]::GetEnvironmentVariable("SSL_CERT_FILE")
$sslCertFileExists = $false
if (-not [string]::IsNullOrWhiteSpace($sslCertFileVal)) {
    try {
        $sslCertFileExists = Test-Path -LiteralPath $sslCertFileVal -ErrorAction Stop
    }
    catch {
        $sslCertFileExists = $false
    }
}

$vibeDir = Join-Path $HOME ".vibe"
$vibeConfigPath = Join-Path $vibeDir "config.toml"
$vibeConfigExists = $false
try {
    $vibeConfigExists = Test-Path -LiteralPath $vibeConfigPath -ErrorAction Stop
}
catch {
    $vibeConfigExists = $false
}
$vibeHasSystemTrust = $null
$vibeHasProxySection = $false
if ($vibeConfigExists) {
    $cfgLines = Get-Content -LiteralPath $vibeConfigPath -ErrorAction SilentlyContinue
    foreach ($line in $cfgLines) {
        if ($line -match '^\s*enable_system_trust_store\s*=\s*(true|false)') {
            $vibeHasSystemTrust = ($Matches[1] -eq "true")
        }
        if ($line -match '^\s*\[proxy\]\s*$') {
            $vibeHasProxySection = $true
        }
    }
}

$rootCertCount = 0
$filteredCerts = @()
try {
    $allRoots = @(Get-ChildItem -Path "Cert:\CurrentUser\Root" -ErrorAction Stop)
    $rootCertCount = $allRoots.Count
    if (-not [string]::IsNullOrWhiteSpace($CertFilter)) {
        $filteredCerts = @(
            $allRoots |
                Where-Object { $_.Subject -like "*$CertFilter*" } |
                Sort-Object Subject |
                ForEach-Object {
                    [ordered]@{
                        subject = $_.Subject
                        thumbprint = $_.Thumbprint
                        not_after = $_.NotAfter.ToString("o")
                    }
                }
        )
    }
}
catch {
    $rootCertCount = -1
}

$integrityStatus = [ordered]@{ checked = $false }
if ($VerifyIntegrity) {
    $integrityPath = Join-Path $scriptDir "INTEGRITY.json"
    $integrityStatus["checked"] = $true
    $integrityStatus["manifest"] = $integrityPath
    $integrityStatus["mismatches"] = @()
    $integrityStatus["missing"] = @()
    $integrityStatus["verified_count"] = 0

    if (-not (Test-Path -LiteralPath $integrityPath)) {
        Write-Error "FAIL_CLOSED: INTEGRITY.json introuvable a $integrityPath"
        exit 1
    }
    $manifest = Get-Content -LiteralPath $integrityPath -Raw -Encoding UTF8 | ConvertFrom-Json
    $mismatches = New-Object System.Collections.Generic.List[string]
    $missing = New-Object System.Collections.Generic.List[string]
    $verifiedCount = 0
    foreach ($prop in $manifest.files.PSObject.Properties) {
        $rel = $prop.Name
        $expected = [string]$prop.Value
        $full = Join-Path $repoRoot ($rel -replace '/', '\')
        if (-not (Test-Path -LiteralPath $full)) {
            $missing.Add($rel)
            continue
        }
        $actual = (Get-FileHash -LiteralPath $full -Algorithm SHA256).Hash.ToLowerInvariant()
        if ($actual -ne $expected.ToLowerInvariant()) {
            $mismatches.Add($rel)
        }
        else {
            $verifiedCount++
        }
    }
    $integrityStatus["verified_count"] = $verifiedCount
    $integrityStatus["mismatches"] = @($mismatches)
    $integrityStatus["missing"] = @($missing)
    if ($mismatches.Count -gt 0 -or $missing.Count -gt 0) {
        Write-Error "FAIL_CLOSED: echec d'integrite SHA-256 (missing=$($missing.Count), mismatches=$($mismatches.Count))."
        exit 1
    }
}

$observed["vr_terre"] = [ordered]@{
    powershell_version = $psVersionStr
    python_version = $pythonVersion
    venv_dirs = @($venvDirs)
    curl_path = $curlPath
    curl_tls_backend = $curlTlsBackend
    env_presence = $envPresence
    env_plaintext_credential_warnings = @($envCredentialWarnings)
    all_proxy_conflict = $allProxyConflict
    ssl_cert_file_exists = $sslCertFileExists
    vibe_config_exists = $vibeConfigExists
    vibe_enable_system_trust_store = $vibeHasSystemTrust
    vibe_has_proxy_section = $vibeHasProxySection
    current_user_root_cert_count = $rootCertCount
    filtered_certs = @($filteredCerts)
    integrity = $integrityStatus
}

Write-Host ("  PowerShell: {0} | Python: {1} | curl TLS: {2}" -f $psVersionStr, $pythonVersion, $curlTlsBackend)
Write-Host ("  Variables presentes -> HTTP_PROXY={0} HTTPS_PROXY={1} ALL_PROXY={2} NO_PROXY={3} SSL_CERT_FILE={4}" -f `
    $envPresence["HTTP_PROXY"], $envPresence["HTTPS_PROXY"], $envPresence["ALL_PROXY"], $envPresence["NO_PROXY"], $envPresence["SSL_CERT_FILE"])
if ($envCredentialWarnings.Count -gt 0) {
    Write-Warning ("  ATTENTION Zero-Trust: identifiants detectes dans {0}. Evitez les mots de passe en clair dans les variables." -f ($envCredentialWarnings -join ", "))
}
if ($allProxyConflict) {
    Write-Warning "  Conflit potentiel: ALL_PROXY est defini en meme temps que HTTP_PROXY/HTTPS_PROXY."
}
if ($VerifyIntegrity) {
    Write-Host ("  Integrite K3 SHA-256: {0} fichiers verifies (OK)" -f $integrityStatus["verified_count"])
}

# ===========================================================================
# AXE VR-MER (P(t)) - Observation bornee du present
# ===========================================================================
Write-Host "=== [VR-Mer] Observation bornee (reseau & journaux) ==="

$networkDiag = [ordered]@{ executed = $false }
if (-not $SkipNetwork) {
    if ($null -eq $curlPath) {
        $networkDiag["executed"] = $false
        $networkDiag["error"] = "curl.exe introuvable sur PATH"
    }
    else {
        $curlArgs = @("-vI", "--connect-timeout", "15")
        if (-not [string]::IsNullOrWhiteSpace($ProxyUrl)) {
            $curlArgs += @("--proxy", $ProxyUrl)
        }
        if (-not [string]::IsNullOrWhiteSpace($CaCertPath)) {
            $curlArgs += @("--cacert", $CaCertPath)
        }
        $curlArgs += $TargetUrl

        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        $rawLines = & $curlPath @curlArgs 2>&1 | ForEach-Object { $_.ToString() }
        $curlExit = $LASTEXITCODE
        $ErrorActionPreference = $prevEap

        $rawText = $rawLines -join "`n"
        $httpStatus = $null
        $proxyAuthMethods = New-Object System.Collections.Generic.List[string]
        $certSubject = $null
        $certIssuer = $null
        $certExpire = $null

        foreach ($line in $rawLines) {
            if ($line -match '^<\s+HTTP/[0-9.]+\s+(\d{3})') {
                $httpStatus = [int]$Matches[1]
            }
            if ($line -match '(?i)^<\s+Proxy-Authenticate:\s*(.+)$') {
                $proxyAuthMethods.Add($Matches[1].Trim())
            }
            if ($line -match '^\*\s+subject:\s*(.+)$') {
                $certSubject = $Matches[1].Trim()
            }
            if ($line -match '^\*\s+issuer:\s*(.+)$') {
                $certIssuer = $Matches[1].Trim()
            }
            if ($line -match '^\*\s+expire date:\s*(.+)$') {
                $certExpire = $Matches[1].Trim()
            }
        }

        $tlsUntrustedRoot = ($rawText -match 'SEC_E_UNTRUSTED_ROOT|unable to get local issuer certificate|curl: \(60\)')
        $tlsRevocationErr = ($rawText -match 'CRYPT_E_NO_REVOCATION_CHECK|0x80092012')

        $networkDiag = [ordered]@{
            executed = $true
            target_url = $TargetUrl
            proxy_supplied = (-not [string]::IsNullOrWhiteSpace($ProxyUrl))
            curl_exit_code = $curlExit
            http_status = $httpStatus
            proxy_authenticate = @($proxyAuthMethods)
            cert_subject = $certSubject
            cert_issuer = $certIssuer
            cert_expire_date = $certExpire
            tls_untrusted_root = $tlsUntrustedRoot
            tls_revocation_check_blocked = $tlsRevocationErr
        }

        Write-Host ("  curl.exe exit={0} | HTTP={1} | issuer={2}" -f $curlExit, $httpStatus, $certIssuer)
        if ($httpStatus -eq 407) {
            $inferred.Add("Erreur 407 observee : le proxy exige une authentification. Testez --proxy-negotiate --proxy-user `":`" ou l'agent proxy local / /proxy-setup.")
        }
        if ($tlsUntrustedRoot) {
            $inferred.Add("Racine TLS non approuvee : importez la CA d'entreprise dans Cert:\CurrentUser\Root ou configurez SSL_CERT_FILE.")
        }
        if ($tlsRevocationErr) {
            $inferred.Add("Verification CRL/OCSP bloquee par le proxy (CRYPT_E_NO_REVOCATION_CHECK).")
        }
    }
}
else {
    $notDemonstrated.Add("Test reseau vers $TargetUrl ignore (-SkipNetwork).")
}

$vibeLogsPath = Join-Path (Join-Path $HOME ".vibe") (Join-Path "logs" "vibe.logs")
$logSummary = [ordered]@{
    executed = (-not $SkipVibeLogs)
    exists = $false
    browser_signin_start_count = 0
    proxy_407_count = 0
    tls_error_count = 0
}
if (-not $SkipVibeLogs) {
    $vibeLogsExists = $false
    try {
        $vibeLogsExists = Test-Path -LiteralPath $vibeLogsPath -ErrorAction Stop
    }
    catch {
        $vibeLogsExists = $false
    }
    if ($vibeLogsExists) {
        $logSummary["exists"] = $true
        $logLines = Get-Content -LiteralPath $vibeLogsPath -ErrorAction SilentlyContinue
        foreach ($line in $logLines) {
            if ($line -match 'Browser sign-in start request') {
                $logSummary["browser_signin_start_count"]++
            }
            if ($line -match '407 Proxy Authentication Required') {
                $logSummary["proxy_407_count"]++
            }
            if ($line -match 'SSL|TLS|CERTIFICATE_VERIFY_FAILED|SEC_E_') {
                $logSummary["tls_error_count"]++
            }
        }
        Write-Host ("  vibe.logs: sign-in={0} | 407={1} | TLS={2}" -f `
            $logSummary["browser_signin_start_count"], $logSummary["proxy_407_count"], $logSummary["tls_error_count"])
    }
    else {
        Write-Host "  vibe.logs: fichier absent (~/.vibe/logs/vibe.logs)"
    }
}
else {
    $notDemonstrated.Add("Inspection de ~/.vibe/logs/vibe.logs ignoree (-SkipVibeLogs).")
}

$observed["vr_mer"] = [ordered]@{
    network = $networkDiag
    vibe_logs_summary = $logSummary
}

# ===========================================================================
# AXE VR-CIEL (C) - Projection coherente (sans secret)
# ===========================================================================
Write-Host "=== [VR-Ciel] Projection coherente ==="

$recommendedTomlLines = New-Object System.Collections.Generic.List[string]
$recommendedTomlLines.Add("# Configuration generee par Supela-K3-Omega (sans secret)")
$recommendedTomlLines.Add("enable_system_trust_store = true")
if (-not [string]::IsNullOrWhiteSpace($ProxyUrl)) {
    $recommendedTomlLines.Add("")
    $recommendedTomlLines.Add("[proxy]")
    $recommendedTomlLines.Add(('http = "{0}"' -f $ProxyUrl.Trim()))
    $recommendedTomlLines.Add(('https = "{0}"' -f $ProxyUrl.Trim()))
    $recommendedTomlLines.Add('no_proxy = ["localhost", "127.0.0.1", "::1"]')
}
$recommendedToml = $recommendedTomlLines -join "`n"

$appliedActions = New-Object System.Collections.Generic.List[string]
if ($GenerateVibeConfig) {
    Write-Host "--- Apercu ~/.vibe/config.toml ---"
    Write-Host $recommendedToml
    if ($Apply) {
        if (-not (Test-Path -LiteralPath $vibeDir)) {
            New-Item -ItemType Directory -Path $vibeDir -Force | Out-Null
        }
        if (Test-Path -LiteralPath $vibeConfigPath) {
            Copy-Item -LiteralPath $vibeConfigPath -Destination ($vibeConfigPath + ".bak") -Force
        }
        $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
        [System.IO.File]::WriteAllText($vibeConfigPath, ($recommendedToml + "`n"), $utf8NoBom)
        $appliedActions.Add("Ecriture de $vibeConfigPath (sauvegarde .bak si existant)")
    }
    else {
        Write-Host "  (Mode apercu : ajoutez -Apply pour ecrire $vibeConfigPath)"
    }
}

if ($ConfigureEnvProxy) {
    if ([string]::IsNullOrWhiteSpace($ProxyUrl) -and [string]::IsNullOrWhiteSpace($CaCertPath)) {
        Write-Warning "  -ConfigureEnvProxy demande -ProxyUrl et/ou -CaCertPath."
    }
    else {
        if (-not [string]::IsNullOrWhiteSpace($ProxyUrl)) {
            Write-Host ('  [Environment]::SetEnvironmentVariable("HTTP_PROXY", "{0}", "User")' -f $ProxyUrl.Trim())
            Write-Host ('  [Environment]::SetEnvironmentVariable("HTTPS_PROXY", "{0}", "User")' -f $ProxyUrl.Trim())
            Write-Host '  [Environment]::SetEnvironmentVariable("NO_PROXY", "localhost,127.0.0.1,::1", "User")'
            if ($Apply) {
                [Environment]::SetEnvironmentVariable("HTTP_PROXY", $ProxyUrl.Trim(), "User")
                [Environment]::SetEnvironmentVariable("HTTPS_PROXY", $ProxyUrl.Trim(), "User")
                [Environment]::SetEnvironmentVariable("NO_PROXY", "localhost,127.0.0.1,::1", "User")
                $appliedActions.Add("Variables utilisateur HTTP_PROXY, HTTPS_PROXY et NO_PROXY definies sans mot de passe")
            }
        }
        if (-not [string]::IsNullOrWhiteSpace($CaCertPath)) {
            if (-not (Test-Path -LiteralPath $CaCertPath)) {
                Write-Error "FAIL_CLOSED: fichier CaCertPath introuvable : $CaCertPath"
                exit 1
            }
            Write-Host ('  [Environment]::SetEnvironmentVariable("SSL_CERT_FILE", "{0}", "User")' -f $CaCertPath)
            if ($Apply) {
                [Environment]::SetEnvironmentVariable("SSL_CERT_FILE", $CaCertPath, "User")
                $appliedActions.Add("Variable utilisateur SSL_CERT_FILE definie")
            }
        }
        if (-not $Apply) {
            Write-Host "  (Mode apercu : ajoutez -Apply pour appliquer au niveau User, puis redemarrez completement VS Code ou utilisez /proxy-setup)"
        }
    }
}

$notDemonstrated.Add("Reussite de la connexion interactive dans l'extension VS Code Mistral Vibe (a verifier apres redemarrage complet ou /proxy-setup).")
$inferred.Add("Le socle scientifique Python 3.15 fonctionne sans h5py pour les fichiers NetCDF-3 (CDF-2) via xarray + scipy.")

$rule4Metadata = [ordered]@{
    status = "DRAFT"
    proofs = @("Observation locale PowerShell + curl.exe + verification SHA-256 si -VerifyIntegrity")
    temporal_context_utc = [DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ")
    revision_conditions = @(
        "Changement de proxy ou de certificat racine d'entreprise",
        "Mise a jour majeure de Mistral Vibe Rust CLI ou Python 3.15"
    )
    archiving_mode = "local-git-sha256-k3"
}

$payload = [ordered]@{
    framework = "Supela-K3-Omega"
    observed = $observed
    inferred = @($inferred)
    not_demonstrated = @($notDemonstrated)
    applied_actions = @($appliedActions)
    rule4_metadata = $rule4Metadata
}

$canonicalJson = $payload | ConvertTo-Json -Depth 8
$k3Sha = Get-Sha256HexFromString -Text $canonicalJson
$payload["k3_sha256"] = $k3Sha

$finalJson = $payload | ConvertTo-Json -Depth 8
if (-not [string]::IsNullOrWhiteSpace($OutputJsonPath)) {
    $outParent = Split-Path -Parent $OutputJsonPath
    if (-not [string]::IsNullOrWhiteSpace($outParent) -and -not (Test-Path -LiteralPath $outParent)) {
        New-Item -ItemType Directory -Path $outParent -Force | Out-Null
    }
    $utf8NoBomOut = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($OutputJsonPath, ($finalJson + "`n"), $utf8NoBomOut)
    Write-Host ("  Rapport JSON Supela ecrit : {0}" -f $OutputJsonPath)
}

Write-Host ("=== [Cloture Supela] k3_sha256={0} ===" -f $k3Sha)
exit 0
