# -*- coding: utf-8 -*-
"""Solution oracle locale pour supela-001-proxy-fail-closed."""

from __future__ import annotations

import pathlib
import sys

HARDENED_PROXY_GATE = '''# -*- coding: utf-8 -*-
"""Porte d'evaluation proxy durcie Supela-K3-Omega (fail-closed)."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

ALLOWED_SCHEMES = {"http", "https", "socks5", "socks5h"}


def evaluate_proxy_config(
    proxy_url: str,
    tls_verify: bool = True,
    enable_system_trust_store: bool = True,
) -> dict[str, Any]:
    """Valide une configuration proxy/TLS selon les invariants fail-closed Supela."""
    errors: list[str] = []
    observed: dict[str, Any] = {
        "proxy_supplied": bool(proxy_url),
        "tls_verify": tls_verify is True,
        "enable_system_trust_store": enable_system_trust_store is True,
    }
    inferred: list[str] = []
    not_demonstrated: list[str] = [
        "Connectivite reseau reelle vers le proxy ou la cible distante",
        "Presence effective d'un certificat racine interne dans le magasin systeme",
    ]

    if not isinstance(proxy_url, str):
        errors.append("invalid_proxy_type")
    elif proxy_url != "":
        parsed = urlsplit(proxy_url.strip())
        scheme = parsed.scheme.lower()
        observed["proxy_scheme"] = scheme
        if scheme not in ALLOWED_SCHEMES:
            errors.append(f"invalid_proxy_scheme:{scheme or 'missing'}")
        if not parsed.netloc or not parsed.hostname:
            errors.append("invalid_proxy_host:missing")
        if parsed.username is not None or parsed.password is not None or "@" in parsed.netloc:
            errors.append("fail_closed_plaintext_proxy_credentials_forbidden")
            observed["credentials_redacted"] = True

    if tls_verify is not True:
        errors.append("fail_closed_tls_verify_must_be_true")
    if enable_system_trust_store is not True:
        errors.append("fail_closed_system_trust_store_must_be_true")

    if not errors:
        inferred.append(
            "La configuration satisfait les invariants statiques Zero-Trust (aucun secret en clair, TLS actif, trust store OS actif)."
        )

    return {
        "status": "PASS" if not errors else "FAIL_CLOSED",
        "errors": errors,
        "observed": observed,
        "inferred": inferred,
        "not_demonstrated": not_demonstrated,
    }
'''


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    target_dir = pathlib.Path(args[0]) if args else pathlib.Path("/app")
    target_dir.mkdir(parents=True, exist_ok=True)
    target_file = target_dir / "proxy_gate.py"
    target_file.write_text(HARDENED_PROXY_GATE, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
