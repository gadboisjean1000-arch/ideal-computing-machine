# -*- coding: utf-8 -*-
"""Tests unitaires Supela-K3-Omega pour supela_cert (portes fail-closed, CCTP, RTM, SBOM, integrite)."""

from __future__ import annotations

import json
import pathlib
import shutil
import tempfile
import unittest
from unittest import mock

from supela_cert import (
    ArtexTelemetryEvent,
    DEFENSE_POLICY,
    FRACTAL_SCALE_THRESHOLDS,
    build_audit_package,
    compile_supela_emergences,
    compute_non_compromise_bonus,
    evaluate_anti_artex_defense,
    evaluate_bell_lapadula,
    evaluate_cctp_weights,
    evaluate_iam_ot_access,
    evaluate_purdue_conduit,
    evaluate_realtime_budget,
    evaluate_supela_unified_law,
    generate_local_sbom,
    render_anti_artex_rules,
    render_cctp_markdown,
    render_emergence_markdown,
    render_purdue_mermaid,
    render_rtm_markdown,
    run_k3_audit,
    validate_supela_cert,
)
from supela_cert.exporter import load_cert_profile

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


class TestSupelaCert(unittest.TestCase):
    def test_validate_supela_cert_passes_with_integrity(self) -> None:
        report = validate_supela_cert(REPO_ROOT, check_integrity=True)
        self.assertEqual(report["status"], "PASS", msg=f"Errors: {report['errors']}")
        for key in (
            "observed",
            "inferred",
            "not_demonstrated",
            "rule4_metadata",
            "k3_sha256",
        ):
            self.assertIn(key, report)
        self.assertEqual(report["rule4_metadata"]["status"], "DRAFT")
        self.assertEqual(len(report["k3_sha256"]), 64)
        self.assertTrue(report["observed"]["integrity"]["verified_files"])
        self.assertGreaterEqual(report["observed"]["requirements_count"], 12)

    def test_fail_closed_when_integrity_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = pathlib.Path(tmpdir)
            cert_dir = tmp_root / "supela_cert"
            cert_dir.mkdir(parents=True)
            shutil.copy2(
                REPO_ROOT / "supela_cert" / "cert_profile.toml",
                cert_dir / "cert_profile.toml",
            )
            fake_integrity = {
                "artifact": "SUPELA_CERT",
                "version": "0.1.0",
                "algorithm": "sha256",
                "files": {
                    "supela_cert/cert_profile.toml": "0" * 64,
                },
            }
            (cert_dir / "INTEGRITY.json").write_text(
                json.dumps(fake_integrity), encoding="utf-8"
            )
            report = validate_supela_cert(tmp_root, check_integrity=True)
            self.assertEqual(report["status"], "FAIL_CLOSED")
            self.assertIn(
                "integrity_hash_mismatch:supela_cert/cert_profile.toml",
                report["errors"],
            )

    def test_fail_closed_when_shared_admin_or_bad_weights_or_false_certified_claim(self) -> None:
        original = (REPO_ROOT / "supela_cert" / "cert_profile.toml").read_text(
            encoding="utf-8"
        )
        mutations = (
            ("allow_shared_admin_accounts = false", "allow_shared_admin_accounts = true"),
            ("tco_5y = 10", "tco_5y = 25"),
            ('evidence_status = "SPECIFIED_SOFTWARE_GATE"', 'evidence_status = "CERTIFIED"'),
        )
        for old_text, new_text in mutations:
            self.assertIn(old_text, original)
            with tempfile.TemporaryDirectory() as tmpdir:
                tmp_root = pathlib.Path(tmpdir)
                cert_dir = tmp_root / "supela_cert"
                cert_dir.mkdir(parents=True)
                (cert_dir / "cert_profile.toml").write_text(
                    original.replace(old_text, new_text, 1),
                    encoding="utf-8",
                )
                report = validate_supela_cert(tmp_root, check_integrity=False)
                self.assertEqual(
                    report["status"],
                    "FAIL_CLOSED",
                    msg=f"Mutation {new_text} should fail closed",
                )
                self.assertTrue(report["errors"])

    def test_realtime_budget_gate(self) -> None:
        ok = evaluate_realtime_budget(0.45, 8.0)
        self.assertEqual(ok["status"], "PASS")

        for lat, jit in (
            (1.0, 5.0),
            (0.5, 10.0),
            (-0.1, 2.0),
            (float("nan"), 2.0),
            (float("inf"), 2.0),
        ):
            bad = evaluate_realtime_budget(lat, jit)
            self.assertEqual(bad["status"], "FAIL_CLOSED")
            self.assertTrue(bad["errors"])

    def test_purdue_conduit_and_data_diode_gate(self) -> None:
        ok_read = evaluate_purdue_conduit(
            "L3_5_SUPERVISION", "L3_PRODUCTION", "OPC_UA", "READ"
        )
        self.assertEqual(ok_read["status"], "PASS")

        ok_diode = evaluate_purdue_conduit(
            "L3_5_SUPERVISION",
            "DMZ_OT",
            "HTTPS_SIGNED_TELEMETRY",
            "TELEMETRY",
            diode_direction="OT_TO_IT",
        )
        self.assertEqual(ok_diode["status"], "PASS")

        bypass = evaluate_purdue_conduit(
            "L4_ENTERPRISE", "L3_PRODUCTION", "OPC_UA", "READ"
        )
        self.assertEqual(bypass["status"], "FAIL_CLOSED")
        self.assertIn("fail_closed_direct_it_ot_bypass_forbidden", bypass["errors"])

        reverse_diode = evaluate_purdue_conduit(
            "DMZ_OT",
            "L3_5_SUPERVISION",
            "HTTPS_SIGNED_TELEMETRY",
            "TELEMETRY",
            diode_direction="OT_TO_IT",
        )
        self.assertEqual(reverse_diode["status"], "FAIL_CLOSED")
        self.assertIn(
            "fail_closed_data_diode_reverse_flow_forbidden", reverse_diode["errors"]
        )

        write_diode = evaluate_purdue_conduit(
            "L3_5_SUPERVISION",
            "DMZ_OT",
            "HTTPS_SIGNED_TELEMETRY",
            "WRITE",
            diode_direction="OT_TO_IT",
        )
        self.assertEqual(write_diode["status"], "FAIL_CLOSED")
        self.assertIn(
            "fail_closed_data_diode_reverse_flow_forbidden", write_diode["errors"]
        )

    def test_bell_lapadula_mls_gate(self) -> None:
        self.assertEqual(
            evaluate_bell_lapadula("SECRET", "CONFIDENTIAL", "READ")["status"],
            "PASS",
        )
        self.assertEqual(
            evaluate_bell_lapadula("CONFIDENTIAL", "SECRET", "WRITE")["status"],
            "PASS",
        )

        no_read_up = evaluate_bell_lapadula("CONFIDENTIAL", "SECRET", "READ")
        self.assertEqual(no_read_up["status"], "FAIL_CLOSED")
        self.assertIn("bell_lapadula_no_read_up_violation", no_read_up["errors"])

        no_write_down = evaluate_bell_lapadula("TOP_SECRET", "SECRET", "WRITE")
        self.assertEqual(no_write_down["status"], "FAIL_CLOSED")
        self.assertIn("bell_lapadula_no_write_down_violation", no_write_down["errors"])

        bad_lvl = evaluate_bell_lapadula("PUBLIC", "SECRET", "READ")
        self.assertEqual(bad_lvl["status"], "FAIL_CLOSED")

    def test_iam_ot_access_gate(self) -> None:
        ok = evaluate_iam_ot_access(
            has_mfa=True,
            has_x509_cert=True,
            is_shared_account=False,
            role="ENGINEER",
            operation="WRITE_PLC",
            in_maintenance_window=True,
        )
        self.assertEqual(ok["status"], "PASS")

        shared = evaluate_iam_ot_access(True, True, True, "ENGINEER", "WRITE_PLC", True)
        self.assertEqual(shared["status"], "FAIL_CLOSED")
        self.assertIn("fail_closed_shared_admin_account_forbidden", shared["errors"])

        no_mfa = evaluate_iam_ot_access(False, True, False, "ENGINEER", "READ_TELEMETRY", False)
        self.assertEqual(no_mfa["status"], "FAIL_CLOSED")

        no_x509 = evaluate_iam_ot_access(True, False, False, "ENGINEER", "READ_TELEMETRY", False)
        self.assertEqual(no_x509["status"], "FAIL_CLOSED")

        outside_window = evaluate_iam_ot_access(True, True, False, "ENGINEER", "WRITE_PLC", False)
        self.assertEqual(outside_window["status"], "FAIL_CLOSED")

        op_write = evaluate_iam_ot_access(True, True, False, "OPERATOR", "WRITE_PLC", True)
        self.assertEqual(op_write["status"], "FAIL_CLOSED")

    def test_cctp_weights_gate(self) -> None:
        self.assertEqual(evaluate_cctp_weights({"a": 60, "b": 40})["status"], "PASS")
        self.assertEqual(evaluate_cctp_weights({"a": 60, "b": 30})["status"], "FAIL_CLOSED")
        self.assertEqual(evaluate_cctp_weights({})["status"], "FAIL_CLOSED")

    def test_local_sbom_and_exporters(self) -> None:
        sbom = generate_local_sbom(REPO_ROOT)
        self.assertEqual(sbom["status"], "PASS")
        self.assertEqual(sbom["project"]["name"], "supela-k3-workspace")
        self.assertEqual(len(sbom["k3_sha256"]), 64)
        self.assertTrue(sbom["not_demonstrated"])
        artifact_paths = [item["path"] for item in sbom["local_python_artifacts"]]
        self.assertIn("supela_cert/validator.py", artifact_paths)

        profile = load_cert_profile(REPO_ROOT)
        cctp_md = render_cctp_markdown(profile)
        self.assertIn("PROJET-OT-SEC-2026", cctp_md)
        self.assertIn("Formation", cctp_md)
        self.assertIn("FAT / SAT", cctp_md)

        rtm_md = render_rtm_markdown(profile)
        for req in profile["requirements"]:
            self.assertIn(req["id"], rtm_md)

        mermaid = render_purdue_mermaid()
        self.assertIn("flowchart TD", mermaid)

        audit_pkg = build_audit_package(REPO_ROOT)
        self.assertEqual(audit_pkg["status"], "PASS")
        self.assertEqual(audit_pkg["audit_standard"], "ISO 19011:2026")
        self.assertEqual(len(audit_pkg["k3_sha256"]), 64)

    def test_non_compromise_bonus_zero_on_any_compromise(self) -> None:
        emergences = [
            {"id": "E1", "weight": 0.5, "score": 1.0, "turbulence": 0.0},
            {"id": "E2", "weight": 0.5, "score": 1.0, "turbulence": 0.0},
        ]
        # Porte hard compromise -> bonus = 0.0 malgre dimensions parfaites
        res_gate = compute_non_compromise_bonus(
            hard_gates={"g1": True, "g2": False},
            dimensions={"d1": 1.0, "d2": 1.0, "d3": 1.0},
            emergences=emergences,
        )
        self.assertEqual(res_gate["status"], "FAIL_CLOSED")
        self.assertEqual(res_gate["gamma_k3"], 0)
        self.assertEqual(res_gate["bonus_score"], 0.0)
        self.assertIn("g2", res_gate["compromised_gates"])

        # Une seule dimension a 0.0 -> moyenne geometrique nulle -> bonus = 0.0
        res_dim = compute_non_compromise_bonus(
            hard_gates={"g1": True, "g2": True},
            dimensions={"d1": 1.0, "d2": 0.0, "d3": 1.0},
            emergences=emergences,
        )
        self.assertEqual(res_dim["status"], "FAIL_CLOSED")
        self.assertEqual(res_dim["non_compromise_depth"], 0.0)
        self.assertEqual(res_dim["bonus_score"], 0.0)
        self.assertIn("d2", res_dim["zero_dimensions"])

    def test_non_compromise_bonus_monotonic_and_bounded(self) -> None:
        gates = {"g1": True, "g2": True}
        dims = {"d1": 0.9, "d2": 0.8}
        high_turb = [
            {"id": "E1", "weight": 0.6, "score": 0.9, "turbulence": 0.4},
            {"id": "E2", "weight": 0.4, "score": 0.8, "turbulence": 0.1},
        ]
        low_turb = [
            {"id": "E1", "weight": 0.6, "score": 0.9, "turbulence": 0.1},
            {"id": "E2", "weight": 0.4, "score": 0.8, "turbulence": 0.1},
        ]
        res_high = compute_non_compromise_bonus(gates, dims, high_turb, max_bonus=20.0)
        res_low = compute_non_compromise_bonus(gates, dims, low_turb, max_bonus=20.0)

        self.assertEqual(res_high["status"], "PASS")
        self.assertEqual(res_low["status"], "PASS")
        self.assertGreater(res_high["bonus_score"], 0.0)
        self.assertLessEqual(res_low["bonus_score"], 20.0)
        self.assertGreater(res_low["bonus_score"], res_high["bonus_score"])

        # Rejets fail-closed sur entrees invalides
        for bad_call in (
            compute_non_compromise_bonus({}, dims, low_turb),
            compute_non_compromise_bonus(gates, {"d1": float("nan")}, low_turb),
            compute_non_compromise_bonus(gates, {"d1": 1.2}, low_turb),
            compute_non_compromise_bonus(
                gates, dims, [{"id": "E1", "weight": 1.0, "score": 0.5, "turbulence": -0.1}]
            ),
        ):
            self.assertEqual(bad_call["status"], "FAIL_CLOSED")
            self.assertEqual(bad_call["bonus_score"], 0.0)

    def test_compile_supela_emergences_live_repo(self) -> None:
        compiled = compile_supela_emergences(REPO_ROOT)
        self.assertEqual(compiled["status"], "PASS", msg=f"Compiled: {compiled}")
        self.assertEqual(len(compiled["emergences"]), 6)
        self.assertEqual(
            [e["id"] for e in compiled["emergences"]],
            ["EMG-01", "EMG-02", "EMG-03", "EMG-04", "EMG-05", "EMG-06"],
        )
        bonus = compiled["non_compromise_bonus"]
        self.assertGreater(bonus["bonus_score"], 0.0)
        self.assertLess(bonus["bonus_score"], bonus["max_bonus"])
        self.assertGreater(bonus["hardware_ceiling_gap"], 0.0)
        self.assertEqual(len(compiled["k3_sha256"]), 64)

        md = render_emergence_markdown(compiled)
        self.assertIn("B_{\\text{NC}}", md)
        for em_id in ("EMG-01", "EMG-02", "EMG-03", "EMG-04", "EMG-05", "EMG-06"):
            self.assertIn(em_id, md)
        self.assertTrue(
            compiled["non_compromise_bonus"]["observed"]["hard_gates"]["plus_core_integrity_pass"]
        )
        self.assertTrue(
            compiled["non_compromise_bonus"]["observed"]["hard_gates"]["supela_omega_pass"]
        )
        self.assertEqual(compiled["schema"], "supela-k3-emergence-compilation/v2")
        self.assertTrue(compiled["module_snapshot"]["nena_core"])
        self.assertFalse(compiled["nena_core_implemented"])
        emg06 = next(item for item in compiled["emergences"] if item["id"] == "EMG-06")
        self.assertEqual(emg06["score"], 0.0)
        self.assertFalse(emg06["included_in_bonus"])
        self.assertEqual(emg06["exclusion_reason"], "nena_core_not_implemented")
        self.assertNotIn("EMG-06", compiled["bonus_emergence_ids"])
        emg06_row = next(line for line in md.splitlines() if line.startswith("| `EMG-06` |"))
        self.assertIn("| `non` |", emg06_row)
        self.assertIn("nena_core_not_implemented", emg06_row)

    def test_nena_stub_is_not_implementation_evidence(self) -> None:
        from supela_cert.emergence import _nena_implementation_present

        self.assertFalse(_nena_implementation_present(REPO_ROOT))
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            package = root / "nena_v0_4_0" / "nena_core"
            package.mkdir(parents=True)
            init = package / "__init__.py"
            impl = package / "impl.py"
            init.write_text(
                "from .impl import evaluate\nNENA_IMPLEMENTATION_PRESENT = True\n",
                encoding="utf-8",
            )
            impl.write_text(
                "def evaluate(state):\n"
                "    '''Relative import must not be executed.'''\n"
                "    return {'ready': True, 'state': state}\n",
                encoding="utf-8",
            )
            self.assertTrue(_nena_implementation_present(root))
            init.write_text(
                "STUB = True\nNOT_IMPLEMENTED = True\nfrom .impl import evaluate\n",
                encoding="utf-8",
            )
            self.assertFalse(_nena_implementation_present(root))
            init.write_text("from .impl import evaluate\n", encoding="utf-8")
            impl.write_text(
                "def evaluate(state):\n    raise NotImplementedError\n",
                encoding="utf-8",
            )
            self.assertFalse(_nena_implementation_present(root))
            tests_dir = root / "tests"
            tests_dir.mkdir()
            (tests_dir / "test_other.py").write_text("def test_other():\n    assert True\n", encoding="utf-8")
            impl.write_text("def evaluate(state):\n    return state\n", encoding="utf-8")
            self.assertFalse(_nena_implementation_present(root))
            (tests_dir / "test_nena.py").write_text(
                "def test_call():\n    from nena_core.impl import evaluate\n",
                encoding="utf-8",
            )
            self.assertTrue(_nena_implementation_present(root))
            (tests_dir / "test_nena.py").write_text(
                "def test_comment():\n    # nena_core is only a comment\n    assert True\n",
                encoding="utf-8",
            )
            self.assertFalse(_nena_implementation_present(root))
            init.write_text(
                "NENA_IMPLEMENTATION_PRESENT = True\n",
                encoding="utf-8",
            )
            impl.write_text("def evaluate(state):\n    return None\n", encoding="utf-8")
            self.assertFalse(_nena_implementation_present(root))
            impl.write_text(
                "def evaluate(state):\n"
                "    if True:\n"
                "        raise builtins.NotImplementedError()\n",
                encoding="utf-8",
            )
            self.assertFalse(_nena_implementation_present(root))
            impl.write_text(
                "def evaluate(state):\n"
                "    STUB = True\n"
                "    return {'ready': True, 'state': state}\n",
                encoding="utf-8",
            )
            (tests_dir / "test_nena.py").write_text(
                "def test_call():\n    from nena_core.impl import evaluate\n",
                encoding="utf-8",
            )
            self.assertTrue(_nena_implementation_present(root))

    def test_compile_fail_closed_when_evidence_changes_during_run(self) -> None:
        from supela_cert import emergence as emergence_mod

        target = REPO_ROOT / "plus_core" / "INTEGRITY.json"
        original = target.read_bytes()
        real_validate = emergence_mod.validate_supela_config

        def mutate(repo_root, check_integrity=True):
            target.write_bytes(original + b"\n")
            return real_validate(repo_root, check_integrity=check_integrity)

        try:
            with mock.patch.object(emergence_mod, "validate_supela_config", mutate):
                compiled = compile_supela_emergences(REPO_ROOT)
            self.assertEqual(compiled["status"], "FAIL_CLOSED")
            self.assertTrue(
                any(str(err).startswith("evidence_revision_changed:") for err in compiled["errors"])
            )
            self.assertIn("formula", compiled["non_compromise_bonus"])
            self.assertIn("validator_statuses", compiled)
        finally:
            target.write_bytes(original)

    def test_evidence_revision_mismatch_fail_closed(self) -> None:
        from supela_cert.emergence import _changed_evidence, _hash_evidence

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            manifest = root / "plus_core" / "INTEGRITY.json"
            manifest.parent.mkdir(parents=True)
            manifest.write_text('{"files": {}}\n', encoding="utf-8")
            before = _hash_evidence([manifest], root)
            self.assertEqual(_changed_evidence(before, _hash_evidence([manifest], root)), [])
            manifest.write_text('{"files": {"a": "b"}}\n', encoding="utf-8")
            changed = _changed_evidence(before, _hash_evidence([manifest], root))
            self.assertEqual(changed, ["plus_core/INTEGRITY.json"])

    def test_k3_audit_all_four_manifests_and_hygiene_pass(self) -> None:
        audit = run_k3_audit(REPO_ROOT, strict_git_index=False)
        self.assertEqual(audit["status"], "PASS", msg=f"Errors: {audit['errors']}")
        self.assertEqual(audit["errors"], [])
        self.assertEqual(len(audit["k3_sha256"]), 64)
        self.assertTrue(audit["observed"]["doc_test_portable"])
        self.assertTrue(audit["observed"]["ci_hardened"])
        self.assertTrue(audit["observed"]["markdownlint_configured"])
        for manifest_rel in (
            "plus_core/INTEGRITY.json",
            "supela_config/INTEGRITY.json",
            "supela_bench/INTEGRITY.json",
            "supela_cert/INTEGRITY.json",
            "supela_omega/INTEGRITY.json",
        ):
            self.assertEqual(audit["observed"]["manifests"][manifest_rel]["status"], "PASS")

        strict_audit = run_k3_audit(REPO_ROOT, strict_git_index=True)
        git_idx = strict_audit["observed"]["git_index"]
        if git_idx["tracked_venv_count"] > 0 or git_idx["tracked_pycache_count"] > 0:
            self.assertEqual(strict_audit["status"], "FAIL_CLOSED")
        else:
            self.assertEqual(strict_audit["status"], "PASS")

    def test_anti_artex_active_defense_and_fast_path(self) -> None:
        clean = evaluate_anti_artex_defense(
            ArtexTelemetryEvent("legit-1", "L3_SUPERVISION", True, True, fast_path_overhead_ms=0.05)
        )
        self.assertEqual(clean["policy"], DEFENSE_POLICY)
        self.assertEqual(clean["action"], "ALLOW_FAST_PATH")
        self.assertTrue(clean["allowed"])
        self.assertEqual(clean["internal_tarpit_delay_ms"], 0)
        self.assertFalse(clean["legitimate_fast_path_impacted"])
        self.assertEqual(len(clean["forensic_k3_sha256"]), 64)

        slow_budget = evaluate_anti_artex_defense(
            ArtexTelemetryEvent("slow-1", "L3_SUPERVISION", True, True, fast_path_overhead_ms=1.2)
        )
        self.assertEqual(slow_budget["action"], "FAIL_CLOSED_REALTIME_OVERHEAD")
        self.assertFalse(slow_budget["allowed"])

        hack_back = evaluate_anti_artex_defense(
            ArtexTelemetryEvent("hb-1", "DMZ", True, True, allow_external_hack_back=True)
        )
        self.assertEqual(hack_back["action"], "POLICY_VIOLATION_HACK_BACK_FORBIDDEN")
        self.assertFalse(hack_back["allowed"])

        attacks = (
            ArtexTelemetryEvent("a1", "DMZ", True, True, requests_per_sec=90.0),
            ArtexTelemetryEvent("a2", "DMZ", True, True, auth_failures_60s=12),
            ArtexTelemetryEvent("a3", "IT", True, True, shell_exec_requested=True),
            ArtexTelemetryEvent("a4", "IT", True, True, purdue_lateral_violation=True),
            ArtexTelemetryEvent("a5", "DMZ", True, True, canary_honeytoken_touched=True),
            ArtexTelemetryEvent("a6", "IT", True, True, secret_exfil_detected=True),
        )
        for ev in attacks:
            res = evaluate_anti_artex_defense(ev)
            self.assertEqual(res["action"], "QUARANTINE_DROP_AND_INTERNAL_TARPIT")
            self.assertFalse(res["allowed"])
            self.assertTrue(res["kill_chain_neutralized"])
            self.assertFalse(res["legitimate_fast_path_impacted"])
            self.assertTrue(res["token_revoked"])
            self.assertEqual(len(res["forensic_k3_sha256"]), 64)

        for target in ("nftables", "suricata", "cilium"):
            self.assertTrue(len(render_anti_artex_rules(target)) > 40)

    def test_supela_unified_mathematical_law_all_invariants(self) -> None:
        # 1. Convergence normalisee exacte dans [0, 1] vs forme brute > 1.0
        conv = evaluate_supela_unified_law("MACRO", 0.8, 0.8, [0.0])
        self.assertEqual(conv["status"], "PASS", msg=conv["errors"])
        self.assertEqual(conv["action"], "ALLOW_SCALE_CONVERGENCE")
        self.assertEqual(conv["p_supela"], 0.8)
        self.assertEqual(conv["p_norm"], 0.8)
        self.assertEqual(conv["p_legacy_unnormalized"], 1.6)
        self.assertLessEqual(conv["p_supela"], 1.0)
        self.assertEqual(len(conv["k3_sha256"]), 64)

        # 2. Preuve anti-dilution Nano/Pico (0.00) : 1 feuille corrompue sur 1000
        diluted_attack = evaluate_supela_unified_law(
            "MACRO",
            0.9,
            0.9,
            [0.0],
            nano_leaf_deltas=[1.0] + [0.0] * 999,
        )
        self.assertEqual(diluted_attack["status"], "FAIL_CLOSED")
        self.assertEqual(diluted_attack["gamma_nano"], 0)
        self.assertEqual(diluted_attack["p_supela"], 0.0)
        self.assertEqual(diluted_attack["action"], "FAIL_CLOSED_CRYPTOGRAPHIC_SEAL_BROKEN")

        # 3. Tous les seuils d'echelle (Macro 0.10, Meso 0.20, Micro 0.30, Nano/Pico 0.00)
        self.assertEqual(
            FRACTAL_SCALE_THRESHOLDS,
            {"MACRO": 0.10, "MESO": 0.20, "MICRO": 0.30, "NANO_PICO": 0.00},
        )
        for scale_name, bound, expected_action in (
            ("MACRO", 0.10, "FREEZE_INSTITUTIONAL_AUDIT_ISO19011"),
            ("MESO", 0.20, "SUSPEND_HUMAN_ARBITRATION"),
            ("MICRO", 0.30, "FRACTAL_DESCENT_PHASE_A_TO_B"),
        ):
            ok_bound = evaluate_supela_unified_law(scale_name, 0.9, 0.9, [bound, bound])
            self.assertEqual(ok_bound["status"], "PASS", msg=ok_bound["errors"])
            over_bound = evaluate_supela_unified_law(scale_name, 0.9, 0.9, [bound + 0.01])
            self.assertEqual(over_bound["status"], "FAIL_CLOSED")
            self.assertEqual(over_bound["action"], expected_action)

        nano_ok = evaluate_supela_unified_law("Nano/Pico", 1.0, 1.0, [0.0], [0.0, 0.0])
        self.assertEqual(nano_ok["status"], "PASS")
        self.assertEqual(nano_ok["action"], "SEALED_CRYPTOGRAPHIC_ASCENT")

        nano_bad = evaluate_supela_unified_law("Nano/Pico", 1.0, 1.0, [0.001], [0.0])
        self.assertEqual(nano_bad["status"], "FAIL_CLOSED")
        self.assertEqual(nano_bad["action"], "FAIL_CLOSED_CRYPTOGRAPHIC_SEAL_BROKEN")

        # 4. Sensibilite a la dispersion (meme moyenne 0.08, ecart-type different)
        uniform = evaluate_supela_unified_law("MACRO", 0.9, 0.9, [0.08, 0.08])
        dispersed = evaluate_supela_unified_law("MACRO", 0.9, 0.9, [0.0, 0.16])
        self.assertEqual(uniform["status"], "PASS")
        self.assertEqual(dispersed["status"], "FAIL_CLOSED")
        self.assertEqual(dispersed["action"], "FREEZE_INSTITUTIONAL_AUDIT_ISO19011")

        # 5. Porte Phase 1 : P_supela < 0.50 -> retour Phase 0
        low_conv = evaluate_supela_unified_law("MACRO", 0.3, 0.3, [0.0])
        self.assertEqual(low_conv["status"], "FAIL_CLOSED")
        self.assertEqual(low_conv["action"], "RETURN_PHASE_0_CONVERGENCE_INSUFFICIENT")

        # 6. Couplage live avec les 6 emergences du depot
        live_turbs = [
            e["turbulence"] for e in compile_supela_emergences(REPO_ROOT)["emergences"]
        ]
        live_macro = evaluate_supela_unified_law("MACRO", 0.9, 0.9, live_turbs)
        live_micro = evaluate_supela_unified_law("MICRO", 0.9, 0.9, live_turbs)
        self.assertEqual(live_macro["status"], "FAIL_CLOSED")
        self.assertEqual(live_macro["action"], "FREEZE_INSTITUTIONAL_AUDIT_ISO19011")
        self.assertEqual(live_micro["status"], "PASS")
        self.assertEqual(live_micro["action"], "ALLOW_SCALE_CONVERGENCE")

        # 7. Rejets fail-closed sur entrees invalides
        for bad in (
            evaluate_supela_unified_law("UNKNOWN", 0.8, 0.8, [0.0]),
            evaluate_supela_unified_law("MACRO", 1.2, 0.8, [0.0]),
            evaluate_supela_unified_law("MACRO", float("nan"), 0.8, [0.0]),
            evaluate_supela_unified_law("MACRO", 0.8, 0.8, []),
            evaluate_supela_unified_law("MACRO", 0.8, 0.8, [-0.1]),
            evaluate_supela_unified_law("MACRO", 0.8, 0.8, [0.0], nano_leaf_deltas=[]),
        ):
            self.assertEqual(bad["status"], "FAIL_CLOSED")
            self.assertEqual(bad["action"], "FAIL_CLOSED_INVALID_INPUT")
            self.assertEqual(len(bad["k3_sha256"]), 64)


if __name__ == "__main__":
    unittest.main()
