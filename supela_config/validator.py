# -*- coding: utf-8 -*-
"""Validateur Zero-Trust Supela-K3-Omega pour le profil supela_config.

Applique le principe fondamental de VALIDATEURS.md :
- Aucun validateur ne declare un etat vrai.
- Toute conclusion distingue explicitement `observed`, `inferred` et `not_demonstrated`.
- Rejette en mode fail-closed toute entorse aux invariants Zero-Trust et a la Regle 4.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys
import tomllib
from typing import Any
from urllib.parse import urlsplit

ALLOWED_PROXY_SCHEMES = {"http", "https", "socks5", "socks5h"}
ALLOWED_STATUSES = {
    "DRAFT",
    "IN-CHAOS",
    "VERIFIED",
    "SIGNED",
    "CANONICAL",
    "REJECTED",
    "SUSPENDED",
}


CANONICAL_GITHUB_BASE = "https://github.com/gadboisjean1000-arch/supela-k3-workspace"


def _sha256_file(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _has_plaintext_credentials(url: str) -> bool:
    """Detecte les identifiants en clair dans une URL HTTP(S) ou git+https://."""
    cleaned = url.strip()
    if cleaned.startswith("git+"):
        cleaned = cleaned[4:]
    parsed = urlsplit(cleaned)
    return bool(
        parsed.username is not None
        or parsed.password is not None
        or "@" in parsed.netloc
    )


def validate_proxy_url(url: str) -> list[str]:
    """Valide une URL proxy en mode fail-closed (zero identifiant en clair)."""
    if url == "":
        return []
    if not isinstance(url, str):
        return ["proxy_url_not_string"]

    errors: list[str] = []
    parsed = urlsplit(url.strip())
    if parsed.scheme.lower() not in ALLOWED_PROXY_SCHEMES:
        errors.append(
            f"invalid_proxy_scheme:{parsed.scheme or 'missing'}"
        )
    if not parsed.netloc or not parsed.hostname:
        errors.append("invalid_proxy_host:missing")
    if _has_plaintext_credentials(url):
        errors.append("fail_closed_plaintext_proxy_credentials_forbidden")
    return errors


def verify_integrity(
    repo_root: pathlib.Path, integrity_path: pathlib.Path
) -> tuple[dict[str, Any], list[str]]:
    """Recalcule les empreintes SHA-256 des fichiers scelles dans INTEGRITY.json."""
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


def validate_supela_config(
    repo_root: pathlib.Path, check_integrity: bool = True
) -> dict[str, Any]:
    """Valide le profil supela_config et produit un rapport Supela structure."""
    repo_root = pathlib.Path(repo_root).resolve()
    profile_path = repo_root / "supela_config" / "supela_profile.toml"
    integrity_path = repo_root / "supela_config" / "INTEGRITY.json"

    errors: list[str] = []
    observed: dict[str, Any] = {
        "repo_root": str(repo_root),
        "profile_path": str(profile_path),
        "python_version": sys.version.split()[0],
    }
    inferred: list[str] = []
    not_demonstrated: list[str] = [
        "Connectivite reseau reelle vers https://console.mistral.ai/api/ via le proxy d'entreprise",
        "Absence d'erreur 407 Proxy Authentication Required dans le contexte utilisateur courant",
        "Signature pair-a-pair Phase 3 (>= 2 bots IA distincts) et notarisation institutionnelle Niveau 3",
        "Existence et synchronisation effective de la branche distante 'main' sur GitHub (non verifiable hors-ligne)",
    ]

    if not profile_path.is_file():
        errors.append(f"profile_missing:{profile_path}")
        return {
            "status": "FAIL_CLOSED",
            "errors": errors,
            "observed": observed,
            "inferred": inferred,
            "not_demonstrated": not_demonstrated,
            "rule4_metadata": {},
        }

    try:
        profile = tomllib.loads(profile_path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        errors.append(f"profile_parse_error:{exc}")
        return {
            "status": "FAIL_CLOSED",
            "errors": errors,
            "observed": observed,
            "inferred": inferred,
            "not_demonstrated": not_demonstrated,
            "rule4_metadata": {},
        }

    meta = profile.get("meta", {})
    axes = profile.get("axes", {})
    security = profile.get("security", {})
    vibe = profile.get("mistral_vibe", {})
    proxy_tpl = profile.get("proxy_template", {})
    repo_cfg = profile.get("repository", {})
    py_env = profile.get("python_env", {})

    # 1. Verification Regle 4
    status_val = meta.get("status")
    temporal_val = meta.get("temporal_context_utc")
    revision_val = meta.get("revision_conditions")
    archiving_val = meta.get("archiving_mode")

    if status_val not in ALLOWED_STATUSES:
        errors.append(f"rule4_invalid_status:{status_val}")
    if not isinstance(temporal_val, str) or not temporal_val.strip():
        errors.append("rule4_missing_temporal_context_utc")
    if not isinstance(revision_val, list) or len(revision_val) == 0:
        errors.append("rule4_missing_revision_conditions")
    if not isinstance(archiving_val, str) or not archiving_val.strip():
        errors.append("rule4_missing_archiving_mode")

    for axis_name in ("vr_terre", "vr_mer", "vr_ciel"):
        if not isinstance(axes.get(axis_name), str) or not axes.get(axis_name, "").strip():
            errors.append(f"missing_axis_definition:{axis_name}")

    # 2. Invariants Zero-Trust
    if security.get("fail_closed") is not True:
        errors.append("invariant_violation:security.fail_closed_must_be_true")
    if security.get("tls_verify") is not True:
        errors.append("invariant_violation:security.tls_verify_must_be_true")
    if security.get("allow_plaintext_proxy_credentials") is not False:
        errors.append("invariant_violation:security.allow_plaintext_proxy_credentials_must_be_false")
    if security.get("redact_logs") is not True:
        errors.append("invariant_violation:security.redact_logs_must_be_true")

    if vibe.get("enable_system_trust_store") is not True:
        errors.append("invariant_violation:mistral_vibe.enable_system_trust_store_must_be_true")
    if vibe.get("interactive_proxy_command") != "/proxy-setup":
        errors.append("invariant_violation:mistral_vibe.interactive_proxy_command_must_be_/proxy-setup")
    if vibe.get("rust_cli_default") is not True:
        errors.append("invariant_violation:mistral_vibe.rust_cli_default_must_be_true")

    # 3. Validation proxy_template (fail-closed sur identifiants)
    for key in ("http", "https"):
        val = proxy_tpl.get(key, "")
        for err in validate_proxy_url(val):
            errors.append(f"proxy_template.{key}:{err}")

    # 4. Invariants Depot GitHub main & Python 3.15 / uv / h5py / NetCDF-3
    repo_url = repo_cfg.get("url", "")
    default_branch = repo_cfg.get("default_branch", "")
    git_install_ref = repo_cfg.get("git_install_ref", "")
    if not isinstance(repo_url, str) or not repo_url.startswith(CANONICAL_GITHUB_BASE):
        errors.append("invariant_violation:repository.url_must_point_to_supela_github")
    elif _has_plaintext_credentials(repo_url):
        errors.append("fail_closed_plaintext_credentials_in_repository_url")
    if default_branch != "main":
        errors.append(f"invariant_violation:repository.default_branch_must_be_main:{default_branch}")
    if (
        not isinstance(git_install_ref, str)
        or not git_install_ref.startswith(f"git+{CANONICAL_GITHUB_BASE}")
        or not git_install_ref.endswith("@main")
    ):
        errors.append("invariant_violation:repository.git_install_ref_must_point_to_github_main")
    elif _has_plaintext_credentials(git_install_ref):
        errors.append("fail_closed_plaintext_credentials_in_git_install_ref")

    if py_env.get("package_manager") != "uv":
        errors.append("invariant_violation:python_env.package_manager_must_be_uv")
    if py_env.get("uv_native_tls") is not True:
        errors.append("invariant_violation:python_env.uv_native_tls_must_be_true")

    core_pkgs = py_env.get("core_packages", [])
    opt_pkgs = py_env.get("optional_hdf5_packages", [])
    if py_env.get("netcdf3_engine") != "scipy":
        errors.append("invariant_violation:python_env.netcdf3_engine_must_be_scipy")
    if not isinstance(core_pkgs, list) or "h5py" in core_pkgs:
        errors.append("invariant_violation:h5py_must_not_be_in_core_packages")
    if not isinstance(opt_pkgs, list) or "h5py" not in opt_pkgs:
        errors.append("invariant_violation:h5py_must_be_in_optional_hdf5_packages")

    pyproject_path = repo_root / "pyproject.toml"
    pyproject_exists = pyproject_path.is_file()
    uv_native_tls_observed: Any = None
    if check_integrity and not pyproject_exists:
        errors.append(f"pyproject_missing:{pyproject_path}")
    elif pyproject_exists:
        try:
            pyproject = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError) as exc:
            errors.append(f"pyproject_parse_error:{exc}")
            pyproject = {}

        if pyproject:
            proj_section = pyproject.get("project", {})
            proj_deps = proj_section.get("dependencies", [])
            if not isinstance(proj_deps, list) or any(
                str(dep).strip().lower().startswith("h5py") for dep in proj_deps
            ):
                errors.append("invariant_violation:pyproject_h5py_must_not_be_in_dependencies")

            uv_section = pyproject.get("tool", {}).get("uv", {})
            uv_native_tls_observed = uv_section.get("native-tls")
            if uv_native_tls_observed is not True:
                errors.append("invariant_violation:pyproject_tool_uv_native_tls_must_be_true")

            proj_urls = proj_section.get("urls", {})
            for url_key, expected_segment in (
                ("Homepage", "/tree/main"),
                ("Source", "/tree/main"),
                ("Documentation", "/blob/main/"),
            ):
                url_val = proj_urls.get(url_key, "")
                if (
                    not isinstance(url_val, str)
                    or not url_val.startswith(CANONICAL_GITHUB_BASE)
                    or expected_segment not in url_val
                    or _has_plaintext_credentials(url_val)
                ):
                    errors.append(f"invariant_violation:pyproject_url_{url_key}_must_point_to_main")

            supela_tool = pyproject.get("tool", {}).get("supela", {})
            if supela_tool.get("default_branch") != "main":
                errors.append("invariant_violation:pyproject_tool_supela_default_branch_must_be_main")
            git_spec = supela_tool.get("git_main_install_spec", "")
            if (
                not isinstance(git_spec, str)
                or not git_spec.startswith(f"git+{CANONICAL_GITHUB_BASE}")
                or not git_spec.endswith("@main")
                or _has_plaintext_credentials(git_spec)
            ):
                errors.append("invariant_violation:pyproject_tool_supela_git_main_install_spec_invalid")

    sample_path = repo_root / str(py_env.get("sample_dataset", ""))
    sample_magic = None
    if sample_path.is_file():
        sample_magic = sample_path.read_bytes()[:4].decode("latin-1")

    observed["profile_sha256"] = _sha256_file(profile_path)
    observed["profile_version"] = meta.get("version")
    observed["repository_default_branch"] = default_branch
    observed["pyproject_exists"] = pyproject_exists
    observed["uv_native_tls"] = uv_native_tls_observed
    observed["mistral_vibe_rust_cli_default"] = vibe.get("rust_cli_default")
    observed["enable_system_trust_store"] = vibe.get("enable_system_trust_store")
    observed["sample_dataset_exists"] = sample_path.is_file()
    observed["sample_dataset_magic"] = sample_magic

    if sample_magic and sample_magic.startswith("CDF"):
        inferred.append(
            "Le jeu de donnees sample_dataset a un en-tete CDF (NetCDF-3) et peut etre lu par xarray avec le moteur scipy sans compiler h5py."
        )
    if vibe.get("enable_system_trust_store") is True:
        inferred.append(
            "La configuration Mistral Vibe active le magasin de confiance systeme (Windows Schannel / OS trust store) pour les CA internes d'entreprise."
        )

    # 5. Integrite K3 SHA-256
    if check_integrity:
        integrity_details, integrity_errors = verify_integrity(repo_root, integrity_path)
        observed["integrity"] = integrity_details
        errors.extend(integrity_errors)
    else:
        observed["integrity"] = {"skipped": True}
        not_demonstrated.append("Verification d'integrite SHA-256 ignoree (check_integrity=False)")

    rule4_metadata = {
        "status": status_val,
        "proofs": [
            "Validation schema TOML et invariants Zero-Trust",
            "Verification SHA-256 K3" if check_integrity else "Integrite non executee",
        ],
        "temporal_context_utc": temporal_val,
        "revision_conditions": revision_val,
        "archiving_mode": archiving_val,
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
        description="Validateur Supela-K3-Omega pour supela_config."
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
        help="Desactive la verification SHA-256 de supela_config/INTEGRITY.json.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Force la sortie JSON structuree (actif par defaut).",
    )
    args = parser.parse_args(argv)
    report = validate_supela_config(
        repo_root=args.repo_root,
        check_integrity=not args.no_integrity,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
