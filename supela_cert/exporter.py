# -*- coding: utf-8 -*-
"""Generateur deterministe CCTP, RTM, diagramme Purdue Mermaid et paquet d'audit K3."""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import tomllib
from typing import Any

from .emergence import compile_supela_emergences, render_emergence_markdown
from .gates import generate_local_sbom
from .validator import validate_supela_cert


def _seal_payload(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def load_cert_profile(repo_root: pathlib.Path) -> dict[str, Any]:
    profile_path = pathlib.Path(repo_root).resolve() / "supela_cert" / "cert_profile.toml"
    return tomllib.loads(profile_path.read_text(encoding="utf-8"))


def render_purdue_mermaid() -> str:
    """Retourne le diagramme Mermaid corrige (Purdue / IEC 62443 Zones & Conduits)."""
    return "\n".join(
        [
            "```mermaid",
            "flowchart TD",
            '    subgraph L4["Niveau 4 : Enterprise (IT)"]',
            '        ERP["ERP / MES"]',
            '        SIEM_SI["SIEM Centralise"]',
            '        User["Utilisateurs IT / Ingenieurs (MFA + Smart Card)"]',
            "    end",
            "",
            '    subgraph DMZ["DMZ OT (Zone de Demilitarisation)"]',
            '        Diode["Data Diode Optique Unidirectionnelle (OT -> IT)"]',
            '        Gateway["Passerelle Bastion / Proxy Industriel"]',
            '        PKI["PKI / Autorite de Certificats X.509 OT"]',
            "    end",
            "",
            '    subgraph L35["Niveau 3.5 : Supervision (Zone A)"]',
            '        HMI["HMI / Stations de Supervision Durcies"]',
            '        AppServer["Serveurs EaaS (Hyperviseur / Noyau PREEMPT_RT)"]',
            '        Container["Conteneurs EaaS (cgroups v2 CPU dedie + SR-IOV)"]',
            '        DB["Base Historienne"]',
            "    end",
            "",
            '    subgraph L3["Niveau 3 : Production (Zone B)"]',
            '        Firewall1["Pare-feu Industriel DPI (ASIC/FPGA Modbus/Profinet/OPC UA)"]',
            '        PLC["PLC / RTU"]',
            '        SCADA["Serveur SCADA"]',
            "    end",
            "",
            '    subgraph L2["Niveau 2 : Fieldbus (Conduit Critique)"]',
            '        Sensors["Capteurs / Actionneurs (< 1 ms)"]',
            "    end",
            "",
            '    subgraph Trust["Infrastructure de Confiance (Hardware Root of Trust)"]',
            '        HSM["HSM Certifie (Cles & Signature)"]',
            '        TPM["TPM 2.0 (Secure Boot & Attestation)"]',
            '        WORM["Stockage WORM (Logs Immuables)"]',
            "    end",
            "",
            "    User --> Gateway",
            "    ERP --> Gateway",
            "    Gateway --> HMI",
            "    HMI --> Firewall1",
            "    AppServer --> Firewall1",
            "    Container --> AppServer",
            "    Firewall1 --> PLC",
            "    Firewall1 --> SCADA",
            "    PLC --> Sensors",
            "",
            "    AppServer --> Diode",
            "    Diode --> SIEM_SI",
            "",
            "    HMI -.-> PKI",
            "    AppServer -.-> PKI",
            "    PKI -.-> HSM",
            "    Container -.-> TPM",
            "    AppServer --> WORM",
            "    Container --> WORM",
            "```",
        ]
    )


def render_cctp_markdown(profile: dict[str, Any]) -> str:
    """Genere le Cahier des Charges Technique Particulier (CCTP) au format Markdown."""
    cctp = profile.get("cctp", {})
    inv = profile.get("invariants", {})
    weights = cctp.get("evaluation_weights", {})
    meta = profile.get("meta", {})

    lines: list[str] = [
        f"# Cahier des Charges Technique (CCTP) — {cctp.get('reference', 'PROJET-OT-SEC-2026')}",
        "",
        f"**Objet :** {cctp.get('title', '')}",
        f"**Normes de reference :** {', '.join(cctp.get('reference_standards', []))}",
        f"**Statut Regle 4 :** `{meta.get('status', 'DRAFT')}` | **Contexte :** `{meta.get('temporal_context_utc', '')}`",
        "",
        "## 1. Perimetre & Invariants Non-Negociables",
        "",
        f"- Determinisme temps reel strict : latence `< {inv.get('max_realtime_latency_ms', 1.0)} ms`, jitter moyen `< {inv.get('max_realtime_jitter_us', 10.0)} us`.",
        f"- Disponibilite cible : `{inv.get('min_availability_percent', 99.999)}%` | RTO maximal : `<= {inv.get('max_rto_minutes', 15)} minutes`.",
        "- Segmentation Purdue / IEC 62443 (zero pont direct L4 Enterprise -> L3 Production / L2 Fieldbus).",
        "- Hardware Root of Trust (TPM 2.0, Secure Boot, HSM), SBOM signe et stockage de logs immuable WORM.",
        "- Zero compte administrateur partage ; MFA materielle et certificats X.509 obligatoires.",
        "",
        "## 2. Livrables Attendus",
        "",
    ]
    for item in cctp.get("deliverables", []):
        lines.append(f"- {item}")

    lines.extend(["", "## 3. Exigences de Formation & Habilitation", ""])
    for item in cctp.get("training_requirements", []):
        lines.append(f"- {item}")

    lines.extend(["", "## 4. Criteres de Reception FAT / SAT", ""])
    for item in cctp.get("acceptance_criteria", []):
        lines.append(f"- {item}")

    weight_labels = {
        "normative_compliance": "Conformite Normative (IEC 62443, CC, NIST, ISO 19011)",
        "realtime_performance": "Performance Temps Reel (latence & jitter cyclictest)",
        "intrinsic_security": "Securite Intrinseque (HSM, TPM, Secure Boot, Data Diodes)",
        "sector_experience": "Experience Sectorielle (OT, Gouvernement, Defense)",
        "tco_5y": "Cout Total de Possession (TCO sur 5 ans)",
    }
    lines.extend(
        [
            "",
            "## 5. Grille d'Evaluation des Offres (Total = 100%)",
            "",
            "| Critere | Poids | Description |",
            "| --- | --- | --- |",
        ]
    )
    for key, pct in weights.items():
        lines.append(f"| {key} | {pct}% | {weight_labels.get(key, key)} |")

    return "\n".join(lines)


def render_rtm_markdown(profile: dict[str, Any]) -> str:
    """Genere la Matrice de Tracabilite des Exigences (RTM) au format Markdown."""
    reqs = profile.get("requirements", [])
    lines: list[str] = [
        "# Matrice de Tracabilite des Exigences (RTM) — Supela-K3-Omega",
        "",
        "| ID | Secteur | Pilier | Norme | Exigence | Methode de Verification | Statut Preuve | Reference Test | Critere d'Acceptation |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for req in reqs:
        lines.append(
            "| {id} | {sector} | {pillar} | {standard} | {title} | {verification_method} | `{evidence_status}` | `{test_ref}` | {acceptance_criteria} |".format(
                id=req.get("id", ""),
                sector=req.get("sector", ""),
                pillar=req.get("pillar", ""),
                standard=req.get("standard", ""),
                title=req.get("title", ""),
                verification_method=req.get("verification_method", ""),
                evidence_status=req.get("evidence_status", ""),
                test_ref=req.get("test_ref", ""),
                acceptance_criteria=req.get("acceptance_criteria", ""),
            )
        )
    return "\n".join(lines)


def build_audit_package(repo_root: pathlib.Path) -> dict[str, Any]:
    """Assemble le paquet d'audit ISO 19011:2026 (validation + SBOM + couverture RTM)."""
    repo_root = pathlib.Path(repo_root).resolve()
    profile = load_cert_profile(repo_root)
    validation = validate_supela_cert(repo_root, check_integrity=True)
    sbom = generate_local_sbom(repo_root)

    reqs = profile.get("requirements", [])
    status_counts: dict[str, int] = {}
    for req in reqs:
        st = str(req.get("evidence_status", "UNKNOWN"))
        status_counts[st] = status_counts.get(st, 0) + 1

    package: dict[str, Any] = {
        "schema": "supela-k3-audit-package/v1",
        "audit_standard": profile.get("meta", {}).get("audit_standard", "ISO 19011:2026"),
        "cctp_reference": profile.get("cctp", {}).get("reference", ""),
        "validation_report": validation,
        "local_sbom": sbom,
        "rtm_summary": {
            "total_requirements": len(reqs),
            "by_evidence_status": status_counts,
        },
        "status": (
            "PASS"
            if validation.get("status") == "PASS" and sbom.get("status") == "PASS"
            else "FAIL_CLOSED"
        ),
    }
    package["k3_sha256"] = _seal_payload(package)
    return package


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Exportateur Supela-K3-Omega (CCTP, RTM, Mermaid, SBOM, Audit JSON)."
    )
    parser.add_argument(
        "--format",
        choices=("cctp", "rtm", "mermaid", "sbom", "json", "emergence", "emergence-md"),
        default="json",
        help="Format d'export a generer.",
    )
    parser.add_argument(
        "--repo-root",
        type=pathlib.Path,
        default=pathlib.Path(__file__).resolve().parent.parent,
        help="Racine du depot Supela.",
    )
    parser.add_argument(
        "--output",
        type=pathlib.Path,
        default=None,
        help="Chemin optionnel d'ecriture du resultat.",
    )
    args = parser.parse_args(argv)
    repo_root = args.repo_root.resolve()

    if args.format == "cctp":
        content = render_cctp_markdown(load_cert_profile(repo_root))
    elif args.format == "rtm":
        content = render_rtm_markdown(load_cert_profile(repo_root))
    elif args.format == "mermaid":
        content = render_purdue_mermaid()
    elif args.format == "sbom":
        content = json.dumps(generate_local_sbom(repo_root), indent=2, ensure_ascii=False)
    elif args.format == "emergence":
        content = json.dumps(compile_supela_emergences(repo_root), indent=2, ensure_ascii=False)
    elif args.format == "emergence-md":
        content = render_emergence_markdown(compile_supela_emergences(repo_root))
    else:
        content = json.dumps(build_audit_package(repo_root), indent=2, ensure_ascii=False)

    if args.output is not None:
        args.output.write_text(content + "\n", encoding="utf-8")
    else:
        print(content)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
