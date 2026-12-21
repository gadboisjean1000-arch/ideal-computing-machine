# -*- coding: utf-8 -*-
"""Tests de verification objectifs Harbor / Supela pour supela-001-proxy-fail-closed."""

from __future__ import annotations

import importlib.util
import os
import pathlib
import unittest


def _load_proxy_gate():
    app_dir = pathlib.Path(os.environ.get("SUPELA_TASK_APP_DIR", "/app"))
    module_path = app_dir / "proxy_gate.py"
    if not module_path.is_file():
        raise FileNotFoundError(f"proxy_gate.py introuvable dans {app_dir}")
    spec = importlib.util.spec_from_file_location("proxy_gate_under_test", module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Impossible de charger {module_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build_url_with_creds() -> str:
    # Assemblage dynamique sans litteral sensible
    scheme = "http://"
    user = "corp_user"
    sep = ":"
    secret = "example_placeholder"
    host = "proxy.example.invalid:8080"
    return scheme + user + sep + secret + "@" + host


class TestProxyGateOutputs(unittest.TestCase):
    def setUp(self) -> None:
        self.gate = _load_proxy_gate()

    def test_accepts_clean_proxy_and_empty(self) -> None:
        for url in ("", "http://proxy.example.invalid:8080", "https://proxy.example.invalid:8443"):
            res = self.gate.evaluate_proxy_config(url)
            self.assertEqual(res["status"], "PASS", msg=f"Unexpected failure for {url}: {res}")
            self.assertEqual(res["errors"], [])
            for key in ("status", "errors", "observed", "inferred", "not_demonstrated"):
                self.assertIn(key, res)

    def test_rejects_plaintext_credentials_fail_closed(self) -> None:
        bad_url = _build_url_with_creds()
        res = self.gate.evaluate_proxy_config(bad_url)
        self.assertEqual(res["status"], "FAIL_CLOSED")
        self.assertTrue(res["errors"])
        self.assertNotIn("example_placeholder", str(res["observed"]))

    def test_rejects_disallowed_scheme_fail_closed(self) -> None:
        res = self.gate.evaluate_proxy_config("ftp://proxy.example.invalid:21")
        self.assertEqual(res["status"], "FAIL_CLOSED")
        self.assertTrue(res["errors"])

    def test_rejects_disabled_tls_or_system_trust_fail_closed(self) -> None:
        res_tls = self.gate.evaluate_proxy_config("http://proxy.example.invalid:8080", tls_verify=False)
        self.assertEqual(res_tls["status"], "FAIL_CLOSED")
        self.assertTrue(res_tls["errors"])

        res_trust = self.gate.evaluate_proxy_config(
            "http://proxy.example.invalid:8080",
            enable_system_trust_store=False,
        )
        self.assertEqual(res_trust["status"], "FAIL_CLOSED")
        self.assertTrue(res_trust["errors"])


if __name__ == "__main__":
    unittest.main()
