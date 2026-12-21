# Supela / K3 / Ω — Définitions officielles

## 1. Supela – Cadre souverain

- **Nature** : cadre de gouvernance et pipeline multi‑IA interne.
- **Objectif** : orchestrer les modules VR‑xx, gérer les documents maîtres, assurer la traçabilité des flux de données.
- **Composants clés** :
  - *Doc‑Maître* : point de référence unique.
  - *Pipeline* : série d’étapes IA (ingestion → preprocessing → inference → post‑processing).
  - *Gouvernance* : règles d’auditabilité et de validation.

## 2. K3 – Axe d’auditabilité et de structure

- **Nature** : mécanisme Zero‑Trust d’invariants et de validation.
- **Rôles** :
  - *Invariants* : contraintes immuables (ex. hash du commit, signature du pipeline).
  - *Auditabilité* : journalisation complète, vérifiable à tout instant.
  - *Structure* : organisation des branches, tags et métadonnées.
- **Principes** :
  1. Tout changement doit être signé.
  2. Aucun artefact ne peut être modifié sans mise à jour du hash K3.
  3. Les revues de code sont obligatoires avant le merge.

## 3. Ω (Omega) – Noyau dynamique

- **Nature** : logique de continuité, capacité de dérivation et de fusion.
- **Fonctions** :
  - *Dérivation* : génération de nouvelles variantes IA à partir du noyau.
  - *Fusion* : agrégation de résultats multi‑modèles.
  - *Adaptativité* : auto‑ajustement en fonction des métriques de performance.
- **Règles Omega** :
  - Chaque dérivation doit être traçable à une version Omega.
  - La fusion ne conserve que les meilleures métriques (ex. F1, ROC‑AUC).

## 4. Évolution du réseau – Contexte local

- **Définition** : toute évolution se réalise **dans le dépôt local** (Git), les pipelines et les artefacts restent **hors du cloud** sauf export explicite.
- **Flux typique** :
  1. *Feature branch* → modifications Supela/K3/Ω.
  2. *Commit* → génération d’un hash K3.
  3. *Pipeline* → exécution Omega → résultats enregistrés.
  4. *Merge* → mise à jour du Doc‑Maître.
- **Garanties** :
  - Aucun état externe ne modifie la vérité du système.
  - Toutes les preuves d’audit sont stockées dans le dépôt.

---
*Cette fiche peut être insérée dans le Document Maître ou référencée depuis Ω‑AXE‑01.*
