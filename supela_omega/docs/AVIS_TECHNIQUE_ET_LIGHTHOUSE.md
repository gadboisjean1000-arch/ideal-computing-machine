# Avis Technique (`SUP-ADV-2026-01`), Boucle Omega & Plan Pilote Lighthouse

Document de présentation institutionnelle et de déploiement pilote **Supela-K3-Ω**, aligné sur [`VALIDATEURS.md`](../../VALIDATEURS.md) et la Règle 4.

## 1. Avis Technique : Supela comme socle d'assurance critique

- **Référence :** `SUP-ADV-2026-01` | **Date :** `2026-12-05` | **Statut Règle 4 :** `DRAFT`
- **Constats :** les infrastructures critiques font face à l'obsolescence cryptographique (*Harvest Now, Decrypt Later*), à la lenteur des audits manuels et au risque d'altération matérielle/supply chain.
- **Approche *Trust by Math* :** combinaison d'un ancrage matériel (`TPM 2.0 / HSM / PUF`), de spécifications formelles ([`supela_access_control.v`](../formal/supela_access_control.v)), d'une isolation noyau/réseau (`Cilium eBPF` / Purdue / Data Diode) et d'une auditabilité automatisée ([`passport.py`](../passport.py) & [`k3_audit.py`](../../supela_cert/k3_audit.py)).

## 2. Boucle de Confiance Supela Omega (`sequenceDiagram`)

```mermaid
sequenceDiagram
    participant HW as "Silicium (PUF / TPM 2.0)"
    participant Coq as "Preuve Formelle (Coq + CI)"
    participant Ledger as "Registre Immuable (K3 / Rekor)"
    participant Gate as "Serveur Central / Verifier"
    participant eBPF as "Noyau OT (Cilium eBPF)"

    HW->>HW: "Challenge-Response physique + HKDF"
    Coq->>Ledger: "Publication preuve Coq + SBOM signe"
    HW->>Gate: "Attestation ZKP + hash preuve Coq"
    Gate->>Ledger: "Verification empreinte Coq & SBOM"
    Ledger-->>Gate: "Preuve valide"
    Gate-->>eBPF: "Cle session hybride PQC + politiques"
    eBPF->>eBPF: "Application default-deny & monitoring temps reel"
```

## 3. Plan Pilote « Lighthouse Project » (30 jours — Risque Maîtrisé)

### Cibles prioritaires

1. **Opérateur d'Énergie Régional (Smart Grid)** *(cible recommandée #1)* : contraintes OT/ICS fortes, pression `NIS 2`, besoin d'isolation sans arrêt de boucle critique.
2. **Laboratoire R&D Pharmaceutique ou Aéronautique** : protection de propriété intellectuelle critique et prévention du clonage serveur.
3. **Hôpital Universitaire (CHU)** : protection contre ransomwares sur plateaux techniques critiques (disponibilité continue).

### Périmètre Minimum Viable Trust (PoC 1 serveur / 1 zone)

- Durcissement et isolation d'un seul serveur de supervision (Niveau 3.5) via politiques `Cilium` / `nftables` *default-deny*.
- Collecte et vérification K3 automatisée via `python -m supela_cert.k3_audit` et `python -m supela_omega.passport --format markdown`.
- Génération du **Certificat de Naissance Mathématique** (`python -m supela_omega.passport --format birth-cert`) scellant l'empreinte Coq, l'audit K3 et le SBOM.

## 4. Plan d'Exécution 48 Heures (Lancement)

- **H0–H2 :** enregistrement du domaine et mise en ligne d'une page statique sobre (*Supela Standards Board*).
- **H2–H12 :** finalisation du livre blanc de 5 pages basé sur [`SUPELA_FOUNDATION_MANIFESTE.md`](SUPELA_FOUNDATION_MANIFESTE.md) et [`SUPELA_COMPLIANCE_MATRIX_PRESENT_FUTURE.md`](SUPELA_COMPLIANCE_MATRIX_PRESENT_FUTURE.md).
- **H12–H24 :** sélection d'un seul partenaire intégrateur ou opérateur cible et préparation du PoC reproductible.
- **H24–H48 :** prise de contact directe avec présentation du Passeport de Conformité et proposition de pilote 30 jours.

## 5. Conformité Règle 4 (Observé / Inféré / Non démontré)

- **Observé :** scripts durcis en mode `--dry-run`, spécification Coq sans `Admitted`, manifestes IaC et générateur de passeport opérationnels.
- **Inféré :** réduction de la charge d'audit documentaire grâce à la génération automatisée des preuves logicielles.
- **Non démontré :** déploiement pilote réel chez un partenaire tiers, benchmarks comparatifs de latence sur cible physique et validation laboratoire PUF/ZKP/QKD.
