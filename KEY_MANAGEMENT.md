# Gestion des clés

## Aucune certification

Ce document ne doit pas être lu comme une certification FIPS, ISO/IEC 27001, ITSG-33 ou autre. « En convergence vers » ces cadres, lorsqu'un texte du dépôt l'écrit, doit rester un objectif. Cela ne doit pas être cité comme une conformité, ni comme une validation cryptographique.

## Règles

- Un secret, une clé privée, un jeton ou un mot de passe ne doit pas être commité dans ce dépôt.
- Une clé, une signature ou une approbation humaine ne doit pas être inventée par un document ou par un agent. Ce fichier ne signe rien.
- Le coffre local de la clé API Mistral, lorsqu'il est utilisé, doit rester hors du dépôt Git. Le script `supela_config/supela_secrets.ps1` chiffre via DPAPI Windows et ne doit pas être présenté comme un HSM, un TPM ou une cérémonie de clés.
- Une spécification qui place un mot de passe en clair dans une URL ne doit pas être acceptée. Le dépôt rejette déjà, en mode fail-closed, les URL de proxy et les spécifications Git de la forme `user:password@`.
- Cette vague ne doit pas réécrire la cryptographie du dépôt.
- Un module matériel (HSM, TPM, diode) ne doit pas être déclaré présent. Il n'est pas démontré.

## Écart résiduel

La gestion institutionnelle des clés (établissement, rotation prouvée, HSM, FIPS) ne doit pas être considérée comme couverte. Elle reste au propriétaire.
