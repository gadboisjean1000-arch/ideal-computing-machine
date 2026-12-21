# Registre des Non-Dits & Non-Formulés (`ND-01` → `ND-08`)

Ce registre formule explicitement les limites réelles, dettes connues et frontières d'autorité de **Supela-K3-Ω**, afin qu'aucun résultat logiciel ne soit présenté comme une certification matérielle ou tierce partie déjà acquise.

---

## Les 8 Non-Formulés explicites

| ID | Non-Dit / Limite formulée | Preuve / Garde-fou fail-closed | Statut honnête |
| --- | --- | --- | --- |
| **`ND-01`** | **Plafond matériel irréductible (`hardware_ceiling_gap > 0`)** : les validateurs logiciels plafonnent volontairement sous `20/20` (`17.534031/20.0` local, `17.5/20.0` CTO) faute de banc `PREEMPT_RT` `< 1 ms`, `TPM 2.0` / `HSM`, `PUF` (`ISO/IEC 23822`) et Data Diode optique. | `compute_non_compromise_bonus` retombe à `0.0` sur compromis et interdit `20.0` sans preuve matérielle. | *Non démontré (matériel)* |
| **`ND-02`** | **Dette GPG ouverte `DETTE-01` (`preuves-publiques/`)** : `5/6` fichiers divergent par `CRLF`/`LF`, mais `metadata-evidence.txt.asc` diverge dans les deux encodages ; la sentinelle `test_dette01` reste rouge (`RC=1`) jusqu'à re-audit et re-signature par `962E...7404`. | `preuves-publiques/` classé `OPEN_GPG_DEBT_HOLD_UNTIL_RESIGNED` et exclu de la divulgation publique. | *Ouvert (non maquillé)* |
| **`ND-03`** | **Défauts amont conservés sans faux-vert** : `chaos-orbite/.../test_audit_token.py::test_valid` (`BLOQUE != PARTIEL`), `tools/test-portes.js` (`independance exit=2 != 3`), et `plus_core/core.py:27` (`plus_cost_robust` non importé dans `core.py` pour `robust_factor > 0`). | Sentinelles laissées intactes (zéro contournement) ; l'erreur d'indentation Python restante dans le monorepo est suivie séparément. | *Observé* |
| **`ND-04`** | **Frontière d'autorité GitHub (zéro `-f`)** : le `GITHUB_TOKEN` du Codespace est scopé sur `supela-k3-workspace` (`HTTP 403` sain sur `Supela-K3-Omega` sans `gh auth login`) ; l'historique Windows local et l'historique Codespace sont distincts et ne doivent jamais être écrasés par `git push -f`. | `publish_supela_local.ps1` et `publish_to_supela_k3_omega.sh` interdisent `-f`/`--force` et exigent un remote vérifié. | *Enforced* |
| **`ND-05`** | **Risques silencieux (poids, copies tierces, Dependabot)** : `.tools/opa.exe` (`94,28 Mo`) frôle la limite `100 Mo` (`GH001`) ; `~3 700` copies `.github/skills/` sont exclues (`skills_noise_in_public == 0`) ; 9 dossiers sensibles restent en `PRIVATE_SECRET_NEVER_PUBLISH` ; `22` alertes Dependabot ouvertes sur `supela-k3-workspace`. | Exclusion `.github/skills/` + scan anti-secrets fail-closed (`0` fuite). | *Observé* |
| **`ND-06`** | **Portée exacte d'A12 (`BORNE T6-LIMIT`) et des preuves `Z3`/`Coq`** : `A12` mesure la présence d'un consommateur, pas son effet ; `Z3` et `Coq` prouvent les modèles mathématiques, pas l'absence de vulnérabilité OS/Python/dépendances. | Documenté dans `standards/A12.txt` et dans chaque certificat `rule4_metadata`. | *Observé* |
| **`ND-07`** | **Statut réglementaire & découplage commercial** : toutes les matrices (`IEC 62443`, `ISO 27001/42001/19011`, `ANSSI`, `DORA`, `CMMC`, `Common Criteria`, `NIST PQC`) sont `DRAFT / AUDIT_READY`, jamais « certifiées » ; `sevengate-store` reste découplé du noyau formel. | `rule4_status: DRAFT`, `authoritative: false` hors organisme accrédité. | *Non démontré (audit externe)* |
| **`ND-08`** | **Blocage `.git/index.lock` sur Windows local** : causé par *Controlled Folder Access* (Windows Defender) sur `Documents` (et non par une corruption Git). Résolu sans contournement via autorisation explicite de `git.exe` ou copie propre hors `Documents` (`publish_supela_local.ps1 -ExportTo C:\dev\supela-k3-workspace`). | `publish_supela_local.ps1` mode `-DryRun` par défaut. | *Observé* |

---

## Récapitulatif Observé / Inféré / Non démontré

- **Observé** : validateurs déterministes (`supela_config`, `supela_bench`, `supela_cert`, `supela_omega`, `k3_audit`), preuves `Z3` (6/6 `unsat`) et `Coq 8.18` (`0 Admitted.`), séparation stricte secret/public (`0` fuite).
- **Inféré** : cohérence inter-dépôts via `ECOSYSTEME_COMPLEMENTAIRE_SUPELA.md` et portabilité Linux/CI des scripts `--dry-run`.
- **Non démontré** : preuves matérielles physiques (TPM/HSM/PUF/Data Diode/PREEMPT_RT), ré-audit PGP `DETTE-01`, et certification réglementaire accréditée par tierce partie.
