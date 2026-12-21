# -*- coding: utf-8 -*-
"""Tests unitaires Supela-K3-Omega pour le module ORCID/Zenodo (supela_omega.zenodo_deposit)."""

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import shutil
import tempfile
import unittest
import zipfile

from supela_omega.zenodo_deposit import (
    CANONICAL_AUTHOR_EMAIL,
    CANONICAL_ORCID,
    ZENODO_SANDBOX_BASE,
    build_zenodo_deposit_archive,
    prepare_zenodo_upload,
    validate_zenodo_orcid_metadata,
    verify_orcid_checksum,
)

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


class TestSupelaZenodo(unittest.TestCase):
    def test_orcid_iso7064_checksum(self) -> None:
        ok, norm = verify_orcid_checksum(CANONICAL_ORCID)
        self.assertTrue(ok)
        self.assertEqual(norm, CANONICAL_ORCID)

        ok_url, norm_url = verify_orcid_checksum(f"https://orcid.org/{CANONICAL_ORCID}")
        self.assertTrue(ok_url)
        self.assertEqual(norm_url, CANONICAL_ORCID)

        bad_chk, _ = verify_orcid_checksum("0009-0001-5361-6794")
        self.assertFalse(bad_chk)
        bad_fmt, _ = verify_orcid_checksum("not-an-orcid")
        self.assertFalse(bad_fmt)

    def test_live_zenodo_orcid_metadata_passes(self) -> None:
        report = validate_zenodo_orcid_metadata(REPO_ROOT)
        self.assertEqual(report["status"], "PASS", msg=f"Errors: {report['errors']}")
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["observed"]["orcid_normalized"], CANONICAL_ORCID)
        self.assertTrue(report["observed"]["orcid_iso7064_checksum_valid"])
        self.assertEqual(report["observed"]["author_email"], CANONICAL_AUTHOR_EMAIL)
        self.assertEqual(len(report["k3_sha256"]), 64)
        self.assertEqual(report["rule4_metadata"]["status"], "DRAFT")
        self.assertTrue(any("DOI" in item for item in report["not_demonstrated"]))

    def test_fail_closed_on_bad_orcid_mismatch_or_secret(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = pathlib.Path(tmpdir)
            shutil.copy2(REPO_ROOT / "CITATION.cff", tmp_root / "CITATION.cff")
            shutil.copy2(REPO_ROOT / ".zenodo.json", tmp_root / ".zenodo.json")

            # 1. Version mismatch
            z_data = json.loads((tmp_root / ".zenodo.json").read_text(encoding="utf-8"))
            z_data["version"] = "9.9.9"
            (tmp_root / ".zenodo.json").write_text(json.dumps(z_data), encoding="utf-8")
            mismatch_rep = validate_zenodo_orcid_metadata(tmp_root)
            self.assertEqual(mismatch_rep["status"], "FAIL_CLOSED")
            self.assertIn("version_mismatch_between_cff_and_zenodo", mismatch_rep["errors"])

            # 2. Invalid ORCID checksum + synthetic secret token
            z_data["version"] = "2.0.0"
            z_data["creators"][0]["orcid"] = "0009-0001-5361-6794"
            z_data["notes"] = "synthetic_" + "ghp" + "_0123456789abcdef"
            (tmp_root / ".zenodo.json").write_text(json.dumps(z_data), encoding="utf-8")
            bad_rep = validate_zenodo_orcid_metadata(tmp_root)
            self.assertEqual(bad_rep["status"], "FAIL_CLOSED")
            self.assertTrue(any("zenodo_creator_invalid_orcid" in e for e in bad_rep["errors"]))
            self.assertTrue(any("forbidden_secret_pattern:github_classic_token" in e for e in bad_rep["errors"]))

    def test_build_zenodo_deposit_archive_and_dry_run_upload(self) -> None:
        with self.assertRaises(ValueError):
            build_zenodo_deposit_archive(REPO_ROOT, REPO_ROOT)

        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = pathlib.Path(tmpdir) / "zenodo_out"
            manifest = build_zenodo_deposit_archive(REPO_ROOT, out_dir, sandbox=True)
            self.assertEqual(manifest["status"], "READY_FOR_AUTHENTICATED_DEPOSIT")
            self.assertEqual(manifest["orcid"], CANONICAL_ORCID)
            self.assertEqual(manifest["target_api_endpoint"], ZENODO_SANDBOX_BASE)
            self.assertEqual(len(manifest["k3_sha256"]), 64)

            archive_path = pathlib.Path(manifest["archive_path"])
            self.assertTrue(archive_path.is_file())
            actual_sha = hashlib.sha256(archive_path.read_bytes()).hexdigest()
            self.assertEqual(actual_sha, manifest["archive_sha256"])

            with zipfile.ZipFile(archive_path, "r") as zf:
                names = set(zf.namelist())
                self.assertIn("CITATION.cff", names)
                self.assertIn(".zenodo.json", names)
                self.assertIn("supela_k3_omega_evidence/supela_premium_report.json", names)
                self.assertIn("supela_k3_omega_evidence/zenodo_metadata.json", names)
                for forbidden in (".venv_pca", "quarantine", "__pycache__", "CHROMEWEBSTORE.md"):
                    self.assertFalse(any(forbidden in n for n in names), msg=f"Forbidden entry {forbidden}")

            dry_run = prepare_zenodo_upload(out_dir, sandbox=True, apply=False)
            self.assertEqual(dry_run["status"], "DRY_RUN")
            self.assertEqual(dry_run["endpoint"], ZENODO_SANDBOX_BASE)

            old_token = os.environ.pop("ZENODO_TOKEN", None)
            try:
                no_tok = prepare_zenodo_upload(out_dir, sandbox=True, apply=True)
                self.assertEqual(no_tok["status"], "FAIL_CLOSED")
                self.assertIn("missing_env_ZENODO_TOKEN", no_tok["errors"])
            finally:
                if old_token is not None:
                    os.environ["ZENODO_TOKEN"] = old_token


if __name__ == "__main__":
    unittest.main()
