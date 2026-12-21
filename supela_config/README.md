# Supela Config — Outillage Réseau, TLS, Mistral Vibe & Python 3.15

Module d'outillage et de validation **Supela-K3-Ω** aligné sur [`VALIDATEURS.md`](../VALIDATEURS.md), le [`Supela_Omega_Integration_Protocol.md`](../Supela_Omega_Integration_Protocol.md) et la Règle 4 du [`Document_Maitre.md`](../Document_Maitre.md).

## Nouveautés 2026 intégrées

- **Mistral Vibe (CLI/TUI Rust par défaut)** :
  - Commande interactive intégrée `/proxy-setup` pour configurer proxy et certificats en session.
  - Option `enable_system_trust_store = true` dans `~/.vibe/config.toml` afin d'hériter du magasin de confiance OS (Windows Schannel / certificats d'entreprise) en complément des racines intégrées.
  - Support des variables standard `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`, `NO_PROXY`, `SSL_CERT_FILE` et `SSL_CERT_DIR`.
  - Distinction stricte entre erreur `407 Proxy Authentication Required` (authentification proxy) et erreur TLS (`SEC_E_UNTRUSTED_ROOT`, `curl: (60)`, `CRYPT_E_NO_REVOCATION_CHECK`).
- **Python 3.15 (`cp315-win_amd64`) & `h5py` (`hdf5.dll`)** :
  - `install_venv.ps1` sépare le socle scientifique compatible Python 3.15 (`numpy`, `pandas`, `scipy`, `scikit-learn`, `matplotlib`, `xarray`, `pytest`) de `h5py`.
  - Le jeu d'exemple `data/temperature.nc` étant au format NetCDF-3 (`CDF-2`), il est lisible directement via `xarray` + `scipy` sans compiler `h5py`.
  - `h5py` est isolé derrière `-IncludeH5py` / `-UseNightlyH5py` avec `--only-binary=:all:` et `pyEOF` derrière `-IncludePyEOF`.

## Correspondance Tri-Axiale Supela-K3-Ω

| Axe | Symbole | Rôle dans `supela_config` |
| --- | --- | --- |
| **VR-Terre** | $T$ | Inventaire certifié (PowerShell, Python, `curl.exe` Schannel/OpenSSL, présence booléenne des variables, `Cert:\CurrentUser\Root`, SHA-256 K3) |
| **VR-Mer** | $P(t)$ | Observation bornée du présent (test réseau `curl.exe -vI`, détection `407`/TLS, comptage redacté de `~/.vibe/logs/vibe.logs`) |
| **VR-Ciel** | $C$ | Projection cohérente et fail-closed (aperçu/écriture de `~/.vibe/config.toml` et variables utilisateur sans secret) |

## Principes Zero-Trust K3 appliqués

1. **Fail-closed sur les identifiants** : toute URL proxy contenant des identifiants en clair (`user:password@`) est immédiatement rejetée (`exit 1`).
2. **Zéro secret journalisé** : les variables d'environnement ne sont vérifiées que par présence booléenne et les journaux ne sont jamais recopiés en clair.
3. **Écriture explicite uniquement** : aucune modification de `~/.vibe/config.toml` ou des variables utilisateur Windows sans `-Apply`.
4. **Scellement K3** : chaque artefact du module est tracé par empreinte SHA-256 dans [`INTEGRITY.json`](INTEGRITY.json).

## Exemples d'utilisation

### 1. Diagnostic tri-axial PowerShell

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File supela_config\supela_diag.ps1 -SkipNetwork -VerifyIntegrity
```

Diagnostic complet avec proxy d'entreprise (sans identifiant) et export JSON :

```powershell
pwsh.exe -NoProfile -ExecutionPolicy Bypass -File supela_config\supela_diag.ps1 `
  -ProxyUrl "http://proxy.entreprise.com:8080" `
  -CertFilter "Enterprise" `
  -VerifyIntegrity `
  -GenerateVibeConfig `
  -OutputJsonPath "supela_diag_report.json"
```

### 2. Validation Python du profil Supela

```powershell
python -m supela_config.validator
```

### 3. Outillage réseau & sécurité 0$ (`net_zero_cost.py`)

Catalogue complet open-source / natif OS (`0$`) dans [`RESEAU_ZERO_DOLLAR.md`](RESEAU_ZERO_DOLLAR.md) et [`net_stack_zero_cost.toml`](net_stack_zero_cost.toml) :

```powershell
python -m supela_config.net_zero_cost --mode validate
python -m supela_config.net_zero_cost --mode inventory
python -m supela_config.net_zero_cost --mode template --template nftables
uv run supela-net --mode inventory
```

### 4. Environnement Python `uv` pour tout Supela (`pyproject.toml` & `install_venv.ps1`)

Le manifeste racine [`pyproject.toml`](../pyproject.toml) unifie **tout le dépôt Supela** (`core`, `plus_core`, `supela_config`, `supela_bench`, `nena_v0_4_0/nena_core` et les scripts EOF) et pointe canoniquement vers la branche `main` sur GitHub (`https://github.com/gadboisjean1000-arch/supela-k3-workspace.git@main`).

Installation recommandée avec `uv` (Windows / dépôt local) :

```powershell
uv sync
uv run pytest
uv run supela-config-validate
```

Exécution directe depuis GitHub `main` via `uvx` (sans clonage préalable, lorsque `main` est à jour sur GitHub) :

```powershell
uvx --from git+https://github.com/gadboisjean1000-arch/supela-k3-workspace.git@main supela-config-validate --no-integrity
```

Via le script PowerShell `install_venv.ps1` (`uv` par défaut, ou repli `pip` avec `-UsePip`) :

```powershell
.\install_venv.ps1
```

Installation directe depuis GitHub `main` dans `.venv_pca` :

```powershell
.\install_venv.ps1 -FromGitHubMain
```

Avec `h5py` depuis l'index nightly pour `cp315` (optionnel) :

```powershell
.\install_venv.ps1 -UseNightlyH5py
```

## Non-dits / Non-formulés (invariants explicites)

1. **Séparation Windows vs WSL / Linux** :
   - Sur cet hôte Windows, `uv 0.13.13` (`uv.exe` et `uvx.exe`) est déjà installé.
   - Les erreurs `Command 'uv' not found` / `sudo snap install astral-uv` et `bash: /usr/local/bin/claude: No such file or directory` proviennent d'un shell Linux/WSL distinct où ni `uv` ni le CLI Claude Code ne sont dans `$PATH`.
   - Remédiation Linux/WSL pour `uv` + `uvx` :

     ```bash
     curl -LsSf https://astral.sh/uv/install.sh | sh
     export PATH="$HOME/.local/bin:$PATH"
     ```

   - Remédiation Linux/WSL pour `claude` : `pip install anthropic` n'installe **que** le SDK Python (`anthropic`), **pas** le binaire `/usr/local/bin/claude`. Utiliser l'installateur officiel Claude Code (`curl -fsSL https://claude.ai/install.sh | bash` ou `npm install -g @anthropic-ai/claude-code` selon votre environnement) sans contourner la politique réseau.
2. **Branche GitHub `main` vs branches locales** :
   - Le dépôt local est sur `feature/section5` (avec `master` locale et `origin/feature/section5`, `origin/feature/plus-core-fix`).
   - Tant que `feature/section5` n'est pas fusionnée et poussée vers `origin main`, toute installation `git+https://github.com/gadboisjean1000-arch/supela-k3-workspace.git@main` ou lancement Binder sur `main` ne récupère pas encore les derniers modules locaux.
3. **TLS d'entreprise (`native-tls = true`)** :
   - `[tool.uv]` active `native-tls = true` (et `install_venv.ps1` exporte `UV_NATIVE_TLS=true`) pour hériter des certificats racines système Windows/OS, en cohérence avec `enable_system_trust_store = true` de Mistral Vibe. Note : `uv 0.13.13` signale que `native-tls` sera remplacé à terme par `system-certs`.
4. **Isolation binaire Python 3.15 (`cp315`)** :
   - `h5py` et `pyEOF`/`rpy2` restent exclus des dépendances de base de `pyproject.toml` afin d'éviter l'échec de compilation `hdf5.dll` / R. Le fichier d'exemple `data/temperature.nc` (`CDF-2`) est lu par `xarray` + `scipy`.
5. **Hygiène du dépôt et scellement K3 SHA-256** :
   - Ne créez **pas** de `uv.toml` séparé à la racine : `uv` ignorerait la section `[tool.uv]` de `pyproject.toml`.
   - Quatre manifestes K3 coexistent de manière indépendante : [`plus_core/INTEGRITY.json`](../plus_core/INTEGRITY.json), [`supela_bench/INTEGRITY.json`](../supela_bench/INTEGRITY.json), [`supela_config/INTEGRITY.json`](INTEGRITY.json) et [`supela_cert/INTEGRITY.json`](../supela_cert/INTEGRITY.json). Toute modification d'un fichier scellé impose la mise à jour du manifeste correspondant.
   - [`tests/test_document_maitre.py`](../tests/test_document_maitre.py) utilise désormais un chemin relatif portable (compatible Linux CI et Windows).

### 5. Gestion et rotation sécurisée de clé API Mistral (`supela_secrets.ps1`)

Vérifier l'état local (présence en session, variables persistantes en clair, coffre DPAPI hors dépôt) sans jamais exposer de secret :

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File supela_config\supela_secrets.ps1 -Action Status
```

Rotation complète après exposition (ouvre [console.mistral.ai](https://console.mistral.ai/api-keys/) pour la révocation humaine authentifiée, purge les variables/historique PSReadLine et chiffre la nouvelle clé via Windows DPAPI hors dépôt) :

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File supela_config\supela_secrets.ps1 -Action Rotate -PurgeHistory -OpenConsole -Apply
```

Recharger la clé chiffrée dans la session courante uniquement :

```powershell
. .\supela_config\supela_secrets.ps1 -Action Load
```

> [!IMPORTANT]
> Le coffre DPAPI est strictement refusé à l'intérieur du dépôt Git (`FAIL_CLOSED`). La révocation côté serveur sur [console.mistral.ai](https://console.mistral.ai/api-keys/) reste une action humaine authentifiée.

### 6. Intégration Serena MCP × Arborescence & Gouvernance Git (`serena_bridge.py`)

Intégration souveraine confinée sans shell (**Zero-Bash**), épinglée sur Python `3.13` (`>=3.11, <3.15` pour `gadboisjean1000-arch/Arborescence`), avec socle `0 $` `LSP` par défaut, opt‑out télémétrie (`SERENA_USAGE_REPORTING=false`) et audit de branches/diffs Git (`three-dot` `A...B` vs `two-dot` `A..B`). Documentation complète dans [`SERENA_INTEGRATION.md`](SERENA_INTEGRATION.md) et profil dans [`serena_profile.toml`](serena_profile.toml).

```powershell
python -m supela_config.serena_bridge --mode validate
python -m supela_config.serena_bridge --mode inspect-global
python -m supela_config.serena_bridge --mode client-config --client uvx-arborescence
python -m supela_config.serena_bridge --mode git-diff --base HEAD --head HEAD --diff-style three-dot
uv run supela-serena --mode validate
```

## Conformité Règle 4 & Validateurs

- **Statut** : `DRAFT` (Phase 0 du protocole d'intégration).
- **Preuves** : validation structurelle TOML (`supela_profile.toml`), contrôle SHA-256 (`INTEGRITY.json`), tests unitaires (`tests/test_supela_config.py`) et exécution réelle sous PowerShell 5.1 et PowerShell 7.x.
- **Contexte temporel** : `2026-12-05T00:00:00Z`.
- **Conditions de révision** : nouvelle version majeure de Mistral Vibe Rust CLI, publication de wheels PyPI officiels `h5py` pour `cp315-win_amd64`, changement d'autorité de certification ou de proxy d'entreprise.
- **Mode d'archivage** : dépôt Git local + manifeste SHA-256 K3 (`local-git-sha256-k3`).

### Séparation Observé / Inféré / Non démontré

- **Observé** : contenu du profil TOML, empreintes SHA-256, présence locale des binaires et variables, résultats des tests locaux.
- **Inféré** : lecture directe de `data/temperature.nc` (`CDF-2`) via `xarray` + `scipy` sans `h5py` ; utilisation du magasin système Windows par Mistral Vibe quand `enable_system_trust_store = true`.
- **Non démontré** : connectivité réelle vers `https://console.mistral.ai/api/` depuis un réseau d'entreprise spécifique, succès de la signature pair-à-pair Phase 3, notarisation institutionnelle Niveau 3.
