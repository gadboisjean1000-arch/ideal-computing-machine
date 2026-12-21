# Architecture Certifiable EaaS / Supela‑K3‑Ω — Cartographie, Feuille de Route, CCTP & RTM

Document de référence technique et d'assurance conformité du module [`supela_cert`](README.md), aligné sur [`VALIDATEURS.md`](../VALIDATEURS.md), [`Supela_Omega_Integration_Protocol.md`](../Supela_Omega_Integration_Protocol.md) et la Règle 4 du [`Document_Maitre.md`](../Document_Maitre.md).

> [!IMPORTANT]
> Ce document formalise l'architecture cible, les portes logicielles déterministes (`supela_cert.gates`), le CCTP fournisseur (`PROJET-OT-SEC-2026`) et la matrice RTM. **Aucune certification matérielle ou réglementaire tierce partie n'est déclarée acquise sans preuves d'audit et mesures sur matériel cible** (voir §7 Observé / Inféré / Non démontré).

---

## 1. Cartographie des exigences par secteur

Référentiel transversal d'audit : **ISO 19011:2026** (*Guidelines for auditing management systems*).

| Secteur | Priorité | Exigences fonctionnelles clés | Garanties matérielles & formelles | Cadres & normes |
| --- | --- | --- | --- | --- |
| **Industriel (OT / ICS)** | Disponibilité & Intégrité temps réel (`< 1 ms`) | Hardening PLC/RTU/HMI, Zones & Conduits IEC 62443, IDS/IPS OT + SIEM, correctifs sans arrêt critique | Équipements durcis, Secure Boot, TPM 2.0 / TEE, Data Diodes optiques, preuve `cyclictest` (`< 1 ms`, jitter `< 10 µs`) | IEC 62443 (2-1, 3-3, 4-2), NIST SP 800-82, NIS2, RGPD, ISO 19011:2026 |
| **Gouvernemental** | Souveraineté & Non-répudiation | Hébergement national, chiffrement bout-en-bout, RBAC/ABAC + MFA forte, logs immuables WORM | HSM certifiés nationaux (ex. ANSSI), attestation formelle, provenance & SBOM signé | ANSSI, CJIS, BSI, Common Criteria (ISO/IEC 15408), FedRAMP, eIDAS |
| **Militaire / Défense** | Confidentialité MLS & Survie | Mode dégradé / air-gap, Bell‑LaPadula (`Unclassified -> Top Secret`), crypto AES‑256 + NIST PQC | Qualification MIL‑STD‑810/461, protection TEMPEST, HSM zéroïsation, preuves formelles (B-method, TLA+, Coq, Frama‑C) | NATO STANAG / EN 4410, CMMC Level 3+, DoD SRG, Common Criteria EAL4+ à EAL7 |

### Tableau de transition EaaS → Garanties certifiables

| Couche EaaS actuelle | Garantie logicielle existante | Garantie certifiable cible (OT / Gov / Mil) |
| --- | --- | --- |
| **CI/CD Pipeline** | Tests unitaires, linting | Build reproductible, SBOM signé, supply chain vérifiée |
| **Orchestration** | Isolation par conteneurs standard | OS durci (`PREEMPT_RT` / `cgroups v2`), Secure Boot, attestation matérielle TPM |
| **Monitoring** | Logs applicatifs | SIEM industriel, IDS/IPS OT, stockage WORM immuable, détection d'anomalies |
| **Cryptographie** | TLS 1.3, JWT | HSM, TPM 2.0, PKI X.509 OT, chiffrement post-quantique (PQC), classification |
| **Gestion des accès** | OAuth2 / OIDC | RBAC/ABAC, MFA matérielle, cartes à puce, habilitation sectorielle |
| **Déploiement** | Docker / Kubernetes standard | Environnements isolés, Zones & Conduits (IEC 62443), Data Diodes |

---

## 2. Les 5 Piliers techniques & feuille de route de migration

### Les 5 Piliers de certifiabilité

1. **Virtualisation & Conteneurisation Temps Réel (`P1_REALTIME_VIRTUALIZATION`)** : hyperviseur Type 1 ou Linux `PREEMPT_RT`, `cgroups v2` avec affinité CPU dédiée, `HugePages`, passthrough NIC `SR-IOV`, validation `cyclictest` (`< 1 ms` latence, `< 10 µs` jitter moyen).
2. **Pare-feux Industriels & Inspection Profonde (`P2_INDUSTRIAL_FIREWALL_DPI`)** : Zones & Conduits IEC 62443, offloading matériel `ASIC/FPGA` pour DPI sémantique `Modbus TCP` / `Profinet` / `OPC UA`, *allow-listing* strict et politique *failsafe*.
3. **Isolation Physique par Data Diode (`P3_DATA_DIODE_ISOLATION`)** : fibre optique unidirectionnelle (émetteur laser OT → photorécepteur IT sans voie retour) ou passerelle DMZ logique signée numériquement, avec supervision de débit.
4. **Gestion Intégrale des Identités & Accès (`P4_IAM_OT`)** : zéro compte administrateur partagé, MFA matérielle (YubiKey / cartes à puce), identité machine par certificats X.509 signés sur HSM (PKI OT), RBAC + ABAC (fenêtre de maintenance, poste certifié).
5. **Traçabilité Immuable & Conformité Continue (`P5_IMMUTABLE_AUDIT_COMPLIANCE`)** : logs signés à la source sur stockage WORM vers SIEM OT isolé, détection de dérive (*Golden Images*), scanner CVE OT, SBOM signé, Digital Twin de validation et journal *append-only*.

### Feuille de route de migration en 5 étapes (*estimations indicatives*)

| Étape | Nom | Fenêtre indicative | Enveloppe indicative | Livrables clés |
| --- | --- | --- | --- | --- |
| **1** | Confinement & Segmentation Totale (Air-Gap Logic) | 3–6 mois (avec étape 2) | 200k – 500k € (avec matériel) | Carte réseau Purdue / IEC 62443, matrice des conduits, Data Diodes |
| **2** | Intégrité Matérielle (Hardware Root of Trust) | Inclus dans 3–6 mois | Inclus dans 200k – 500k € | Architecture PKI OT & HSM, attestation Secure Boot / TPM 2.0 / PUF |
| **3** | Preuves Formelles & SBOM Signé | 6–12 mois | 500k – 1M €+ | SBOM signé, preuves formelles (`TLA+`, `Coq`, `Frama-C`), dossier Common Criteria |
| **4** | Supply Chain Sécurisée (DevSecOps Certifié) | 1–2 mois (init & doc) | 50k – 100k € | Environnements de build isolés, certificats de signature, logs de build immuables |
| **5** | Conformité Réglementaire Continue (ISO 19011:2026) | Continu (revues trim./ann.) | 100k – 200k €/an | Audit continu automatisé, RSSI dédié, exercices PRA (`RTO <= 15 min`), audits tiers |

### Feuille de route opérationnelle OT / IEC 62443 (12 mois)

- **Phase 1 — Audit & Cartographie (Mois 1–2)** : inventaire complet PLC/HMI/serveurs, matrice des flux et SBOM initial.
- **Phase 2 — Segmentation & Durcissement (Mois 3–6)** : Zones & Conduits, pare-feux DPI, durcissement HMI/SCADA et blocage USB.
- **Phase 3 — Intégration EaaS Sécurisée (Mois 7–9)** : déploiement EaaS en supervision (Niveau 3.5), certificats OPC UA, pentests internes et vérification de non-impact temps réel.
- **Phase 4 — Certification & Audit (Mois 10–12)** : audit tierce partie accréditée (`IEC 62443-3-3` / `4-2`) et plan de remédiation.

---

## 3. Diagramme d'architecture logique (Purdue / IEC 62443)

```mermaid
flowchart TD
    subgraph L4["Niveau 4 : Enterprise (IT)"]
        ERP["ERP / MES"]
        SIEM_SI["SIEM Centralise"]
        User["Utilisateurs IT / Ingenieurs (MFA + Smart Card)"]
    end

    subgraph DMZ["DMZ OT (Zone de Demilitarisation)"]
        Diode["Data Diode Optique Unidirectionnelle (OT -> IT)"]
        Gateway["Passerelle Bastion / Proxy Industriel"]
        PKI["PKI / Autorite de Certificats X.509 OT"]
    end

    subgraph L35["Niveau 3.5 : Supervision (Zone A)"]
        HMI["HMI / Stations de Supervision Durcies"]
        AppServer["Serveurs EaaS (Hyperviseur / Noyau PREEMPT_RT)"]
        Container["Conteneurs EaaS (cgroups v2 CPU dedie + SR-IOV)"]
        DB["Base Historienne"]
    end

    subgraph L3["Niveau 3 : Production (Zone B)"]
        Firewall1["Pare-feu Industriel DPI (ASIC/FPGA Modbus/Profinet/OPC UA)"]
        PLC["PLC / RTU"]
        SCADA["Serveur SCADA"]
    end

    subgraph L2["Niveau 2 : Fieldbus (Conduit Critique)"]
        Sensors["Capteurs / Actionneurs (< 1 ms)"]
    end

    subgraph Trust["Infrastructure de Confiance (Hardware Root of Trust)"]
        HSM["HSM Certifie (Cles & Signature)"]
        TPM["TPM 2.0 (Secure Boot & Attestation)"]
        WORM["Stockage WORM (Logs Immuables)"]
    end

    User --> Gateway
    ERP --> Gateway
    Gateway --> HMI
    HMI --> Firewall1
    AppServer --> Firewall1
    Container --> AppServer
    Firewall1 --> PLC
    Firewall1 --> SCADA
    PLC --> Sensors

    AppServer --> Diode
    Diode --> SIEM_SI

    HMI -.-> PKI
    AppServer -.-> PKI
    PKI -.-> HSM
    Container -.-> TPM
    AppServer --> WORM
    Container --> WORM
```

---

## 4. Cahier des Charges Technique Fournisseur (CCTP — `PROJET-OT-SEC-2026`)

> Générable automatiquement via `python -m supela_cert.exporter --format cctp`.

### 4.1 Périmètre et exigences non-négociables

- **Temps réel strict** : latence bout-en-bout `< 1.0 ms`, jitter moyen `< 10 µs` (`PREEMPT_RT` ou hyperviseur temps réel + `cgroups v2` + affinité CPU).
- **Disponibilité & Résilience** : disponibilité cible `99.999%`, temps de reprise `RTO <= 15 minutes`.
- **Segmentation réseau** : Zones & Conduits IEC 62443, zéro pont direct `L4 Enterprise -> L3 Production / L2 Fieldbus`, pare-feu DPI `Modbus TCP / Profinet / OPC UA` et Data Diode OT → IT.
- **Confiance & Identité** : Secure Boot complet, TPM 2.0 / HSM, PKI X.509 OT, MFA matérielle, RBAC/ABAC strict, zéro compte administrateur partagé.
- **Traçabilité & Supply Chain** : logs signés à la source sur stockage WORM vers SIEM isolé, SBOM signé par version livrée.

### 4.2 Livrables attendus

1. Architecture Technique Détaillée (flux Purdue, Zones & Conduits, haute disponibilité).
2. Rapport de tests de pénétration par tiers indépendant (couches logicielles et matérielles).
3. Preuves de conformité `IEC 62443-4-2` (composants) et `IEC 62443-3-3` (système).
4. Guide de déploiement sécurisé, durcissement et procédures de maintenance hors-ligne.
5. Plan de formation et preuves d'habilitation / compétence des équipes OT et sécurité.

### 4.3 Exigences de formation & habilitation

- Hygiène cyber OT pour opérateurs et automaticiens (interdiction des clés USB inconnues, gestion des supports amovibles).
- Administration de la PKI OT, cycle de vie des certificats X.509 machines, MFA matérielle et politiques RBAC/ABAC.
- Exercices périodiques de réponse à incident et reprise d'activité (PRA/DRP, cible `RTO <= 15 min`).
- Trace d'audit obligatoire : feuilles de présence signées et attestations de compétence pour audit **ISO 19011:2026**.

### 4.4 Critères de réception (FAT / SAT)

- **FAT/SAT Temps Réel** : rapport `cyclictest` sous charge critique prouvant latence `< 1 ms` et jitter moyen `< 10 µs`.
- **FAT/SAT Réseau Purdue** : validation *zero-bypass* bloquant tout flux direct `L4 Enterprise -> L3 Production / L2 Fieldbus`.
- **FAT/SAT Data Diode** : vérification physique unidirectionnelle (fibre optique / zéro voie retour) et signature DMZ.
- **FAT/SAT IAM & Logs** : rejet des comptes admin partagés, vérification MFA/X.509, immuabilité WORM et transfert SIEM.
- **Supply Chain & Sécurité** : SBOM signé livré avec 0 CVE critique non atténuée et rapport pentest tiers clos.
- **Résilience & PRA** : exercice de bascule prouvant disponibilité cible `99.999%` et `RTO <= 15 minutes`.

### 4.5 Critères d'évaluation des offres (`Total = 100%`)

| Critère | Poids | Description |
| --- | --- | --- |
| Conformité Normative | 30% | Preuve de conformité IEC 62443, Common Criteria, NIST, ISO 19011:2026 |
| Performance Temps Réel | 25% | Résultats de benchmarks `cyclictest` de latence et de jitter |
| Sécurité Intrinsèque | 25% | Architecture de confiance (HSM, TPM 2.0, Secure Boot, Data Diodes) |
| Expérience Sectorielle | 10% | Références vérifiables dans les milieux OT, Gouvernement ou Défense |
| Coût Total de Possession (TCO) | 10% | Coût complet sur 5 ans (licences, matériel, maintenance, formation) |

---

## 5. Matrice de Traçabilité des Exigences & Tests (RTM)

> Générable directement depuis [`cert_profile.toml`](cert_profile.toml) via `python -m supela_cert.exporter --format rtm`.

| ID | Secteur | Pilier | Norme | Exigence | Vérification | Statut preuve | Référence test |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `REQ-OT-RT-01` | `ot_ics` | `P1_REALTIME_VIRTUALIZATION` | IEC 62443-4-2 / Temps Réel | Déterminisme temps réel (`< 1 ms`, `< 10 µs`) | `evaluate_realtime_budget` + `cyclictest` FAT/SAT | `SPECIFIED_SOFTWARE_GATE` | `test_realtime_budget_gate` |
| `REQ-OT-NET-01` | `ot_ics` | `P2_INDUSTRIAL_FIREWALL_DPI` | IEC 62443-2-1 / 3-3 | Segmentation Purdue & DPI Modbus/Profinet/OPC UA | `evaluate_purdue_conduit` + audit DPI ASIC/FPGA | `SPECIFIED_SOFTWARE_GATE` | `test_purdue_conduit_and_data_diode_gate` |
| `REQ-OT-DIODE-01` | `ot_ics` | `P3_DATA_DIODE_ISOLATION` | IEC 62443-3-3 | Étanchéité unidirectionnelle OT → IT | `evaluate_purdue_conduit` + audit fibre optique | `SPECIFIED_SOFTWARE_GATE` | `test_purdue_conduit_and_data_diode_gate` |
| `REQ-OT-IAM-01` | `ot_ics` | `P4_IAM_OT` | IEC 62443-4-2 / NIST SP 800-53 | MFA, X.509, RBAC/ABAC, zéro admin partagé | `evaluate_iam_ot_access` + audit PKI/HSM | `SPECIFIED_SOFTWARE_GATE` | `test_iam_ot_access_gate` |
| `REQ-OT-LOG-01` | `ot_ics` | `P5_IMMUTABLE_AUDIT_COMPLIANCE` | IEC 62443-3-3 / ISO 27001 / NIS2 | Logs signés, stockage WORM et SIEM OT | Invariant TOML + test WORM SAT | `NOT_DEMONSTRATED_HARDWARE` | `test_validate_supela_cert_passes_with_integrity` |
| `REQ-OT-TWIN-01` | `ot_ics` | `P5_IMMUTABLE_AUDIT_COMPLIANCE` | IEC 62443-2-1 / PRA | Digital Twin patch validation (`RTO <= 15 min`) | Invariant `max_rto_minutes` + exercice PRA | `NOT_DEMONSTRATED_HARDWARE` | `test_local_sbom_and_exporters` |
| `REQ-GOV-SOV-01` | `government` | `P3_DATA_DIODE_ISOLATION` | ANSSI / FedRAMP / eIDAS / RGPD | Souveraineté hébergement & non-répudiation | Revue CCTP + audit souverain | `NOT_DEMONSTRATED_HARDWARE` | `test_local_sbom_and_exporters` |
| `REQ-GOV-HSM-01` | `government` | `P4_IAM_OT` | ANSSI / Common Criteria EAL4+ | Root of Trust TPM 2.0, Secure Boot, HSM qualifié | Invariant TOML + attestation cible | `NOT_DEMONSTRATED_HARDWARE` | `test_validate_supela_cert_passes_with_integrity` |
| `REQ-DEF-MLS-01` | `defense` | `P4_IAM_OT` | NATO STANAG / Bell-LaPadula | Isolation multi-niveaux (`Unclassified -> Top Secret`) | `evaluate_bell_lapadula` + éval CC | `SPECIFIED_SOFTWARE_GATE` | `test_bell_lapadula_mls_gate` |
| `REQ-DEF-PQC-01` | `defense` | `P3_DATA_DIODE_ISOLATION` | NIST PQC / MIL-STD-810/461 / TEMPEST | PQC, mode dégradé air-gap, blindage EM | Qualification laboratoire MIL-STD/TEMPEST | `NOT_DEMONSTRATED_HARDWARE` | `test_local_sbom_and_exporters` |
| `REQ-DEF-FORMAL-01` | `defense` | `P5_IMMUTABLE_AUDIT_COMPLIANCE` | Common Criteria EAL4+ à EAL7 / CMMC 3+ | Vérification formelle (`B`, `TLA+`, `Coq`, `Frama-C`) | Preuves formelles & évaluation EAL7 | `NOT_DEMONSTRATED_HARDWARE` | `test_validate_supela_cert_passes_with_integrity` |
| `REQ-SUP-SBOM-01` | `ot_ics` | `P5_IMMUTABLE_AUDIT_COMPLIANCE` | IEC 62443-4-1 / DevSecOps | Build reproductible & SBOM scellé SHA-256 | `generate_local_sbom` + signature release | `SPECIFIED_SOFTWARE_GATE` | `test_local_sbom_and_exporters` |
| `REQ-AUD-19011-01` | `government` | `P5_IMMUTABLE_AUDIT_COMPLIANCE` | ISO 19011:2026 | Auditabilité stricte Observé / Inféré / Non démontré | `validate_supela_cert` + `build_audit_package` | `SPECIFIED_SOFTWARE_GATE` | `test_validate_supela_cert_passes_with_integrity` |

---

## 6. Conformité Règle 4 & Séparation Observé / Inféré / Non démontré

- **Statut** : `DRAFT`
- **Contexte temporel** : `2026-12-05T00:00:00Z`
- **Conditions de révision** : évolution normative (`IEC 62443`, `ISO 19011:2026`, `ANSSI`, `NIST PQC`, `CMMC`, `ISO/IEC 15408`), acquisition matérielle (`TPM 2.0`, `HSM`, `Data Diode`, `PREEMPT_RT`) et campagnes `cyclictest` / pentest.
- **Mode d'archivage** : `local-git-sha256-k3` ([`INTEGRITY.json`](INTEGRITY.json)).
- **Observé** : profil TOML validé, portes logicielles fail-closed exécutables, SBOM local scellé SHA-256, tests unitaires passants.
- **Inféré** : cohérence structurelle avec le modèle Purdue / IEC 62443 et les grilles d'appel d'offres CCTP ; estimations budgétaires et calendaires fournies à titre purement indicatif.
- **Non démontré** : toute attestation matérielle réelle (`TPM`, `HSM`, `Secure Boot`, `PUF`), mesures temps réel `cyclictest` sur noyau `PREEMPT_RT`, audit physique de Data Diode optique, preuves formelles `EAL7` / `TLA+`, signature pair-à-pair Phase 3 et notarisation Niveau 3.
