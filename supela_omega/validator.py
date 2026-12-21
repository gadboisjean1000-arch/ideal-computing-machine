# -*- coding: utf-8 -*-
"""Validateur Zero-Trust Supela-K3-Omega pour le module supela_omega.

Ne depend d'aucun autre module Supela (stdlib-only) afin de garantir
l'absence totale d'imports circulaires.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys
from typing import Any

REQUIRED_THEOREMS: tuple[str, ...] = (
    "shared_account_always_denied",
    "mfa_and_x509_required",
    "write_plc_requires_engineer_and_window",
    "bell_lapadula_no_read_up",
    "bell_lapadula_no_write_down",
)
REQUIRED_DOCS: tuple[str, ...] = (
    "supela_omega/docs/SUPELA_FOUNDATION_MANIFESTE.md",
    "supela_omega/docs/SUPELA_COMPLIANCE_MATRIX_PRESENT_FUTURE.md",
    "supela_omega/docs/AVIS_TECHNIQUE_ET_LIGHTHOUSE.md",
)
FORBIDDEN_SCRIPT_PATTERNS: tuple[tuple[str, str], ...] = (
    ("ChangeMe" + "OnFirstLogin!", "hardcoded_default_password_forbidden"),
    ("cloudswift.io", "invalid_trivy_mirror_typo_cloudswift"),
    ("meta l4proto { tcp, udp } accept", "insecure_open_l4_accept_rule"),
    ("wget --secure", "invalid_wget_secure_flag"),
    ('"compliance_ready": true', "false_positive_compliance_ready_claim"),
)


def _sha256_file(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _seal_payload(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def verify_integrity(
    repo_root: pathlib.Path, integrity_path: pathlib.Path
) -> tuple[dict[str, Any], list[str]]:
    """Verifie les empreintes SHA-256 de supela_omega/INTEGRITY.json."""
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


def _find_working_bash() -> str | None:
    bash_path = shutil.which("bash")
    if not bash_path:
        return None
    try:
        probe = subprocess.run(
            [bash_path, "-n"],
            input=b"true\n",
            capture_output=True,
            check=False,
        )
        if probe.returncode == 0:
            return bash_path
    except OSError:
        return None
    return None


def validate_supela_omega(
    repo_root: pathlib.Path, check_integrity: bool = True
) -> dict[str, Any]:
    """Valide les scripts durcis, la spec Coq, l'IaC et les documents supela_omega."""
    repo_root = pathlib.Path(repo_root).resolve()
    errors: list[str] = []

    scripts = (
        "supela_omega/scripts/install_supela_security_stack.sh",
        "supela_omega/scripts/supela_omega_init.sh",
    )
    bash_bin = _find_working_bash()
    bash_syntax: dict[str, str] = {}

    for rel_script in scripts:
        script_path = repo_root / rel_script
        if not script_path.is_file():
            errors.append(f"missing_script:{rel_script}")
            continue
        text = script_path.read_text(encoding="utf-8")
        if "set -euo pipefail" not in text:
            errors.append(f"script_missing_strict_mode:{rel_script}")
        if "--apply" not in text:
            errors.append(f"script_missing_dry_run_apply_guard:{rel_script}")
        for pattern, code in FORBIDDEN_SCRIPT_PATTERNS:
            if pattern in text:
                errors.append(f"fail_closed_{code}:{rel_script}")
        if bash_bin is not None:
            proc = subprocess.run(
                [bash_bin, "-n"],
                input=text.replace("\r\n", "\n").encode("utf-8"),
                capture_output=True,
                check=False,
            )
            if proc.returncode != 0:
                bash_syntax[rel_script] = "FAIL"
                err_txt = proc.stderr.decode("utf-8", errors="replace").strip()
                errors.append(f"bash_syntax_error:{rel_script}:{err_txt}")
            else:
                bash_syntax[rel_script] = "PASS"
        else:
            bash_syntax[rel_script] = "SKIPPED_NO_WORKING_BASH"

    coq_path = repo_root / "supela_omega" / "formal" / "supela_access_control.v"
    coq_theorems_ok = False
    if not coq_path.is_file():
        errors.append("missing_coq_spec:supela_omega/formal/supela_access_control.v")
    else:
        coq_text = coq_path.read_text(encoding="utf-8")
        if "Admitted." in coq_text:
            errors.append("fail_closed_coq_contains_admitted")
        if "Qed." not in coq_text:
            errors.append("coq_missing_qed")
        missing_thms = [t for t in REQUIRED_THEOREMS if t not in coq_text]
        for thm in missing_thms:
            errors.append(f"coq_missing_theorem:{thm}")
        coq_theorems_ok = ("Admitted." not in coq_text) and ("Qed." in coq_text) and (not missing_thms)

    cilium_path = repo_root / "supela_omega" / "iac" / "cilium_zero_trust.yaml"
    tf_path = repo_root / "supela_omega" / "iac" / "main.tf"
    if not cilium_path.is_file():
        errors.append("missing_iac:supela_omega/iac/cilium_zero_trust.yaml")
    else:
        cilium_text = cilium_path.read_text(encoding="utf-8")
        for token in ("CiliumNetworkPolicy", "default-deny"):
            if token not in cilium_text:
                errors.append(f"cilium_missing_token:{token}")

    if not tf_path.is_file():
        errors.append("missing_iac:supela_omega/iac/main.tf")
    else:
        tf_text = tf_path.read_text(encoding="utf-8")
        for token in ("helm_release", "cilium", "spire"):
            if token not in tf_text:
                errors.append(f"terraform_missing_token:{token}")

    docs_present: dict[str, bool] = {}
    for rel_doc in REQUIRED_DOCS:
        doc_path = repo_root / rel_doc
        exists = doc_path.is_file() and len(doc_path.read_text(encoding="utf-8").strip()) > 0
        docs_present[rel_doc] = exists
        if not exists:
            errors.append(f"missing_or_empty_doc:{rel_doc}")

    integrity_path = repo_root / "supela_omega" / "INTEGRITY.json"
    if check_integrity:
        integrity_details, integrity_errors = verify_integrity(repo_root, integrity_path)
        errors.extend(integrity_errors)
    else:
        integrity_details = {"skipped": True}

    not_demonstrated: list[str] = [
        "Compilation formelle Coq effective par coqc sur machine cible",
        "Execution reellement appliquee (--apply) des scripts Bash sur hote Debian/Ubuntu",
        "Deploiement Terraform/Cilium/SPIRE sur cluster Kubernetes cible",
        "Integration materielle reelle PUF (ISO/IEC 23822), QKD (ISO/IEC 24970), TPM 2.0 / HSM et ZKP Halo2",
    ]
    if not check_integrity:
        not_demonstrated.append("Verification SHA-256 supela_omega ignoree (check_integrity=False)")

    report: dict[str, Any] = {
        "status": "PASS" if not errors else "FAIL_CLOSED",
        "errors": errors,
        "observed": {
            "repo_root": str(repo_root),
            "python_version": sys.version.split()[0],
            "bash_syntax": bash_syntax,
            "coq_theorems_present_without_admitted": coq_theorems_ok,
            "iac_files_present": cilium_path.is_file() and tf_path.is_file(),
            "docs_present": docs_present,
            "integrity": integrity_details,
        },
        "inferred": [
            "Les scripts Bash durcis (--dry-run par defaut), la specification Coq sans Admitted et les manifestes IaC respectent la posture fail-closed Supela."
        ],
        "not_demonstrated": not_demonstrated,
        "rule4_metadata": {
            "status": "DRAFT",
            "proofs": [
                "Controle structurel et garde-fous fail-closed des scripts Bash, Coq et IaC",
                "Verification SHA-256 K3" if check_integrity else "Integrite non executee",
            ],
            "temporal_context_utc": "2026-12-05T00:00:00Z",
            "revision_conditions": [
                "Execution coqc / terraform validate / helm lint sur environnement cible",
                "Integration materielle PUF / HSM / eBPF en projet pilote Lighthouse",
            ],
            "archiving_mode": "local-git-sha256-k3",
        },
    }
    report["k3_sha256"] = _seal_payload(report)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validateur Zero-Trust Supela-K3-Omega pour supela_omega."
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
        help="Desactive la verification SHA-256 de supela_omega/INTEGRITY.json.",
    )
    args = parser.parse_args(argv)
    report = validate_supela_omega(
        repo_root=args.repo_root,
        check_integrity=not args.no_integrity,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
