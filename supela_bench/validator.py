# -*- coding: utf-8 -*-
"""Validateur Zero-Trust Supela-K3-Omega pour les taches Harbor / cline-bench."""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys
import tomllib
from typing import Any

REQUIRED_TASK_FILES = (
    "instruction.md",
    "task.toml",
    "environment/Dockerfile",
    "solution/solve.sh",
    "tests/test.sh",
    "tests/test_outputs.py",
)

ALLOWED_STATUSES = {
    "DRAFT",
    "IN-CHAOS",
    "VERIFIED",
    "SIGNED",
    "CANONICAL",
    "REJECTED",
    "SUSPENDED",
}

FORBIDDEN_URL_CREDS_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9+.-]*://[^/\s@]+@[^\s/]+")
FORBIDDEN_TLS_FALSE_RE = re.compile(r"tls_verify\s*=\s*false", re.IGNORECASE)


def _sha256_file(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _scan_forbidden_patterns(rel_label: str, text: str) -> list[str]:
    errs: list[str] = []
    if "--insecure" in text:
        errs.append(f"fail_closed_forbidden_flag:--insecure:{rel_label}")
    if FORBIDDEN_TLS_FALSE_RE.search(text):
        errs.append(f"fail_closed_forbidden_tls_false:{rel_label}")
    if FORBIDDEN_URL_CREDS_RE.search(text):
        errs.append(f"fail_closed_forbidden_url_credentials:{rel_label}")
    return errs


def validate_task(task_dir: pathlib.Path) -> dict[str, Any]:
    """Valide une tache Harbor/Supela en mode fail-closed."""
    task_dir = pathlib.Path(task_dir).resolve()
    errors: list[str] = []
    observed: dict[str, Any] = {
        "task_id": task_dir.name,
        "task_dir": str(task_dir),
        "required_files_present": {},
    }

    for rel in REQUIRED_TASK_FILES:
        exists = (task_dir / rel).is_file()
        observed["required_files_present"][rel] = exists
        if not exists:
            errors.append(f"missing_required_file:{rel}")

    toml_path = task_dir / "task.toml"
    if toml_path.is_file():
        toml_text = toml_path.read_text(encoding="utf-8")
        errors.extend(_scan_forbidden_patterns("task.toml", toml_text))
        try:
            cfg = tomllib.loads(toml_text)
        except tomllib.TOMLDecodeError as exc:
            errors.append(f"task_toml_parse_error:{exc}")
            cfg = {}

        if not cfg.get("version"):
            errors.append("task_toml_missing_version")
        for section in ("metadata", "verifier", "agent", "environment", "supela"):
            if not isinstance(cfg.get(section), dict):
                errors.append(f"task_toml_missing_section:{section}")

        supela = cfg.get("supela", {})
        if isinstance(supela, dict):
            status_val = supela.get("status")
            if status_val not in ALLOWED_STATUSES:
                errors.append(f"supela_invalid_status:{status_val}")
            if not isinstance(supela.get("temporal_context_utc"), str) or not supela.get("temporal_context_utc", "").strip():
                errors.append("supela_missing_temporal_context_utc")
            rev = supela.get("revision_conditions")
            if not isinstance(rev, list) or len(rev) == 0:
                errors.append("supela_missing_revision_conditions")
            if not isinstance(supela.get("archiving_mode"), str) or not supela.get("archiving_mode", "").strip():
                errors.append("supela_missing_archiving_mode")
            axes = supela.get("axes")
            if not isinstance(axes, dict):
                errors.append("supela_missing_axes")
            else:
                for ax in ("vr_terre", "vr_mer", "vr_ciel"):
                    if not isinstance(axes.get(ax), str) or not axes.get(ax, "").strip():
                        errors.append(f"supela_missing_axis:{ax}")

    dockerfile_path = task_dir / "environment" / "Dockerfile"
    if dockerfile_path.is_file():
        df_text = dockerfile_path.read_text(encoding="utf-8")
        errors.extend(_scan_forbidden_patterns("environment/Dockerfile", df_text))
        if not re.search(r"^\s*FROM\s+\S+", df_text, re.MULTILINE):
            errors.append("dockerfile_missing_FROM")
        if not re.search(r"^\s*WORKDIR\s+\S+", df_text, re.MULTILINE):
            errors.append("dockerfile_missing_WORKDIR")

    solve_sh_path = task_dir / "solution" / "solve.sh"
    if solve_sh_path.is_file():
        solve_text = solve_sh_path.read_text(encoding="utf-8")
        errors.extend(_scan_forbidden_patterns("solution/solve.sh", solve_text))

    test_sh_path = task_dir / "tests" / "test.sh"
    if test_sh_path.is_file():
        test_sh_text = test_sh_path.read_text(encoding="utf-8")
        if "reward.txt" not in test_sh_text:
            errors.append("test_sh_missing_reward_txt")

    return {
        "task_id": task_dir.name,
        "status": "PASS" if not errors else "FAIL_CLOSED",
        "errors": errors,
        "observed": observed,
    }


def verify_integrity(
    repo_root: pathlib.Path, integrity_path: pathlib.Path
) -> tuple[dict[str, Any], list[str]]:
    """Recalcule les empreintes SHA-256 des fichiers scelles dans supela_bench/INTEGRITY.json."""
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


def validate_bench(
    repo_root: pathlib.Path, check_integrity: bool = True
) -> dict[str, Any]:
    """Valide toutes les taches sous supela_bench/tasks/ ainsi que l'integrite K3."""
    repo_root = pathlib.Path(repo_root).resolve()
    tasks_root = repo_root / "supela_bench" / "tasks"
    integrity_path = repo_root / "supela_bench" / "INTEGRITY.json"

    errors: list[str] = []
    task_reports: list[dict[str, Any]] = []

    if not tasks_root.is_dir():
        errors.append(f"tasks_root_missing:{tasks_root}")
    else:
        task_dirs = sorted(p for p in tasks_root.iterdir() if p.is_dir())
        if not task_dirs:
            errors.append("no_benchmark_tasks_found")
        for tdir in task_dirs:
            treport = validate_task(tdir)
            task_reports.append(treport)
            if treport["status"] != "PASS":
                for err in treport["errors"]:
                    errors.append(f"{treport['task_id']}:{err}")

    observed: dict[str, Any] = {
        "repo_root": str(repo_root),
        "python_version": sys.version.split()[0],
        "tasks_validated": [r["task_id"] for r in task_reports],
        "task_reports": task_reports,
    }
    inferred: list[str] = [
        "Les taches validees respectent la structure Harbor (instruction.md, task.toml, environment/Dockerfile, solution/solve.sh, tests/test.sh, tests/test_outputs.py) et les invariants Zero-Trust Supela.",
    ]
    not_demonstrated: list[str] = [
        "Build et execution du conteneur Docker reel (harbor / docker build)",
        "Signature pair-a-pair Phase 3 et notarisation Niveau 3",
    ]

    if check_integrity:
        integrity_details, integrity_errors = verify_integrity(repo_root, integrity_path)
        observed["integrity"] = integrity_details
        errors.extend(integrity_errors)
    else:
        observed["integrity"] = {"skipped": True}
        not_demonstrated.append("Verification d'integrite SHA-256 ignoree (check_integrity=False)")

    rule4_metadata = {
        "status": "DRAFT",
        "proofs": [
            "Validation schema Harbor/Supela task.toml et invariants Zero-Trust",
            "Verification SHA-256 K3" if check_integrity else "Integrite non executee",
        ],
        "temporal_context_utc": "2026-12-05T00:00:00Z",
        "revision_conditions": [
            "Evolution du schema Harbor / cline-bench",
            "Ajout ou revision de taches dans supela_bench/tasks/",
        ],
        "archiving_mode": "local-git-sha256-k3",
    }

    return {
        "status": "PASS" if not errors else "FAIL_CLOSED",
        "errors": errors,
        "observed": observed,
        "inferred": inferred,
        "not_demonstrated": not_demonstrated,
        "rule4_metadata": rule4_metadata,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validateur Supela-K3-Omega pour supela_bench."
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
        help="Desactive la verification SHA-256 de supela_bench/INTEGRITY.json.",
    )
    args = parser.parse_args(argv)
    report = validate_bench(
        repo_root=args.repo_root,
        check_integrity=not args.no_integrity,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
