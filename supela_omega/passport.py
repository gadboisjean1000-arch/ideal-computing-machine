# -*- coding: utf-8 -*-
"""Generateur du Supela Compliance Passport (Present & Futur) et du Certificat de Naissance Mathematique."""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import pathlib
from typing import Any

from .validator import validate_supela_omega


def _sha256_file(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _seal_payload(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build_compliance_passport(repo_root: pathlib.Path) -> dict[str, Any]:
    """Construit le Passeport de Conformite multi-normes (Present & Futur) scelle K3."""
    from supela_cert.k3_audit import run_k3_audit

    repo_root = pathlib.Path(repo_root).resolve()
    omega_report = validate_supela_omega(repo_root, check_integrity=True)
    k3_report = run_k3_audit(repo_root, strict_git_index=False)

    all_ok = (omega_report.get("status") == "PASS") and (k3_report.get("status") == "PASS")
    sw_status = "SPECIFIED_SOFTWARE_GATE" if all_ok else "NOT_DEMONSTRATED_HARDWARE_OR_AUDIT"

    frameworks: list[dict[str, str]] = [
        {
            "framework": "IEC 62443 (2-1 / 3-3 / 4-2)",
            "horizon": "PRESENT_2024_2026",
            "control_mapping": "supela_cert.gates (Purdue, Data Diode, IAM OT) + Cilium default-deny + CCTP PROJET-OT-SEC-2026",
            "evidence_status": sw_status,
        },
        {
            "framework": "ISO/IEC 27001",
            "horizon": "PRESENT_2024_2026",
            "control_mapping": "Politiques Zero-Trust, separation des roles, scellement K3 SHA-256 des artefacts",
            "evidence_status": sw_status,
        },
        {
            "framework": "ISO 19011:2026",
            "horizon": "PRESENT_2024_2026",
            "control_mapping": "Rapports structures Observe / Infere / Non demontre (k3_audit, validator, RTM)",
            "evidence_status": sw_status,
        },
        {
            "framework": "NIST SP 800-53 (AC-2, AC-3)",
            "horizon": "PRESENT_2024_2026",
            "control_mapping": "evaluate_iam_ot_access + specification Coq authorize (MFA, X.509, zero compte partage)",
            "evidence_status": sw_status,
        },
        {
            "framework": "NIST CSF 2.0",
            "horizon": "PRESENT_2024_2026",
            "control_mapping": "Inventaire reseau 0$ (net_zero_cost), gates OT/Gov/Mil, plan PRA/RTO <= 15 min",
            "evidence_status": sw_status,
        },
        {
            "framework": "NIST PQC (FIPS 203 / 204 / 205)",
            "horizon": "FUTURE_2027_2030+",
            "control_mapping": "Trajectoire crypto-agilite liboqs (ML-KEM / ML-DSA / SLH-DSA) + clause VIT-01",
            "evidence_status": "NOT_DEMONSTRATED_HARDWARE_OR_AUDIT",
        },
        {
            "framework": "RGPD / NIS2",
            "horizon": "PRESENT_2024_2026",
            "control_mapping": "Zero secret dans les logs, coffre DPAPI hors depot, segmentation Zones & Conduits",
            "evidence_status": sw_status,
        },
        {
            "framework": "EU Cyber Resilience Act (CRA)",
            "horizon": "FUTURE_2027_2030+",
            "control_mapping": "SBOM local scelle SHA-256 (generate_local_sbom) + scan Gitleaks CI + Trivy/Syft/Grype",
            "evidence_status": sw_status,
        },
        {
            "framework": "EU AI Act / ISO/IEC 23894",
            "horizon": "FUTURE_2027_2030+",
            "control_mapping": "Garde-fou epistemique anti-inflation, portes deterministes et Bonus B_NC borne",
            "evidence_status": sw_status,
        },
        {
            "framework": "NATO STANAG / Common Criteria (ISO/IEC 15408)",
            "horizon": "PRESENT_2024_2026",
            "control_mapping": "Bell-LaPadula MLS (evaluate_bell_lapadula + Coq) + EAL4+-EAL7 sur cible",
            "evidence_status": "NOT_DEMONSTRATED_HARDWARE_OR_AUDIT",
        },
    ]

    passport: dict[str, Any] = {
        "schema": "supela-compliance-passport/v1",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "PASS" if all_ok else "FAIL_CLOSED",
        "framework_count": len(frameworks),
        "frameworks": frameworks,
        "observed": {
            "omega_validator_status": omega_report.get("status"),
            "k3_audit_status": k3_report.get("status"),
            "k3_audit_sha256": k3_report.get("k3_sha256"),
            "non_compromise_bonus": k3_report.get("observed", {}).get("non_compromise_bonus"),
            "hardware_ceiling_gap": k3_report.get("observed", {}).get("hardware_ceiling_gap"),
        },
        "inferred": [
            "Les controles logiciels et formels actuels couvrent structurellement les 10 referentiels sans jamais declarer de certification tierce partie acquise."
        ],
        "not_demonstrated": [
            "Audit tierce partie accreditee (ANSSI, BSI, Common Criteria EAL4+-EAL7, IEC 62443, CMMC)",
            "Attestation materielle PUF (ISO/IEC 23822), QKD (ISO/IEC 24970), TPM 2.0 et HSM",
            "Execution effective de coqc, liboqs et Cilium eBPF sur materiel cible",
        ],
        "rule4_metadata": {
            "status": "DRAFT",
            "temporal_context_utc": "2026-12-05T00:00:00Z",
            "revision_conditions": [
                "Mise a jour d'un manifeste K3 ou obtention d'une preuve materielle/tierce partie"
            ],
            "archiving_mode": "local-git-sha256-k3",
        },
    }
    passport["k3_sha256"] = _seal_payload(passport)
    return passport


def build_birth_certificate(repo_root: pathlib.Path) -> dict[str, Any]:
    """Genere le Certificat de Naissance Mathematique Supela Omega (payload QR compact scelle)."""
    from supela_cert.gates import generate_local_sbom
    from supela_cert.k3_audit import run_k3_audit

    repo_root = pathlib.Path(repo_root).resolve()
    coq_path = repo_root / "supela_omega" / "formal" / "supela_access_control.v"
    coq_sha256 = _sha256_file(coq_path) if coq_path.is_file() else "0" * 64
    k3_report = run_k3_audit(repo_root, strict_git_index=False)
    sbom = generate_local_sbom(repo_root)

    audit_sha = str(k3_report.get("k3_sha256", "0" * 64))
    sbom_sha = str(sbom.get("k3_sha256", "0" * 64))
    qr_payload = (
        f"supela://omega-birth/v1?coq={coq_sha256[:16]}"
        f"&audit={audit_sha[:16]}&sbom={sbom_sha[:16]}&puf=SIMULATION_ONLY"
    )

    cert: dict[str, Any] = {
        "schema": "supela-omega-birth-certificate/v1",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "PASS" if (k3_report.get("status") == "PASS" and coq_path.is_file()) else "FAIL_CLOSED",
        "coq_spec_path": "supela_omega/formal/supela_access_control.v",
        "coq_spec_sha256": coq_sha256,
        "k3_audit_sha256": audit_sha,
        "sbom_sha256": sbom_sha,
        "puf_attestation_mode": "NOT_DEMONSTRATED_SOFTWARE_ONLY",
        "pqc_crypto_agility_target": [
            "ML-KEM-1024 (FIPS 203)",
            "ML-DSA-87 (FIPS 204)",
            "SLH-DSA (FIPS 205)",
        ],
        "qr_payload": qr_payload,
        "not_demonstrated": [
            "Empreinte PUF silicium reelle (mode logiciel/simulation uniquement a ce stade)",
            "Signature HSM et ancrage sur ledger public Rekor",
        ],
    }
    cert["k3_sha256"] = _seal_payload(cert)
    return cert


def render_passport_markdown(
    passport: dict[str, Any], birth_cert: dict[str, Any]
) -> str:
    """Genere la vue Markdown du Compliance Passport et du Certificat de Naissance."""
    lines: list[str] = [
        "# Supela Compliance Passport & Certificat de Naissance Mathematique",
        "",
        f"- **Statut global :** `{passport.get('status')}`",
        f"- **Bonus de Non-Compromission ($B_{{\\text{{NC}}}}$) :** `{passport.get('observed', {}).get('non_compromise_bonus')}` (ecart plafond materiel : `{passport.get('observed', {}).get('hardware_ceiling_gap')}`)",
        f"- **Empreinte Audit K3 :** `{passport.get('observed', {}).get('k3_audit_sha256')}`",
        f"- **QR Certificat de Naissance :** `{birth_cert.get('qr_payload')}`",
        f"- **Mode PUF :** `{birth_cert.get('puf_attestation_mode')}`",
        "",
        "## Cartographie Normative (Present & Futur)",
        "",
        "| Referentiel | Horizon | Controles Supela associes | Statut preuve |",
        "| --- | --- | --- | --- |",
    ]
    for fw in passport.get("frameworks", []):
        lines.append(
            f"| {fw.get('framework')} | `{fw.get('horizon')}` | {fw.get('control_mapping')} | `{fw.get('evidence_status')}` |"
        )
    lines.extend(["", "## Limites (Non demontre)", ""])
    for item in passport.get("not_demonstrated", []):
        lines.append(f"- {item}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generateur du Supela Compliance Passport et du Certificat de Naissance Mathematique."
    )
    parser.add_argument(
        "--format",
        choices=("json", "markdown", "birth-cert"),
        default="json",
        help="Format de sortie.",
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

    if args.format == "birth-cert":
        birth_cert = build_birth_certificate(repo_root)
        content = json.dumps(birth_cert, indent=2, ensure_ascii=False)
        ok = birth_cert.get("status") == "PASS"
    elif args.format == "markdown":
        passport = build_compliance_passport(repo_root)
        birth_cert = build_birth_certificate(repo_root)
        content = render_passport_markdown(passport, birth_cert)
        ok = passport.get("status") == "PASS" and birth_cert.get("status") == "PASS"
    else:
        passport = build_compliance_passport(repo_root)
        birth_cert = build_birth_certificate(repo_root)
        payload = {"passport": passport, "birth_certificate": birth_cert}
        content = json.dumps(payload, indent=2, ensure_ascii=False)
        ok = passport.get("status") == "PASS" and birth_cert.get("status") == "PASS"

    if args.output is not None:
        args.output.write_text(content + "\n", encoding="utf-8")
    else:
        print(content)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
