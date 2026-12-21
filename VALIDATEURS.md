# Validateurs de conformité

## Principe fondamental

Aucun validateur ne déclare un état vrai.

Chaque validateur produit une observation vérifiable.

La conformité résulte de la comparaison entre les observations, les exigences et les preuves disponibles.

Toute conclusion doit énoncer explicitement ce qui est observé,
ce qui est inféré,
et ce qui n'est pas démontré.
>

## Niveau 1 — Validation conceptuelle

- **Métadonnées** : description formelle des artefacts (YAML/JSON) et de leurs dépendances.
- **Invariants** : règles VR‑xx / Ω‑AXE‑xx (ex. VR‑19, VR‑23, Ω‑AXE‑05) qui garantissent la cohérence sémantique.
- **Cohérence documentaire** : les schémas de sortie sont alignés avec le schéma maître, les références sont résolues.
- **VR‑xx / Ω‑AXE‑xx** : vérification automatisée que chaque nouveau module respecte les exigences du catalogue.

## Niveau 2 — Validation technique

- **Résolution des références Git** : `git rev-parse <ref>` vérifie qu'une référence ou un objet Git se résout correctement.
- **Intégrité de l'objet** : `git cat-file -t <hash>` confirme l'existence et le type de l'objet.
- **Signature (obligatoire)** : `git verify-commit <commit>` ou `git log --show-signature -1 <commit>` vérifie la signature cryptographique GPG/SSH.
- **Tests** : exécution de la suite de tests unitaires et d’intégration.
- **Reproductibilité** : utilisation de conteneurs Docker identiques pour garantir le même environnement.
- **Solveurs / preuves formelles** : SMT‑solver (Z3, CVC4) et/ou Zero‑Knowledge Proofs pour prouver les invariants logiques.

### Commandes de référence

```bash
# Résolution de référence
git rev-parse HEAD

# Type de l'objet
git cat-file -t HEAD

# Vérification de signature
git verify-commit HEAD

# Affichage détaillé de la signature
git log --show-signature -1 HEAD

# Intégrité du dépôt
git fsck --full

# Vérification du diff
git diff --check
```

## Niveau 3 — Validation institutionnelle

- **Notarisation** : signature numérique qualifiée du Document Maître (e‑IDAS, DSS).
- **Attestation tierce** : audit externe délivré par un cabinet de conformité.
- **Archivage immuable** : dépôt dans un registre à horodatage immuable (Google Cloud Archive, blockchain).
- **Certification** : obtention d’une certification officielle (ex. ISO 27001, SOC 2) attestant le respect du processus de validation.
