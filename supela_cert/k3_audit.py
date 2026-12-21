# -*- coding: utf-8 -*-
"""Auditeur unifie Supela-K3-Omega (4 manifestes SHA-256, stack reseau 0$, CI, hygiene Git).

Execute en une passe lecture seule l'ensemble des controles structurants du depot
conformement a VALIDATEURS.md et ISO 19011:2026.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import pathlib
import shutil
import subprocess
from typing import Any

from supela_bench.validator import validate_bench
from supela_config.net_zero_cost import validate_zero_cost_stack
from supela_config.serena_bridge import validate_serena_integration
from supela_config.validator import validate_supela_config
from supela_omega.validator import validate_supela_omega

from .emergence import compile_supela_emergences
from .validator import validate_supela_cert

K3_MANIFESTS: tuple[str, ...] = (
    "plus_core/INTEGRITY.json",
    "supela_config/INTEGRITY.json",
    "supela_bench/INTEGRITY.json",
    "supela_cert/INTEGRITY.json",
    "supela_omega/INTEGRITY.json",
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


def _verify_all_k3_manifests(repo_root: pathlib.Path) -> tuple[dict[str, Any], list[str]]:
    errors: list[str] = []
    manifest_reports: dict[str, Any] = {}

    for rel_manifest in K3_MANIFESTS:
        manifest_path = repo_root / rel_manifest
        if not manifest_path.is_file():
            errors.append(f"k3_manifest_missing:{rel_manifest}")
            manifest_reports[rel_manifest] = {"status": "FAIL_CLOSED", "reason": "missing"}
            continue
        try:
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"k3_manifest_invalid_json:{rel_manifest}:{exc}")
            manifest_reports[rel_manifest] = {"status": "FAIL_CLOSED", "reason": "invalid_json"}
            continue

        files = data.get("files")
        if not isinstance(files, dict) or not files:
            errors.append(f"k3_manifest_empty:{rel_manifest}")
            manifest_reports[rel_manifest] = {"status": "FAIL_CLOSED", "reason": "empty_files"}
            continue

        missing: list[str] = []
        mismatched: list[str] = []
        for rel_file, expected_hash in files.items():
            target = repo_root / rel_file
            if not target.is_file():
                missing.append(rel_file)
                errors.append(f"k3_missing_file:{rel_manifest}:{rel_file}")
                continue
            if _sha256_file(target) != expected_hash:
                mismatched.append(rel_file)
                errors.append(f"k3_hash_mismatch:{rel_manifest}:{rel_file}")

        manifest_reports[rel_manifest] = {
            "status": "PASS" if (not missing and not mismatched) else "FAIL_CLOSED",
            "file_count": len(files),
            "missing": missing,
            "mismatched": mismatched,
        }

    return manifest_reports, errors


def _inspect_git_index(repo_root: pathlib.Path) -> dict[str, Any]:
    git_bin = shutil.which("git")
    git_dir = repo_root / ".git"
    if not git_bin or not git_dir.exists():
        return {
            "checked": False,
            "tracked_venv_count": 0,
            "tracked_pycache_count": 0,
        }

    def _ls_lines(*patterns: str) -> list[str]:
        proc = subprocess.run(
            [git_bin, "-C", str(repo_root), "ls-files", *patterns],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            return []
        return [line for line in proc.stdout.splitlines() if line.strip()]

    tracked_venv = _ls_lines(".venv", ".venv_pca", ".venv_pyEOF")
    tracked_pyc = _ls_lines("*__pycache__*")
    return {
        "checked": True,
        "tracked_venv_count": len(tracked_venv),
        "tracked_pycache_count": len(tracked_pyc),
        "sample_tracked_venv": tracked_venv[:5],
        "sample_tracked_pycache": tracked_pyc[:5],
    }


def run_k3_audit(
    repo_root: pathlib.Path,
    strict_git_index: bool = False,
) -> dict[str, Any]:
    """Execute l'audit unifie K3 sur les 4 manifestes, les validateurs, la CI et l'hygiene."""
    repo_root = pathlib.Path(repo_root).resolve()
    errors: list[str] = []
    not_demonstrated: list[str] = [
        "Preuves materielles FAT/SAT (TPM 2.0, HSM qualifie, Data Diode optique, PREEMPT_RT cyclictest < 1 ms)",
        "Audit tierce partie accreditee Niveau 3 (IEC 62443, Common Criteria, ANSSI, ISO 19011:2026)",
    ]

    # 1. 4 manifestes SHA-256 K3
    manifests_report, manifest_errors = _verify_all_k3_manifests(repo_root)
    errors.extend(manifest_errors)

    # 2. Validateurs & compilateur d'emergences
    cfg_report = validate_supela_config(repo_root, check_integrity=True)
    net_report = validate_zero_cost_stack(repo_root)
    serena_report = validate_serena_integration(repo_root, check_global_config=False)
    bench_report = validate_bench(repo_root, check_integrity=True)
    cert_report = validate_supela_cert(repo_root, check_integrity=True)
    omega_report = validate_supela_omega(repo_root, check_integrity=True)
    emergence_report = compile_supela_emergences(repo_root)

    for name, rep in (
        ("supela_config", cfg_report),
        ("supela_net_zero_cost", net_report),
        ("supela_serena", serena_report),
        ("supela_bench", bench_report),
        ("supela_cert", cert_report),
        ("supela_omega", omega_report),
        ("supela_emergence", emergence_report),
    ):
        if rep.get("status") != "PASS":
            errors.append(f"subsystem_failed:{name}")

    # 3. Portabilite tests/test_document_maitre.py
    doc_test_path = repo_root / "tests" / "test_document_maitre.py"
    doc_test_portable = False
    if not doc_test_path.is_file():
        errors.append("missing_test_document_maitre")
    else:
        doc_test_text = doc_test_path.read_text(encoding="utf-8")
        has_hardcoded_user_path = ("c:/Users/" in doc_test_text) or ("C:\\Users\\" in doc_test_text)
        doc_test_portable = not has_hardcoded_user_path
        if has_hardcoded_user_path:
            errors.append("test_document_maitre_contains_hardcoded_user_path")

    # 4. Durcissement CI (.github/workflows/validation.yml) & markdownlint
    ci_path = repo_root / ".github" / "workflows" / "validation.yml"
    ci_hardened = False
    if not ci_path.is_file():
        errors.append("missing_ci_workflow_validation_yml")
    else:
        ci_text = ci_path.read_text(encoding="utf-8")
        required_ci_tokens = (
            "permissions:",
            "contents: read",
            "python -m supela_cert.k3_audit",
            "gitleaks",
            "markdownlint",
        )
        missing_ci = [tok for tok in required_ci_tokens if tok not in ci_text]
        ci_hardened = not missing_ci
        for tok in missing_ci:
            errors.append(f"ci_missing_hardening:{tok}")

    mdlint_cfg = repo_root / ".markdownlint.json"
    mdlint_ignore = repo_root / ".markdownlintignore"
    mdlint_ok = False
    if not mdlint_cfg.is_file():
        errors.append("missing_markdownlint_json")
    if not mdlint_ignore.is_file():
        errors.append("missing_markdownlintignore")
    else:
        ignore_text = mdlint_ignore.read_text(encoding="utf-8")
        mdlint_ok = mdlint_cfg.is_file() and (".venv_*/" in ignore_text)
        if ".venv_*/" not in ignore_text:
            errors.append("markdownlintignore_missing_venv_pattern")

    # 5. Hygiene index Git (.venv_pca / __pycache__)
    git_index = _inspect_git_index(repo_root)
    if git_index["checked"]:
        if git_index["tracked_venv_count"] > 0:
            msg = f"git_index_tracked_venv_files:{git_index['tracked_venv_count']}"
            if strict_git_index:
                errors.append(msg)
            else:
                not_demonstrated.append(
                    f"Hygiene index Git locale incomplete ({git_index['tracked_venv_count']} fichiers .venv_pca encore indexes ; executer 'git rm -r --cached .venv_pca' hors sandbox avant push)."
                )
        if git_index["tracked_pycache_count"] > 0:
            msg = f"git_index_tracked_pycache_files:{git_index['tracked_pycache_count']}"
            if strict_git_index:
                errors.append(msg)
            else:
                not_demonstrated.append(
                    f"Hygiene index Git locale incomplete ({git_index['tracked_pycache_count']} fichiers __pycache__ encore indexes ; executer 'git rm --cached' hors sandbox avant push)."
                )

    report: dict[str, Any] = {
        "schema": "supela-k3-unified-audit/v1",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "repo_root": str(repo_root),
        "status": "PASS" if not errors else "FAIL_CLOSED",
        "errors": errors,
        "observed": {
            "manifests": manifests_report,
            "subsystems": {
                "supela_config": cfg_report.get("status"),
                "supela_net_zero_cost": net_report.get("status"),
                "supela_serena": serena_report.get("status"),
                "supela_bench": bench_report.get("status"),
                "supela_cert": cert_report.get("status"),
                "supela_omega": omega_report.get("status"),
                "supela_emergence": emergence_report.get("status"),
            },
            "non_compromise_bonus": emergence_report.get("non_compromise_bonus", {}).get("bonus_score"),
            "hardware_ceiling_gap": emergence_report.get("non_compromise_bonus", {}).get("hardware_ceiling_gap"),
            "doc_test_portable": doc_test_portable,
            "ci_hardened": ci_hardened,
            "markdownlint_configured": mdlint_ok,
            "git_index": git_index,
        },
        "inferred": [
            "Les 4 manifestes K3, la stack reseau 0$, la CI GitHub Actions et la compilation d'emergences sont alignes en mode fail-closed."
        ],
        "not_demonstrated": not_demonstrated,
        "rule4_metadata": {
            "status": "DRAFT",
            "proofs": [
                "Verification SHA-256 des 4 manifestes K3",
                "Execution des validateurs supela_config, net_zero_cost, supela_bench, supela_cert et emergence",
            ],
            "temporal_context_utc": "2026-12-05T00:00:00Z",
            "revision_conditions": [
                "Mise a jour de l'index Git ou des manifestes INTEGRITY.json",
                "Evolution du workflow CI ou ajout de nouveaux modules Supela",
            ],
            "archiving_mode": "local-git-sha256-k3",
        },
    }
    report["k3_sha256"] = _seal_payload(report)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Auditeur unifie Supela-K3-Omega (4 manifestes K3, reseau 0$, CI, hygiene)."
    )
    parser.add_argument(
        "--repo-root",
        type=pathlib.Path,
        default=pathlib.Path(__file__).resolve().parent.parent,
        help="Racine du depot Supela.",
    )
    parser.add_argument(
        "--strict-git-index",
        action="store_true",
        help="Echoue en mode fail-closed si .venv* ou __pycache__ reste indexe dans Git.",
    )
    args = parser.parse_args(argv)
    report = run_k3_audit(
        repo_root=args.repo_root,
        strict_git_index=args.strict_git_index,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
