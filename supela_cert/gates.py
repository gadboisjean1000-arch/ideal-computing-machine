# -*- coding: utf-8 -*-
"""Portes deterministes fail-closed Supela-K3-Omega pour la certifiabilite OT / Gov / Mil."""

from __future__ import annotations

import datetime
import hashlib
import json
import math
import pathlib
import tomllib
from collections.abc import Sequence
from typing import Any

PURDUE_LEVELS: tuple[str, ...] = (
    "L2_FIELDBUS",
    "L3_PRODUCTION",
    "L3_5_SUPERVISION",
    "DMZ_OT",
    "L4_ENTERPRISE",
)
PURDUE_RANK: dict[str, int] = {level: idx for idx, level in enumerate(PURDUE_LEVELS)}

ALLOWED_PROTOCOLS: frozenset[str] = frozenset(
    {
        "MODBUS_TCP",
        "PROFINET",
        "OPC_UA",
        "HTTPS_SIGNED_TELEMETRY",
        "SYSLOG_TLS",
    }
)
FIELDBUS_PROTOCOLS: frozenset[str] = frozenset({"MODBUS_TCP", "PROFINET"})
ALLOWED_CONDUIT_ACTIONS: frozenset[str] = frozenset({"READ", "WRITE", "TELEMETRY"})

CLASSIFICATION_RANK: dict[str, int] = {
    "UNCLASSIFIED": 0,
    "CONFIDENTIAL": 1,
    "SECRET": 2,
    "TOP_SECRET": 3,
}

ALLOWED_IAM_ROLES: frozenset[str] = frozenset({"OPERATOR", "ENGINEER", "AUDITOR"})
ALLOWED_IAM_OPERATIONS: frozenset[str] = frozenset(
    {"READ_TELEMETRY", "WRITE_PLC", "AUDIT_LOGS"}
)

FRACTAL_SCALE_THRESHOLDS: dict[str, float] = {
    "MACRO": 0.10,
    "MESO": 0.20,
    "MICRO": 0.30,
    "NANO_PICO": 0.00,
}
FRACTAL_SCALE_ACTIONS: dict[str, str] = {
    "MACRO": "FREEZE_INSTITUTIONAL_AUDIT_ISO19011",
    "MESO": "SUSPEND_HUMAN_ARBITRATION",
    "MICRO": "FRACTAL_DESCENT_PHASE_A_TO_B",
    "NANO_PICO": "FAIL_CLOSED_CRYPTOGRAPHIC_SEAL_BROKEN",
}
FRACTAL_SCALE_ISO19011_ANCHORS: dict[str, str] = {
    "MACRO": "ISO 19011:2026 Clauses 5 & 6 — Gestion du programme d'audit par les risques et gel institutionnel",
    "MESO": "ISO 19011:2026 Clause 7 — Competence numerique, impartialite de l'auditeur et arbitrage humain",
    "MICRO": "ISO 19011:2026 Lieux virtuels & perimetre etendu — Descente fractale sur depots, CI et SaaS",
    "NANO_PICO": "ISO 19011:2026 Fiabilite des preuves numeriques — Tolerance nulle (0.00) et scellement SHA-256",
}


def _seal_payload(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _is_real_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def evaluate_realtime_budget(
    latency_ms: float,
    jitter_us: float,
    max_latency_ms: float = 1.0,
    max_jitter_us: float = 10.0,
) -> dict[str, Any]:
    """Evalue en mode fail-closed le budget temps reel (< 1 ms latence, < 10 us jitter)."""
    errors: list[str] = []
    if not _is_real_number(latency_ms):
        errors.append("invalid_latency_ms_non_finite")
    elif float(latency_ms) < 0.0:
        errors.append("invalid_latency_ms_negative")
    elif float(latency_ms) >= float(max_latency_ms):
        errors.append(
            f"fail_closed_realtime_latency_exceeded:{latency_ms}>={max_latency_ms}ms"
        )

    if not _is_real_number(jitter_us):
        errors.append("invalid_jitter_us_non_finite")
    elif float(jitter_us) < 0.0:
        errors.append("invalid_jitter_us_negative")
    elif float(jitter_us) >= float(max_jitter_us):
        errors.append(
            f"fail_closed_realtime_jitter_exceeded:{jitter_us}>={max_jitter_us}us"
        )

    return {
        "gate": "realtime_budget",
        "status": "PASS" if not errors else "FAIL_CLOSED",
        "errors": errors,
        "observed": {
            "latency_ms": latency_ms,
            "jitter_us": jitter_us,
            "max_latency_ms_exclusive": max_latency_ms,
            "max_jitter_us_exclusive": max_jitter_us,
        },
    }


def evaluate_purdue_conduit(
    src_level: str,
    dst_level: str,
    protocol: str,
    action: str,
    diode_direction: str | None = None,
) -> dict[str, Any]:
    """Valide un flux reseau Purdue / IEC 62443 et le sens physique d'une Data Diode."""
    errors: list[str] = []
    src = str(src_level).strip().upper()
    dst = str(dst_level).strip().upper()
    proto = str(protocol).strip().upper()
    act = str(action).strip().upper()
    diode = None if diode_direction is None else str(diode_direction).strip().upper()

    if src not in PURDUE_RANK:
        errors.append(f"invalid_src_purdue_level:{src_level}")
    if dst not in PURDUE_RANK:
        errors.append(f"invalid_dst_purdue_level:{dst_level}")
    if proto not in ALLOWED_PROTOCOLS:
        errors.append(f"invalid_protocol:{protocol}")
    if act not in ALLOWED_CONDUIT_ACTIONS:
        errors.append(f"invalid_conduit_action:{action}")

    if not errors:
        # Interdiction stricte de tout contournement de la DMZ OT entre L4 Enterprise et les zones OT
        if (src == "L4_ENTERPRISE" and dst in {"L3_5_SUPERVISION", "L3_PRODUCTION", "L2_FIELDBUS"}) or (
            dst == "L4_ENTERPRISE" and src in {"L3_5_SUPERVISION", "L3_PRODUCTION", "L2_FIELDBUS"}
        ):
            errors.append("fail_closed_direct_it_ot_bypass_forbidden")

        if proto in FIELDBUS_PROTOCOLS and (
            src in {"DMZ_OT", "L4_ENTERPRISE"} or dst in {"DMZ_OT", "L4_ENTERPRISE"}
        ):
            errors.append("fail_closed_fieldbus_protocol_outside_ot_zone")

        if src in {"L4_ENTERPRISE", "DMZ_OT"} and dst in {"L3_PRODUCTION", "L2_FIELDBUS"} and act == "WRITE":
            errors.append("fail_closed_unapproved_remote_write_to_production")

        if diode is not None:
            if diode == "OT_TO_IT":
                if PURDUE_RANK[src] >= PURDUE_RANK[dst] or act == "WRITE":
                    errors.append("fail_closed_data_diode_reverse_flow_forbidden")
            elif diode == "IT_TO_OT":
                if PURDUE_RANK[src] <= PURDUE_RANK[dst]:
                    errors.append("fail_closed_data_diode_reverse_flow_forbidden")
            else:
                errors.append(f"invalid_diode_direction:{diode_direction}")

    return {
        "gate": "purdue_conduit",
        "status": "PASS" if not errors else "FAIL_CLOSED",
        "errors": errors,
        "observed": {
            "src_level": src,
            "dst_level": dst,
            "protocol": proto,
            "action": act,
            "diode_direction": diode,
        },
    }


def evaluate_bell_lapadula(
    subject_level: str,
    object_level: str,
    operation: str,
) -> dict[str, Any]:
    """Applique le modele Bell-LaPadula (No Read Up / No Write Down) en mode fail-closed."""
    errors: list[str] = []
    subj = str(subject_level).strip().upper()
    obj = str(object_level).strip().upper()
    op = str(operation).strip().upper()

    if subj not in CLASSIFICATION_RANK:
        errors.append(f"invalid_subject_classification:{subject_level}")
    if obj not in CLASSIFICATION_RANK:
        errors.append(f"invalid_object_classification:{object_level}")
    if op not in {"READ", "WRITE"}:
        errors.append(f"invalid_mls_operation:{operation}")

    if not errors:
        if op == "READ" and CLASSIFICATION_RANK[subj] < CLASSIFICATION_RANK[obj]:
            errors.append("bell_lapadula_no_read_up_violation")
        elif op == "WRITE" and CLASSIFICATION_RANK[subj] > CLASSIFICATION_RANK[obj]:
            errors.append("bell_lapadula_no_write_down_violation")

    return {
        "gate": "bell_lapadula",
        "status": "PASS" if not errors else "FAIL_CLOSED",
        "errors": errors,
        "observed": {
            "subject_level": subj,
            "object_level": obj,
            "operation": op,
        },
    }


def evaluate_iam_ot_access(
    has_mfa: bool,
    has_x509_cert: bool,
    is_shared_account: bool,
    role: str,
    operation: str,
    in_maintenance_window: bool = False,
) -> dict[str, Any]:
    """Controle IAM OT (zero compte partage, MFA + X.509 obligatoires, RBAC/ABAC)."""
    errors: list[str] = []
    role_norm = str(role).strip().upper()
    op_norm = str(operation).strip().upper()

    if is_shared_account:
        errors.append("fail_closed_shared_admin_account_forbidden")
    if not has_mfa:
        errors.append("fail_closed_mfa_required")
    if not has_x509_cert:
        errors.append("fail_closed_x509_machine_identity_required")
    if role_norm not in ALLOWED_IAM_ROLES:
        errors.append(f"invalid_iam_role:{role}")
    if op_norm not in ALLOWED_IAM_OPERATIONS:
        errors.append(f"invalid_iam_operation:{operation}")

    if not errors:
        if op_norm == "WRITE_PLC":
            if role_norm != "ENGINEER":
                errors.append("fail_closed_rbac_write_plc_requires_engineer")
            if not in_maintenance_window:
                errors.append("fail_closed_abac_write_plc_outside_maintenance_window")
        elif op_norm == "AUDIT_LOGS" and role_norm == "OPERATOR":
            errors.append("fail_closed_rbac_operator_cannot_audit_logs")

    return {
        "gate": "iam_ot_access",
        "status": "PASS" if not errors else "FAIL_CLOSED",
        "errors": errors,
        "observed": {
            "has_mfa": bool(has_mfa),
            "has_x509_cert": bool(has_x509_cert),
            "is_shared_account": bool(is_shared_account),
            "role": role_norm,
            "operation": op_norm,
            "in_maintenance_window": bool(in_maintenance_window),
        },
    }


def evaluate_cctp_weights(weights: dict[str, int | float]) -> dict[str, Any]:
    """Verifie que la grille de ponderation CCTP est positive et somme exactement a 100."""
    errors: list[str] = []
    if not isinstance(weights, dict) or not weights:
        errors.append("cctp_weights_empty")
        total = 0.0
    else:
        total = 0.0
        for key, val in weights.items():
            if not _is_real_number(val) or float(val) <= 0.0:
                errors.append(f"cctp_weight_invalid:{key}={val}")
            else:
                total += float(val)
        if not errors and abs(total - 100.0) > 1e-9:
            errors.append(f"cctp_weights_sum_must_equal_100:got={total}")

    return {
        "gate": "cctp_weights",
        "status": "PASS" if not errors else "FAIL_CLOSED",
        "errors": errors,
        "observed": {
            "weights": weights,
            "total": total,
        },
    }


def _sha256_file(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def generate_local_sbom(repo_root: pathlib.Path) -> dict[str, Any]:
    """Genere un SBOM local scelle SHA-256 K3 a partir de pyproject.toml et des modules Supela."""
    repo_root = pathlib.Path(repo_root).resolve()
    pyproject_path = repo_root / "pyproject.toml"
    errors: list[str] = []
    project_name = "unknown"
    project_version = "0.0.0"
    requires_python = ""
    core_dependencies: list[str] = []
    optional_dependencies: dict[str, list[str]] = {}
    declared_packages: list[str] = []

    if not pyproject_path.is_file():
        errors.append(f"pyproject_missing:{pyproject_path}")
    else:
        try:
            pyproject = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError) as exc:
            errors.append(f"pyproject_parse_error:{exc}")
            pyproject = {}

        if pyproject:
            proj = pyproject.get("project", {})
            project_name = str(proj.get("name", "unknown"))
            project_version = str(proj.get("version", "0.0.0"))
            requires_python = str(proj.get("requires-python", ""))
            core_dependencies = [str(d) for d in proj.get("dependencies", [])]
            optional_dependencies = {
                str(k): [str(item) for item in v]
                for k, v in proj.get("optional-dependencies", {}).items()
                if isinstance(v, list)
            }
            declared_packages = [
                str(p)
                for p in pyproject.get("tool", {}).get("setuptools", {}).get("packages", [])
            ]

    module_files: list[dict[str, str]] = []
    candidate_dirs = ("core", "plus_core", "supela_config", "supela_bench", "supela_cert", "nena_v0_4_0")
    for rel_dir in candidate_dirs:
        base_dir = repo_root / rel_dir
        if not base_dir.is_dir():
            continue
        for file_path in sorted(base_dir.rglob("*.py")):
            if "__pycache__" in file_path.parts:
                continue
            rel_path = file_path.relative_to(repo_root).as_posix()
            module_files.append(
                {
                    "path": rel_path,
                    "sha256": _sha256_file(file_path),
                }
            )

    sbom_core: dict[str, Any] = {
        "schema": "supela-k3-local-sbom/v1",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "project": {
            "name": project_name,
            "version": project_version,
            "requires_python": requires_python,
            "declared_packages": declared_packages,
        },
        "dependencies": {
            "core": core_dependencies,
            "optional": optional_dependencies,
        },
        "local_python_artifacts": module_files,
        "observed": {
            "pyproject_exists": pyproject_path.is_file(),
            "artifact_count": len(module_files),
        },
        "inferred": [
            "Inventaire local coherent avec pyproject.toml pour un audit supply chain preliminaire."
        ],
        "not_demonstrated": [
            "Verification des vulnerabilites CVE en ligne contre bases NVD / OT CVE",
            "Signature cryptographique code-signing par autorite de certification / HSM",
            "Reproductibilite binaire multi-environnements (Docker / Linux PREEMPT_RT)",
        ],
    }
    sbom_core["status"] = "PASS" if not errors else "FAIL_CLOSED"
    sbom_core["errors"] = errors
    sbom_core["k3_sha256"] = _seal_payload(sbom_core)
    return sbom_core


def _normalize_fractal_scale(scale: str) -> str:
    norm = str(scale).strip().upper().replace("/", "_").replace("-", "_").replace(" ", "_")
    if norm in {"NANO", "PICO", "NANOPICO", "NANO_PICO"}:
        return "NANO_PICO"
    return norm


def evaluate_supela_unified_law(
    scale: str,
    terre: float,
    ciel: float,
    turbulences: Sequence[float],
    nano_leaf_deltas: Sequence[float] = (0.0,),
    k_dispersion: float = 1.0,
    phase1_min_present: float = 0.5,
) -> dict[str, Any]:
    """Evalue en mode fail-closed la loi mathematique unifiee Supela-K3-Omega :

        P_Supela(t) = Gamma_Nano * ((T + C) / (2 * (1 + Delta_eff)))
        Delta_eff   = mean(Delta) + k * sigma(Delta)
        Gamma_Nano  = prod_j 1[Delta_nano,j == 0]
    """
    errors: list[str] = []
    scale_norm = _normalize_fractal_scale(scale)
    if scale_norm not in FRACTAL_SCALE_THRESHOLDS:
        errors.append(f"invalid_fractal_scale:{scale}")

    for name, val in (
        ("terre", terre),
        ("ciel", ciel),
        ("phase1_min_present", phase1_min_present),
    ):
        if not _is_real_number(val) or float(val) < 0.0 or float(val) > 1.0:
            errors.append(f"invalid_unit_interval_param:{name}={val}")

    if not _is_real_number(k_dispersion) or float(k_dispersion) < 0.0:
        errors.append(f"invalid_k_dispersion_negative_or_non_finite:{k_dispersion}")

    turb_vals: list[float] = []
    if (
        not isinstance(turbulences, Sequence)
        or isinstance(turbulences, (str, bytes))
        or not turbulences
    ):
        errors.append("turbulences_empty")
    else:
        for idx, raw in enumerate(turbulences):
            if not _is_real_number(raw) or float(raw) < 0.0:
                errors.append(f"invalid_turbulence_value:{idx}={raw}")
            else:
                turb_vals.append(float(raw))

    nano_vals: list[float] = []
    if (
        not isinstance(nano_leaf_deltas, Sequence)
        or isinstance(nano_leaf_deltas, (str, bytes))
        or not nano_leaf_deltas
    ):
        errors.append("nano_leaf_deltas_empty")
    else:
        for idx, raw in enumerate(nano_leaf_deltas):
            if not _is_real_number(raw) or float(raw) < 0.0:
                errors.append(f"invalid_nano_leaf_delta:{idx}={raw}")
            else:
                nano_vals.append(float(raw))

    formula = "P_Supela = Gamma_Nano * ((T + C) / (2 * (1 + Delta_eff))), Delta_eff = mean(Delta) + k * sigma(Delta)"

    if errors:
        report: dict[str, Any] = {
            "gate": "supela_unified_law",
            "schema": "supela-unified-law/v1",
            "status": "FAIL_CLOSED",
            "action": "FAIL_CLOSED_INVALID_INPUT",
            "errors": errors,
            "formula": formula,
            "scale": scale_norm,
            "threshold_delta_max": FRACTAL_SCALE_THRESHOLDS.get(scale_norm),
            "iso19011_anchor": FRACTAL_SCALE_ISO19011_ANCHORS.get(scale_norm),
            "gamma_nano": 0,
            "mean_delta": 0.0,
            "std_delta": 0.0,
            "delta_eff": 0.0,
            "p_norm": 0.0,
            "p_supela": 0.0,
            "p_legacy_unnormalized": 0.0,
            "observed": {
                "scale_input": scale,
                "terre": terre,
                "ciel": ciel,
                "k_dispersion": k_dispersion,
                "phase1_min_present": phase1_min_present,
            },
            "inferred": [],
            "not_demonstrated": [
                "Evaluation bloquee en mode fail-closed suite a des entrees invalides."
            ],
        }
        report["k3_sha256"] = _seal_payload(report)
        return report

    t_val = float(terre)
    c_val = float(ciel)
    k_val = float(k_dispersion)
    min_p_val = float(phase1_min_present)
    threshold = FRACTAL_SCALE_THRESHOLDS[scale_norm]

    mean_delta = sum(turb_vals) / len(turb_vals)
    var_delta = sum((d - mean_delta) ** 2 for d in turb_vals) / len(turb_vals)
    std_delta = math.sqrt(var_delta) if var_delta > 0.0 else 0.0
    delta_eff = mean_delta + k_val * std_delta

    nano_clean = all(v == 0.0 for v in nano_vals)
    if scale_norm == "NANO_PICO":
        nano_clean = nano_clean and all(v == 0.0 for v in turb_vals)
    gamma_nano = 1 if nano_clean else 0

    p_norm = (t_val + c_val) / (2.0 * (1.0 + delta_eff))
    p_supela = float(gamma_nano) * p_norm
    p_legacy = (t_val + c_val) / (1.0 + delta_eff)

    if gamma_nano == 0:
        status = "FAIL_CLOSED"
        action = FRACTAL_SCALE_ACTIONS["NANO_PICO"]
        errors.append("fail_closed_nano_pico_zero_tolerance_breached")
    elif delta_eff > threshold + 1e-12:
        status = "FAIL_CLOSED"
        action = FRACTAL_SCALE_ACTIONS[scale_norm]
        errors.append(
            f"fail_closed_scale_threshold_exceeded:{scale_norm}:{delta_eff:.6f}>{threshold:.2f}"
        )
    elif p_supela < min_p_val - 1e-12:
        status = "FAIL_CLOSED"
        action = "RETURN_PHASE_0_CONVERGENCE_INSUFFICIENT"
        errors.append(
            f"fail_closed_phase1_present_below_min:{p_supela:.6f}<{min_p_val:.2f}"
        )
    else:
        status = "PASS"
        action = (
            "SEALED_CRYPTOGRAPHIC_ASCENT"
            if scale_norm == "NANO_PICO"
            else "ALLOW_SCALE_CONVERGENCE"
        )

    inferred = [
        "La loi unifiee borne P_Supela dans [0, 1] sans dilution arithmetique des feuilles Nano/Pico (0.00).",
    ]
    if p_legacy > 1.0:
        inferred.append(
            "La forme brute (T+C)/(1+Delta) depasse 1.0 ; seule la normalisation P_norm=(T+C)/(2*(1+Delta_eff)) garantit la borne [0, 1] et la limite (T+C)/2."
        )

    report = {
        "gate": "supela_unified_law",
        "schema": "supela-unified-law/v1",
        "status": status,
        "action": action,
        "errors": errors,
        "formula": formula,
        "scale": scale_norm,
        "threshold_delta_max": threshold,
        "iso19011_anchor": FRACTAL_SCALE_ISO19011_ANCHORS[scale_norm],
        "gamma_nano": gamma_nano,
        "mean_delta": round(mean_delta, 6),
        "std_delta": round(std_delta, 6),
        "delta_eff": round(delta_eff, 6),
        "p_norm": round(p_norm, 6),
        "p_supela": round(p_supela, 6),
        "p_legacy_unnormalized": round(p_legacy, 6),
        "observed": {
            "scale_input": scale,
            "terre": t_val,
            "ciel": c_val,
            "k_dispersion": k_val,
            "phase1_min_present": min_p_val,
            "turbulence_count": len(turb_vals),
            "nano_leaf_count": len(nano_vals),
            "nano_all_zero": nano_clean,
        },
        "inferred": inferred,
        "not_demonstrated": [
            "Le scellement logiciel SHA-256 prouve la detection au bit pres (tamper-evident), pas l'inviolabilite physique sans HSM/TPM/Data Diode.",
            "L'audit institutionnel tierce partie ISO 19011:2026 reste hors preuve logicielle autonome.",
        ],
    }
    report["k3_sha256"] = _seal_payload(report)
    return report
