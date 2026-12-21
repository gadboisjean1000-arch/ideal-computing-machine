# -*- coding: utf-8 -*-
"""Porte d'evaluation proxy initiale (volontairement permissive / non conforme Supela)."""

from __future__ import annotations

from typing import Any


def evaluate_proxy_config(
    proxy_url: str,
    tls_verify: bool = True,
    enable_system_trust_store: bool = True,
) -> dict[str, Any]:
    """Version initiale defectueuse : accepte n'importe quelle configuration sans rejet fail-closed."""
    return {
        "ok": True,
        "proxy_url": proxy_url,
        "tls_verify": tls_verify,
        "enable_system_trust_store": enable_system_trust_store,
    }
