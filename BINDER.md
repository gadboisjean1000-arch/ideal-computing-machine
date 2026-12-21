# Lancer ce dépôt sur Binder (mybinder.org)

Ce dépôt est prêt à être exécuté dans le navigateur via **mybinder.org**
(service public gratuit basé sur BinderHub). Aucune installation locale requise.

## Lien de lancement (à générer)

Rendez-vous sur [mybinder.org](https://mybinder.org) et renseignez :

- **Git repository URL** : `https://github.com/gadboisjean1000-arch/supela-k3-workspace`
- **Branch** : `main`

Ou construisez l'URL manuellement :

```text
https://mybinder.org/v2/gh/gadboisjean1000-arch/supela-k3-workspace/main
```

## Ce qui s'installe

`binder/requirements.txt` installe : numpy, pandas, scipy, scikit-learn,
matplotlib, h5py, xarray, pytest.

## ⚠️ Limites connues (transparence)

- **Branche `main` sur GitHub** : les développements locaux réalisés sur `feature/section5` doivent être fusionnés et poussés vers `origin main` pour que Binder (`.../main`) et les installations `uv` (`git+https://github.com/gadboisjean1000-arch/supela-k3-workspace.git@main`) servent les derniers modules.

| Script | Fonctionne sur Binder ? |
| -------- | -------------------------- |
| `run_eof_pca_netcdf.py` | ✅ Oui (scikit-learn, sans R) |
| `plus_core` (tests) | ✅ Oui (Python pur) |
| `run_eof.py` | ❌ Non — importe `pyEOF` → nécessite R |
| `run_eof_varimax_netcdf.py` | ❌ Non — importe `pyEOF` à la ligne 38 → nécessite R |

Pour faire fonctionner pyEOF sur Binder, il faudrait ajouter un `binder/apt.txt`
avec `r-base` et un `binder/install.R`, ce qui alourdit considérablement le build.
Alternative plus légère : réécrire les deux scripts pour éviter pyEOF, comme
`run_eof_pca_netcdf.py` le fait déjà.
