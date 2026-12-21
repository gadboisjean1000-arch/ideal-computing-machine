# Intégration Souveraine Serena MCP × Arborescence — Supela‑K3‑Ω

Ce guide décrit l'intégration Zero‑Trust de **Serena MCP** (`oraios/serena`, via le fork [`gadboisjean1000-arch/Arborescence`](https://github.com/gadboisjean1000-arch/Arborescence)) dans `supela-k3-workspace`, alignée sur [`VALIDATEURS.md`](../VALIDATEURS.md), la Règle 4 du [`Document_Maitre.md`](../Document_Maitre.md) et la documentation officielle [Serena Configuration](https://oraios.github.io/serena/02-usage/050_configuration.html).

## 1. Cartographie Tri-Axiale Supela‑K3‑Ω

| Axe | Symbole | Rôle dans l'intégration Serena × Arborescence |
| --- | --- | --- |
| **VR-Terre** | $T$ | Configuration projet scellée (`.serena/project.yml`), mémoires canoniques en lecture seule (`supela_canonical_*`) et manifestes SHA‑256 K3 |
| **VR-Mer** | $P(t)$ | Audit lecture seule de `~/.serena/serena_config.yml` (avec rédaction intégrale d'`auth_secret`) et inspection Git (`--mode git-diff`) |
| **VR-Ciel** | $C$ | Génération sans secret de configurations clients MCP (`antigravity`, `claude-code`, `vibe`, `uvx-arborescence`) et règles de gouvernance PR |

## 2. Confinement Zero-Bash et Zéro-Télémétrie

- **Zéro outil shell côté agent MCP** : `execute_shell_command` est explicitement exclu dans [`.serena/project.yml`](../.serena/project.yml) et `activation_command` reste vide.
- **Interface d'outils classique** : `agent_interface: tools` est exigé lors de l'audit global ; le tableau de bord web local reste strictement lié à l'interface loopback (`127.0.0.1` / `localhost`, port par défaut `24282`).
- **Zéro secret dans le dépôt** : toute occurrence d'`auth_secret:` ou d'identifiant en clair (`user:password@`) dans `.serena/project.yml` ou `.serena/memories/` déclenche un rejet `FAIL_CLOSED`.
- **Désactivation de la télémétrie au démarrage** : tous les extraits générés par `serena_bridge` injectent `SERENA_USAGE_REPORTING=false` (opt‑out officiel Serena).

## 3. Configuration Multi-Couches Serena v2

1. **Globale (`~/.serena/serena_config.yml` ou `$SERENA_HOME`)** : conserve `auth_secret` hors dépôt, le bind loopback et la liste des projets de confiance (`trusted_project_path_patterns`).
2. **Projet (`.serena/project.yml`)** : versionnée et scellée par K3 (`supela_config/INTEGRITY.json`). Active `added_modes: ["no-onboarding"]` pour éviter le ré-onboarding redondant tout en conservant les outils mémoire, et injecte `{{ embed_memory("supela_canonical_k3_invariants") }}` et `{{ tool_names['find_symbol'] }}` dans `initial_prompt`.
3. **Surcharge locale (`.serena/project.local.yml`)** : ignorée par [`.gitignore`](../.gitignore) pour vos préférences machine locales (ex. basculement temporaire vers le plugin JetBrains).
4. **Contextes single-project** : `--context claude-code` pour Claude Code et `--context ide` pour Antigravity, Mistral Vibe et `uvx-arborescence` avec `--project <racine>`.

## 4. Séparation des Versions Python et Backends (LSP vs JetBrains)

| Composant | Contrainte Python | Backend par défaut | Coût | Outils exposés |
| --- | --- | --- | --- | --- |
| **Socle Supela** (`pyproject.toml`) | `>=3.11` (testé jusqu'à `3.15` / `cp315`) | N/A (`xarray` + `scipy` sur `CDF-2`) | `0 $` | Scripts & validateurs K3 |
| **Serena / `Arborescence`** | `>=3.11, <3.15` (épingler `-p 3.13`) | `LSP` (`python` Pyright ; alternatives `python_basedpyright`, `python_ty`, `python_jedi`) | `0 $` FOSS | `~29` outils MCP |
| **Plugin JetBrains (optionnel local)** | `>=3.11, <3.15` | `JetBrains` (uniquement en surcharge locale hors dépôt) | Payant (essai gratuit) | `53` outils (`jet_brains_*`, débogueur REPL) |

> [!NOTE]
> Le dépôt versionné impose `language_backend: "LSP"` (`0 $`) afin de garantir la reproductibilité sans licence commerciale. Un développeur disposant du plugin JetBrains peut l'activer localement via `~/.serena/serena_config.yml` ou `.serena/project.local.yml`.

## 5. Gouvernance des Branches Git et Comparaisons Diff

Conformément à la documentation [GitHub Branches](https://docs.github.com/fr/pull-requests/reference/branches), [`git`](https://git-scm.com/docs/git) et [`git-diff`](https://git-scm.com/docs/git-diff) :

- **Branche protégée `main`** : aucun push direct (`publish_supela_local.ps1` refuse `main` et `master` en mode `FAIL_CLOSED` et interdit `--force`). Travailler sur une branche de fonctionnalité puis fusionner via Pull Request avec vérifications CI et commits signés.
- **Diff à 3 points (`git diff A...B`)** : compare l'ancêtre commun (`merge-base`) avec la pointe de la branche `head` ; c'est la vue Pull Request affichant exactement ce que la branche introduit.
- **Diff à 2 points (`git diff A..B`)** : compare directement les pointes de `A` et `B`. Fusionner régulièrement `main` dans la branche de fonctionnalité rend les deux vues identiques.
- **Mode `--mode git-diff` de `serena_bridge`** : exécute `git --no-pager` avec `GIT_TERMINAL_PROMPT=0` en lecture seule, valide les références contre l'injection d'options et identifie les manifestes K3 impactés (`plus_core`, `supela_config`, `supela_bench`, `supela_cert`, `supela_omega`).

## 6. Commandes CLI de Référence

```powershell
python -m supela_config.serena_bridge --mode validate
python -m supela_config.serena_bridge --mode inspect-global
python -m supela_config.serena_bridge --mode client-config --client antigravity
python -m supela_config.serena_bridge --mode client-config --client claude-code
python -m supela_config.serena_bridge --mode client-config --client uvx-arborescence
python -m supela_config.serena_bridge --mode git-diff --base HEAD --head HEAD --diff-style three-dot
uv run supela-serena --mode validate
```

## 7. Conformité Règle 4 (Observé / Inféré / Non démontré)

- **Observé** : présence et contenu de `.serena/project.yml`, des 3 mémoires canoniques, de `serena_profile.toml`, des règles `.gitignore`, des empreintes SHA‑256 K3 et de la configuration globale locale (avec `auth_secret` redacté).
- **Inféré** : cohérence du confinement Zero‑Bash (`execute_shell_command` exclu, `activation_command` vide), du socle `0 $` `LSP`, de l'opt‑out télémétrie et de la cartographie des diffs Git vers les portées K3.
- **Non démontré** : exécution réelle du serveur LSP Python sur l'hôte, connexion active d'un client MCP tiers, disponibilité réseau de `gadboisjean1000-arch/Arborescence` hors‑ligne, et règles de protection de branche configurées côté serveur GitHub.
