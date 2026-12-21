# -*- coding: utf-8 -*-
"""Tests unitaires Supela-K3-Omega Premium (tri-axial, --standalone, bundle & scripts)."""

from __future__ import annotations

import hashlib
import json
import pathlib
import shutil
import subprocess
import tempfile
import unittest

from supela_omega import (
    evaluate_tri_axial_premium,
    export_premium_bundle,
    get_operational_toolkit_catalog,
    render_premium_markdown,
)
from supela_omega.premium_ops import main as premium_main

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def _find_powershell() -> str | None:
    for candidate in ("powershell.exe", "powershell", "pwsh.exe", "pwsh"):
        found = shutil.which(candidate)
        if not found:
            continue
        try:
            probe = subprocess.run(
                [found, "-NoProfile", "-Command", "exit 0"],
                capture_output=True,
                text=True,
                check=False,
            )
            if probe.returncode == 0:
                return found
        except OSError:
            continue
    return None


def _sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TestSupelaPremium(unittest.TestCase):
    def test_tri_axial_premium_live_audit_passes(self) -> None:
        report = evaluate_tri_axial_premium(REPO_ROOT, scale="MICRO")
        self.assertEqual(report["status"], "PASS", msg=f"Errors: {report['errors']}")
        self.assertEqual(report["errors"], [])
        self.assertEqual(len(report["k3_sha256"]), 64)
        self.assertEqual(report["observed"]["gamma_nano"], 1)
        self.assertTrue(report["observed"]["manifests_all_pass"])
        self.assertTrue(report["observed"]["subsystems_all_pass"])

        matrix = report["fractal_matrix"]
        self.assertEqual(matrix["MACRO"]["status"], "FAIL_CLOSED")
        self.assertEqual(matrix["MACRO"]["action"], "FREEZE_INSTITUTIONAL_AUDIT_ISO19011")
        self.assertEqual(matrix["MICRO"]["status"], "PASS")
        self.assertEqual(matrix["NANO_PICO"]["status"], "PASS")
        self.assertEqual(matrix["NANO_PICO"]["action"], "SEALED_CRYPTOGRAPHIC_ASCENT")

        serena_brick = report["optional_confined_bricks"]["serena_mcp"]
        self.assertEqual(serena_brick["mode"], "CONFINED_OPTIONAL_BRICK")
        self.assertFalse(serena_brick["required_by_supela"])
        self.assertEqual(serena_brick["status"], "PASS")

    def test_supela_premium_runs_standalone_without_serena_dependency(self) -> None:
        report = evaluate_tri_axial_premium(
            REPO_ROOT, scale="MICRO", include_optional_serena=False
        )
        self.assertEqual(report["status"], "PASS", msg=f"Errors: {report['errors']}")
        serena_brick = report["optional_confined_bricks"]["serena_mcp"]
        self.assertEqual(serena_brick["mode"], "DISABLED_STANDALONE")
        self.assertEqual(serena_brick["status"], "SKIPPED_STANDALONE")
        self.assertFalse(serena_brick["required_by_supela"])
        self.assertEqual(
            premium_main(["--repo-root", str(REPO_ROOT), "--mode", "audit", "--standalone"]),
            0,
        )

    def test_render_premium_markdown_and_toolkit_catalog(self) -> None:
        report = evaluate_tri_axial_premium(REPO_ROOT, scale="MICRO")
        md = render_premium_markdown(report)
        for token in (
            "VR‑Terre",
            "VR‑Mer",
            "VR‑Ciel",
            "ISO 19011:2026",
            "P_{\\text{Supela}}",
            "B_{\\text{NC}}",
            "supela://omega-birth/v1?",
        ):
            self.assertIn(token, md)

        catalog = get_operational_toolkit_catalog(REPO_ROOT)
        self.assertEqual(catalog["status"], "PASS", msg=f"Errors: {catalog['errors']}")
        cli_map = catalog["observed"]["cli_entrypoints"]
        for cmd in ("supela-premium", "supela-serena", "supela-k3-audit", "supela-passport"):
            self.assertIn(cmd, cli_map)
        ps_scripts = catalog["observed"]["powershell_scripts"]
        self.assertTrue(ps_scripts["supela_omega/scripts/supela_premium_ops.ps1"])
        self.assertTrue(ps_scripts["supela_omega/scripts/supela_startup.ps1"])
        self.assertTrue(all(ps_scripts.values()))

    def test_export_premium_bundle_creates_sealed_artifacts_and_rejects_unsafe_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_dir = pathlib.Path(tmpdir) / "bundle"
            manifest = export_premium_bundle(REPO_ROOT, out_dir, scale="MICRO")
            self.assertEqual(manifest["status"], "PASS")
            self.assertEqual(len(manifest["bundle_k3_sha256"]), 64)
            self.assertEqual(len(manifest["files"]), 7)
            for fname, expected_sha in manifest["files"].items():
                fpath = out_dir / fname
                self.assertTrue(fpath.is_file(), msg=f"Missing exported file: {fname}")
                self.assertEqual(_sha256_file(fpath), expected_sha)
            self.assertTrue((out_dir / "BUNDLE_MANIFEST.sha256.json").is_file())

        with self.assertRaises(ValueError):
            export_premium_bundle(REPO_ROOT, REPO_ROOT)
        with self.assertRaises(ValueError):
            export_premium_bundle(REPO_ROOT, REPO_ROOT / ".git" / "bad")

    def test_cli_modes_law_audit_and_tooling(self) -> None:
        self.assertEqual(
            premium_main(
                [
                    "--mode",
                    "law",
                    "--scale",
                    "NANO_PICO",
                    "--terre",
                    "1.0",
                    "--ciel",
                    "1.0",
                    "--turbulences",
                    "0.0",
                    "--nano-deltas",
                    "0.0",
                ]
            ),
            0,
        )
        self.assertEqual(
            premium_main(
                [
                    "--mode",
                    "law",
                    "--scale",
                    "NANO_PICO",
                    "--terre",
                    "1.0",
                    "--ciel",
                    "1.0",
                    "--turbulences",
                    "0.001",
                    "--nano-deltas",
                    "0.0",
                ]
            ),
            1,
        )
        self.assertEqual(premium_main(["--repo-root", str(REPO_ROOT), "--mode", "tooling"]), 0)

    def test_powershell_premium_and_startup_scripts_syntax_and_dry_run(self) -> None:
        ps = _find_powershell()
        if not ps:
            self.skipTest("PowerShell non disponible sur cet hote")

        for rel in (
            "supela_omega/scripts/supela_premium_ops.ps1",
            "supela_omega/scripts/supela_startup.ps1",
        ):
            script_path = str((REPO_ROOT / rel).resolve())
            parse_cmd = (
                "$errors = $null; $tokens = $null; "
                f"[void][System.Management.Automation.Language.Parser]::ParseFile('{script_path}', [ref]$tokens, [ref]$errors); "
                "if ($errors -and $errors.Count -gt 0) { exit 1 }"
            )
            proc = subprocess.run(
                [ps, "-NoProfile", "-Command", parse_cmd],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=f"Syntax error in {rel}: {proc.stderr}")

        ops_script = str((REPO_ROOT / "supela_omega" / "scripts" / "supela_premium_ops.ps1").resolve())
        proc_tooling = subprocess.run(
            [ps, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ops_script, "-Action", "Tooling"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc_tooling.returncode, 0, msg=proc_tooling.stderr)

        startup_script = str((REPO_ROOT / "supela_omega" / "scripts" / "supela_startup.ps1").resolve())
        proc_dry = subprocess.run(
            [ps, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", startup_script, "-Action", "Install", "-Standalone"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc_dry.returncode, 0, msg=proc_dry.stderr)
        dry_payload = json.loads(proc_dry.stdout)
        self.assertEqual(dry_payload["mode"], "DRY_RUN")
        self.assertFalse(dry_payload["touches_other_startup_items"])

        inside_log = str((REPO_ROOT / "supela_omega" / "forbidden_logs").resolve())
        proc_bad_dir = subprocess.run(
            [ps, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", startup_script, "-Action", "RunOnce", "-LogDir", inside_log],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(proc_bad_dir.returncode, 0)
        self.assertIn("FAIL_CLOSED", proc_bad_dir.stdout + proc_bad_dir.stderr)


if __name__ == "__main__":
    unittest.main()
