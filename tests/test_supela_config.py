# -*- coding: utf-8 -*-
"""Tests unitaires Supela-K3-Omega pour supela_config et install_venv.ps1."""

from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import tempfile
import tomllib
import unittest

from supela_config import (
    generate_zero_cost_template,
    inventory_local_net_tools,
    probe_local_network,
    validate_zero_cost_stack,
)
from supela_config.validator import validate_proxy_url, validate_supela_config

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


def _build_test_proxy_with_creds() -> str:
    # Construction dynamique pour ne pas embarquer de motif secret litteral
    scheme = "http://"
    account = "demo_user"
    sep = ":"
    token = "demo_placeholder"
    host = "proxy.example.invalid:8080"
    return scheme + account + sep + token + "@" + host


class TestSupelaConfig(unittest.TestCase):
    def test_validate_repo_supela_config_passes_with_integrity(self) -> None:
        report = validate_supela_config(REPO_ROOT, check_integrity=True)
        self.assertEqual(report["status"], "PASS", msg=f"Errors: {report['errors']}")
        for required_key in ("observed", "inferred", "not_demonstrated", "rule4_metadata"):
            self.assertIn(required_key, report)
        self.assertEqual(report["rule4_metadata"]["status"], "DRAFT")
        self.assertTrue(report["observed"]["integrity"]["verified_files"])

    def test_fail_closed_proxy_url_with_credentials(self) -> None:
        bad_url = _build_test_proxy_with_creds()
        errors = validate_proxy_url(bad_url)
        self.assertIn("fail_closed_plaintext_proxy_credentials_forbidden", errors)

        good_url = "http://proxy.example.invalid:8080"
        self.assertEqual(validate_proxy_url(good_url), [])
        self.assertEqual(validate_proxy_url(""), [])

    def test_fail_closed_when_tls_verify_or_system_trust_disabled(self) -> None:
        original_toml = (REPO_ROOT / "supela_config" / "supela_profile.toml").read_text(
            encoding="utf-8"
        )
        for replacement in (
            ("tls_verify = true", "tls_verify = false"),
            ("enable_system_trust_store = true", "enable_system_trust_store = false"),
        ):
            with tempfile.TemporaryDirectory() as tmpdir:
                tmp_root = pathlib.Path(tmpdir)
                cfg_dir = tmp_root / "supela_config"
                cfg_dir.mkdir(parents=True)
                mutated = original_toml.replace(replacement[0], replacement[1], 1)
                (cfg_dir / "supela_profile.toml").write_text(mutated, encoding="utf-8")
                report = validate_supela_config(tmp_root, check_integrity=False)
                self.assertEqual(report["status"], "FAIL_CLOSED")
                self.assertTrue(report["errors"])

    def test_fail_closed_when_integrity_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = pathlib.Path(tmpdir)
            cfg_dir = tmp_root / "supela_config"
            cfg_dir.mkdir(parents=True)
            shutil.copy2(
                REPO_ROOT / "supela_config" / "supela_profile.toml",
                cfg_dir / "supela_profile.toml",
            )
            fake_integrity = {
                "artifact": "SUPELA_CONFIG",
                "version": "0.1.0",
                "algorithm": "sha256",
                "files": {
                    "supela_config/supela_profile.toml": "0" * 64,
                },
            }
            (cfg_dir / "INTEGRITY.json").write_text(
                json.dumps(fake_integrity), encoding="utf-8"
            )
            report = validate_supela_config(tmp_root, check_integrity=True)
            self.assertEqual(report["status"], "FAIL_CLOSED")
            self.assertIn(
                "integrity_hash_mismatch:supela_config/supela_profile.toml",
                report["errors"],
            )

    def test_powershell_scripts_syntax_valid(self) -> None:
        ps = _find_powershell()
        if not ps:
            self.skipTest("PowerShell non disponible sur cet hote")
        for script_rel in (
            "supela_config/supela_diag.ps1",
            "supela_config/supela_secrets.ps1",
            "install_venv.ps1",
        ):
            script_path = str((REPO_ROOT / script_rel).resolve())
            cmd = (
                "$errors = $null; $tokens = $null; "
                f"[void][System.Management.Automation.Language.Parser]::ParseFile('{script_path}', [ref]$tokens, [ref]$errors); "
                "if ($errors -and $errors.Count -gt 0) { $errors | ForEach-Object { Write-Error $_.Message }; exit 1 }"
            )
            proc = subprocess.run(
                [ps, "-NoProfile", "-Command", cmd],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                proc.returncode,
                0,
                msg=f"Erreur de syntaxe dans {script_rel}: {proc.stderr}\n{proc.stdout}",
            )

    def test_supela_diag_execution_and_json_output(self) -> None:
        ps = _find_powershell()
        if not ps:
            self.skipTest("PowerShell non disponible sur cet hote")
        diag_script = str((REPO_ROOT / "supela_config" / "supela_diag.ps1").resolve())
        with tempfile.TemporaryDirectory() as tmpdir:
            out_json = pathlib.Path(tmpdir) / "diag.json"
            proc = subprocess.run(
                [
                    ps,
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    diag_script,
                    "-SkipNetwork",
                    "-SkipVibeLogs",
                    "-VerifyIntegrity",
                    "-OutputJsonPath",
                    str(out_json),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                proc.returncode,
                0,
                msg=f"supela_diag.ps1 failed: {proc.stderr}\n{proc.stdout}",
            )
            self.assertTrue(out_json.is_file(), msg="OutputJsonPath non cree")
            data = json.loads(out_json.read_text(encoding="utf-8"))
            for key in (
                "observed",
                "inferred",
                "not_demonstrated",
                "rule4_metadata",
                "k3_sha256",
            ):
                self.assertIn(key, data)
            self.assertEqual(len(data["k3_sha256"]), 64)

    def test_supela_diag_rejects_proxy_with_credentials_fail_closed(self) -> None:
        ps = _find_powershell()
        if not ps:
            self.skipTest("PowerShell non disponible sur cet hote")
        diag_script = str((REPO_ROOT / "supela_config" / "supela_diag.ps1").resolve())
        bad_proxy = _build_test_proxy_with_creds()
        proc = subprocess.run(
            [
                ps,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                diag_script,
                "-SkipNetwork",
                "-SkipVibeLogs",
                "-ProxyUrl",
                bad_proxy,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(proc.returncode, 0)
        combined = proc.stdout + "\n" + proc.stderr
        self.assertIn("FAIL_CLOSED", combined)

    def test_supela_secrets_status_and_fail_closed_in_repo_vault(self) -> None:
        secrets_script = REPO_ROOT / "supela_config" / "supela_secrets.ps1"
        script_text = secrets_script.read_text(encoding="utf-8")
        self.assertNotIn("[string]$ApiKey", script_text)

        ps = _find_powershell()
        if not ps:
            self.skipTest("PowerShell non disponible sur cet hote")

        with tempfile.TemporaryDirectory() as tmpdir:
            outside_vault = pathlib.Path(tmpdir) / "outside_vault.xml"
            proc_ok = subprocess.run(
                [
                    ps,
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-File",
                    str(secrets_script.resolve()),
                    "-Action",
                    "Status",
                    "-VaultPath",
                    str(outside_vault),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                proc_ok.returncode,
                0,
                msg=f"supela_secrets.ps1 Status failed: {proc_ok.stderr}\n{proc_ok.stdout}",
            )

        inside_vault = REPO_ROOT / "supela_config" / "forbidden_vault.xml"
        proc_bad = subprocess.run(
            [
                ps,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(secrets_script.resolve()),
                "-Action",
                "Status",
                "-VaultPath",
                str(inside_vault),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(proc_bad.returncode, 0)
        combined = proc_bad.stdout + "\n" + proc_bad.stderr
        self.assertIn("FAIL_CLOSED", combined)

    def test_pyproject_covers_all_supela_and_points_to_github_main(self) -> None:
        pyproject_path = REPO_ROOT / "pyproject.toml"
        self.assertTrue(pyproject_path.is_file(), msg="pyproject.toml manquant")
        data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))

        packages = data.get("tool", {}).get("setuptools", {}).get("packages", [])
        for pkg in ("core", "plus_core", "supela_config", "supela_bench", "supela_cert", "supela_omega", "nena_core"):
            self.assertIn(pkg, packages)

        deps = [str(d).lower() for d in data.get("project", {}).get("dependencies", [])]
        self.assertFalse(any(d.startswith("h5py") for d in deps))
        self.assertIn(
            "h5py",
            data.get("project", {}).get("optional-dependencies", {}).get("hdf5", []),
        )
        self.assertIs(data.get("tool", {}).get("uv", {}).get("native-tls"), True)

        expected_base = "https://github.com/gadboisjean1000-arch/supela-k3-workspace"
        urls = data.get("project", {}).get("urls", {})
        self.assertTrue(str(urls.get("Homepage", "")).startswith(expected_base))
        self.assertIn("/tree/main", str(urls.get("Homepage", "")))
        self.assertTrue(str(urls.get("Source", "")).startswith(expected_base))
        self.assertIn("/tree/main", str(urls.get("Source", "")))
        self.assertTrue(str(urls.get("Documentation", "")).startswith(expected_base))
        self.assertIn("/blob/main/", str(urls.get("Documentation", "")))

        supela_cfg = data.get("tool", {}).get("supela", {})
        self.assertEqual(supela_cfg.get("default_branch"), "main")
        self.assertEqual(
            supela_cfg.get("git_main_install_spec"),
            f"git+{expected_base}.git@main",
        )

    def test_binder_points_to_github_main(self) -> None:
        binder_text = (REPO_ROOT / "BINDER.md").read_text(encoding="utf-8")
        self.assertIn(
            "https://github.com/gadboisjean1000-arch/supela-k3-workspace",
            binder_text,
        )
        self.assertIn(
            "https://mybinder.org/v2/gh/gadboisjean1000-arch/supela-k3-workspace/main",
            binder_text,
        )
        self.assertIn("**Branch** : `main`", binder_text)

    def test_fail_closed_when_repository_branch_not_main(self) -> None:
        original_toml = (REPO_ROOT / "supela_config" / "supela_profile.toml").read_text(
            encoding="utf-8"
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = pathlib.Path(tmpdir)
            cfg_dir = tmp_root / "supela_config"
            cfg_dir.mkdir(parents=True)
            mutated = original_toml.replace(
                'default_branch = "main"',
                'default_branch = "feature/section5"',
                1,
            )
            (cfg_dir / "supela_profile.toml").write_text(mutated, encoding="utf-8")
            report = validate_supela_config(tmp_root, check_integrity=False)
            self.assertEqual(report["status"], "FAIL_CLOSED")
            self.assertIn(
                "invariant_violation:repository.default_branch_must_be_main:feature/section5",
                report["errors"],
            )

    def test_install_venv_rejects_plaintext_credentials_in_github_spec(self) -> None:
        ps = _find_powershell()
        if not ps:
            self.skipTest("PowerShell non disponible sur cet hote")
        install_script = str((REPO_ROOT / "install_venv.ps1").resolve())
        bad_spec = (
            "git+https://"
            + "demo_user"
            + ":"
            + "demo_placeholder"
            + "@github.com/gadboisjean1000-arch/supela-k3-workspace.git@main"
        )
        proc = subprocess.run(
            [
                ps,
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                install_script,
                "-FromGitHubMain",
                "-GitHubMainSpec",
                bad_spec,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(proc.returncode, 0)
        combined = proc.stdout + "\n" + proc.stderr
        self.assertIn("FAIL_CLOSED", combined)

    def test_zero_cost_net_stack_validates_and_rejects_paid_tool(self) -> None:
        report = validate_zero_cost_stack(REPO_ROOT)
        self.assertEqual(report["status"], "PASS", msg=f"Errors: {report['errors']}")
        self.assertGreaterEqual(report["observed"]["tool_count"], 9)
        self.assertEqual(report["observed"]["max_allowed_cost_usd"], 0)
        self.assertEqual(len(report["k3_sha256"]), 64)

        original_toml = (
            REPO_ROOT / "supela_config" / "net_stack_zero_cost.toml"
        ).read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = pathlib.Path(tmpdir)
            cfg_dir = tmp_root / "supela_config"
            cfg_dir.mkdir(parents=True)
            (cfg_dir / "net_stack_zero_cost.toml").write_text(
                original_toml.replace("\ncost_usd = 0\n", "\ncost_usd = 10\n", 1),
                encoding="utf-8",
            )
            bad_report = validate_zero_cost_stack(tmp_root)
            self.assertEqual(bad_report["status"], "FAIL_CLOSED")
            self.assertTrue(
                any("fail_closed_nonzero_cost_forbidden" in e for e in bad_report["errors"])
            )

    def test_zero_cost_net_inventory_probe_and_templates(self) -> None:
        inv = inventory_local_net_tools(REPO_ROOT)
        self.assertEqual(inv["status"], "PASS", msg=f"Errors: {inv['errors']}")
        self.assertEqual(len(inv["k3_sha256"]), 64)
        self.assertGreater(inv["observed"]["binaries_available_count"], 0)
        self.assertIsInstance(inv["observed"]["proxy_env_present"], dict)

        probe = probe_local_network()
        self.assertEqual(probe["status"], "PASS")
        self.assertTrue(probe["observed"]["loopback_127_0_0_1_ok"])
        self.assertEqual(len(probe["k3_sha256"]), 64)

        for kind, expected_token in (
            ("nftables", "table inet supela_purdue"),
            ("wireguard", "<RUN_wg_genkey_LOCALLY>"),
            ("suricata", "modbus: function 5,6,15,16"),
            ("caddy", "protocols tls1.3"),
            ("windows-firewall", "New-NetFirewallRule"),
        ):
            rendered = generate_zero_cost_template(kind)
            self.assertIn(expected_token, rendered)

        with self.assertRaises(ValueError):
            generate_zero_cost_template("unknown-template")


if __name__ == "__main__":
    unittest.main()
