# Suite Opérationnelle Supela‑K3‑Ω Premium — Guide Tri‑Axial & Outillage Complet

Ce document décrit l'orchestration opérationnelle complète de **Supela‑K3‑Ω Premium** (`supela_omega.premium_ops`), reliant les trois axes canoniques, la loi mathématique unifiée, le confinement Serena MCP et l'outillage Windows/Linux.

## 1. Architecture Tri‑Axiale Opérationnelle

| Axe | Symbole | Socle exécutable | Rôle fail‑closed |
| --- | --- | --- | --- |
| **VR‑Terre** | $T$ | `supela_cert.k3_audit`, `supela_omega.validator`, `generate_local_sbom` | Vérifie les 5 manifestes SHA‑256 K3, l'absence d'`Admitted.` en Coq et le SBOM local |
| **VR‑Mer** | $P(t)$ | `supela_cert.gates`, `anti_artex`, `serena_bridge`, `emergence` | Exécute les portes temps réel/Purdue/MLS/IAM, la défense Anti‑Artex, le confinement Zero‑Bash et le diff Git lecture seule |
| **VR‑Ciel** | $C$ | `supela_omega.passport`, `net_zero_cost`, `iac/`, `AVIS_TECHNIQUE_ET_LIGHTHOUSE.md` | Génère le Passeport 10 normes, le Certificat QR, la stack réseau `0 $` et les manifestes IaC |

## 2. Loi Mathématique Unifiée et Seuils ISO 19011:2026

$$P_{\text{Supela}}(t) = \Gamma_{\text{Nano}} \cdot \frac{T + C}{2\,(1 + \bar{\Delta} + k\,\sigma_{\Delta})}, \qquad \Gamma_{\text{Nano}} = \prod_{j=1}^{m} \mathbf{1}\!\left[\Delta_{\text{nano}, j} = 0\right]$$

| Échelle | $\Delta_{\max}$ | Action si dépassé | Ancrage ISO 19011:2026 |
| --- | --- | --- | --- |
| **Macro** | `0.10` | `FREEZE_INSTITUTIONAL_AUDIT_ISO19011` | Clauses 5 & 6 — Gestion par les risques et gel institutionnel |
| **Méso** | `0.20` | `SUSPEND_HUMAN_ARBITRATION` | Clause 7 — Compétence numérique, impartialité et arbitrage humain |
| **Micro** | `0.30` | `FRACTAL_DESCENT_PHASE_A_TO_B` | Lieux virtuels — Descente fractale sur dépôts, CI et environnements distants |
| **Nano / Pico** | `0.00` | `FAIL_CLOSED_CRYPTOGRAPHIC_SEAL_BROKEN` | Fiabilité des preuves numériques — Tolérance nulle et scellement SHA‑256 |

## 3. Catalogue Complet des Outils CLI & Scripts

### Commandes Python (`pyproject.toml`)

```powershell
uv run supela-premium --mode audit
uv run supela-premium --mode audit --standalone
uv run supela-premium --mode markdown
uv run supela-premium --mode tooling
uv run supela-premium --mode law --scale NANO_PICO --terre 1.0 --ciel 1.0 --turbulences 0.0 --nano-deltas 0.0
uv run supela-premium --mode export --output-dir C:\temp\supela_bundle
uv run supela-k3-audit --strict-git-index
uv run supela-serena --mode validate
uv run supela-passport --format birth-cert
```

### Scripts PowerShell Windows & Bash Linux

- [`supela_omega/scripts/supela_premium_ops.ps1`](../scripts/supela_premium_ops.ps1) : lanceur unifié Windows (`Audit`, `Markdown`, `Law`, `Tooling`, `PublishCheck`, `Export -Apply -OutputDir <dir>`).
- [`supela_omega/scripts/supela_startup.ps1`](../scripts/supela_startup.ps1) : intégration additive au démarrage de session Windows (`-Action Status`, `-Action RunOnce`, `-Action Install -Apply`, `-Action Uninstall -Apply`), exécutant l'audit Supela sans toucher aux autres programmes déjà configurés au démarrage (mode `-DryRun` par défaut, support de `-Standalone` sans Serena).
- [`publish_supela_local.ps1`](../../publish_supela_local.ps1) : publication locale non destructive (refuse `main`/`master` et nettoie `.venv_pca`).
- [`supela_config/supela_diag.ps1`](../../supela_config/supela_diag.ps1) et [`supela_config/supela_secrets.ps1`](../../supela_config/supela_secrets.ps1) : diagnostic TLS/proxy sans secret et coffre DPAPI hors dépôt.
- [`supela_omega/scripts/install_supela_security_stack.sh`](../scripts/install_supela_security_stack.sh) et [`supela_omega/scripts/supela_omega_init.sh`](../scripts/supela_omega_init.sh) : déploiement Linux durci (`--dry-run` par défaut, `--apply` explicite requis).

## 4. Conformité Règle 4 (Observé / Inféré / Non démontré)

- **Observé :** exécution stdlib‑only de `evaluate_tri_axial_premium`, export scellé `BUNDLE_MANIFEST.sha256.json` et inventaire complet de l'outillage.
- **Inféré :** cohérence de bout en bout entre preuve formelle Coq, portes déterministes OT/Gov/Mil, confinement Serena MCP et conformité logicielle ISO 19011:2026.
- **Non démontré :** preuves matérielles (`TPM 2.0`, `HSM`, `PUF`, `Data Diode`, `PREEMPT_RT` `< 1 ms`), exécution réelle `--apply` sous Linux/Kubernetes et audit tierce partie Niveau 3.
