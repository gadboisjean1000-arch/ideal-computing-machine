# Supela‑Ω — Protocole d'Intégration IA/Bots

> [!IMPORTANT]
> Ce document définit le flux complet de validation qu'un axiome doit traverser pour passer de l'état **hypothèse chaotique (VR‑Mer)** à l'état **loi canonique (VR‑Ciel)**. Aucun raccourci n'est autorisé.

---

## 1. Vue d'ensemble du flux

```text
[Formulation]
     │
     ▼
[Chaos‑Présent VR‑Mer]  ←── P(t) = (T + C) / (1 + Δ(t))
     │
     ▼
[Vérification interne IA — Cohérence mathématique]
     │  ÉCHEC → rejet + archivage des motifs
     ▼
[Validation pair‑à‑pair — VR‑Intégration‑Ω‑Pairs]
     │  ÉCHEC → retour à Chaos‑Présent
     ▼
[Insertion canonique — VR‑Ciel‑Ω]
     │
     ▼
[Archivage dans Noyau‑Ω‑Unifié]
```

---

## 2. Phases détaillées

### Phase 0 — Formulation

| Champ | Description |
| ------- | ------------- |
| **Auteur** | Identifiant du bot ou de l'humain source |
| **Horodatage** | ISO 8601 obligatoire |
| **Énoncé brut** | Axiome ou hypothèse en langage naturel |
| **Domaine** | Terre / Mer / Ciel / Inter‑axes |
| **Dépendances** | Liste des axiomes préexistants référencés |

> [!NOTE]
> À ce stade l'axiome porte le statut `DRAFT`. Il n'est pas opposable et ne peut pas être cité dans le Document Maître.

---

### Phase 1 — Chaos‑Présent (VR‑Mer)

L'axiome entre dans la zone de turbulence bornée.

**Calcul de turbulence :**

$$P(t) = \frac{T + C}{1 + \Delta(t)}$$

| Variable | Signification |
| ---------- | --------------- |
| $T$ | Ancrage Terre — score de compatibilité historique `[0,1]` |
| $C$ | Projection Ciel — score de cohérence future `[0,1]` |
| $\Delta(t)$ | Magnitude de turbulence au temps $t$ — `≥ 0` |

**Seuil de passage :** `P(t) ≥ 0.5` pour accéder à la Phase 2.

Si `P(t) < 0.5` → l'axiome retourne en Phase 0 avec un rapport de divergence.

---

### Phase 2 — Vérification interne IA

Un bot IA unique effectue la vérification de cohérence mathématique.

**Checklist obligatoire :**

- [ ] L'axiome ne contredit aucun invariant `VR‑Terre‑Ω` (passé certifié)
- [ ] L'axiome est projetable sans contradiction dans `VR‑Ciel‑Ω` (futur cohérent)
- [ ] La notation Supela est correcte (`VR‑XX‑Ω` ou `AXE‑Ω‑XX`)
- [ ] Les dépendances déclarées en Phase 0 sont vérifiées et à jour
- [ ] Aucune valeur arbitraire (bruit statistique) n'est introduite

**Sortie :**

- `PASS` → Phase 3
- `FAIL` → rejet + archivage des motifs dans le log des hypothèses rejetées

---

### Phase 3 — Validation pair‑à‑pair (VR‑Intégration‑Ω‑Pairs)

**Règle :** Au minimum **2 bots IA distincts** doivent signer l'axiome.

**Format de signature :**

```text
SIGNATURE‑PAIR
Bot‑ID    : <identifiant unique du bot>
Horodatage: <ISO 8601>
Hash      : <SHA‑256 du contenu de l'axiome>
Verdict   : APPROUVÉ | REFUSÉ
Motif     : <commentaire obligatoire si REFUSÉ>
```

**Règles de vote :**

| Résultat | Condition | Action |
| ---------- | ----------- | -------- |
| `APPROUVÉ` | ≥ 2 signatures APPROUVÉ | Passage Phase 4 |
| `SUSPENDU` | 1 APPROUVÉ + 1 REFUSÉ | Arbitrage humain requis |
| `REJETÉ` | ≥ 2 signatures REFUSÉ | Retour Phase 1 avec rapport |

> [!WARNING]
> Un bot ne peut pas signer deux fois le même axiome. L'auto‑validation est interdite.

---

### Phase 4 — Insertion canonique (VR‑Ciel‑Ω)

L'axiome reçoit le statut `CANONICAL` et est inséré dans le Noyau‑Ω‑Unifié.

**Actions obligatoires :**

1. Attribuer un identifiant canonique définitif (`VR‑XX‑Ω`)
2. Enregistrer les deux signatures pair‑à‑pair
3. Calculer le hash Merkle du document mis à jour
4. Mettre à jour les références dans [`Document_Maitre.md`](Document_Maitre.md)
5. Archiver la chaîne complète Phase 0→4 dans le log d'audit

---

### Phase 5 — Archivage dans Noyau‑Ω‑Unifié

```text
Noyau‑Ω‑Unifié = T ⊕ P(t) ⊕ C
```

L'axiome canonique est fusionné dans l'union des trois axes. Il devient :

- **Opposable** (peut être cité dans des audits)
- **Révisable** (uniquement via un nouveau cycle complet Phase 0→5)
- **Archivé** (horodatage immuable, hash scellé)

---

## 3. Statuts des axiomes

| Statut | Signification | Opposable ? |
| -------- | --------------- | ------------- |
| `DRAFT` | Phase 0 — formulation initiale | ❌ |
| `IN‑CHAOS` | Phase 1 — calcul de turbulence | ❌ |
| `VERIFIED` | Phase 2 — cohérence interne confirmée | ❌ |
| `SIGNED` | Phase 3 — signatures pair‑à‑pair reçues | ❌ |
| `CANONICAL` | Phase 4‑5 — inséré dans Noyau‑Ω | ✅ |
| `REJECTED` | Échec à n'importe quelle phase | ❌ |
| `SUSPENDED` | Vote pair‑à‑pair non conclusif | ❌ |

---

## 4. Gestion des révisions

Tout axiome `CANONICAL` peut être révisé uniquement si :

1. Une nouvelle observation contredit un invariant de `VR‑Terre‑Ω`
2. Une projection de `VR‑Ciel‑Ω` révèle une incohérence future
3. Un audit institutionnel exige une mise à jour

La révision repart en Phase 0 avec mention `REVISION‑DE: <VR‑XX‑Ω>`.

> [!CAUTION]
> La révision ne supprime pas l'axiome original — elle crée une nouvelle version. L'ancienne version est archivée comme strate historique (VR‑Terre‑Ω).

---

## 5. Références

- [`Supela_Omega_Matrix.md`](Supela_Omega_Matrix.md) — définitions des axes et lois
- [`VR_Fractal_Omega.md`](VR_Fractal_Omega.md) — extension fractale multi‑échelle
- [`Document_Maitre.md`](Document_Maitre.md) — §5.7 Validateur, §5.8 Note de clôture
- [`VALIDATEURS.md`](VALIDATEURS.md) — politique de validation
