# Matrice de Conformité Stratégique Supela : Présent & Futur Anticipé

Alignement du cadre **Supela-K3-Ω** sur les référentiels en vigueur (**2024–2026**) et émergents (**2027–2030+**), conforme à [`VALIDATEURS.md`](../../VALIDATEURS.md) et la Règle 4.

## 1. Matrice Présent (2024–2026) vs Futur (2027–2030+)

| Domaine | Standards actuels (2024–2026) | Standards futurs anticipés (2027–2030+) | Cible Supela Omega | Statut actuel dans le dépôt |
| --- | --- | --- | --- | --- |
| **Cryptographie** | NIST SP 800-175B, TLS 1.3, AES-256 | NIST PQC (`FIPS 203` ML-KEM / `FIPS 204` ML-DSA / `FIPS 205` SLH-DSA), crypto-agilité | Stack hybride classique + PQC (`liboqs` + PKI agile) | `SPECIFIED_SOFTWARE_GATE` / Script `--dry-run` |
| **Identité & Auth** | NIST SP 800-63-3, FIDO2/MFA, X.509 | W3C Verifiable Credentials (VC), DID, ZK-Auth | `SPIFFE/SPIRE` + ZKP + MFA/X.509 OT | `SPECIFIED_SOFTWARE_GATE` (`evaluate_iam_ot_access`) |
| **Sécurité matérielle** | Common Criteria (ISO/IEC 15408) EAL4+–EAL7, FIPS 140-3 | ISO/IEC 23822 (PUF), ISO/IEC 24970 (QKD) | PUF matériel + TPM 2.0 + HSM + QKD fibre | `NOT_DEMONSTRATED_HARDWARE` (simulation logicielle uniquement) |
| **Logiciel & Preuves** | ISO/IEC 27034, IEC 62443-4-1/4-2 | Vérification formelle continue, ISO/IEC 23894 (AI Risk), EU AI Act | Spécification Coq ([`supela_access_control.v`](../formal/supela_access_control.v)) + Edge AI déterministe | `SPECIFIED_SOFTWARE_GATE` (Coq source présent ; `coqc` hors-ligne non démontré) |
| **Supply Chain** | ISO/IEC 27036, NIST SSDF, SBOM (SPDX/CycloneDX) | Digital Product Passport (UE), provenance W3C, registres immuables | `generate_local_sbom` + Sigstore Cosign / Rekor | `SPECIFIED_SOFTWARE_GATE` (SBOM local SHA-256 ; Cosign/CVE hors-ligne) |
| **Réseau & OT** | IEC 62443-3-3, NIST SP 800-82, NIS2 | eBPF natif noyau, segmentation dynamique, 5G-Adv / 6G | `Cilium` eBPF ([`cilium_zero_trust.yaml`](../iac/cilium_zero_trust.yaml)) + Purdue + Data Diode | `SPECIFIED_SOFTWARE_GATE` (`evaluate_purdue_conduit`) |

## 2. Exigences CCTP « Supela Velocity » & « Conformité Future »

### Clauses Velocity (anticipation & réactivité)

- **VIT-01 (Crypto-Agilité immédiate)** : capacité à basculer d'un algorithme classique à un algorithme PQC (`FIPS 203/204/205`) en moins de 24 h via configuration PKI centralisée sans interruption critique.
- **VIT-02 (Vérification formelle continue)** : exécution automatique des preuves Coq/Isabelle dans le pipeline CI/CD avant déploiement de tout module critique.
- **VIT-03 (Détection & réponse `< 1 ms`)** : boucle de confinement eBPF / pare-feu noyau limitant l'isolation d'anomalie sous la milliseconde.

### Clauses Omega & Futur

- **OMEGA-01 (PUF & TPM)** : dérivation de clé HKDF à partir d'un PUF matériel certifié (`ISO/IEC 23822`) lié au TPM/HSM.
- **OMEGA-02 (Preuves formelles signées)** : artefacts Coq/Isabelle signés et archivés sur registre immuable.
- **OMEGA-03 (ZKP)** : authentification inter-nœuds par preuve à connaissance nulle sans fuite d'identité physique.
- **CON-FUT-01 à 04** : crypto-agilité hybride (protection *Harvest Now, Decrypt Later*), traçabilité SBOM + ledger immuable, identité physique non clonable et audit automatisé (`Compliance Passport`).

## 3. Conformité Règle 4 (Observé / Inféré / Non démontré)

- **Statut :** `DRAFT` | **Contexte temporel :** `2026-12-05T00:00:00Z` | **Archivage :** `local-git-sha256-k3`.
- **Observé :** présence des spécifications Coq, des politiques Cilium/Terraform, des portes Python et du générateur [`passport.py`](../passport.py).
- **Inféré :** compatibilité structurelle de ces contrôles avec les trajectoires NIST PQC, EU CRA, NIS2 et IEC 62443.
- **Non démontré :** exécution du compilateur `coqc`, intégration matérielle PUF/QKD/HSM, tests de latence `< 1 ms` sous eBPF/PREEMPT_RT et certification officielle par laboratoire accrédité.
