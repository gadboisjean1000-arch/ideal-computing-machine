# Architecture Canonique — Supela-K3-Ω

Ce document mémoire décrit l'architecture souveraine de `supela-k3-workspace` pour les agents MCP Serena. Le point d'entrée canonique reste [`Document_Maitre.md`](../../Document_Maitre.md).

## Modèle Tri-Axial (Noyau-Ω-Unifié)

| Axe | Symbole | Rôle canonique |
| --- | --- | --- |
| **VR-Terre** | $T$ | Ancrage phénoménologique et historique certifié (inventaire local, empreintes SHA-256 K3) |
| **VR-Mer** | $P(t)$ | Turbulence bornée du présent (observations bornées, télémétrie, rédaction sans fuite) |
| **VR-Ciel** | $C$ | Projection cosmologique cohérente (gouvernance fail-closed, IaC, Coq, passeports) |

L'union dynamique converge dans le **Noyau-Ω-Unifié** : $\Omega\text{-Union} = T \oplus P(t) \oplus C$.

## Modules Python et Scripts du Dépôt

| Composant | Rôle principal |
| --- | --- |
| `core` | Moteur axial terrestre stabilisé (`earth_axis.py`, `engine.py`) |
| `plus_core` | Orchestrateur multi-IA isolé (graphes, coûts, gates, loi sémantique) |
| `supela_config` | Outillage Zero-Trust réseau `0$`, TLS, Mistral Vibe, Python 3.15 et pont Serena MCP |
| `supela_bench` | Benchmark Harbor et adaptateur Mistral |
| `supela_cert` | Portes fail-closed, CCTP/RTM, SBOM, anti-Artex, émergence et audit unifié K3 |
| `supela_omega` | Scripts Bash durcis (`--dry-run` par défaut), preuves Coq sans `Admitted`, IaC Cilium/Terraform et Compliance Passport |
| `nena_v0_4_0/nena_core` | Référence NENA v0.4.0 |
| `run_eof.py`, `run_eof_pca_netcdf.py`, `run_eof_varimax_netcdf.py` | Scripts scientifiques EOF/PCA/Varimax sur `data/temperature.nc` (`CDF-2`) |

## Cartographie Multi-Dépôts

| Dépôt | Visibilité | Rôle dans l'écosystème |
| --- | --- | --- |
| `supela-k3-workspace` | `PRIVATE` | Coffre complet local, R&D et socle K3-Ω |
| `Supela-K3-Omega` | `PUBLIC` | Monolithe formel et porte CTO 3 secteurs |
| `supela-aims-audit` | `PUBLIC` | Pack audit ISO/IEC 42001:2023 et ISO 19011 |
| `omega-zero-4d` | `PUBLIC` | Noyau Ω-ZERO Local-Cloud-4D |
| `sevengate-store` | `PUBLIC` | Vitrine commerciale découplée |
| `Arborescence` | `PUBLIC` | Fork Serena MCP (`gadboisjean1000-arch/Arborescence`) pour navigation AST/LSP/JetBrains confinée |
