# -*- coding: utf-8 -*-
"""Tests unitaires Supela-K3-Omega pour supela_omega (scripts durcis, Coq, IaC, Passeport & QR)."""

from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import tempfile
import unittest

from supela_omega import (
    build_birth_certificate,
    build_compliance_passport,
    render_passport_markdown,
    validate_supela_omega,
)

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


class TestSupelaOmega(unittest.TestCase):
    def test_validate_supela_omega_passes_with_integrity(self) -> None:
        report = validate_supela_omega(REPO_ROOT, check_integrity=True)
        self.assertEqual(report["status"], "PASS", msg=f"Errors: {report['errors']}")
        self.assertEqual(report["errors"], [])
        self.assertEqual(len(report["k3_sha256"]), 64)
        self.assertTrue(report["observed"]["coq_theorems_present_without_admitted"])
        self.assertTrue(report["observed"]["iac_files_present"])
        self.assertTrue(all(report["observed"]["docs_present"].values()))
        self.assertTrue(report["observed"]["integrity"]["verified_files"])

    def test_fail_closed_on_integrity_mismatch_and_insecure_script_or_admitted_coq(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = pathlib.Path(tmpdir)
            shutil.copytree(REPO_ROOT / "supela_omega", tmp_root / "supela_omega")
            shutil.copy2(
                REPO_ROOT / "tests" / "test_supela_omega.py",
                tmp_root / "tests" / "test_supela_omega.py",
            ) if (tmp_root / "tests").is_dir() else None
            (tmp_root / "tests").mkdir(parents=True, exist_ok=True)
            shutil.copy2(
                REPO_ROOT / "tests" / "test_supela_omega.py",
                tmp_root / "tests" / "test_supela_omega.py",
            )

            # 1. Integrity mismatch
            integrity_path = tmp_root / "supela_omega" / "INTEGRITY.json"
            manifest = json.loads(integrity_path.read_text(encoding="utf-8"))
            manifest["files"]["supela_omega/formal/supela_access_control.v"] = "0" * 64
            integrity_path.write_text(json.dumps(manifest), encoding="utf-8")
            bad_hash = validate_supela_omega(tmp_root, check_integrity=True)
            self.assertEqual(bad_hash["status"], "FAIL_CLOSED")

            # 2. Forbidden default password in install script
            inst = tmp_root / "supela_omega" / "scripts" / "install_supela_security_stack.sh"
            inst.write_text(
                inst.read_text(encoding="utf-8") + "\n# ChangeMe" + "OnFirstLogin!\n",
                encoding="utf-8",
            )
            bad_pw = validate_supela_omega(tmp_root, check_integrity=False)
            self.assertEqual(bad_pw["status"], "FAIL_CLOSED")
            self.assertTrue(
                any("hardcoded_default_password_forbidden" in e for e in bad_pw["errors"])
            )

            # 3. Invalid trivy mirror cloudswift.io + false compliance_ready claim
            init_sh = tmp_root / "supela_omega" / "scripts" / "supela_omega_init.sh"
            init_sh.write_text(
                init_sh.read_text(encoding="utf-8")
                + '\n# cloudswift.io\n# "compliance_ready": true\n',
                encoding="utf-8",
            )
            bad_init = validate_supela_omega(tmp_root, check_integrity=False)
            self.assertEqual(bad_init["status"], "FAIL_CLOSED")
            self.assertTrue(any("cloudswift" in e for e in bad_init["errors"]))
            self.assertTrue(any("compliance_ready" in e for e in bad_init["errors"]))

            # 4. Admitted. in Coq specification
            coq_file = tmp_root / "supela_omega" / "formal" / "supela_access_control.v"
            coq_file.write_text(
                coq_file.read_text(encoding="utf-8") + "\nAdmitted.\n",
                encoding="utf-8",
            )
            bad_coq = validate_supela_omega(tmp_root, check_integrity=False)
            self.assertEqual(bad_coq["status"], "FAIL_CLOSED")
            self.assertIn("fail_closed_coq_contains_admitted", bad_coq["errors"])

    def test_compliance_passport_and_birth_certificate(self) -> None:
        passport = build_compliance_passport(REPO_ROOT)
        self.assertEqual(passport["status"], "PASS")
        self.assertEqual(passport["framework_count"], 10)
        self.assertEqual(len(passport["k3_sha256"]), 64)
        for fw in passport["frameworks"]:
            self.assertIn(
                fw["evidence_status"],
                {"SPECIFIED_SOFTWARE_GATE", "NOT_DEMONSTRATED_HARDWARE_OR_AUDIT"},
            )
            self.assertNotEqual(fw["evidence_status"], "CERTIFIED")

        birth_cert = build_birth_certificate(REPO_ROOT)
        self.assertEqual(birth_cert["status"], "PASS")
        self.assertEqual(
            birth_cert["puf_attestation_mode"],
            "NOT_DEMONSTRATED_SOFTWARE_ONLY",
        )
        self.assertTrue(
            str(birth_cert["qr_payload"]).startswith("supela://omega-birth/v1?")
        )
        self.assertEqual(len(birth_cert["k3_sha256"]), 64)

        md = render_passport_markdown(passport, birth_cert)
        self.assertIn("Supela Compliance Passport", md)
        self.assertIn("supela://omega-birth/v1?", md)
        self.assertIn("IEC 62443", md)
        self.assertIn("NIST PQC", md)

    def test_ecosystem_non_dits_docs_and_publish_script_valid(self) -> None:
        eco_doc = (REPO_ROOT / "supela_omega" / "docs" / "ECOSYSTEME_COMPLEMENTAIRE_SUPELA.md").read_text(encoding="utf-8")
        for repo in ("supela-k3-workspace", "Supela-K3-Omega", "supela-aims-audit", "omega-zero-4d", "sevengate-store"):
            self.assertIn(repo, eco_doc)

        nd_doc = (REPO_ROOT / "supela_omega" / "docs" / "REGISTRE_NON_DITS_ET_NON_FORMULES.md").read_text(encoding="utf-8")
        for nd_id in tuple(f"ND-0{i}" for i in range(1, 9)):
            self.assertIn(nd_id, nd_doc)
        for marker in ("Observé", "Inféré", "Non démontré"):
            self.assertIn(marker, nd_doc)

        ps1_path = REPO_ROOT / "publish_supela_local.ps1"
        ps1_text = ps1_path.read_text(encoding="utf-8")
        self.assertIn("-Apply", ps1_text)
        self.assertIn("supela-k3-workspace.git", ps1_text)
        self.assertNotIn("push -f", ps1_text)
        self.assertNotIn("push --force", ps1_text)

        pwsh = shutil.which("powershell") or shutil.which("pwsh")
        if pwsh:
            cmd = (
                "$errs = $null; "
                f"[void][System.Management.Automation.Language.Parser]::ParseFile('{ps1_path}', [ref]$null, [ref]$errs); "
                "if ($errs.Count -gt 0) { exit 1 }"
            )
            proc = subprocess.run([pwsh, "-NoProfile", "-Command", cmd], capture_output=True, text=True, check=False)
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)


if __name__ == "__main__":
    unittest.main()
