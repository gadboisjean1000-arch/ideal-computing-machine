# Commandes Canoniques — Supela-K3-Ω & Serena

Les commandes ci-dessous sont exécutées côté opérateur ou CI (les agents Serena confinés n'exposent pas `execute_shell_command`).

## Validation Stdlib-Only et Audit K3

```powershell
python -m supela_config.serena_bridge --mode validate
python -m supela_config.validator
python -m supela_config.net_zero_cost --mode validate
python -m supela_bench.validator
python -m supela_cert.validator
python -m supela_omega.validator
python -m supela_cert.k3_audit --strict-git-index
```

## Suite de Tests Unitaires et Pytest

```powershell
python -m unittest tests/test_supela_config.py tests/test_supela_serena.py tests/test_supela_bench.py tests/test_supela_cert.py tests/test_supela_omega.py -v
uv sync --group dev
uv run pytest -v
```

## Outillage CLI Serena Bridge

```powershell
python -m supela_config.serena_bridge --mode inspect-global
python -m supela_config.serena_bridge --mode client-config --client antigravity
python -m supela_config.serena_bridge --mode client-config --client uvx-arborescence
uv run supela-serena --mode validate
```

## Lancement Serena MCP depuis Arborescence (Python 3.13)

```powershell
$env:SERENA_USAGE_REPORTING = "false"
uvx --python 3.13 --from git+https://github.com/gadboisjean1000-arch/Arborescence.git@main serena start-mcp-server --context ide --project C:\Users\Group\Documents\antigravity\excited-meitner
```

## Gouvernance Branches Git & Diff (3 points vs 2 points)

- Ne jamais pousser directement sur une branche protégée (`main` ou `master`) : travailler sur une branche de fonctionnalité puis ouvrir une Pull Request avec vérifications CI et commits signés.
- Comparaison à 3 points (`git diff main...HEAD`) : isole uniquement les changements introduits par la branche `head` depuis la base de fusion (`merge-base`), correspondant à la vue PR GitHub.
- Comparaison à 2 points (`git diff main..HEAD`) : compare directement les pointes actuelles de `main` et `HEAD`. Fusionner régulièrement `main` dans la branche de fonctionnalité rend les deux diffs identiques.

```powershell
python -m supela_config.serena_bridge --mode git-diff --base origin/feature/section5 --head HEAD --diff-style three-dot
```
