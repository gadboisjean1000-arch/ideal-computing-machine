# -*- coding: utf-8 -*-
"""Validateur ORCID/Zenodo et prepareur d'archive souveraine Supela-K3-Omega.

Module stdlib-only :
- Verifie la somme de controle ISO 7064 Mod 11-2 de l'ORCID (0009-0001-5361-6795)
- Valide CITATION.cff (CFF 1.2.0) et .zenodo.json sans aucun secret
- Construit un paquet .zip purifie et scelle SHA-256 pour depot Zenodo
- Prepare un plan d'envoi REST (--dry-run par defaut, sandbox.zenodo.org par defaut,
  jeton lu uniquement via la variable d'environnement ZENODO_TOKEN sous --apply)
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request
import zipfile
from typing import Any

from .passport import build_birth_certificate, build_compliance_passport
from .premium_ops import evaluate_tri_axial_premium
from .validator import validate_supela_omega

CANONICAL_ORCID = "0009-0001-5361-6795"
CANONICAL_ORCID_URL = f"https://orcid.org/{CANONICAL_ORCID}"
CANONICAL_AUTHOR_EMAIL = "gadboisjean1000@gmail.com"
ZENODO_SANDBOX_BASE = "https://sandbox.zenodo.org/api/deposit/depositions"
ZENODO_PROD_BASE = "https://zenodo.org/api/deposit/depositions"

_ORCID_RE = re.compile(r"^(?:https://orcid\.org/)?(\d{4}-\d{4}-\d{4}-\d{3}[\dX])$")
_FORBIDDEN_SECRET_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"ghp" + r"_[A-Za-z0-9]{10,}"), "github_classic_token"),
    (re.compile(r"github_pat" + r"_[A-Za-z0-9_]{10,}"), "github_fine_grained_token"),
    (re.compile(r"AK" + r"IA[0-9A-Z]{16}"), "aws_access_key_id"),
    (re.compile(r"-----BEGIN " + r"(?:RSA |OPENSSH |EC )?PRIVATE KEY-----"), "pem_private_key"),
    (re.compile(r"glpat" + r"-[A-Za-z0-9_-]{10,}"), "gitlab_pat"),
    (re.compile(r"xoxb" + r"-[0-9A-Za-z-]{10,}"), "slack_bot_token"),
    (re.compile(r"Bearer\s+[A-Za-z0-9._-]{16,}"), "hardcoded_bearer_token"),
    (re.compile(r"ZENODO_TOKEN\s*=\s*['\"]?[A-Za-z0-9]{12,}"), "hardcoded_zenodo_token_assignment"),
)
_PUBLIC_ALLOWLIST_TOP: tuple[str, ...] = (
    "CITATION.cff",
    ".zenodo.json",
    "BINDER.md",
    "Document_Maitre.md",
    "Noyau_Omega_Unifie.md",
    "ROADMAP_PLUS_CORE.md",
    "Section5.md",
    "Supela_K3_Omega_Definitions.md",
    "Supela_Omega_Integration_Protocol.md",
    "Supela_Omega_Matrix.md",
    "VALIDATEURS.md",
    "VR_Fractal_Omega.md",
    "pyproject.toml",
    "core",
    "plus_core",
    "supela_config",
    "supela_bench",
    "supela_cert",
    "supela_omega",
    "tests",
)
_EXCLUDED_SEGMENTS: frozenset[str] = frozenset(
    {
        ".git",
        ".venv",
        ".venv_pca",
        ".venv_pyEOF",
        "__pycache__",
        ".pytest_cache",
        "quarantine",
        "cles-api-centre",
        "supela-k3-omega-premium",
        ".tools",
        "CHROMEWEBSTORE.md",
        "Document_Maitre_v1.0_archive.md",
    }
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


def verify_orcid_checksum(orcid_input: str) -> tuple[bool, str]:
    """Verifie le format ORCID et sa somme de controle ISO/IEC 7064 Mod 11-2."""
    match = _ORCID_RE.match(str(orcid_input).strip())
    if not match:
        return False, ""
    normalized = match.group(1)
    digits = normalized.replace("-", "")
    total = 0
    for ch in digits[:-1]:
        total = (total + int(ch)) * 2
    remainder = total % 11
    result = (12 - remainder) % 11
    expected = "X" if result == 10 else str(result)
    return digits[-1] == expected, normalized


def _scan_forbidden_secrets(text: str, source_label: str) -> list[str]:
    hits: list[str] = []
    for regex, code in _FORBIDDEN_SECRET_PATTERNS:
        if regex.search(text):
            hits.append(f"forbidden_secret_pattern:{code}:{source_label}")
    return hits


def _parse_citation_cff_scalars(text: str) -> dict[str, str]:
    """Extrait de maniere deterministe les champs cles CFF 1.2.0 sans dependance YAML."""
    parsed: dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.rstrip()
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if ":" not in stripped:
            continue
        key, value = stripped.split(":", 1)
        key_clean = key.strip().lstrip("-").strip()
        val_clean = value.strip().strip('"').strip("'")
        if key_clean in {
            "cff-version",
            "title",
            "message",
            "type",
            "version",
            "date-released",
            "license",
            "repository-code",
            "url",
            "family-names",
            "given-names",
            "email",
            "orcid",
        } and key_clean not in parsed:
            parsed[key_clean] = val_clean
    return parsed


def validate_zenodo_orcid_metadata(repo_root: pathlib.Path) -> dict[str, Any]:
    """Valide CITATION.cff et .zenodo.json (ORCID ISO 7064, coherence, zero secret)."""
    repo_root = pathlib.Path(repo_root).resolve()
    errors: list[str] = []

    cff_path = repo_root / "CITATION.cff"
    zenodo_path = repo_root / ".zenodo.json"

    cff_data: dict[str, str] = {}
    if not cff_path.is_file():
        errors.append("missing_citation_cff")
    else:
        cff_text = cff_path.read_text(encoding="utf-8")
        errors.extend(_scan_forbidden_secrets(cff_text, "CITATION.cff"))
        cff_data = _parse_citation_cff_scalars(cff_text)
        if cff_data.get("cff-version") != "1.2.0":
            errors.append(f"invalid_cff_version:{cff_data.get('cff-version')}")
        for req in ("title", "version", "date-released", "license", "family-names", "given-names", "orcid"):
            if not cff_data.get(req):
                errors.append(f"citation_cff_missing_{req}")
        cff_orcid_raw = cff_data.get("orcid", "")
        if not cff_orcid_raw.startswith("https://orcid.org/"):
            errors.append("citation_cff_orcid_must_be_https_url")
        cff_orcid_ok, cff_orcid_norm = verify_orcid_checksum(cff_orcid_raw)
        if not cff_orcid_ok:
            errors.append(f"citation_cff_invalid_orcid_checksum:{cff_orcid_raw}")
    if not cff_path.is_file():
        cff_orcid_ok = False
        cff_orcid_norm = ""

    zenodo_data: dict[str, Any] = {}
    zenodo_creator_orcids: list[str] = []
    if not zenodo_path.is_file():
        errors.append("missing_dot_zenodo_json")
    else:
        zenodo_text = zenodo_path.read_text(encoding="utf-8")
        errors.extend(_scan_forbidden_secrets(zenodo_text, ".zenodo.json"))
        try:
            loaded = json.loads(zenodo_text)
            if not isinstance(loaded, dict):
                errors.append("dot_zenodo_json_not_object")
            else:
                zenodo_data = loaded
        except json.JSONDecodeError as exc:
            errors.append(f"dot_zenodo_json_invalid:{exc}")

    if zenodo_data:
        for req in ("title", "version", "publication_date", "upload_type", "description", "license", "access_right"):
            if not str(zenodo_data.get(req, "")).strip():
                errors.append(f"zenodo_missing_{req}")
        creators = zenodo_data.get("creators")
        if not isinstance(creators, list) or not creators:
            errors.append("zenodo_missing_creators")
        else:
            for idx, creator in enumerate(creators):
                if not isinstance(creator, dict) or not str(creator.get("name", "")).strip():
                    errors.append(f"zenodo_creator_invalid_name:{idx}")
                    continue
                c_orcid = str(creator.get("orcid", "")).strip()
                c_ok, c_norm = verify_orcid_checksum(c_orcid)
                if not c_ok:
                    errors.append(f"zenodo_creator_invalid_orcid:{idx}:{c_orcid}")
                else:
                    zenodo_creator_orcids.append(c_norm)

        if cff_data.get("version") and str(zenodo_data.get("version", "")) != cff_data.get("version"):
            errors.append("version_mismatch_between_cff_and_zenodo")
        if cff_orcid_ok and zenodo_creator_orcids and cff_orcid_norm not in zenodo_creator_orcids:
            errors.append("orcid_mismatch_between_cff_and_zenodo")

    report: dict[str, Any] = {
        "schema": "supela-zenodo-orcid-validation/v1",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "repo_root": str(repo_root),
        "status": "PASS" if not errors else "FAIL_CLOSED",
        "errors": errors,
        "observed": {
            "citation_cff_present": cff_path.is_file(),
            "zenodo_json_present": zenodo_path.is_file(),
            "orcid_normalized": cff_orcid_norm or (zenodo_creator_orcids[0] if zenodo_creator_orcids else ""),
            "orcid_iso7064_checksum_valid": bool(cff_orcid_ok and zenodo_creator_orcids),
            "version": zenodo_data.get("version") or cff_data.get("version"),
            "license": zenodo_data.get("license") or cff_data.get("license"),
            "author_email": cff_data.get("email"),
        },
        "inferred": [
            "Les metadonnees CFF 1.2.0 et .zenodo.json sont syntaxiquement coherentes et exemptes de secrets."
        ],
        "not_demonstrated": [
            "Enregistrement ou attribution effective d'un DOI sur zenodo.org / sandbox.zenodo.org (necessite jeton ZENODO_TOKEN authentifie ou depot sur depot GitHub PUBLIC tel que Supela-K3-Omega)"
        ],
        "rule4_metadata": {
            "status": "DRAFT",
            "proofs": [
                "Verification deterministe ISO/IEC 7064 Mod 11-2 de l'identifiant ORCID",
                "Scan fail-closed anti-fuites de secrets sur CITATION.cff et .zenodo.json",
            ],
            "temporal_context_utc": "2026-12-06T19:41:00Z",
            "revision_conditions": [
                "Attribution d'un DOI reel apres depot authentifie sur Zenodo ou release GitHub publique",
                "Mise a jour de version ou de licence dans CITATION.cff et .zenodo.json",
            ],
            "archiving_mode": "local-git-sha256-k3",
        },
    }
    report["k3_sha256"] = _seal_payload(report)
    return report


def _is_safe_output_dir(repo_root: pathlib.Path, output_dir: pathlib.Path) -> tuple[bool, str]:
    resolved_repo = repo_root.resolve()
    resolved_out = output_dir.resolve()
    if resolved_out == resolved_repo:
        return False, "output_dir_cannot_be_repo_root"
    for bad in (".git", ".venv", ".venv_pca", ".venv_pyEOF", "quarantine", "cles-api-centre"):
        if bad in resolved_out.parts:
            return False, f"output_dir_contains_forbidden_segment:{bad}"
    return True, ""


def _collect_allowlisted_public_files(repo_root: pathlib.Path) -> list[pathlib.Path]:
    collected: list[pathlib.Path] = []
    for entry in _PUBLIC_ALLOWLIST_TOP:
        target = repo_root / entry
        if target.is_file():
            if target.name not in _EXCLUDED_SEGMENTS:
                collected.append(target)
        elif target.is_dir():
            for root, dirs, files in os.walk(target):
                dirs[:] = sorted(d for d in dirs if d not in _EXCLUDED_SEGMENTS)
                root_path = pathlib.Path(root)
                for fname in sorted(files):
                    if fname in _EXCLUDED_SEGMENTS or fname.endswith(".pyc"):
                        continue
                    fpath = root_path / fname
                    if any(part in _EXCLUDED_SEGMENTS for part in fpath.relative_to(repo_root).parts):
                        continue
                    collected.append(fpath)
    return sorted(set(collected))


def build_zenodo_deposit_archive(
    repo_root: pathlib.Path,
    output_dir: pathlib.Path,
    sandbox: bool = True,
) -> dict[str, Any]:
    """Assemble un paquet .zip purifie, sans secrets et scelle SHA-256 pour depot Zenodo."""
    repo_root = pathlib.Path(repo_root).resolve()
    output_dir = pathlib.Path(output_dir).resolve()

    safe_ok, safe_reason = _is_safe_output_dir(repo_root, output_dir)
    if not safe_ok:
        raise ValueError(f"FAIL_CLOSED: {safe_reason}")

    meta_report = validate_zenodo_orcid_metadata(repo_root)
    if meta_report["status"] != "PASS":
        raise ValueError(f"FAIL_CLOSED: metadata_validation_failed:{meta_report['errors']}")

    omega_report = validate_supela_omega(repo_root, check_integrity=True)
    if omega_report["status"] != "PASS":
        raise ValueError(f"FAIL_CLOSED: supela_omega_validation_failed:{omega_report['errors']}")

    zenodo_meta = json.loads((repo_root / ".zenodo.json").read_text(encoding="utf-8"))
    version = str(zenodo_meta.get("version", "2.0.0"))
    archive_name = f"supela-k3-omega-{version}-zenodo-deposit.zip"
    output_dir.mkdir(parents=True, exist_ok=True)
    archive_path = output_dir / archive_name

    public_files = _collect_allowlisted_public_files(repo_root)
    for fpath in public_files:
        try:
            text = fpath.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        rel = fpath.relative_to(repo_root).as_posix()
        hits = _scan_forbidden_secrets(text, rel)
        if hits:
            raise ValueError(f"FAIL_CLOSED: secret_detected_during_archive:{hits}")

    premium_report = evaluate_tri_axial_premium(repo_root, scale="MICRO", include_optional_serena=False)
    passport_report = build_compliance_passport(repo_root)
    birth_cert = build_birth_certificate(repo_root)
    zenodo_api_payload = {
        "metadata": {
            "title": zenodo_meta["title"],
            "upload_type": zenodo_meta["upload_type"],
            "description": zenodo_meta["description"],
            "creators": zenodo_meta["creators"],
            "version": zenodo_meta["version"],
            "publication_date": zenodo_meta["publication_date"],
            "access_right": zenodo_meta["access_right"],
            "license": zenodo_meta["license"],
            "keywords": zenodo_meta.get("keywords", []),
            "related_identifiers": zenodo_meta.get("related_identifiers", []),
            "notes": zenodo_meta.get("notes", ""),
        }
    }
    metadata_file_path = output_dir / "zenodo_metadata.json"
    metadata_file_path.write_text(
        json.dumps(zenodo_api_payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    archived_entries: list[str] = []
    with zipfile.ZipFile(archive_path, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fpath in public_files:
            rel = fpath.relative_to(repo_root).as_posix()
            zf.write(fpath, arcname=rel)
            archived_entries.append(rel)

        generated_blobs = {
            "supela_k3_omega_evidence/supela_premium_report.json": json.dumps(
                premium_report, indent=2, ensure_ascii=False
            ),
            "supela_k3_omega_evidence/supela_compliance_passport.json": json.dumps(
                passport_report, indent=2, ensure_ascii=False
            ),
            "supela_k3_omega_evidence/supela_birth_certificate.json": json.dumps(
                birth_cert, indent=2, ensure_ascii=False
            ),
            "supela_k3_omega_evidence/zenodo_metadata.json": json.dumps(
                zenodo_api_payload, indent=2, ensure_ascii=False
            ),
        }
        for arcname, content in generated_blobs.items():
            zf.writestr(arcname, content + "\n")
            archived_entries.append(arcname)

    archive_sha256 = _sha256_file(archive_path)
    target_api = ZENODO_SANDBOX_BASE if sandbox else ZENODO_PROD_BASE

    manifest: dict[str, Any] = {
        "schema": "supela-zenodo-deposit-manifest/v1",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "READY_FOR_AUTHENTICATED_DEPOSIT",
        "sandbox_mode": sandbox,
        "target_api_endpoint": target_api,
        "orcid": meta_report["observed"]["orcid_normalized"],
        "orcid_url": f"https://orcid.org/{meta_report['observed']['orcid_normalized']}",
        "author_email": meta_report["observed"]["author_email"],
        "version": version,
        "archive_filename": archive_name,
        "archive_path": str(archive_path),
        "archive_sha256": archive_sha256,
        "archive_size_bytes": archive_path.stat().st_size,
        "archived_file_count": len(archived_entries),
        "metadata_payload_path": str(metadata_file_path),
        "metadata_payload_sha256": _sha256_file(metadata_file_path),
        "premium_report_k3_sha256": premium_report.get("k3_sha256"),
        "dry_run_commands": {
            "powershell_env_upload_draft": (
                "$env:ZENODO_TOKEN = '<votre_jeton_zenodo>'; "
                f"python -m supela_omega.zenodo_deposit --mode upload --output-dir \"{output_dir}\" --apply"
                + ("" if sandbox else " --production")
            ),
            "github_public_webhook_note": (
                "Le depot supela-k3-workspace est PRIVATE ; pour l'archivage automatique GitHub->Zenodo DOI, "
                "publiez la release taguee sur un depot PUBLIC (ex. Supela-K3-Omega ou supela-aims-audit) "
                "ou televersez directement l'archive .zip via Zenodo."
            ),
        },
        "not_demonstrated": meta_report["not_demonstrated"],
        "rule4_metadata": {
            "status": "DRAFT",
            "temporal_context_utc": "2026-12-06T19:41:00Z",
            "archiving_mode": "local-git-sha256-k3",
        },
    }
    manifest["k3_sha256"] = _seal_payload(manifest)
    manifest_path = output_dir / "ZENODO_DEPOSIT_MANIFEST.sha256.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return manifest


def prepare_zenodo_upload(
    archive_dir: pathlib.Path,
    sandbox: bool = True,
    apply: bool = False,
    publish: bool = False,
) -> dict[str, Any]:
    """Prepare ou execute (--apply + ZENODO_TOKEN) le depot d'archive vers Zenodo REST API."""
    archive_dir = pathlib.Path(archive_dir).resolve()
    manifest_path = archive_dir / "ZENODO_DEPOSIT_MANIFEST.sha256.json"
    if not manifest_path.is_file():
        return {
            "schema": "supela-zenodo-upload/v1",
            "status": "FAIL_CLOSED",
            "errors": [f"missing_deposit_manifest:{manifest_path}"],
        }

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    archive_path = pathlib.Path(manifest["archive_path"])
    metadata_path = pathlib.Path(manifest["metadata_payload_path"])
    if not archive_path.is_file() or not metadata_path.is_file():
        return {
            "schema": "supela-zenodo-upload/v1",
            "status": "FAIL_CLOSED",
            "errors": ["missing_archive_or_metadata_payload"],
        }

    actual_sha = _sha256_file(archive_path)
    if actual_sha != manifest.get("archive_sha256"):
        return {
            "schema": "supela-zenodo-upload/v1",
            "status": "FAIL_CLOSED",
            "errors": ["archive_sha256_mismatch"],
        }

    endpoint = ZENODO_SANDBOX_BASE if sandbox else ZENODO_PROD_BASE
    if not apply:
        return {
            "schema": "supela-zenodo-upload/v1",
            "status": "DRY_RUN",
            "sandbox_mode": sandbox,
            "endpoint": endpoint,
            "archive_path": str(archive_path),
            "archive_sha256": actual_sha,
            "publish_requested": publish,
            "required_env_var": "ZENODO_TOKEN",
            "note": "Aucune requete reseau effectuee en mode --dry-run. Ajoutez --apply avec ZENODO_TOKEN defini en memoire.",
        }

    token = os.environ.get("ZENODO_TOKEN", "").strip()
    if not token:
        return {
            "schema": "supela-zenodo-upload/v1",
            "status": "FAIL_CLOSED",
            "errors": ["missing_env_ZENODO_TOKEN"],
        }

    headers_json = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    metadata_bytes = metadata_path.read_bytes()
    create_req = urllib.request.Request(
        endpoint,
        data=metadata_bytes,
        headers=headers_json,
        method="POST",
    )
    try:
        with urllib.request.urlopen(create_req, timeout=30) as resp:
            dep = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return {
            "schema": "supela-zenodo-upload/v1",
            "status": "FAIL_CLOSED",
            "errors": [f"zenodo_create_http_error:{exc.code}"],
        }
    except urllib.error.URLError as exc:
        return {
            "schema": "supela-zenodo-upload/v1",
            "status": "FAIL_CLOSED",
            "errors": [f"zenodo_create_url_error:{exc.reason}"],
        }

    bucket_url = str(dep.get("links", {}).get("bucket", "")).rstrip("/")
    deposition_id = dep.get("id")
    if not bucket_url or not deposition_id:
        return {
            "schema": "supela-zenodo-upload/v1",
            "status": "FAIL_CLOSED",
            "errors": ["zenodo_missing_bucket_or_id"],
        }

    put_url = f"{bucket_url}/{archive_path.name}"
    put_req = urllib.request.Request(
        put_url,
        data=archive_path.read_bytes(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/octet-stream",
        },
        method="PUT",
    )
    try:
        with urllib.request.urlopen(put_req, timeout=120) as resp:
            upload_ack = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return {
            "schema": "supela-zenodo-upload/v1",
            "status": "FAIL_CLOSED",
            "errors": [f"zenodo_upload_http_error:{exc.code}"],
        }

    published_doi = None
    if publish:
        publish_url = f"{endpoint}/{deposition_id}/actions/publish"
        pub_req = urllib.request.Request(
            publish_url,
            data=b"",
            headers={"Authorization": f"Bearer {token}"},
            method="POST",
        )
        with urllib.request.urlopen(pub_req, timeout=30) as resp:
            pub_resp = json.loads(resp.read().decode("utf-8"))
            published_doi = pub_resp.get("doi")

    return {
        "schema": "supela-zenodo-upload/v1",
        "status": "PUBLISHED" if published_doi else "DRAFT_UPLOADED",
        "sandbox_mode": sandbox,
        "deposition_id": deposition_id,
        "prereserve_doi": dep.get("metadata", {}).get("prereserve_doi", {}).get("doi"),
        "published_doi": published_doi,
        "uploaded_checksum": upload_ack.get("checksum"),
        "html_url": dep.get("links", {}).get("html"),
    }


def _default_deposit_dir() -> pathlib.Path:
    local_app = os.environ.get("LOCALAPPDATA")
    if local_app:
        return pathlib.Path(local_app) / "SupelaK3Omega" / "zenodo_deposit"
    return pathlib.Path.home() / ".supela_k3_omega" / "zenodo_deposit"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validateur ORCID/Zenodo et prepareur d'archive Supela-K3-Omega."
    )
    parser.add_argument("--repo-root", default=".", help="Racine du depot")
    parser.add_argument(
        "--mode",
        choices=("validate", "pack", "upload"),
        default="validate",
        help="validate: verifie CITATION.cff + .zenodo.json ; pack: cree le .zip scelle ; upload: plan/envoi REST",
    )
    parser.add_argument("--output-dir", default="", help="Dossier cible hors depot pour pack/upload")
    parser.add_argument("--production", action="store_true", help="Cible zenodo.org au lieu de sandbox.zenodo.org")
    parser.add_argument("--apply", action="store_true", help="Active l'envoi reel (requiert ZENODO_TOKEN)")
    parser.add_argument("--publish", action="store_true", help="Publie et scelle definitivement le DOI sous --apply")
    args = parser.parse_args(argv)

    repo_root = pathlib.Path(args.repo_root).resolve()
    sandbox = not args.production

    if args.mode == "validate":
        report = validate_zenodo_orcid_metadata(repo_root)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0 if report["status"] == "PASS" else 1

    target_dir = pathlib.Path(args.output_dir).resolve() if args.output_dir else _default_deposit_dir()

    if args.mode == "pack":
        manifest = build_zenodo_deposit_archive(repo_root, target_dir, sandbox=sandbox)
        print(json.dumps(manifest, indent=2, ensure_ascii=False))
        return 0

    upload_report = prepare_zenodo_upload(
        target_dir,
        sandbox=sandbox,
        apply=args.apply,
        publish=args.publish,
    )
    print(json.dumps(upload_report, indent=2, ensure_ascii=False))
    return 0 if upload_report["status"] in {"DRY_RUN", "DRAFT_UPLOADED", "PUBLISHED"} else 1


if __name__ == "__main__":
    sys.exit(main())
