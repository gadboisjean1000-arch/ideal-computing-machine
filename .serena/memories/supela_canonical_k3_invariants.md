# Invariants K3 & Règles Zero-Trust — Supela-K3-Ω

Toute opération menée via Serena MCP doit respecter ces invariants **fail-closed**.

## Règle 4 et Véracité des Validateurs

- Aucun validateur ne déclare un état vrai ou certifié sans preuve vérifiable (`VALIDATEURS.md`).
- Chaque rapport distingue explicitement trois catégories : `observed`, `inferred` et `not_demonstrated`.
- Tout échec de précondition critique retourne `status: "FAIL_CLOSED"` et un code de sortie non nul (`1`).

## Scellement SHA-256 K3 (`INTEGRITY.json`)

Cinq manifestes SHA-256 indépendants scellent les octets exacts sur disque :

- `plus_core/INTEGRITY.json`
- `supela_config/INTEGRITY.json`
- `supela_bench/INTEGRITY.json`
- `supela_cert/INTEGRITY.json`
- `supela_omega/INTEGRITY.json`

Toute modification d'un fichier listé dans l'un de ces manifestes impose la mise à jour immédiate des empreintes SHA-256 correspondantes et la vérification via `python -m supela_cert.k3_audit`.

## Séparation des Versions Python (Supela vs Serena)

- **Socle Supela** (`pyproject.toml`) : compatible Python `>=3.11` (testé jusqu'à `3.15` / `cp315`). `h5py` et `pyEOF`/`rpy2` sont isolés hors des dépendances cœur ; `data/temperature.nc` (`CDF-2`) est lu via `xarray` + `scipy`.
- **Serena MCP / `Arborescence`** (`oraios/serena`) : requiert `>=3.11, <3.15`. Exécuter ou installer Serena avec Python `3.13` épinglé (`uv tool install -p 3.13 ...` ou `uvx --python 3.13 ...`).

## Confinement Zero-Bash et Hygiène des Secrets

- `execute_shell_command` est exclu dans `.serena/project.yml` et `activation_command` reste vide.
- Le dépôt utilise exclusivement `language_backend: "LSP"` (`0$` FOSS, 29 outils exposés). Un basculement vers `JetBrains` (53 outils, plugin payant) se fait uniquement en local hors dépôt (`.serena/project.local.yml` ou `~/.serena/serena_config.yml`).
- Aucun `auth_secret`, aucune clé API et aucun identifiant en clair (`user:password@`) ne doivent figurer dans le dépôt.
- Le tableau de bord Serena reste lié exclusivement au loopback (`127.0.0.1` / `localhost`).
- `[tool.uv]` active `native-tls = true` pour hériter des certificats racines système sans désactiver TLS.
