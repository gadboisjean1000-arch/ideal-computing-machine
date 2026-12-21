# -*- coding: utf-8 -*-
"""Tests unitaires Supela-K3-Omega pour l'integration Serena MCP x Arborescence."""

from __future__ import annotations

import json
import pathlib
import shutil
import tempfile
import unittest

from supela_config import (
    generate_mcp_client_config,
    inspect_git_branch_diff,
    inspect_global_serena_config,
    validate_serena_integration,
)

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def _copy_serena_tree(dst_root: pathlib.Path) -> None:
    (dst_root / "supela_config").mkdir(parents=True, exist_ok=True)
    shutil.copy2(
        REPO_ROOT / "supela_config" / "serena_profile.toml",
        dst_root / "supela_config" / "serena_profile.toml",
    )
    shutil.copytree(REPO_ROOT / ".serena", dst_root / ".serena")
    shutil.copy2(REPO_ROOT / ".gitignore", dst_root / ".gitignore")


class TestSupelaSerena(unittest.TestCase):
    def test_validate_live_repo_serena_integration_passes(self) -> None:
        report = validate_serena_integration(REPO_ROOT, check_global_config=False)
        self.assertEqual(report["status"], "PASS", msg=f"Errors: {report['errors']}")
        self.assertEqual(report["errors"], [])
        for key in (
            "observed",
            "inferred",
            "not_demonstrated",
            "rule4_metadata",
            "k3_sha256",
        ):
            self.assertIn(key, report)
        self.assertEqual(len(report["k3_sha256"]), 64)
        self.assertIn("execute_shell_command", report["observed"]["excluded_tools"])
        self.assertIn("no-onboarding", report["observed"]["added_modes"])
        self.assertTrue(report["observed"]["embeds_k3_invariants"])
        self.assertTrue(all(report["observed"]["memories_present"].values()))

    def test_fail_closed_when_shell_tool_not_excluded(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = pathlib.Path(tmpdir)
            _copy_serena_tree(tmp_root)
            proj_yml = tmp_root / ".serena" / "project.yml"
            text = proj_yml.read_text(encoding="utf-8")
            mutated = text.replace('  - "execute_shell_command"\n', "", 1)
            proj_yml.write_text(mutated, encoding="utf-8")

            report = validate_serena_integration(tmp_root, check_global_config=False)
            self.assertEqual(report["status"], "FAIL_CLOSED")
            self.assertIn(
                "fail_closed_missing_excluded_tool:execute_shell_command",
                report["errors"],
            )

    def test_fail_closed_when_activation_command_set(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = pathlib.Path(tmpdir)
            _copy_serena_tree(tmp_root)
            proj_yml = tmp_root / ".serena" / "project.yml"
            text = proj_yml.read_text(encoding="utf-8")
            mutated = text.replace(
                "activation_command:",
                'activation_command: "echo hi"',
                1,
            )
            proj_yml.write_text(mutated, encoding="utf-8")

            report = validate_serena_integration(tmp_root, check_global_config=False)
            self.assertEqual(report["status"], "FAIL_CLOSED")
            self.assertIn(
                "fail_closed_activation_command_must_be_empty",
                report["errors"],
            )

    def test_fail_closed_when_auth_secret_leaked_in_repo(self) -> None:
        fake_secret = "11111111-2222-3333-4444-555555555555"
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = pathlib.Path(tmpdir)
            _copy_serena_tree(tmp_root)
            proj_yml = tmp_root / ".serena" / "project.yml"
            proj_yml.write_text(
                proj_yml.read_text(encoding="utf-8")
                + f"\nauth_secret: {fake_secret}\n",
                encoding="utf-8",
            )

            report = validate_serena_integration(tmp_root, check_global_config=False)
            self.assertEqual(report["status"], "FAIL_CLOSED")
            self.assertIn(
                "fail_closed_auth_secret_in_repo:.serena/project.yml",
                report["errors"],
            )
            serialized = json.dumps(report, ensure_ascii=False)
            self.assertNotIn(fake_secret, serialized)

    def test_fail_closed_when_backend_paid_jetbrains_hardcoded_in_repo(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = pathlib.Path(tmpdir)
            _copy_serena_tree(tmp_root)
            proj_yml = tmp_root / ".serena" / "project.yml"
            text = proj_yml.read_text(encoding="utf-8")
            mutated = text.replace(
                'language_backend: "LSP"',
                'language_backend: "JetBrains"',
                1,
            )
            proj_yml.write_text(mutated, encoding="utf-8")

            report = validate_serena_integration(tmp_root, check_global_config=False)
            self.assertEqual(report["status"], "FAIL_CLOSED")
            self.assertIn(
                "fail_closed_repo_language_backend_must_be_LSP:JetBrains",
                report["errors"],
            )

    def test_inspect_global_config_redacts_secret_and_rejects_non_loopback(self) -> None:
        fake_secret = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_dir = pathlib.Path(tmpdir)

            # 1. Fichier absent -> PASS honnete (exists=False)
            missing_report = inspect_global_serena_config(
                tmp_dir / "missing.yml", repo_root=REPO_ROOT
            )
            self.assertEqual(missing_report["status"], "PASS")
            self.assertFalse(missing_report["observed"]["exists"])

            # 2. Config loopback valide avec secret redacte
            good_cfg = tmp_dir / "good.yml"
            good_cfg.write_text(
                "\n".join(
                    [
                        "language_backend: LSP",
                        "web_dashboard: true",
                        "web_dashboard_listen_address: 127.0.0.1",
                        f"auth_secret: {fake_secret}",
                        "agent_interface: tools",
                        "projects:",
                        f'  - "{REPO_ROOT}"',
                    ]
                ),
                encoding="utf-8",
            )
            good_report = inspect_global_serena_config(good_cfg, repo_root=REPO_ROOT)
            self.assertEqual(good_report["status"], "PASS", msg=good_report["errors"])
            self.assertTrue(good_report["observed"]["auth_secret_present"])
            self.assertTrue(good_report["observed"]["auth_secret_redacted"])
            self.assertTrue(good_report["observed"]["project_registered"])
            self.assertNotIn(fake_secret, json.dumps(good_report))

            # 3. Bind non-loopback 0.0.0.0 -> FAIL_CLOSED
            bad_bind = tmp_dir / "bad_bind.yml"
            bad_bind.write_text(
                "language_backend: LSP\nweb_dashboard_listen_address: 0.0.0.0\nagent_interface: tools\n",
                encoding="utf-8",
            )
            bad_bind_report = inspect_global_serena_config(bad_bind)
            self.assertEqual(bad_bind_report["status"], "FAIL_CLOSED")
            self.assertIn(
                "fail_closed_dashboard_non_loopback_bind:0.0.0.0",
                bad_bind_report["errors"],
            )

            # 4. agent_interface: REPL -> FAIL_CLOSED
            bad_iface = tmp_dir / "bad_iface.yml"
            bad_iface.write_text(
                "language_backend: LSP\nweb_dashboard_listen_address: 127.0.0.1\nagent_interface: REPL\n",
                encoding="utf-8",
            )
            bad_iface_report = inspect_global_serena_config(bad_iface)
            self.assertEqual(bad_iface_report["status"], "FAIL_CLOSED")
            self.assertIn(
                "fail_closed_global_agent_interface_not_tools:REPL",
                bad_iface_report["errors"],
            )

    def test_generate_mcp_client_config_all_clients(self) -> None:
        for client_name, expected_ctx in (
            ("antigravity", "ide"),
            ("claude-code", "claude-code"),
            ("vibe", "ide"),
            ("uvx-arborescence", "ide"),
        ):
            cfg = generate_mcp_client_config(REPO_ROOT, client=client_name)
            self.assertEqual(cfg["client"], client_name)
            self.assertEqual(cfg["context"], expected_ctx)
            self.assertEqual(cfg["python_pin"], "3.13")
            self.assertEqual(cfg["env"]["SERENA_USAGE_REPORTING"], "false")
            self.assertEqual(
                cfg["source_repo"],
                "https://github.com/gadboisjean1000-arch/Arborescence",
            )
            self.assertEqual(len(cfg["k3_sha256"]), 64)
            serialized = json.dumps(cfg)
            self.assertNotIn("auth_secret", json.dumps(cfg["config_snippet"]).lower())
            self.assertNotIn("auth_secret", cfg["cli_command"].lower())
            self.assertIn("--context", serialized)
            self.assertIn(expected_ctx, serialized)

        uvx_cfg = generate_mcp_client_config(REPO_ROOT, client="uvx-arborescence")
        entry = uvx_cfg["config_snippet"]["mcpServers"]["serena-supela"]
        self.assertEqual(entry["command"], "uvx")
        self.assertIn(
            "git+https://github.com/gadboisjean1000-arch/Arborescence.git@main",
            entry["args"],
        )
        self.assertEqual(entry["env"]["SERENA_USAGE_REPORTING"], "false")

        with self.assertRaises(ValueError):
            generate_mcp_client_config(REPO_ROOT, client="unknown-client")
        with self.assertRaises(ValueError):
            generate_mcp_client_config(REPO_ROOT, backend="UnknownBackend")

    def test_inspect_git_branch_diff_three_dot_vs_two_dot_and_fail_closed_refs(self) -> None:
        for style in ("three-dot", "two-dot"):
            rep = inspect_git_branch_diff(
                REPO_ROOT, base_ref="HEAD", head_ref="HEAD", diff_style=style
            )
            self.assertEqual(rep["status"], "PASS", msg=rep["errors"])
            self.assertEqual(rep["observed"]["diff_style"], style)
            self.assertTrue(rep["observed"]["base_synced_with_merge_base"])
            self.assertEqual(rep["observed"]["changed_count"], 0)
            self.assertEqual(len(rep["k3_sha256"]), 64)

        for bad_ref in ("--exec=calc", "main;whoami", "HEAD@{0}", "a..b"):
            bad = inspect_git_branch_diff(
                REPO_ROOT, base_ref=bad_ref, head_ref="HEAD"
            )
            self.assertEqual(bad["status"], "FAIL_CLOSED")
            self.assertTrue(
                any("fail_closed_invalid_git_ref" in err for err in bad["errors"])
            )

        bad_style = inspect_git_branch_diff(
            REPO_ROOT, base_ref="HEAD", head_ref="HEAD", diff_style="four-dot"
        )
        self.assertEqual(bad_style["status"], "FAIL_CLOSED")
        self.assertIn("fail_closed_invalid_diff_style:four-dot", bad_style["errors"])


if __name__ == "__main__":
    unittest.main()
