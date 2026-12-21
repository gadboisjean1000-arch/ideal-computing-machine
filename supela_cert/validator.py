# -*- coding: utf-8 -*-
"""Validateur Zero-Trust Supela-K3-Omega pour le module de certifiabilite supela_cert.

Applique les principes de VALIDATEURS.md et de la Regle 4 :
- Aucun validateur ne declare un etat materiel ou reglementaire certifie sans preuve.
- Distinction stricte entre `observed`, `inferred` et `not_demonstrated`.
- Rejet fail-closed de toute violation d'invariant, faux positif ou derive SHA-256.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys
import tomllib
from typing import Any

from .gates import (
    evaluate_bell_lapadula,
    evaluate_cctp_weights,
    evaluate_iam_ot_access,
    evaluate_purdue_conduit,
    evaluate_realtime_budget,
)

ALLOWED_STATUSES: frozenset[str] = frozenset(
    {
        "DRAFT",
        "IN-CHAOS",
        "VERIFIED",
        "SIGNED",
        "CANONICAL",
        "REJECTED",
        "SUSPENDED",
    }
)
ALLOWED_EVIDENCE_STATUSES: frozenset[str] = frozenset(
    {"SPECIFIED_SOFTWARE_GATE", "NOT_DEMONSTRATED_HARDWARE"}
)
REQUIRED_SECTORS: tuple[str, ...] = ("ot_ics", "government", "defense")
REQUIRED_PILLAR_IDS: tuple[str, ...] = (
    "P1_REALTIME_VIRTUALIZATION",
    "P2_INDUSTRIAL_FIREWALL_DPI",
    "P3_DATA_DIODE_ISOLATION",
    "P4_IAM_OT",
    "P5_IMMUTABLE_AUDIT_COMPLIANCE",
)


def _sha256_file(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _seal_report(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def verify_integrity(
    repo_root: pathlib.Path, integrity_path: pathlib.Path
) -> tuple[dict[str, Any], list[str]]:
    """Verifie les empreintes SHA-256 K3 de supela_cert/INTEGRITY.json."""
    errors: list[str] = []
    details: dict[str, Any] = {
        "integrity_file": str(integrity_path),
        "verified_files": {},
        "missing_files": [],
        "mismatched_files": [],
    }

    if not integrity_path.is_file():
        errors.append(f"integrity_manifest_missing:{integrity_path}")
        return details, errors

    try:
        manifest = json.loads(integrity_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"integrity_manifest_invalid:{exc}")
        return details, errors

    files = manifest.get("files")
    if not isinstance(files, dict) or not files:
        errors.append("integrity_manifest_empty_files")
        return details, errors

    for rel_path, expected_hash in files.items():
        target = repo_root / rel_path
        if not target.is_file():
            details["missing_files"].append(rel_path)
            errors.append(f"integrity_missing_file:{rel_path}")
            continue
        actual_hash = _sha256_file(target)
        details["verified_files"][rel_path] = {
            "expected": expected_hash,
            "actual": actual_hash,
            "match": actual_hash == expected_hash,
        }
        if actual_hash != expected_hash:
            details["mismatched_files"].append(rel_path)
            errors.append(f"integrity_hash_mismatch:{rel_path}")

    return details, errors


def _run_gate_self_checks() -> tuple[dict[str, Any], list[str]]:
    """Verifie le comportement nominal et fail-closed des portes deterministes."""
    errors: list[str] = []
    checks = {
        "realtime_pass": evaluate_realtime_budget(0.45, 8.0),
        "realtime_fail_latency": evaluate_realtime_budget(1.0, 5.0),
        "purdue_pass": evaluate_purdue_conduit("L3_5_SUPERVISION", "L3_PRODUCTION", "OPC_UA", "READ"),
        "purdue_fail_bypass": evaluate_purdue_conduit("L4_ENTERPRISE", "L3_PRODUCTION", "OPC_UA", "READ"),
        "purdue_fail_diode": evaluate_purdue_conduit(
            "L4_ENTERPRISE", "DMZ_OT", "HTTPS_SIGNED_TELEMETRY", "TELEMETRY", diode_direction="OT_TO_IT"
        ),
        "mls_pass": evaluate_bell_lapadula("SECRET", "CONFIDENTIAL", "READ"),
        "mls_fail_read_up": evaluate_bell_lapadula("CONFIDENTIAL", "SECRET", "READ"),
        "mls_fail_write_down": evaluate_bell_lapadula("TOP_SECRET", "SECRET", "WRITE"),
        "iam_pass": evaluate_iam_ot_access(True, True, False, "ENGINEER", "WRITE_PLC", True),
        "iam_fail_shared": evaluate_iam_ot_access(True, True, True, "ENGINEER", "WRITE_PLC", True),
    }

    expected_pass = ("realtime_pass", "purdue_pass", "mls_pass", "iam_pass")
    expected_fail = (
        "realtime_fail_latency",
        "purdue_fail_bypass",
        "purdue_fail_diode",
        "mls_fail_read_up",
        "mls_fail_write_down",
        "iam_fail_shared",
    )

    for key in expected_pass:
        if checks[key]["status"] != "PASS":
            errors.append(f"self_check_expected_pass_failed:{key}")
    for key in expected_fail:
        if checks[key]["status"] != "FAIL_CLOSED":
            errors.append(f"self_check_expected_fail_closed_missed:{key}")

    summary = {k: v["status"] for k, v in checks.items()}
    return summary, errors


def validate_supela_cert(
    repo_root: pathlib.Path, check_integrity: bool = True
) -> dict[str, Any]:
    """Valide le profil supela_cert et retourne un rapport structure ISO 19011 / K3."""
    repo_root = pathlib.Path(repo_root).resolve()
    profile_path = repo_root / "supela_cert" / "cert_profile.toml"
    integrity_path = repo_root / "supela_cert" / "INTEGRITY.json"

    errors: list[str] = []
    observed: dict[str, Any] = {
        "repo_root": str(repo_root),
        "profile_path": str(profile_path),
        "python_version": sys.version.split()[0],
    }
    inferred: list[str] = [
        "Les portes deterministes de supela_cert.gates imposent la posture fail-closed au niveau specification et logique applicative.",
        "La matrice RTM et le CCTP PROJET-OT-SEC-2026 couvrent les secteurs OT/ICS, Gouvernement et Defense sans surenchere de statut.",
    ]
    not_demonstrated: list[str] = [
        "Attestation materielle reelle TPM 2.0, Secure Boot BIOS/UEFI->Kernel, HSM qualifie et modules PUF",
        "Mesures kernel temps reel cyclictest (< 1 ms latence, < 10 us jitter) sur materiel PREEMPT_RT cible",
        "Audit physique de Data Diode optique unidirectionnelle et inspection DPI ASIC/FPGA sous charge industrielle",
        "Certification tierce partie accreditee (IEC 62443-3-3/4-2, Common Criteria EAL4+-EAL7, ANSSI, CMMC, MIL-STD, TEMPEST)",
        "Signature pair-a-pair Phase 3 et notarisation institutionnelle Niveau 3",
    ]

    if not profile_path.is_file():
        errors.append(f"cert_profile_missing:{profile_path}")
        report = {
            "status": "FAIL_CLOSED",
            "errors": errors,
            "observed": observed,
            "inferred": inferred,
            "not_demonstrated": not_demonstrated,
            "rule4_metadata": {},
        }
        report["k3_sha256"] = _seal_report(report)
        return report

    try:
        profile = tomllib.loads(profile_path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        errors.append(f"cert_profile_parse_error:{exc}")
        report = {
            "status": "FAIL_CLOSED",
            "errors": errors,
            "observed": observed,
            "inferred": inferred,
            "not_demonstrated": not_demonstrated,
            "rule4_metadata": {},
        }
        report["k3_sha256"] = _seal_report(report)
        return report

    meta = profile.get("meta", {})
    axes = profile.get("axes", {})
    invariants = profile.get("invariants", {})
    sectors = profile.get("sectors", {})
    pillars = profile.get("pillars", [])
    roadmap = profile.get("migration_roadmap", [])
    ot_phases = profile.get("ot_migration_phases", [])
    transition = profile.get("transition_matrix", [])
    cctp = profile.get("cctp", {})
    requirements = profile.get("requirements", [])

    # 1. Regle 4 & ISO 19011:2026
    status_val = meta.get("status")
    temporal_val = meta.get("temporal_context_utc")
    revision_val = meta.get("revision_conditions")
    archiving_val = meta.get("archiving_mode")
    if status_val not in ALLOWED_STATUSES:
        errors.append(f"rule4_invalid_status:{status_val}")
    if not isinstance(temporal_val, str) or not temporal_val.strip():
        errors.append("rule4_missing_temporal_context_utc")
    if not isinstance(revision_val, list) or not revision_val:
        errors.append("rule4_missing_revision_conditions")
    if not isinstance(archiving_val, str) or not archiving_val.strip():
        errors.append("rule4_missing_archiving_mode")
    if meta.get("audit_standard") != "ISO 19011:2026":
        errors.append("invariant_violation:meta.audit_standard_must_be_ISO_19011_2026")

    for axis_name in ("vr_terre", "vr_mer", "vr_ciel"):
        if not isinstance(axes.get(axis_name), str) or not axes.get(axis_name, "").strip():
            errors.append(f"missing_axis_definition:{axis_name}")

    # 2. Invariants Zero-Trust
    bool_checks = (
        ("fail_closed", True),
        ("require_hardware_root_of_trust", True),
        ("require_signed_sbom", True),
        ("require_worm_audit_logs", True),
        ("allow_shared_admin_accounts", False),
        ("allow_unencrypted_ot_it_bridge", False),
    )
    for key, expected_val in bool_checks:
        if invariants.get(key) is not expected_val:
            errors.append(f"invariant_violation:invariants.{key}_must_be_{expected_val}")

    if float(invariants.get("max_realtime_latency_ms", 999.0)) > 1.0:
        errors.append("invariant_violation:max_realtime_latency_ms_gt_1.0")
    if float(invariants.get("max_realtime_jitter_us", 999.0)) > 10.0:
        errors.append("invariant_violation:max_realtime_jitter_us_gt_10.0")
    if float(invariants.get("min_availability_percent", 0.0)) < 99.999:
        errors.append("invariant_violation:min_availability_percent_lt_99.999")
    if int(invariants.get("max_rto_minutes", 999)) > 15:
        errors.append("invariant_violation:max_rto_minutes_gt_15")

    # 3. Secteurs, piliers, feuilles de route, transition
    for sec in REQUIRED_SECTORS:
        sec_obj = sectors.get(sec)
        if not isinstance(sec_obj, dict):
            errors.append(f"missing_sector:{sec}")
            continue
        for req_field in ("name", "standards", "functional_requirements", "hardware_formal_guarantees"):
            if not sec_obj.get(req_field):
                errors.append(f"sector_{sec}_missing:{req_field}")

    pillar_ids: list[str] = []
    if not isinstance(pillars, list):
        errors.append("pillars_must_be_list")
    else:
        for p in pillars:
            pid = p.get("id")
            if isinstance(pid, str) and pid:
                pillar_ids.append(pid)
        for req_pid in REQUIRED_PILLAR_IDS:
            if req_pid not in pillar_ids:
                errors.append(f"missing_required_pillar:{req_pid}")

    if not isinstance(roadmap, list) or len(roadmap) < 5:
        errors.append("migration_roadmap_must_have_5_stages")
    if not isinstance(ot_phases, list) or len(ot_phases) < 4:
        errors.append("ot_migration_phases_must_have_4_phases")
    if not isinstance(transition, list) or len(transition) < 6:
        errors.append("transition_matrix_must_have_6_layers")

    # 4. CCTP & Ponderation
    if not isinstance(cctp, dict) or not str(cctp.get("reference", "")).strip():
        errors.append("cctp_missing_reference")
    for list_key in ("deliverables", "training_requirements", "acceptance_criteria"):
        val = cctp.get(list_key)
        if not isinstance(val, list) or not val:
            errors.append(f"cctp_missing:{list_key}")

    weights_res = evaluate_cctp_weights(cctp.get("evaluation_weights", {}))
    if weights_res["status"] != "PASS":
        errors.extend(weights_res["errors"])

    # 5. Matrice de tracabilite RTM (zero faux positif "CERTIFIED")
    seen_req_ids: set[str] = set()
    if not isinstance(requirements, list) or len(requirements) < 12:
        errors.append("rtm_requirements_must_have_at_least_12_entries")
    else:
        for req in requirements:
            req_id = str(req.get("id", "")).strip()
            if not req_id:
                errors.append("rtm_requirement_missing_id")
                continue
            if req_id in seen_req_ids:
                errors.append(f"rtm_duplicate_id:{req_id}")
            seen_req_ids.add(req_id)

            sec = req.get("sector")
            if sec not in REQUIRED_SECTORS:
                errors.append(f"rtm_unknown_sector:{req_id}:{sec}")
            pil = req.get("pillar")
            if pil not in pillar_ids:
                errors.append(f"rtm_unknown_pillar:{req_id}:{pil}")

            ev_status = req.get("evidence_status")
            if ev_status not in ALLOWED_EVIDENCE_STATUSES:
                errors.append(
                    f"fail_closed_invalid_evidence_status:{req_id}:{ev_status}"
                )

            for field in ("standard", "title", "verification_method", "test_ref", "acceptance_criteria"):
                if not str(req.get(field, "")).strip():
                    errors.append(f"rtm_missing_field:{req_id}:{field}")

    # 6. Auto-verification des portes logicielles
    gate_summary, gate_errors = _run_gate_self_checks()
    errors.extend(gate_errors)

    observed["profile_sha256"] = _sha256_file(profile_path)
    observed["profile_version"] = meta.get("version")
    observed["audit_standard"] = meta.get("audit_standard")
    observed["sectors_count"] = len(sectors) if isinstance(sectors, dict) else 0
    observed["pillars_count"] = len(pillars) if isinstance(pillars, list) else 0
    observed["requirements_count"] = len(requirements) if isinstance(requirements, list) else 0
    observed["cctp_reference"] = cctp.get("reference")
    observed["gate_self_checks"] = gate_summary

    # 7. Integrite K3 SHA-256
    if check_integrity:
        integrity_details, integrity_errors = verify_integrity(repo_root, integrity_path)
        observed["integrity"] = integrity_details
        errors.extend(integrity_errors)
    else:
        observed["integrity"] = {"skipped": True}
        not_demonstrated.append("Verification d'integrite SHA-256 supela_cert ignoree (check_integrity=False)")

    rule4_metadata = {
        "status": status_val,
        "proofs": [
            "Validation schema TOML cert_profile.toml et invariants Zero-Trust",
            "Auto-test deterministe des portes (temps reel, Purdue, Data Diode, Bell-LaPadula, IAM OT, CCTP)",
            "Verification SHA-256 K3" if check_integrity else "Integrite non executee",
        ],
        "temporal_context_utc": temporal_val,
        "revision_conditions": revision_val,
        "archiving_mode": archiving_val,
    }

    report: dict[str, Any] = {
        "status": "PASS" if not errors else "FAIL_CLOSED",
        "errors": errors,
        "observed": observed,
        "inferred": inferred,
        "not_demonstrated": not_demonstrated,
        "rule4_metadata": rule4_metadata,
    }
    report["k3_sha256"] = _seal_report(report)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validateur Supela-K3-Omega pour supela_cert."
    )
    parser.add_argument(
        "--repo-root",
        type=pathlib.Path,
        default=pathlib.Path(__file__).resolve().parent.parent,
        help="Racine du depot Supela.",
    )
    parser.add_argument(
        "--no-integrity",
        action="store_true",
        help="Desactive la verification SHA-256 de supela_cert/INTEGRITY.json.",
    )
    args = parser.parse_args(argv)
    report = validate_supela_cert(
        repo_root=args.repo_root,
        check_integrity=not args.no_integrity,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
