# PLUS core — feuille de route (ce qui reste à construire)

État au dernier commit : le noyau `plus_core` est **fonctionnel, testé et
déterministe**, embarque un **générateur de parcours de graphe réel**
(roadmap #1, v0.3.0) et une **dimension sémantique optionnelle** (v0.4.0).
Ce document liste, sans enjolivement, ce qui est fait et ce qui reste à
construire pour brancher PLUS sur un pipeline multi-IA réel.

## ✅ Fait (v0.3.0)

- [x] `cost.py` — modèle de coût pondéré robuste (dict **et** objets,
      valeurs manquantes/non numériques/NaN/inf sanitisées).
- [x] `law.py` — `PlusLaw` (abstrait) + `MinimalCostLaw(max_cost=...)`.
      **Bug critique corrigé** : plus de `AttributeError` sur les `dict`.
- [x] `core.py` — orchestrateur generate → cost → filtre lois → sélection
      min-coût (tie-break déterministe par id) → dispatch optionnel → audit.
      Coût **attaché** au path ; générateur **injectable** ; `history`
      tracée même sans dispatch ; `NoCompliantPathError` (fail-closed).
- [x] `graph.py` — **générateur réel (roadmap #1)** : `PipelineGraph`,
      `Node`, `Edge`, `enumerate_paths()` (chemins simples, déterministes,
      sans cycle), `graph_path_generator()` et `demo_pipeline()`. Remplace le
      générateur aléatoire de démo par un parcours du graphe du pipeline.
- [x] `semantic.py` — **dimension sémantique optionnelle (le « non-dit »)** :
      `SemanticScorer` (interface), `NullScorer` (neutre, défaut),
      `KeywordScorer` (heuristique **rudimentaire**, démo only), `extended_cost`.
      `PlusCore` accepte `scorer=` + `lambda_sem=` ; coût total =
      `plus_cost + lambda_sem * score`. **Neutre par défaut** : sans scorer ou
      λ=0, comportement identique (non-régression vérifiée). Chaque path
      retient `base_cost` / `semantic_cost` / `cost`. ⚠️ Le `KeywordScorer` n'est
      PAS de la vraie sémantique (substring) — à remplacer par un vrai
      évaluateur (LLM/embedding/règle métier) pour un usage sérieux.
- [x] `__init__.py` — API publique exportée (`PlusCore`, lois, `plus_cost`,
      `PipelineGraph`, `Node`, `Edge`, `graph_path_generator`, `SemanticScorer`,
      `NullScorer`, `KeywordScorer`, `extended_cost`).
- [x] `tests/test_plus_core.py` + `test_plus_core_graph.py` +
      `test_plus_core_semantic.py` — **46 tests** au total (non-régression,
      déterminisme, graphe, dimension sémantique, neutralité par défaut).
- [x] `example_use.py` — exemple reproductible sur graphe réel (py3.11/3.13).
- [x] `README.md` — doc d'usage (sections graphe + sémantique).

## 🔧 À construire

Priorité haute : items 1–3. Priorité moyenne : items 4–6. Priorité basse : items 7–8.

1. **Évaluateur sémantique réel.** *(priorité haute)*
   Le `KeywordScorer` livré est un placeholder rudimentaire (substring), **pas
   de la vraie sémantique**. Pour un usage sérieux, écrire un `SemanticScorer`
   qui mesure réellement le « non-dit » : similarité d'embeddings, appel LLM,
   ou règles métier (conformité, cohérence de vocabulaire, contexte). Définir
   aussi comment `lambda_sem` est calibré (λ=0 → ignore ; λ≫1 → domine). Le
   scorer doit rester **déterministe** (ou mis en cache) pour préserver la
   reproductibilité de PLUS.

2. **Modèle de coût calibré.** *(priorité haute)*
   Les poids `alpha/beta/gamma/delta` sont à l'unité par défaut. Il faut les
   calibrer (latence réelle, coût tokens, risque mesuré) et documenter leur
   provenance. Envisager un coût normalisé pour comparer des échelles
   hétérogènes.

3. **Lois de domaine.** *(priorité haute)*
   Écrire les lois spécifiques au cadre (budget de tokens maximal, respect
   des vérifications GF/ISV, interdiction d'étapes non signées, etc.) en
   sous-classant `PlusLaw`.

4. **Persistance de l'audit.** *(priorité moyenne)*
   `history` est en mémoire. Ajouter une sérialisation (JSONL/WORM) pour un
   journal opposable et un `hash` de scellement par chemin sélectionné.

5. **Benchmark de sélection.** *(priorité moyenne)*
   Mesurer le surcoût du noyau (temps de génération + sélection) sur des
   graphes de grande taille ; documenter la complexité.

6. **Typage strict.** *(priorité moyenne)*
   Les annotations sont volontairement relâchées (`dict`/`Any`) pour rester
   compatible 3.11+. Introduire des `TypedDict`/`Protocol` pour `Path` et
   faire passer `mypy`/`pyright`.

7. **Parallélisme de l'évaluation.** *(priorité basse)*
   `evaluate_paths` est séquentiel ; parallélisable si le coût devient cher.

8. **Intégration Supela-K3-Ω.** *(priorité basse)*
   Projeter chaque chemin sélectionné comme artefact (hash, horodatage,
   verdict) pour l'opposabilité documentaire, si le cadre l'exige.

---

**Note honnête :** la valeur « universelle » de PLUS tient à une seule idée —
parmi des chemins admissibles, retenir celui de coût minimal, de façon
reproductible et traçable. Le reste (générateur réel, coûts calibrés, lois
métier) est du travail d'intégration, pas de la théorie.
