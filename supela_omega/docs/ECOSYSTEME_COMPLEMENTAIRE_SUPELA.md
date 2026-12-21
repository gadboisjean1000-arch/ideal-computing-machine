# Écosystème Complémentaire Supela — Architecture Multi-Dépôts (3 Secteurs)

Ce document aligne le socle local **Supela-K3-Ω** (`supela_config`, `supela_bench`, `supela_cert`, `supela_omega`) avec la cartographie officielle des dépôts GitHub de `@gadboisjean1000-arch`.

## 1. Répartition des rôles entre dépôts GitHub

| Dépôt | Visibilité | Rôle principal | Contenu autorisé |
| --- | --- | --- | --- |
| `supela-k3-workspace` | **PRIVATE** | Coffre complet (Âme, R&D privée, clés hors dépôt, audit) | `SOUL_CORE_PROTECTED` + `PRIVATE_SECRET_NEVER_PUBLISH` (`cles-api-centre/`, `supela-k3-omega-premium/`, `.tools/`, etc.) |
| `Supela-K3-Omega` | **PUBLIC** | Monolithe formel & porte CTO 3 secteurs + divulgation | `supela_cto`, OPA 13/13, WORM, Z3 + Coq, `pack-diffusion/` purifié |
| `supela-aims-audit` | **PUBLIC** | Pack audit ISO/IEC 42001:2023 & ISO 19011 | `SoA.json`, `MANIFEST_AIMS.sha256.json`, horodatage RFC 3161, ECDSA P-256 PKI, `test_break_01..05`, Zenodo/ORCID |
| `omega-zero-4d` | **PUBLIC** | Noyau Ω-ZERO Local-Cloud-4D | `Π₀`, Rust, OPA Rego v1, schémas JSON Draft 2020-12, GRPO, GitHub Pages |
| `sevengate-store` | **PUBLIC** | Vitrine commerciale découplée | Frontend & déploiement Cloudflare / Railway / Vercel (découplé des preuves K3) |
| `Arborescence` | **PUBLIC** | Fork Serena MCP (`oraios/serena`) | Navigation AST/LSP/JetBrains confinée Zero-Bash, mémoires `.serena/memories/`, pont `supela_config.serena_bridge` |

## 2. Complémentarité par secteur

| Secteur | Briques publiques complémentaires | Frontière privée (`supela-k3-workspace`) |
| --- | --- | --- |
| **OT / ICS (`IEC 62443`, `NIST 800-82`, `NIS2`)** | `Supela-K3-Omega` (Purdue, Data Diode, budget `< 1 ms`, IAM OT, OPA 13/13) + `omega-zero-4d` (Rust/Rego v1) | R&D CUDA, télémétrie interne, `.tools/` locaux (`PRIVATE_SECRET_NEVER_PUBLISH`) |
| **Gouvernement & Régulateurs (`ANSSI`, `ISO 27001/42001/19011`, `DORA`, `CPMI-IOSCO`)** | `supela-aims-audit` (RFC 3161, PKI, `SoA.json`, Zenodo/ORCID) + `Supela-K3-Omega` (matrices ISO 27001 / SWIFT CSP / FATF R.16, A12) | Clés API, logs bruts, quarantaine (`PRIVATE_SECRET_NEVER_PUBLISH`) |
| **Militaire / Défense (`NATO STANAG`, `MIL-STD`, `CMMC`, `DGA`, `NIST PQC`)** | `Supela-K3-Omega` (Bell‑LaPadula MLS, `IC-001..IC-005` FIPS 203/204/205, Z3 + Coq) + `omega-zero-4d` (machine 4D) | Coffre IP propriétaire (`supela-k3-omega-premium/`) et dette GPG `DETTE-01` retenue |

## 3. Flux de promotion sûr (zéro force-push)

1. Validation locale et sur Codespace (`Z3 SMT`, `coqc`, `k3_audit`, `disclosure_gate --verify` avec `0` secret).
2. Sauvegarde privée vers `supela-k3-workspace` (`feat/supela-local-omega-unification` ou `feat/supela-cto-unified-3-sectors`) sans `-f`.
3. Promotion publique uniquement par **Draft PR** (`pack-diffusion/publish_to_supela_k3_omega.sh --apply`) vers `Supela-K3-Omega`.
