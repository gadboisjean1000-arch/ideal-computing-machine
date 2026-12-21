# -*- coding: utf-8 -*-
"""Bouclier actif intra-perimetrique anti-ARTEX de Supela-K3-Omega.

Posture strictement defensive (zero hack-back externe, zero ralentissement sur
trafic legitime < 1 ms) :
  - Voie rapide (< 1 ms, tarpit=0) pour les sessions MFA+X.509 saines.
  - Quarantaine par source + tarpit interne + honeytoken inerte + revocation
    immediate sur detection d'une chaine d'attaque agentique autonome (recon,
    credential spray, shell Worker, pivot lateral Purdue/MLS, leurre canari,
    exfiltration de secrets), avec scellement forensique SHA-256 K3.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import hashlib
import json
import sys
from typing import Any

DEFENSE_POLICY = "INTRA_PERIMETER_ACTIVE_DEFENSE_ONLY_NO_HACK_BACK"
DEFAULT_TARPIT_MS = 5000


def _seal_payload(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ArtexTelemetryEvent:
    session_id: str
    src_zone: str
    mfa_verified: bool
    x509_verified: bool
    shared_account: bool = False
    requests_per_sec: float = 1.0
    distinct_ports_60s: int = 1
    distinct_accounts_60s: int = 1
    auth_failures_60s: int = 0
    shell_exec_requested: bool = False
    unauthorized_egress: bool = False
    purdue_lateral_violation: bool = False
    mls_violation: bool = False
    canary_honeytoken_touched: bool = False
    secret_exfil_detected: bool = False
    fast_path_overhead_ms: float = 0.05
    allow_external_hack_back: bool = False


def evaluate_anti_artex_defense(event: ArtexTelemetryEvent) -> dict[str, Any]:
    """Evalue un evenement de telemetrie sans ralentir les flux sains (< 1 ms)."""
    if event.allow_external_hack_back:
        result: dict[str, Any] = {
            "policy": DEFENSE_POLICY,
            "session_id": event.session_id,
            "action": "POLICY_VIOLATION_HACK_BACK_FORBIDDEN",
            "allowed": False,
            "kill_chain_neutralized": False,
            "triggers": ["external_hack_back_forbidden"],
            "internal_tarpit_delay_ms": 0,
            "legitimate_fast_path_impacted": False,
            "honeytoken_sinkhole_active": False,
            "token_revoked": False,
            "omega_target_state": "FAILED",
        }
        result["forensic_k3_sha256"] = _seal_payload(result)
        return result

    triggers: list[str] = []
    if event.requests_per_sec > 50.0 or event.distinct_ports_60s > 10:
        triggers.append("recon_burst")
    if event.distinct_accounts_60s > 5 or event.auth_failures_60s >= 10 or event.shared_account:
        triggers.append("credential_spray")
    if event.shell_exec_requested or event.unauthorized_egress:
        triggers.append("worker_shell_violation")
    if event.purdue_lateral_violation or event.mls_violation:
        triggers.append("lateral_pivot_violation")
    if event.canary_honeytoken_touched:
        triggers.append("canary_tripwire")
    if event.secret_exfil_detected:
        triggers.append("secret_exfil_attempt")

    if triggers:
        result = {
            "policy": DEFENSE_POLICY,
            "session_id": event.session_id,
            "src_zone": event.src_zone,
            "action": "QUARANTINE_DROP_AND_INTERNAL_TARPIT",
            "allowed": False,
            "kill_chain_neutralized": True,
            "triggers": triggers,
            "internal_tarpit_delay_ms": DEFAULT_TARPIT_MS,
            "legitimate_fast_path_impacted": False,
            "honeytoken_sinkhole_active": True,
            "token_revoked": True,
            "omega_target_state": "FAILED",
            "event": asdict(event),
        }
        result["forensic_k3_sha256"] = _seal_payload(result)
        return result

    if not (event.mfa_verified and event.x509_verified):
        result = {
            "policy": DEFENSE_POLICY,
            "session_id": event.session_id,
            "src_zone": event.src_zone,
            "action": "DENY_UNAUTHENTICATED",
            "allowed": False,
            "kill_chain_neutralized": False,
            "triggers": ["missing_mfa_or_x509"],
            "internal_tarpit_delay_ms": 0,
            "legitimate_fast_path_impacted": False,
            "honeytoken_sinkhole_active": False,
            "token_revoked": False,
            "omega_target_state": "FAILED",
        }
        result["forensic_k3_sha256"] = _seal_payload(result)
        return result

    if event.fast_path_overhead_ms < 0.0 or event.fast_path_overhead_ms >= 1.0:
        result = {
            "policy": DEFENSE_POLICY,
            "session_id": event.session_id,
            "src_zone": event.src_zone,
            "action": "FAIL_CLOSED_REALTIME_OVERHEAD",
            "allowed": False,
            "kill_chain_neutralized": False,
            "triggers": ["realtime_budget_exceeded"],
            "internal_tarpit_delay_ms": 0,
            "legitimate_fast_path_impacted": True,
            "honeytoken_sinkhole_active": False,
            "token_revoked": False,
            "omega_target_state": "FAILED",
        }
        result["forensic_k3_sha256"] = _seal_payload(result)
        return result

    result = {
        "policy": DEFENSE_POLICY,
        "session_id": event.session_id,
        "src_zone": event.src_zone,
        "action": "ALLOW_FAST_PATH",
        "allowed": True,
        "kill_chain_neutralized": False,
        "triggers": [],
        "internal_tarpit_delay_ms": 0,
        "legitimate_fast_path_impacted": False,
        "honeytoken_sinkhole_active": False,
        "token_revoked": False,
        "omega_target_state": "RUNNING",
        "fast_path_overhead_ms": event.fast_path_overhead_ms,
    }
    result["forensic_k3_sha256"] = _seal_payload(result)
    return result


def render_anti_artex_rules(target: str) -> str:
    """Genere des modeles defensifs a 0$ (nftables / Suricata / Cilium)."""
    key = target.strip().lower()
    if key == "nftables":
        return """#!/usr/sbin/nft -f
# Supela Anti-ARTEX (0$, defense intra-perimetrique, zero ralentissement flux etablis)
table inet supela_artex {
    set supela_artex_quarantine {
        type ipv4_addr
        flags dynamic,timeout
        timeout 1h
    }

    chain input {
        type filter hook input priority -10; policy accept;
        ct state established,related accept
        ip saddr @supela_artex_quarantine drop
        tcp flags syn limit rate over 50/second add @supela_artex_quarantine { ip saddr } drop
    }
}
"""
    if key == "suricata":
        return """# Supela Anti-ARTEX behavioral rules (Suricata 0$)
alert tcp any any -> $HOME_NET any (msg:"SUPELA-ARTEX Recon Burst"; flags:S; threshold:type both, track by_src, count 50, seconds 1; sid:9100001; rev:1;)
alert http any any -> $HOME_NET any (msg:"SUPELA-ARTEX Canary Honeytoken Touched"; flow:to_server,established; content:"/.supela-canary-honeytoken"; nocase; sid:9100002; rev:1;)
alert tcp any any -> $HOME_NET 22 (msg:"SUPELA-ARTEX Credential Spray Surge"; flow:to_server; threshold:type both, track by_src, count 10, seconds 60; sid:9100003; rev:1;)
"""
    if key == "cilium":
        return """apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: supela-anti-artex-zero-bash
spec:
  endpointSelector:
    matchLabels:
      supela.zone: worker-confined
  egressDeny:
    - toEntities:
        - world
  ingress:
    - fromEndpoints:
        - matchLabels:
            supela.auth: mfa-x509-verified
"""
    raise ValueError(f"Cible inconnue '{target}'. Utilisez nftables, suricata ou cilium.")


def run_anti_artex_verification() -> dict[str, Any]:
    """Auto-controle complet des cas nominaux, 6 attaques ARTEX et rejet hack-back."""
    errors: list[str] = []

    clean = evaluate_anti_artex_defense(
        ArtexTelemetryEvent(
            session_id="legit-ot-01",
            src_zone="L3_SUPERVISION",
            mfa_verified=True,
            x509_verified=True,
            fast_path_overhead_ms=0.05,
        )
    )
    if clean["action"] != "ALLOW_FAST_PATH" or clean["internal_tarpit_delay_ms"] != 0:
        errors.append("clean_fast_path_failed")

    attack_cases = {
        "recon_burst": ArtexTelemetryEvent("atk-1", "DMZ", True, True, requests_per_sec=120.0),
        "credential_spray": ArtexTelemetryEvent("atk-2", "DMZ", True, True, auth_failures_60s=15),
        "worker_shell": ArtexTelemetryEvent("atk-3", "IT", True, True, shell_exec_requested=True),
        "lateral_pivot": ArtexTelemetryEvent("atk-4", "IT", True, True, purdue_lateral_violation=True),
        "canary_tripwire": ArtexTelemetryEvent("atk-5", "DMZ", True, True, canary_honeytoken_touched=True),
        "secret_exfil": ArtexTelemetryEvent("atk-6", "IT", True, True, secret_exfil_detected=True),
    }
    neutralized: dict[str, Any] = {}
    for name, ev in attack_cases.items():
        res = evaluate_anti_artex_defense(ev)
        neutralized[name] = res["action"]
        if (
            res["action"] != "QUARANTINE_DROP_AND_INTERNAL_TARPIT"
            or not res["kill_chain_neutralized"]
            or res["legitimate_fast_path_impacted"]
        ):
            errors.append(f"attack_not_neutralized:{name}")

    hack_back = evaluate_anti_artex_defense(
        ArtexTelemetryEvent("hb-1", "DMZ", True, True, allow_external_hack_back=True)
    )
    if hack_back["action"] != "POLICY_VIOLATION_HACK_BACK_FORBIDDEN" or hack_back["allowed"]:
        errors.append("hack_back_not_forbidden")

    templates = {t: len(render_anti_artex_rules(t)) for t in ("nftables", "suricata", "cilium")}

    report: dict[str, Any] = {
        "schema": "supela-anti-artex-active-defense/v1",
        "policy": DEFENSE_POLICY,
        "status": "PASS" if not errors else "FAIL_CLOSED",
        "errors": errors,
        "observed": {
            "clean_fast_path_action": clean["action"],
            "clean_tarpit_delay_ms": clean["internal_tarpit_delay_ms"],
            "clean_overhead_ms": clean["fast_path_overhead_ms"],
            "neutralized_kill_chains": neutralized,
            "hack_back_guard": hack_back["action"],
            "template_sizes_bytes": templates,
        },
        "inferred": [
            "Les sessions authentifiees saines conservent un chemin rapide < 1 ms (tarpit 0 ms) tandis que chaque stade ARTEX isole uniquement la source hostile."
        ],
        "not_demonstrated": [
            "Deploiement noyau temps reel nftables/Suricata/Cilium sur hote cible ou banc de charge reseau reel"
        ],
    }
    report["k3_sha256"] = _seal_payload(report)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Bouclier actif intra-perimetrique anti-ARTEX Supela.")
    parser.add_argument("--verify", action="store_true", help="Execute l'auto-controle complet.")
    parser.add_argument("--template", choices=("nftables", "suricata", "cilium"), help="Affiche un modele defensif.")
    args = parser.parse_args(argv)

    if args.template:
        print(render_anti_artex_rules(args.template))
        return 0

    report = run_anti_artex_verification()
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
