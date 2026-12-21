# Supela Cert — Certifiabilité Multi-Sectorielle, Portes Fail-Closed & Audit ISO 19011:2026

Module d'assurance et de spécification **Supela-K3-Ω** implémentant la transition d'une architecture logicielle EaaS/Supela vers des exigences certifiables (**Industriel OT/ICS**, **Gouvernement**, **Militaire/Défense**), aligné sur [`VALIDATEURS.md`](../VALIDATEURS.md) et la Règle 4 du [`Document_Maitre.md`](../Document_Maitre.md).

## Correspondance Tri-Axiale Supela-K3-Ω

| Axe | Symbole | Rôle dans `supela_cert` |
| --- | --- | --- |
| **VR-Terre** | $T$ | Inventaire certifié : [`cert_profile.toml`](cert_profile.toml), CCTP/RTM, SBOM local (`generate_local_sbom`) et empreintes SHA-256 K3 ([`INTEGRITY.json`](INTEGRITY.json)) |
| **VR-Mer** | $P(t)$ | Portes déterministes *fail-closed* ([`gates.py`](gates.py)) : budget temps réel (`< 1 ms` / `< 10 µs`), conduits Purdue, Data Diode, Bell‑LaPadula MLS, IAM OT et pondération CCTP |
| **VR-Ciel** | $C$ | Projection cohérente et auditable **ISO 19011:2026** : [`ARCHITECTURE_CCTP_RTM.md`](ARCHITECTURE_CCTP_RTM.md), exports ([`exporter.py`](exporter.py)) et rapport structuré [`validator.py`](validator.py) |

## Commandes de référence

### 1. Valider le module `supela_cert` et son intégrité SHA-256 K3

```powershell
python -m supela_cert.validator
```

### 2. Exporter les livrables CCTP, RTM, Mermaid ou SBOM scellé

```powershell
python -m supela_cert.exporter --format cctp
python -m supela_cert.exporter --format rtm
python -m supela_cert.exporter --format mermaid
python -m supela_cert.exporter --format sbom
python -m supela_cert.exporter --format json
```

### 3. Compiler les émergences Supela et le Bonus de Non-Compromission

```powershell
python -m supela_cert.emergence --format markdown
python -m supela_cert.emergence --format json
python -m supela_cert.exporter --format emergence-md
```

### 4. Audit unifié K3 (4 manifestes SHA-256, réseau 0$, CI & hygiène)

```powershell
python -m supela_cert.k3_audit
```

### 5. Via les points d'entrée `uv` / `pyproject.toml`

```powershell
uv run supela-cert-validate
uv run supela-cert-export --format rtm
uv run supela-emergence --format markdown
uv run supela-k3-audit
```

## Bonus de Non-Compromission ($B_{\text{NC}}$) & Compilation d'Émergences

Implémenté dans [`emergence.py`](emergence.py) sans modifier les équations canoniques du [`Document_Maitre.md`](../Document_Maitre.md) :

$$B_{\text{NC}} = \Gamma_{\text{K3}} \cdot B_{\max} \cdot \left(\prod_{k=1}^{K} d_k\right)^{1/K} \cdot \frac{1 + \eta \, S_{\text{em}}}{1 + \eta}, \qquad S_{\text{em}} = \frac{\sum_{j=1}^{N} w_j \, e_j}{1 + \bar{\Delta} + \sigma_{\Delta}}$$

- **Zéro compromis ($\Gamma_{\text{K3}}$ et moyenne géométrique $D_{\text{NC}}$)** : toute porte *hard* compromise ou toute dimension nulle annule immédiatement $B_{\text{NC}} = 0$ sans compensation possible.
- **6 émergences inter-modules compilées** (`EMG-01` à `EMG-06`) couvrant `pyproject.toml`, `supela_config`, `supela_bench`, `supela_cert`, `plus_core`, `core` et `nena_v0_4_0/nena_core`.
- **Plafond honnête (`hardware_ceiling_gap`)** : mesure la fraction du bonus verrouillée tant que les preuves matérielles (`TPM`, `HSM`, `Data Diode`, `PREEMPT_RT`) et Niveau 3 restent `non démontrées`.

## Principes Zero-Trust appliqués

1. **Aucune certification matérielle simulée** : chaque exigence de la RTM distingue strictement `SPECIFIED_SOFTWARE_GATE` et `NOT_DEMONSTRATED_HARDWARE` ; toute tentative de déclarer `CERTIFIED` hors preuve entraîne `FAIL_CLOSED`.
2. **Portes déterministes fail-closed** :
   - `evaluate_realtime_budget` rejette latence `>= 1.0 ms`, jitter `>= 10.0 µs`, valeurs négatives ou non finies.
   - `evaluate_purdue_conduit` bloque tout pont direct `L4 Enterprise <-> OT` et tout flux inverse sur Data Diode unidirectionnelle.
   - `evaluate_bell_lapadula` applique strictement *No Read Up / No Write Down* (`UNCLASSIFIED` → `TOP_SECRET`).
   - `evaluate_iam_ot_access` interdit tout compte administrateur partagé et exige MFA + certificat X.509 + RBAC/ABAC.
   - `evaluate_cctp_weights` vérifie une pondération positive totalisant exactement `100%`.
3. **Scellement K3** : chaque artefact du module est tracé par empreinte SHA-256 dans [`INTEGRITY.json`](INTEGRITY.json).

## Conformité Règle 4

- **Statut** : `DRAFT` (Phase 0 du protocole d'intégration).
- **Contexte temporel** : `2026-12-05T00:00:00Z`.
- **Conditions de révision** : évolution des normes référencées (`IEC 62443`, `ISO 19011:2026`, `Common Criteria`, `ANSSI`, `CMMC`, `NIST PQC`), acquisition matérielle ou résultats de campagnes `cyclictest` / pentest.
- **Mode d'archivage** : `local-git-sha256-k3`.
