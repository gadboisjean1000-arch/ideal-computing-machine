# -*- coding: utf-8 -*-
"""Adaptateur Zero-Trust Supela-K3-Omega pour le SDK officiel Mistral."""

from __future__ import annotations

import argparse
import os
import sys
from typing import Any, Mapping
from urllib.parse import urlsplit

from .runner import seal_trajectory_record

ALLOWED_MODELS = (
    "mistral-large-latest",
    "mistral-medium-latest",
    "mistral-small-latest",
)
PROXY_ENV_KEYS = (
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
)
PLACEHOLDER_API_KEYS = {"YOUR_API_KEY", "REPLACE_ME", "CHANGEME"}


def _resolve_mistral_client_cls() -> Any | None:
    try:
        from mistralai.client import Mistral  # type: ignore

        return Mistral
    except Exception:
        try:
            from mistralai import Mistral  # type: ignore

            return Mistral
        except Exception:
            return None


def _check_proxy_env_zero_trust(env_map: Mapping[str, str]) -> tuple[dict[str, bool], list[str]]:
    presence: dict[str, bool] = {}
    errors: list[str] = []
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
        val = env_map.get(key) or env_map.get(key.lower()) or ""
        presence[key] = bool(val.strip())
    for key in PROXY_ENV_KEYS:
        val = env_map.get(key, "")
        if not val or not val.strip():
            continue
        parsed = urlsplit(val.strip())
        if parsed.username is not None or parsed.password is not None or "@" in parsed.netloc:
            errors.append(f"fail_closed_proxy_credentials_forbidden:{key}")
    return presence, errors


def call_mistral_chat(
    prompt: str,
    model: str = "mistral-large-latest",
    dry_run: bool = False,
    env: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Prepare ou execute un appel chat Mistral sous invariants Supela-K3-Omega."""
    env_map: Mapping[str, str] = os.environ if env is None else env
    errors: list[str] = []

    if not isinstance(prompt, str) or not prompt.strip():
        errors.append("fail_closed_empty_prompt")
    if model not in ALLOWED_MODELS:
        errors.append(f"fail_closed_disallowed_model:{model}")

    proxy_presence, proxy_errors = _check_proxy_env_zero_trust(env_map)
    errors.extend(proxy_errors)

    api_key = env_map.get("MISTRAL_API_KEY", "").strip()
    api_key_present = bool(api_key)
    api_key_is_placeholder = api_key.upper() in PLACEHOLDER_API_KEYS

    mistral_cls = _resolve_mistral_client_cls()
    sdk_available = mistral_cls is not None

    observed: dict[str, Any] = {
        "python_version": sys.version.split()[0],
        "model": model,
        "dry_run": dry_run,
        "sdk_available": sdk_available,
        "api_key_present": api_key_present,
        "proxy_env_presence": proxy_presence,
    }
    inferred: list[str] = []
    not_demonstrated: list[str] = []
    response_content: str | None = None

    if dry_run:
        inferred.append(
            "Verification statique Zero-Trust effectuee sans appel reseau (dry_run=True)."
        )
        not_demonstrated.extend(
            [
                "Validite distante de MISTRAL_API_KEY aupres de l'API Mistral",
                "Connectivite TLS/proxy effective vers https://api.mistral.ai",
            ]
        )
    else:
        if not api_key_present:
            errors.append("fail_closed_missing_MISTRAL_API_KEY")
        elif api_key_is_placeholder:
            errors.append("fail_closed_placeholder_MISTRAL_API_KEY")
        if not sdk_available:
            errors.append("fail_closed_mistralai_sdk_not_installed")

        if not errors and mistral_cls is not None:
            client = mistral_cls(api_key=api_key)
            response = client.chat.complete(
                model=model,
                messages=[{"role": "user", "content": prompt}],
            )
            response_content = response.choices[0].message.content
            observed["response_received"] = True
            inferred.append("Reponse recue via le SDK officiel mistralai.")
        else:
            not_demonstrated.append(
                "Appel chat.complete non execute (garde-fou fail-closed declenche)."
            )

    payload: dict[str, Any] = {
        "framework": "Supela-K3-Omega",
        "status": "PASS" if not errors else "FAIL_CLOSED",
        "errors": errors,
        "observed": observed,
        "inferred": inferred,
        "not_demonstrated": not_demonstrated,
    }
    if response_content is not None:
        payload["response_content"] = response_content

    return seal_trajectory_record(payload)


def main(argv: list[str] | None = None) -> int:
    import json

    parser = argparse.ArgumentParser(
        description="Adaptateur Zero-Trust Supela-K3-Omega pour Mistral SDK."
    )
    parser.add_argument(
        "--prompt",
        default="Hello!",
        help="Message utilisateur a transmettre au modele.",
    )
    parser.add_argument(
        "--model",
        default="mistral-large-latest",
        help="Modele Mistral autorise (mistral-large-latest, mistral-medium-latest, mistral-small-latest).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Valide la posture Zero-Trust sans effectuer d'appel reseau.",
    )
    args = parser.parse_args(argv)
    report = call_mistral_chat(
        prompt=args.prompt,
        model=args.model,
        dry_run=args.dry_run,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
