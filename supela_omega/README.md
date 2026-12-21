# Supela Omega — Scripts Durcis, Preuves Coq, IaC & Compliance Passport

Module d'opérationnalisation et de projection normative **Supela-K3-Ω** complétant [`supela_config`](../supela_config/README.md) et [`supela_cert`](../supela_cert/README.md), conformément à [`VALIDATEURS.md`](../VALIDATEURS.md) et à la Règle 4 du [`Document_Maitre.md`](../Document_Maitre.md).

## Contenu du module

- **Scripts Bash durcis (`--dry-run` par défaut, `--apply` explicite requis)** :
  - [`scripts/install_supela_security_stack.sh`](scripts/install_supela_security_stack.sh) : installation stack 0 \$ (`step-ca`, `WireGuard`, `nftables`, `Suricata`, `Caddy`, `CoreDNS`, `Trivy`, `Syft`, `Grype`, `Gitleaks`, `Cosign`, `Wazuh`, relais `socat`+`curl --tlsv1.3`) sans mot de passe en dur.
  - [`scripts/supela_omega_init.sh`](scripts/supela_omega_init.sh) : préparation `liboqs` (`cmake`), simulation logicielle PUF explicitement étiquetée, règles `nftables` et rapport honnête `Observed / Inferred / Not Demonstrated`.
- **Spécification formelle Coq (zéro `Admitted`)** :
  - [`formal/supela_access_control.v`](formal/supela_access_control.v) : 5 théorèmes complets prouvés par `Qed.` (contrôle d'accès IAM OT + modèle Bell‑LaPadula *No Read Up / No Write Down*).
- **Infrastructure as Code (Zero-Trust & GitOps)** :
  - [`iac/cilium_zero_trust.yaml`](iac/cilium_zero_trust.yaml) : politiques `CiliumNetworkPolicy` (*default-deny*, OPC UA `4840`, télémétrie DMZ `8443`).
  - [`iac/main.tf`](iac/main.tf) : déploiement Terraform `Helm` pour `Cilium` (Hubble), `step-ca` et `SPIRE`.
- **Documentation stratégique & conformité** :
  - [`docs/SUPELA_FOUNDATION_MANIFESTE.md`](docs/SUPELA_FOUNDATION_MANIFESTE.md)
  - [`docs/SUPELA_COMPLIANCE_MATRIX_PRESENT_FUTURE.md`](docs/SUPELA_COMPLIANCE_MATRIX_PRESENT_FUTURE.md)
  - [`docs/AVIS_TECHNIQUE_ET_LIGHTHOUSE.md`](docs/AVIS_TECHNIQUE_ET_LIGHTHOUSE.md)
- **Outillage Python & Audit** :
  - [`validator.py`](validator.py) (`python -m supela_omega.validator`)
  - [`passport.py`](passport.py) (`python -m supela_omega.passport --format markdown | birth-cert | json`)
  - [`premium_ops.py`](premium_ops.py) (`python -m supela_omega.premium_ops --mode audit | markdown | law | tooling | export`, option `--standalone` sans dépendance Serena)
  - [`zenodo_deposit.py`](zenodo_deposit.py) (`python -m supela_omega.zenodo_deposit --mode validate | pack | upload`, validation ORCID ISO 7064 + archive `.zip` purifiée + `--dry-run`)
  - [`scripts/supela_premium_ops.ps1`](scripts/supela_premium_ops.ps1) & [`scripts/supela_startup.ps1`](scripts/supela_startup.ps1) (lanceur PowerShell et tâche additive de démarrage Windows)
  - [`docs/SUPELA_PREMIUM_TRI_AXIAL.md`](docs/SUPELA_PREMIUM_TRI_AXIAL.md)

## Commandes de référence

```powershell
python -m supela_omega.validator
python -m supela_omega.passport --format markdown
python -m supela_omega.passport --format birth-cert
python -m supela_omega.zenodo_deposit --mode validate
uv run supela-omega-validate
uv run supela-passport --format markdown
uv run supela-premium --mode audit
uv run supela-premium --mode audit --standalone
uv run supela-zenodo --mode validate
```

## Conformité Règle 4 (Observé / Inféré / Non démontré)

- **Statut :** `DRAFT` | **Contexte temporel :** `2026-12-05T00:00:00Z` | **Archivage :** `local-git-sha256-k3` ([`INTEGRITY.json`](INTEGRITY.json)).
- **Observé :** scripts durcis en mode `--dry-run`, 5 théorèmes Coq sans `Admitted`, manifestes IaC, générateur de passeport et empreintes SHA-256 K3.
- **Inféré :** cohérence avec les trajectoires `IEC 62443`, `NIST PQC` (`FIPS 203/204/205`), `EU CRA`, `NIS2` et `ISO 19011:2026`.
- **Non démontré :** exécution `coqc`, déploiement réel `--apply` / Terraform / Cilium sur cible Linux/Kubernetes, PUF silicium physique (`ISO/IEC 23822`), QKD (`ISO/IEC 24970`) et certification tierce partie.
