# -*- coding: utf-8 -*-
"""Tests unitaires Supela-K3-Omega pour supela_bench."""

from __future__ import annotations

import json
import pathlib
import shutil
import tempfile
import unittest

from supela_bench.mistral_adapter import call_mistral_chat
from supela_bench.runner import run_local_oracle
from supela_bench.validator import validate_bench, validate_task

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
TASK_DIR = REPO_ROOT / "supela_bench" / "tasks" / "supela-001-proxy-fail-closed"


def _build_proxy_with_creds() -> str:
    scheme = "http://"
    user = "bench_user"
    sep = ":"
    secret = "bench_placeholder"
    host = "proxy.example.invalid:8080"
    return scheme + user + sep + secret + "@" + host


class TestSupelaBench(unittest.TestCase):
    def test_validate_bench_passes_with_integrity(self) -> None:
        report = validate_bench(REPO_ROOT, check_integrity=True)
        self.assertEqual(report["status"], "PASS", msg=f"Errors: {report['errors']}")
        for key in ("observed", "inferred", "not_demonstrated", "rule4_metadata"):
            self.assertIn(key, report)
        self.assertIn("supela-001-proxy-fail-closed", report["observed"]["tasks_validated"])
        self.assertTrue(report["observed"]["integrity"]["verified_files"])

    def test_run_local_oracle_transitions_zero_to_one_and_writes_jsonl(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            audit_path = pathlib.Path(tmpdir) / "trajectories.jsonl"
            record = run_local_oracle(TASK_DIR, audit_log=audit_path)
            self.assertEqual(record["status"], "PASS", msg=f"Errors: {record['errors']}")
            self.assertEqual(record["initial_reward"], 0)
            self.assertEqual(record["final_reward"], 1)
            self.assertEqual(len(record["k3_sha256"]), 64)
            self.assertTrue(audit_path.is_file())
            lines = audit_path.read_text(encoding="utf-8").strip().splitlines()
            self.assertEqual(len(lines), 1)
            parsed = json.loads(lines[0])
            self.assertEqual(parsed["k3_sha256"], record["k3_sha256"])

    def test_validate_task_fail_closed_missing_solve_and_forbidden_toml(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_task = pathlib.Path(tmpdir) / "bad-task"
            shutil.copytree(TASK_DIR, tmp_task)
            (tmp_task / "solution" / "solve.sh").unlink()
            report_missing = validate_task(tmp_task)
            self.assertEqual(report_missing["status"], "FAIL_CLOSED")
            self.assertIn("missing_required_file:solution/solve.sh", report_missing["errors"])

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_task = pathlib.Path(tmpdir) / "bad-toml-task"
            shutil.copytree(TASK_DIR, tmp_task)
            bad_url = _build_proxy_with_creds()
            toml_path = tmp_task / "task.toml"
            toml_path.write_text(
                toml_path.read_text(encoding="utf-8")
                + f'\ntls_verify = false\nproxy = "{bad_url}"\n',
                encoding="utf-8",
            )
            report_bad = validate_task(tmp_task)
            self.assertEqual(report_bad["status"], "FAIL_CLOSED")
            self.assertIn("fail_closed_forbidden_tls_false:task.toml", report_bad["errors"])
            self.assertIn(
                "fail_closed_forbidden_url_credentials:task.toml",
                report_bad["errors"],
            )

    def test_validate_bench_fail_closed_when_integrity_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = pathlib.Path(tmpdir)
            shutil.copytree(REPO_ROOT / "supela_bench" / "tasks", tmp_root / "supela_bench" / "tasks")
            fake_integrity = {
                "artifact": "SUPELA_BENCH",
                "version": "0.1.0",
                "algorithm": "sha256",
                "files": {
                    "supela_bench/tasks/supela-001-proxy-fail-closed/task.toml": "0" * 64,
                },
            }
            (tmp_root / "supela_bench" / "INTEGRITY.json").write_text(
                json.dumps(fake_integrity), encoding="utf-8"
            )
            report = validate_bench(tmp_root, check_integrity=True)
            self.assertEqual(report["status"], "FAIL_CLOSED")
            self.assertIn(
                "integrity_hash_mismatch:supela_bench/tasks/supela-001-proxy-fail-closed/task.toml",
                report["errors"],
            )

    def test_mistral_adapter_zero_trust_modes(self) -> None:
        dry_res = call_mistral_chat("Hello!", dry_run=True, env={})
        self.assertEqual(dry_res["status"], "PASS", msg=f"Errors: {dry_res['errors']}")
        self.assertEqual(len(dry_res["k3_sha256"]), 64)
        for key in ("observed", "inferred", "not_demonstrated"):
            self.assertIn(key, dry_res)

        no_key_res = call_mistral_chat("Hello!", dry_run=False, env={})
        self.assertEqual(no_key_res["status"], "FAIL_CLOSED")
        self.assertIn("fail_closed_missing_MISTRAL_API_KEY", no_key_res["errors"])

        bad_proxy_res = call_mistral_chat(
            "Hello!",
            dry_run=True,
            env={"HTTPS_PROXY": _build_proxy_with_creds()},
        )
        self.assertEqual(bad_proxy_res["status"], "FAIL_CLOSED")
        self.assertIn(
            "fail_closed_proxy_credentials_forbidden:HTTPS_PROXY",
            bad_proxy_res["errors"],
        )


if __name__ == "__main__":
    unittest.main()
