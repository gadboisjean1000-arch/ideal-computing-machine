# Tâche `supela-001-proxy-fail-closed`

Durcir le module `/app/proxy_gate.py` afin qu'il applique les invariants Zero-Trust **Supela-K3-Ω** en mode **fail-closed**.

## Spécification attendue

Implémenter dans `/app/proxy_gate.py` la fonction :

```python
def evaluate_proxy_config(
    proxy_url: str,
    tls_verify: bool = True,
    enable_system_trust_store: bool = True,
) -> dict:
```

### Règles de validation

1. **URL proxy (`proxy_url`)** :
   - La chaîne vide `""` est autorisée (aucun proxy forcé).
   - Sinon, `proxy_url` doit être une chaîne dont le schéma est strictement dans `{"http", "https", "socks5", "socks5h"}` et dont l'hôte (`hostname`) est non vide.
   - **Fail-closed** : toute URL contenant des identifiants en clair (`username`, `password`, ou `@` dans l'autorité `netloc`) doit être rejetée.
2. **Invariants TLS** :
   - `tls_verify` doit être strictement `True` (sinon rejet fail-closed).
   - `enable_system_trust_store` doit être strictement `True` (sinon rejet fail-closed).
3. **Format de sortie Supela** :
   - `status`: `"PASS"` si aucune erreur n'est relevée, sinon `"FAIL_CLOSED"`.
   - `errors`: liste de codes d'erreur explicites (vide si `"PASS"`).
   - `observed`: dictionnaire des faits observés (sans jamais exposer de secret ou d'identifiant en clair).
   - `inferred`: liste des inférences explicites.
   - `not_demonstrated`: liste des points non prouvés localement (ex. connectivité réseau réelle).
