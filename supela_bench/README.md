# Supela Bench — Évaluation Agentique Harbor / `cline-bench` & SDK Mistral Zero-Trust

Module d'évaluation reproductible **Supela-K3-Ω** aligné sur le format **Harbor / `cline-bench`**, [`VALIDATEURS.md`](../VALIDATEURS.md) et la Règle 4 du [`Document_Maitre.md`](../Document_Maitre.md).

## Architecture Tri-Axiale

| Axe | Symbole | Rôle dans `supela_bench` |
| --- | --- | --- |
| **VR-Terre** | $T$ | Snapshot initial reproductible (`environment/Dockerfile`, `environment/workspace/`) et intégrité SHA-256 K3 |
| **VR-Mer** | $P(t)$ | Exécution bornée de la trajectoire locale (`runner.py`), validateur `validator.py` et adaptateur `mistral_adapter.py` |
| **VR-Ciel** | $C$ | Verdict binaire objectif (`tests/test_outputs.py`, `reward.txt`) et journalisation JSONL scellée (`k3_sha256`) |

## Tâche incluse : `supela-001-proxy-fail-closed`

- [`task.toml`](tasks/supela-001-proxy-fail-closed/task.toml) : métadonnées Harbor + section `[supela]` (Règle 4 et axes).
- [`instruction.md`](tasks/supela-001-proxy-fail-closed/instruction.md) : spécification Zero-Trust pour `proxy_gate.py`.
- [`environment/Dockerfile`](tasks/supela-001-proxy-fail-closed/environment/Dockerfile) et [`environment/workspace/proxy_gate.py`](tasks/supela-001-proxy-fail-closed/environment/workspace/proxy_gate.py) : état initial volontairement permissif.
- [`solution/solve.sh`](tasks/supela-001-proxy-fail-closed/solution/solve.sh) et [`solution/solve_local.py`](tasks/supela-001-proxy-fail-closed/solution/solve_local.py) : solution oracle durcie.
- [`tests/test.sh`](tasks/supela-001-proxy-fail-closed/tests/test.sh) et [`tests/test_outputs.py`](tasks/supela-001-proxy-fail-closed/tests/test_outputs.py) : suite de vérification binaire (`reward.txt` `1` ou `0`).

## Adaptateur SDK Mistral Zero-Trust (`mistral_adapter.py`)

Plutôt que d'inscrire une clé API en clair dans `main.py`, [`mistral_adapter.py`](mistral_adapter.py) encapsule le SDK officiel (`from mistralai.client import Mistral`) selon les invariants K3 :

- Lecture exclusive de la clé depuis `$env:MISTRAL_API_KEY` (rejet **fail-closed** si absente ou égale à un placeholder).
- Modèles autorisés : `mistral-large-latest`, `mistral-medium-latest`, `mistral-small-latest`.
- Rejet **fail-closed** de toute variable proxy (`HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`) contenant des identifiants en clair.
- Sortie JSON structurée (`observed`, `inferred`, `not_demonstrated`) et scellée (`k3_sha256`).

## Commandes de référence

### 1. Valider les tâches et l'intégrité SHA-256

```powershell
python -m supela_bench.validator
```

### 2. Exécuter la boucle oracle locale (`0 -> 1`)

```powershell
python -m supela_bench.runner --task supela-001-proxy-fail-closed
```

### 3. Tester l'adaptateur Mistral SDK en mode dry-run (sans appel réseau)

```powershell
python -m supela_bench.mistral_adapter --prompt "Hello!" --model mistral-large-latest --dry-run
```

### 4. Appel réel avec `mistralai` installé

```powershell
pip install mistralai
$env:MISTRAL_API_KEY = "<votre_cle_api>"
python -m supela_bench.mistral_adapter --prompt "Hello!" --model mistral-large-latest
```

### 5. Exécution en conteneur Docker / Harbor

```bash
docker build -t supela-001 supela_bench/tasks/supela-001-proxy-fail-closed/environment
```

## Conformité Règle 4 & Validateurs

- **Statut** : `DRAFT` (Phase 0 du protocole d'intégration).
- **Preuves** : validation structurelle Harbor (`validator.py`), transition oracle locale `0 -> 1` (`runner.py`), tests unitaires (`tests/test_supela_bench.py`) et manifeste SHA-256 ([`INTEGRITY.json`](INTEGRITY.json)).
- **Contexte temporel** : `2026-12-05T00:00:00Z`.
- **Conditions de révision** : évolution du schéma Harbor/`cline-bench`, ajout de nouvelles tâches dans `supela_bench/tasks/`, évolution du SDK `mistralai`.
- **Mode d'archivage** : dépôt Git local + empreintes SHA-256 K3 (`local-git-sha256-k3`).

### Séparation Observé / Inféré / Non démontré

- **Observé** : présence des artefacts Harbor, hashes SHA-256, transition locale `initial_reward = 0` puis `final_reward = 1`, posture dry-run de `mistral_adapter.py`.
- **Inféré** : conformité des artefacts au format Harbor et compatibilité avec l'écosystème `cline-bench`.
- **Non démontré** : construction et exécution Docker réelles (`Dockerfile` / `test.sh`), appel réseau distant réel vers l'API Mistral (sauf exécution avec `MISTRAL_API_KEY` valide et `mistralai` installé).
