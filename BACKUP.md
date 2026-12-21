# Sauvegarde

## Aucune certification

Ce document ne doit pas être lu comme une certification ISO/IEC 27001, ITSG-33 ou autre. Lorsqu'un texte du dépôt écrit « en convergence vers » ces cadres, cela doit rester un objectif. Cela ne doit pas être cité comme une conformité.

## Ce que la sauvegarde doit faire

Le workflow `.github/workflows/backup.yml` doit, à chaque exécution :

- créer un bundle Git de toutes les références présentes dans le clone (`git bundle create --all`) ;
- écrire l'empreinte SHA-256 de ce bundle ;
- rejouer, dans le même job `backup-and-restore`, une restauration : `sha256sum -c`, `git bundle verify`, `git clone` depuis le bundle, puis comparaison du SHA de `HEAD` avec celui du clone d'origine ;
- déposer le bundle et le fichier SHA-256 en artefact, conservés 90 jours.

Le clone du job doit être un historique complet de la référence courante (`actions/checkout` avec `fetch-depth: 0`). Cela ne doit pas être présenté comme un miroir de toutes les branches distantes que ce clone n'a pas récupérées.

## Ce que la sauvegarde ne doit pas prétendre

- La copie ne doit pas être présentée comme une sauvegarde hors site ni comme une copie chiffrée chez un autre fournisseur. Elle reste sur l'infrastructure GitHub, le même fournisseur que le dépôt.
- Une copie hors site chiffrée ne doit pas être déclarée faite. C'est un écart qui reste au propriétaire (objectif seulement « en convergence vers » ISO/IEC 27001:2022 A.8.13 et NIST SP 800-53 CP-9).
- L'exécution planifiée (`schedule`) ne doit pas être présentée comme active depuis `main` tant que la branche par défaut du dépôt est `supela-k3-gouvernance`. GitHub n'exécute `schedule` que depuis la branche par défaut. `workflow_dispatch` ne doit pas non plus être présenté comme disponible avant que ce workflow figure sur cette branche par défaut.
- Le test de restauration sur une pull request doit être la preuve d'exécution retenue ici. Il ne doit pas être confondu avec une sauvegarde hors site.
