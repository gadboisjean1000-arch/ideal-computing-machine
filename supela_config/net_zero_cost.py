# -*- coding: utf-8 -*-
"""Outillage reseau & securite 0$ Supela-K3-Omega (inventaire, validation, templates).

100% stdlib-only, lecture seule sur l'hote, aucun appel reseau externe non sollicite,
aucun secret journalise (presence booleenne uniquement pour les variables proxy).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import platform
import shutil
import socket
import ssl
import tomllib
from typing import Any
from urllib.parse import urlsplit

REQUIRED_TOOL_DOMAINS: tuple[str, ...] = (
    "NET-FW-01",
    "NET-DPI-02",
    "NET-VPN-03",
    "NET-DIODE-04",
    "NET-PKI-05",
    "NET-PROXY-06",
    "NET-SIEM-07",
    "NET-SUPPLY-08",
    "NET-DIAG-09",
)
TEMPLATE_KINDS: tuple[str, ...] = (
    "nftables",
    "wireguard",
    "suricata",
    "caddy",
    "windows-firewall",
)
PROXY_ENV_VARS: tuple[str, ...] = (
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "NO_PROXY",
    "SSL_CERT_FILE",
    "SSL_CERT_DIR",
)


def _seal_payload(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _has_plaintext_credentials(url: str) -> bool:
    cleaned = url.strip()
    if not cleaned:
        return False
    parsed = urlsplit(cleaned)
    return bool(
        parsed.username is not None
        or parsed.password is not None
        or "@" in parsed.netloc
    )


def load_zero_cost_stack(repo_root: pathlib.Path) -> dict[str, Any]:
    """Charge le catalogue TOML de la stack reseau 0$."""
    stack_path = pathlib.Path(repo_root).resolve() / "supela_config" / "net_stack_zero_cost.toml"
    return tomllib.loads(stack_path.read_text(encoding="utf-8"))


def validate_zero_cost_stack(repo_root: pathlib.Path) -> dict[str, Any]:
    """Valide en mode fail-closed le catalogue net_stack_zero_cost.toml (cout strict = 0$)."""
    repo_root = pathlib.Path(repo_root).resolve()
    stack_path = repo_root / "supela_config" / "net_stack_zero_cost.toml"
    errors: list[str] = []

    if not stack_path.is_file():
        errors.append(f"zero_cost_stack_missing:{stack_path}")
        res = {
            "status": "FAIL_CLOSED",
            "errors": errors,
            "observed": {"stack_path": str(stack_path), "exists": False},
            "inferred": [],
            "not_demonstrated": [
                "Installation effective sur hote cible des binaires FOSS non presents localement."
            ],
        }
        res["k3_sha256"] = _seal_payload(res)
        return res

    try:
        data = tomllib.loads(stack_path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        errors.append(f"zero_cost_stack_parse_error:{exc}")
        res = {
            "status": "FAIL_CLOSED",
            "errors": errors,
            "observed": {"stack_path": str(stack_path), "exists": True},
            "inferred": [],
            "not_demonstrated": [],
        }
        res["k3_sha256"] = _seal_payload(res)
        return res

    meta = data.get("meta", {})
    tools = data.get("tools", [])

    if meta.get("max_allowed_cost_usd") != 0:
        errors.append("invariant_violation:meta.max_allowed_cost_usd_must_be_0")
    if meta.get("status") != "DRAFT":
        errors.append(f"rule4_unexpected_status:{meta.get('status')}")
    if not meta.get("temporal_context_utc") or not meta.get("revision_conditions"):
        errors.append("rule4_missing_metadata")

    seen_ids: list[str] = []
    if not isinstance(tools, list) or len(tools) < len(REQUIRED_TOOL_DOMAINS):
        errors.append("zero_cost_stack_insufficient_tools")
    else:
        for tool in tools:
            tid = str(tool.get("id", "")).strip()
            if not tid:
                errors.append("zero_cost_tool_missing_id")
                continue
            if tid in seen_ids:
                errors.append(f"zero_cost_duplicate_id:{tid}")
            seen_ids.append(tid)

            cost = tool.get("cost_usd")
            if isinstance(cost, bool) or cost != 0:
                errors.append(f"fail_closed_nonzero_cost_forbidden:{tid}:{cost}")

            for field in (
                "domain",
                "license",
                "windows_install",
                "linux_install",
                "limits_not_demonstrated",
            ):
                if not str(tool.get(field, "")).strip():
                    errors.append(f"zero_cost_missing_field:{tid}:{field}")

            for list_field in ("primary_tools", "binary_probes"):
                val = tool.get(list_field)
                if not isinstance(val, list) or not val:
                    errors.append(f"zero_cost_missing_list:{tid}:{list_field}")

    for req_id in REQUIRED_TOOL_DOMAINS:
        if req_id not in seen_ids:
            errors.append(f"zero_cost_missing_domain:{req_id}")

    res = {
        "status": "PASS" if not errors else "FAIL_CLOSED",
        "errors": errors,
        "observed": {
            "stack_path": str(stack_path),
            "tool_count": len(tools) if isinstance(tools, list) else 0,
            "tool_ids": seen_ids,
            "max_allowed_cost_usd": meta.get("max_allowed_cost_usd"),
        },
        "inferred": [
            "Tous les composants declares dans net_stack_zero_cost.toml sont a 0$ (open-source ou natifs OS)."
        ],
        "not_demonstrated": [
            "Disponibilite physique sur cet hote des outils necessitant une installation manuelle (OPNsense, Suricata, WireGuard, step-ca, Wazuh).",
            "Certification materielle ou reglementaire (Data Diode optique, HSM qualifie, IEC 62443, ANSSI).",
        ],
        "rule4_metadata": {
            "status": meta.get("status"),
            "temporal_context_utc": meta.get("temporal_context_utc"),
            "revision_conditions": meta.get("revision_conditions", []),
            "archiving_mode": meta.get("archiving_mode"),
        },
    }
    res["k3_sha256"] = _seal_payload(res)
    return res


def inventory_local_net_tools(repo_root: pathlib.Path) -> dict[str, Any]:
    """Inventorie les binaires reseau/securite 0$ presents dans le PATH local sans appel reseau."""
    repo_root = pathlib.Path(repo_root).resolve()
    validation = validate_zero_cost_stack(repo_root)
    errors = list(validation["errors"])

    probes: set[str] = {
        "curl",
        "ssh",
        "openssl",
        "git",
        "python",
        "uv",
        "netsh",
        "nft",
        "wg",
        "tshark",
        "nmap",
        "trivy",
        "gitleaks",
        "docker",
    }
    if validation["status"] == "PASS":
        stack = load_zero_cost_stack(repo_root)
        for tool in stack.get("tools", []):
            for b in tool.get("binary_probes", []):
                probes.add(str(b))

    binaries: dict[str, dict[str, Any]] = {}
    for name in sorted(probes):
        resolved = shutil.which(name)
        binaries[name] = {
            "available": resolved is not None,
            "path": resolved,
        }

    proxy_env_presence: dict[str, bool] = {}
    proxy_credential_errors: list[str] = []
    for var_name in PROXY_ENV_VARS:
        val = os.environ.get(var_name, "")
        proxy_env_presence[var_name] = bool(val.strip())
        if var_name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY") and _has_plaintext_credentials(val):
            proxy_credential_errors.append(
                f"fail_closed_plaintext_proxy_credentials_in_env:{var_name}"
            )

    errors.extend(proxy_credential_errors)
    available_count = sum(1 for info in binaries.values() if info["available"])

    report = {
        "status": "PASS" if not errors else "FAIL_CLOSED",
        "errors": errors,
        "observed": {
            "platform": platform.platform(),
            "binaries_checked": len(binaries),
            "binaries_available_count": available_count,
            "binaries": binaries,
            "proxy_env_present": proxy_env_presence,
        },
        "inferred": [
            "Inventaire realise hors-ligne par resolution PATH et presence booleenne des variables d'environnement (zero secret journalise)."
        ],
        "not_demonstrated": [
            "Bon fonctionnement authentifie derriere un proxy d'entreprise (HTTP 407) ou pare-feu externe."
        ],
    }
    report["k3_sha256"] = _seal_payload(report)
    return report


def probe_local_network() -> dict[str, Any]:
    """Diagnostic reseau et TLS local (100% hors-ligne, boucle locale et magasin CA OS)."""
    hostname = socket.gethostname()
    loopback_ok = False
    try:
        info = socket.getaddrinfo("127.0.0.1", None)
        loopback_ok = len(info) > 0
    except OSError:
        loopback_ok = False

    verify_paths = ssl.get_default_verify_paths()
    report = {
        "status": "PASS" if loopback_ok else "FAIL_CLOSED",
        "errors": [] if loopback_ok else ["loopback_resolution_failed"],
        "observed": {
            "hostname": hostname,
            "system": platform.system(),
            "release": platform.release(),
            "loopback_127_0_0_1_ok": loopback_ok,
            "ssl_cafile_env": bool(os.environ.get(verify_paths.openssl_cafile_env or "", "")),
            "ssl_capath_env": bool(os.environ.get(verify_paths.openssl_capath_env or "", "")),
            "openssl_cafile_exists": bool(
                verify_paths.openssl_cafile and pathlib.Path(verify_paths.openssl_cafile).is_file()
            ),
        },
        "inferred": [
            "La pile socket boucle locale et la configuration TLS par defaut ont ete inspectees sans trafic sortant."
        ],
        "not_demonstrated": [
            "Connectivite Internet sortante, resolution DNS externe ou negociation TLS distante."
        ],
    }
    report["k3_sha256"] = _seal_payload(report)
    return report


def generate_zero_cost_template(kind: str) -> str:
    """Genere un modele de configuration 0$ (sortie texte uniquement, zero secret integre)."""
    normalized = str(kind).strip().lower()

    if normalized == "nftables":
        return "\n".join(
            [
                "#!/usr/sbin/nft -f",
                "# Supela-K3-Omega — Segmentation Purdue 0$ (nftables)",
                "flush ruleset",
                "",
                "table inet supela_purdue {",
                "    chain forward {",
                "        type filter hook forward priority 0; policy drop;",
                "        ct state established,related accept",
                "        # Interdire tout pont direct L4 Enterprise -> L3 Production / L2 Fieldbus",
                '        iifname "eth_l4" oifname { "eth_l3", "eth_l2" } drop',
                "        # Autoriser L4 -> DMZ OT (bastion/proxy) et Supervision -> L3 OPC UA",
                '        iifname "eth_l4" oifname "eth_dmz" tcp dport { 443, 8443 } accept',
                '        iifname "eth_l35" oifname "eth_l3" tcp dport 4840 accept',
                "    }",
                "}",
            ]
        )

    if normalized == "wireguard":
        return "\n".join(
            [
                "# Supela-K3-Omega — Tunnel Zero-Trust 0$ (WireGuard)",
                "# Generez vos cles localement avec : wg genkey | tee private.key | wg pubkey > public.key",
                "[Interface]",
                "Address = 10.77.0.1/24",
                "ListenPort = 51820",
                "PrivateKey = <RUN_wg_genkey_LOCALLY>",
                "",
                "[Peer]",
                "PublicKey = <PEER_PUBLIC_KEY_FROM_wg_pubkey>",
                "AllowedIPs = 10.77.0.2/32",
                "PersistentKeepalive = 25",
            ]
        )

    if normalized == "suricata":
        return "\n".join(
            [
                "# Supela-K3-Omega — Regle IDS OT 0$ (Suricata Modbus TCP)",
                "# Alerte sur ecriture Modbus TCP (codes fonction 5, 6, 15, 16) hors zone supervision autorisee",
                'alert tcp !$SUPERVISION_NET any -> $PLC_NET 502 (msg:"SUPELA OT Unauthorized Modbus Write Attempt"; modbus: function 5,6,15,16; classtype:attempted-admin; sid:9001001; rev:1;)',
            ]
        )

    if normalized == "caddy":
        return "\n".join(
            [
                "# Supela-K3-Omega — Reverse Proxy mTLS 0$ (Caddy)",
                "https://supela-dmz.internal {",
                "    tls {",
                "        protocols tls1.3",
                "        client_auth {",
                "            mode require_and_verify",
                "            trusted_ca_cert_file /etc/supela/pki/ot_ca.crt",
                "        }",
                "    }",
                "    reverse_proxy 127.0.0.1:8080",
                "}",
            ]
        )

    if normalized == "windows-firewall":
        return "\n".join(
            [
                "# Supela-K3-Omega — Apercu Pare-feu Windows 0$ (PowerShell Administrateur)",
                "# Verification prealable avant application : utilisez -WhatIf pour previsualiser",
                'New-NetFirewallRule -DisplayName "Supela-Block-Inbound-Modbus-IT" -Direction Inbound -Protocol TCP -LocalPort 502 -Action Block -Profile Public,Domain -WhatIf',
                'New-NetFirewallRule -DisplayName "Supela-Allow-Loopback-API" -Direction Inbound -Protocol TCP -LocalPort 8080 -RemoteAddress 127.0.0.1 -Action Allow -WhatIf',
            ]
        )

    raise ValueError(f"Modele inconnu '{kind}'. Valeurs autorisees : {', '.join(TEMPLATE_KINDS)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Outillage reseau & securite 0$ Supela-K3-Omega."
    )
    parser.add_argument(
        "--mode",
        choices=("inventory", "stack", "probe", "template", "validate"),
        default="inventory",
        help="Mode d'execution.",
    )
    parser.add_argument(
        "--template",
        choices=TEMPLATE_KINDS,
        default="nftables",
        help="Modele de configuration 0$ a generer lorsque --mode template est actif.",
    )
    parser.add_argument(
        "--repo-root",
        type=pathlib.Path,
        default=pathlib.Path(__file__).resolve().parent.parent,
        help="Racine du depot Supela.",
    )
    args = parser.parse_args(argv)
    repo_root = args.repo_root.resolve()

    if args.mode == "template":
        print(generate_zero_cost_template(args.template))
        return 0
    if args.mode == "stack":
        payload = load_zero_cost_stack(repo_root)
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0
    if args.mode == "validate":
        res = validate_zero_cost_stack(repo_root)
    elif args.mode == "probe":
        res = probe_local_network()
    else:
        res = inventory_local_net_tools(repo_root)

    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
