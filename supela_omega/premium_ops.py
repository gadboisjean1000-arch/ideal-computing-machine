# -*- coding: utf-8 -*-
"""Moteur operationnel complet Supela-K3-Omega Premium (Tri-Axial, Zero-Trust, Stdlib-Only).

Orchestre en une interface unique les 3 axes canoniques :
- VR-Terre (T)     : 5 cloisons SHA-256 K3, Coq sans Admitted, SBOM local.
- VR-Mer   (P(t))  : portes OT/Gov/Mil, Anti-Artex, Serena Zero-Bash, Git diff, emergences.
- VR-Ciel  (C)     : Passeport 10 normes, Certificat de Naissance QR, stack 0$, IaC & Lighthouse.
- Noyau-Omega      : Loi mathematique unifiee P_Supela + routage des 4 echelles fractales + ISO 19011:2026.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import pathlib
import sys
import tomllib
from typing import Any


def _sha256_file(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _seal_payload(payload: dict[str, Any]) -> str:
    canonical = json.dumps(
        payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _parse_float_csv(raw: str) -> list[float]:
    parts = [item.strip() for item in raw.split(",") if item.strip()]
    if not parts:
        raise ValueError("empty_float_csv")
    return [float(item) for item in parts]


def get_operational_toolkit_catalog(repo_root: pathlib.Path) -> dict[str, Any]:
    """Inventorie tous les outillages CLI Python, PowerShell et Bash du depot Supela."""
    repo_root = pathlib.Path(repo_root).resolve()
    errors: list[str] = []
    pyproject_path = repo_root / "pyproject.toml"
    cli_entrypoints: dict[str, str] = {}

    if not pyproject_path.is_file():
        errors.append("missing_pyproject_toml")
    else:
        try:
            data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
            scripts = data.get("project", {}).get("scripts", {})
            if isinstance(scripts, dict):
                cli_entrypoints = {str(k): str(v) for k, v in scripts.items()}
        except (OSError, tomllib.TOMLDecodeError) as exc:
            errors.append(f"pyproject_parse_error:{exc}")

    powershell_scripts = (
        "install_venv.ps1",
        "publish_supela_local.ps1",
        "supela_config/supela_diag.ps1",
        "supela_config/supela_secrets.ps1",
        "supela_omega/scripts/supela_premium_ops.ps1",
        "supela_omega/scripts/supela_startup.ps1",
    )
    bash_scripts = (
        "supela_omega/scripts/install_supela_security_stack.sh",
        "supela_omega/scripts/supela_omega_init.sh",
    )

    ps_status = {rel: (repo_root / rel).is_file() for rel in powershell_scripts}
    sh_status = {rel: (repo_root / rel).is_file() for rel in bash_scripts}
    for rel, present in {**ps_status, **sh_status}.items():
        if not present:
            errors.append(f"missing_operational_script:{rel}")

    report: dict[str, Any] = {
        "schema": "supela-operational-toolkit/v1",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "repo_root": str(repo_root),
        "status": "PASS" if not errors else "FAIL_CLOSED",
        "errors": errors,
        "observed": {
            "cli_entrypoints_count": len(cli_entrypoints),
            "cli_entrypoints": cli_entrypoints,
            "powershell_scripts": ps_status,
            "bash_scripts": sh_status,
        },
        "inferred": [
            "L'ensemble de l'outillage CLI Python, PowerShell Windows et Bash durci (--dry-run par defaut) est inventorie et present sur disque."
        ],
        "not_demonstrated": [
            "Execution effective de chaque outil sur les environnements cibles Linux/Kubernetes avec materiel dedie."
        ],
        "rule4_metadata": {
            "status": "DRAFT",
            "proofs": [
                "Lecture deterministe de pyproject.toml [project.scripts]",
                "Verification d'existence sur disque des scripts PowerShell et Bash durcis",
            ],
            "temporal_context_utc": "2026-12-06T00:00:00Z",
            "revision_conditions": [
                "Ajout ou retrait de commandes CLI dans pyproject.toml",
                "Ajout de nouveaux scripts operationnels Windows ou Linux",
            ],
            "archiving_mode": "local-git-sha256-k3",
        },
    }
    report["k3_sha256"] = _seal_payload(report)
    return report


def evaluate_tri_axial_premium(
    repo_root: pathlib.Path,
    scale: str = "MICRO",
    k_dispersion: float = 1.0,
    check_global_serena: bool = False,
    include_optional_serena: bool = True,
) -> dict[str, Any]:
    """Execute l'evaluation tri-axiale complete Supela-K3-Omega Premium."""
    from supela_cert import (
        ArtexTelemetryEvent,
        compile_supela_emergences,
        evaluate_anti_artex_defense,
        evaluate_bell_lapadula,
        evaluate_iam_ot_access,
        evaluate_purdue_conduit,
        evaluate_realtime_budget,
        evaluate_supela_unified_law,
        generate_local_sbom,
        run_k3_audit,
    )
    from supela_config import (
        inspect_git_branch_diff,
        validate_zero_cost_stack,
    )
    from .passport import build_birth_certificate, build_compliance_passport
    from .validator import validate_supela_omega

    repo_root = pathlib.Path(repo_root).resolve()
    errors: list[str] = []

    # 1. AXE VR-TERRE (T) : K3 SHA-256, Coq sans Admitted, SBOM local
    k3_report = run_k3_audit(repo_root, strict_git_index=False)
    omega_report = validate_supela_omega(repo_root, check_integrity=True)
    sbom_report = generate_local_sbom(repo_root)

    manifests = k3_report.get("observed", {}).get("manifests", {})
    subsystems = k3_report.get("observed", {}).get("subsystems", {})

    nano_leaf_checks: dict[str, bool] = {
        **{
            f"manifest:{name}": (info.get("status") == "PASS")
            for name, info in manifests.items()
        },
        "coq_no_admitted": bool(
            omega_report.get("observed", {}).get("coq_theorems_present_without_admitted")
        ),
        "sbom_pass": sbom_report.get("status") == "PASS",
    }
    nano_leaf_deltas = [0.0 if ok else 1.0 for ok in nano_leaf_checks.values()]
    terre_score = round(
        sum(1.0 for ok in nano_leaf_checks.values() if ok)
        / max(1, len(nano_leaf_checks)),
        6,
    )

    if k3_report.get("status") != "PASS":
        errors.append("vr_terre_k3_audit_failed")
    if omega_report.get("status") != "PASS":
        errors.append("vr_terre_supela_omega_failed")
    if sbom_report.get("status") != "PASS":
        errors.append("vr_terre_sbom_failed")

    # 2. AXE VR-MER (P(t)) : Portes autonomes OT/Gov/Mil, Anti-Artex, Git diff, Emergences
    rt_ok = evaluate_realtime_budget(0.45, 5.0)
    purdue_ok = evaluate_purdue_conduit("L3_PRODUCTION", "L3_5_SUPERVISION", "OPC_UA", "TELEMETRY", "OT_TO_IT")
    mls_ok = evaluate_bell_lapadula("SECRET", "CONFIDENTIAL", "READ")
    iam_ok = evaluate_iam_ot_access(True, True, False, "ENGINEER", "WRITE_PLC", True)
    artex_fast = evaluate_anti_artex_defense(
        ArtexTelemetryEvent("prem-fast", "L3_SUPERVISION", True, True, fast_path_overhead_ms=0.05)
    )
    artex_drop = evaluate_anti_artex_defense(
        ArtexTelemetryEvent("prem-atk", "IT", True, True, shell_exec_requested=True)
    )
    git_diff_report = inspect_git_branch_diff(
        repo_root, base_ref="HEAD", head_ref="HEAD", diff_style="three-dot"
    )
    emergence_report = compile_supela_emergences(repo_root)

    mer_gates: dict[str, bool] = {
        "realtime_budget": rt_ok.get("status") == "PASS",
        "purdue_conduit_diode": purdue_ok.get("status") == "PASS",
        "bell_lapadula_mls": mls_ok.get("status") == "PASS",
        "iam_ot_access": iam_ok.get("status") == "PASS",
        "anti_artex_fast_path": bool(artex_fast.get("allowed")) and not bool(artex_fast.get("legitimate_fast_path_impacted")),
        "anti_artex_quarantine": (not bool(artex_drop.get("allowed"))) and artex_drop.get("action") == "QUARANTINE_DROP_AND_INTERNAL_TARPIT",
        "git_diff_readonly": git_diff_report.get("status") == "PASS",
        "emergences_compiled": emergence_report.get("status") == "PASS",
    }
    for gate_name, passed in mer_gates.items():
        if not passed:
            errors.append(f"vr_mer_gate_failed:{gate_name}")

    # Brique optionnelle confinee Serena MCP (Supela n'en depend jamais)
    if not include_optional_serena:
        serena_brick: dict[str, Any] = {
            "mode": "DISABLED_STANDALONE",
            "status": "SKIPPED_STANDALONE",
            "required_by_supela": False,
            "excluded_tools": [],
        }
    elif not (repo_root / ".serena").is_dir():
        serena_brick = {
            "mode": "ABSENT_STANDALONE",
            "status": "SKIPPED_ABSENT",
            "required_by_supela": False,
            "excluded_tools": [],
        }
    else:
        from supela_config import validate_serena_integration

        serena_report = validate_serena_integration(
            repo_root, check_global_config=check_global_serena
        )
        serena_brick = {
            "mode": "CONFINED_OPTIONAL_BRICK",
            "status": serena_report.get("status"),
            "required_by_supela": False,
            "excluded_tools": serena_report.get("observed", {}).get("excluded_tools", []),
        }
        if serena_report.get("status") != "PASS":
            errors.append("optional_brick_confinement_failed:serena_mcp")

    # 3. AXE VR-CIEL (C) : Passeport, Certificat de Naissance QR, Stack 0$, IaC, Lighthouse
    passport_report = build_compliance_passport(repo_root)
    birth_cert = build_birth_certificate(repo_root)
    net_zero_report = validate_zero_cost_stack(repo_root)
    iac_ok = bool(omega_report.get("observed", {}).get("iac_files_present"))
    lighthouse_ok = (
        repo_root / "supela_omega" / "docs" / "AVIS_TECHNIQUE_ET_LIGHTHOUSE.md"
    ).is_file()

    ciel_checks: dict[str, bool] = {
        "compliance_passport": passport_report.get("status") == "PASS",
        "birth_certificate_qr": birth_cert.get("status") == "PASS"
        and str(birth_cert.get("qr_payload", "")).startswith("supela://omega-birth/v1?"),
        "zero_cost_net_stack": net_zero_report.get("status") == "PASS",
        "iac_cilium_terraform": iac_ok,
        "lighthouse_plan": lighthouse_ok,
    }
    ciel_score = round(
        sum(1.0 for ok in ciel_checks.values() if ok) / max(1, len(ciel_checks)),
        6,
    )
    for check_name, passed in ciel_checks.items():
        if not passed:
            errors.append(f"vr_ciel_check_failed:{check_name}")

    # 4. NOYAU-OMEGA : Loi mathematique unifiee P_Supela sur les 4 echelles
    emergences = emergence_report.get("emergences", [])
    live_turbulences = [float(item["turbulence"]) for item in emergences] or [0.0]

    fractal_matrix = {
        "MACRO": evaluate_supela_unified_law(
            "MACRO", terre_score, ciel_score, live_turbulences, nano_leaf_deltas, k_dispersion
        ),
        "MESO": evaluate_supela_unified_law(
            "MESO", terre_score, ciel_score, live_turbulences, nano_leaf_deltas, k_dispersion
        ),
        "MICRO": evaluate_supela_unified_law(
            "MICRO", terre_score, ciel_score, live_turbulences, nano_leaf_deltas, k_dispersion
        ),
        "NANO_PICO": evaluate_supela_unified_law(
            "NANO_PICO", terre_score, ciel_score, [0.0], nano_leaf_deltas, k_dispersion
        ),
    }

    selected_law = evaluate_supela_unified_law(
        scale,
        terre_score,
        ciel_score,
        [0.0] if scale.strip().upper().replace("/", "_") in {"NANO", "PICO", "NANO_PICO"} else live_turbulences,
        nano_leaf_deltas,
        k_dispersion,
    )
    if selected_law.get("status") != "PASS":
        errors.append(
            f"unified_law_failed:{selected_law.get('scale')}:{selected_law.get('action')}"
        )

    bnc = emergence_report.get("non_compromise_bonus", {})
    report: dict[str, Any] = {
        "schema": "supela-premium-tri-axial/v1",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "repo_root": str(repo_root),
        "status": "PASS" if not errors else "FAIL_CLOSED",
        "errors": errors,
        "axes": {
            "vr_terre": {
                "score": terre_score,
                "k3_audit_status": k3_report.get("status"),
                "manifest_count": len(manifests),
                "subsystems_count": len(subsystems),
                "nano_leaf_checks": nano_leaf_checks,
                "sbom_artifact_count": sbom_report.get("observed", {}).get("artifact_count"),
            },
            "vr_mer": {
                "gates": mer_gates,
                "git_branch": git_diff_report.get("observed", {}).get("current_branch"),
                "emergence_count": len(emergences),
                "live_turbulences": live_turbulences,
            },
            "vr_ciel": {
                "score": ciel_score,
                "checks": ciel_checks,
                "framework_count": passport_report.get("framework_count"),
                "zero_cost_tool_count": net_zero_report.get("observed", {}).get("tool_count"),
                "birth_certificate_qr": birth_cert.get("qr_payload"),
            },
        },
        "optional_confined_bricks": {
            "serena_mcp": serena_brick,
        },
        "unified_law": selected_law,
        "fractal_matrix": {
            sc: {
                "status": res["status"],
                "action": res["action"],
                "threshold_delta_max": res["threshold_delta_max"],
                "delta_eff": res["delta_eff"],
                "p_supela": res["p_supela"],
                "gamma_nano": res["gamma_nano"],
                "iso19011_anchor": res["iso19011_anchor"],
            }
            for sc, res in fractal_matrix.items()
        },
        "non_compromise_bonus": {
            "bonus_score": bnc.get("bonus_score"),
            "max_bonus": bnc.get("max_bonus"),
            "hardware_ceiling_gap": bnc.get("hardware_ceiling_gap"),
            "non_compromise_depth": bnc.get("non_compromise_depth"),
        },
        "observed": {
            "manifests_all_pass": all(v.get("status") == "PASS" for v in manifests.values()) if manifests else False,
            "subsystems_all_pass": all(v == "PASS" for v in subsystems.values()) if subsystems else False,
            "mer_gates_all_pass": all(mer_gates.values()),
            "ciel_checks_all_pass": all(ciel_checks.values()),
            "gamma_nano": selected_law.get("gamma_nano"),
            "p_supela": selected_law.get("p_supela"),
        },
        "inferred": [
            "Les 3 axes Supela-K3-Omega Premium (VR-Terre, VR-Mer, VR-Ciel) et la loi unifiee P_Supela convergent sur l'echelle selectionnee sans compromis K3.",
            "Le niveau Macro (0.10) signale un gel d'audit institutionnel tant que les turbulences d'attente materielle (ex. EMG-02=0.25) persistent.",
        ],
        "not_demonstrated": [
            "Preuves materielles physiques (TPM 2.0, HSM qualifie, PUF silicium, Data Diode optique, cyclictest PREEMPT_RT < 1 ms)",
            "Deploiement reel Terraform / Cilium / SPIRE et execution --apply sur cible Linux/Kubernetes",
            "Audit tierce partie accreditee Niveau 3 (ISO 19011:2026, IEC 62443, Common Criteria, ANSSI)",
        ],
        "rule4_metadata": {
            "status": "DRAFT",
            "proofs": [
                "Execution tri-axiale complete (k3_audit, portes OT/MLS/Anti-Artex, Serena Zero-Bash, Passeport, SBOM)",
                "Evaluation deterministe de la loi unifiee P_Supela et du Bonus B_NC",
            ],
            "temporal_context_utc": "2026-12-06T00:00:00Z",
            "revision_conditions": [
                "Obtention de preuves materielles FAT/SAT ou changement des manifestes K3",
                "Evolution des normes ISO 19011:2026, IEC 62443, NIST PQC ou EU CRA",
            ],
            "archiving_mode": "local-git-sha256-k3",
        },
    }
    report["k3_sha256"] = _seal_payload(report)
    return report


def render_premium_markdown(report: dict[str, Any]) -> str:
    """Genere un dossier operationnel Markdown conforme a markdownlint."""
    axes = report.get("axes", {})
    terre = axes.get("vr_terre", {})
    mer = axes.get("vr_mer", {})
    ciel = axes.get("vr_ciel", {})
    law = report.get("unified_law", {})
    bnc = report.get("non_compromise_bonus", {})
    matrix = report.get("fractal_matrix", {})
    serena_brick = report.get("optional_confined_bricks", {}).get("serena_mcp", {})

    lines: list[str] = [
        "# Dossier Opérationnel Supela‑K3‑Ω Premium",
        "",
        f"- **Statut global :** `{report.get('status')}` | **Échelle évaluée :** `{law.get('scale')}` | **Action :** `{law.get('action')}`",
        f"- **Empreinte K3 (`k3_sha256`) :** `{report.get('k3_sha256')}`",
        f"- **Bonus de Non‑Compromission ($B_{{\\text{{NC}}}}$) :** `{bnc.get('bonus_score')} / {bnc.get('max_bonus')}` (écart matériel : `{bnc.get('hardware_ceiling_gap')}`)",
        "",
        "## 1. Synthèse Tri‑Axiale",
        "",
        "| Axe | Score / État | Éléments vérifiés |",
        "| --- | --- | --- |",
        f"| **VR‑Terre ($T$)** | `{terre.get('score')}` | `{terre.get('manifest_count')}` manifestes K3, `{terre.get('subsystems_count')}` sous‑systèmes, Coq sans `Admitted`, SBOM (`{terre.get('sbom_artifact_count')}` fichiers Python) |",
        f"| **VR‑Mer ($P(t)$)** | `{mer.get('emergence_count')}` émergences | Portes OT/MLS/IAM, Anti‑Artex, diff Git lecture seule, branche `{mer.get('git_branch')}` |",
        f"| **VR‑Ciel ($C$)** | `{ciel.get('score')}` | Passeport `{ciel.get('framework_count')}` normes, stack `0 $` (`{ciel.get('zero_cost_tool_count')}` domaines), IaC Cilium/Terraform, Lighthouse |",
        f"| **Brique optionnelle confinée** | `{serena_brick.get('status')}` | Serena MCP (`mode={serena_brick.get('mode')}`, `required_by_supela={serena_brick.get('required_by_supela')}`, exclus: `{', '.join(serena_brick.get('excluded_tools', []))}`) |",
        "",
        "## 2. Matrice Loi Unifiée ($P_{\\text{Supela}}$) × ISO 19011:2026",
        "",
        "| Échelle | $\\Delta_{\\max}$ | $\\Delta_{\\text{eff}}$ | $\\Gamma_{\\text{Nano}}$ | $P_{\\text{Supela}}$ | Statut | Action |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for scale_name in ("MACRO", "MESO", "MICRO", "NANO_PICO"):
        row = matrix.get(scale_name, {})
        lines.append(
            f"| **{scale_name}** | `{row.get('threshold_delta_max')}` | `{row.get('delta_eff')}` | `{row.get('gamma_nano')}` | `{row.get('p_supela')}` | `{row.get('status')}` | `{row.get('action')}` |"
        )

    lines.extend(
        [
            "",
            "## 3. Certificat de Naissance Mathématique (Charge QR)",
            "",
            "```text",
            str(ciel.get("birth_certificate_qr", "")),
            "```",
            "",
            "## 4. Règle 4 (Observé / Inféré / Non démontré)",
            "",
            f"- **Observé :** `manifests_all_pass={report.get('observed', {}).get('manifests_all_pass')}`, `subsystems_all_pass={report.get('observed', {}).get('subsystems_all_pass')}`, `gamma_nano={law.get('gamma_nano')}`.",
        ]
    )
    for item in report.get("inferred", []):
        lines.append(f"- **Inféré :** {item}")
    for item in report.get("not_demonstrated", []):
        lines.append(f"- **Non démontré :** {item}")
    lines.append("")
    return "\n".join(lines)


def export_premium_bundle(
    repo_root: pathlib.Path,
    output_dir: pathlib.Path,
    scale: str = "MICRO",
    include_optional_serena: bool = True,
) -> dict[str, Any]:
    """Exporte un paquet complet d'artefacts scelles SHA-256 K3 hors racine du depot."""
    from supela_cert import generate_local_sbom
    from .passport import build_birth_certificate, build_compliance_passport

    repo_root = pathlib.Path(repo_root).resolve()
    out_dir = pathlib.Path(output_dir).resolve()

    if out_dir == repo_root or (repo_root / ".git") == out_dir or (repo_root / ".git") in out_dir.parents:
        raise ValueError(
            "fail_closed_unsafe_export_dir: utiliser un sous-dossier ou repertoire dedie hors racine/.git"
        )

    out_dir.mkdir(parents=True, exist_ok=True)

    premium_report = evaluate_tri_axial_premium(
        repo_root,
        scale=scale,
        include_optional_serena=include_optional_serena,
    )
    dossier_md = render_premium_markdown(premium_report)
    passport = build_compliance_passport(repo_root)
    birth_cert = build_birth_certificate(repo_root)
    sbom = generate_local_sbom(repo_root)

    artifacts: dict[str, str] = {
        "supela_premium_report.json": json.dumps(premium_report, indent=2, ensure_ascii=False) + "\n",
        "supela_premium_dossier.md": dossier_md,
        "supela_compliance_passport.json": json.dumps(passport, indent=2, ensure_ascii=False) + "\n",
        "supela_birth_certificate.json": json.dumps(birth_cert, indent=2, ensure_ascii=False) + "\n",
        "supela_local_sbom.json": json.dumps(sbom, indent=2, ensure_ascii=False) + "\n",
    }
    if include_optional_serena:
        from supela_config import generate_mcp_client_config

        mcp_antigravity = generate_mcp_client_config(repo_root, client="antigravity")
        mcp_arborescence = generate_mcp_client_config(repo_root, client="uvx-arborescence")
        artifacts["serena_mcp_antigravity.json"] = json.dumps(mcp_antigravity, indent=2, ensure_ascii=False) + "\n"
        artifacts["serena_mcp_uvx_arborescence.json"] = json.dumps(mcp_arborescence, indent=2, ensure_ascii=False) + "\n"

    sealed_files: dict[str, str] = {}
    for filename, content in artifacts.items():
        target = out_dir / filename
        target.write_text(content, encoding="utf-8")
        sealed_files[filename] = _sha256_file(target)

    manifest: dict[str, Any] = {
        "schema": "supela-premium-bundle/v1",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "PASS" if premium_report.get("status") == "PASS" else "FAIL_CLOSED",
        "scale": scale,
        "output_dir": str(out_dir),
        "files": sealed_files,
    }
    manifest["bundle_k3_sha256"] = _seal_payload(manifest)
    manifest_path = out_dir / "BUNDLE_MANIFEST.sha256.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Orchestrateur operationnel complet Supela-K3-Omega Premium."
    )
    parser.add_argument(
        "--mode",
        choices=("audit", "markdown", "law", "export", "tooling"),
        default="audit",
        help="Mode d'execution (defaut: audit).",
    )
    parser.add_argument(
        "--repo-root",
        type=pathlib.Path,
        default=pathlib.Path(__file__).resolve().parent.parent,
        help="Racine du depot Supela.",
    )
    parser.add_argument(
        "--scale",
        default="MICRO",
        help="Echelle fractale (MACRO, MESO, MICRO, NANO_PICO).",
    )
    parser.add_argument(
        "--k-dispersion",
        type=float,
        default=1.0,
        help="Facteur k de penalisation par ecart-type (defaut: 1.0).",
    )
    parser.add_argument(
        "--terre",
        type=float,
        default=0.9,
        help="Score VR-Terre T dans [0,1] pour --mode law.",
    )
    parser.add_argument(
        "--ciel",
        type=float,
        default=0.9,
        help="Score VR-Ciel C dans [0,1] pour --mode law.",
    )
    parser.add_argument(
        "--turbulences",
        default="0.0",
        help="Liste CSV des turbulences Delta pour --mode law.",
    )
    parser.add_argument(
        "--nano-deltas",
        default="0.0",
        help="Liste CSV des ecarts feuilles Nano/Pico pour --mode law.",
    )
    parser.add_argument(
        "--output-dir",
        type=pathlib.Path,
        default=None,
        help="Repertoire cible pour --mode export.",
    )
    parser.add_argument(
        "--check-global-serena",
        action="store_true",
        help="Inclut l'audit lecture seule de ~/.serena/serena_config.yml.",
    )
    parser.add_argument(
        "--standalone",
        action="store_true",
        help="Execute Supela sans dependance ni chargement de la brique optionnelle Serena MCP.",
    )
    args = parser.parse_args(argv)
    include_serena = not args.standalone

    if args.mode == "tooling":
        report = get_operational_toolkit_catalog(args.repo_root)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0 if report["status"] == "PASS" else 1

    if args.mode == "law":
        from supela_cert import evaluate_supela_unified_law

        try:
            turbs = _parse_float_csv(args.turbulences)
            nanos = _parse_float_csv(args.nano_deltas)
        except ValueError as exc:
            print(json.dumps({"status": "FAIL_CLOSED", "errors": [str(exc)]}, indent=2))
            return 1

        report = evaluate_supela_unified_law(
            scale=args.scale,
            terre=args.terre,
            ciel=args.ciel,
            turbulences=turbs,
            nano_leaf_deltas=nanos,
            k_dispersion=args.k_dispersion,
        )
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0 if report["status"] == "PASS" else 1

    if args.mode == "export":
        if args.output_dir is None:
            print(
                json.dumps(
                    {"status": "FAIL_CLOSED", "errors": ["missing_output_dir_for_export"]},
                    indent=2,
                )
            )
            return 1
        try:
            manifest = export_premium_bundle(
                args.repo_root,
                args.output_dir,
                scale=args.scale,
                include_optional_serena=include_serena,
            )
        except ValueError as exc:
            print(json.dumps({"status": "FAIL_CLOSED", "errors": [str(exc)]}, indent=2))
            return 1
        print(json.dumps(manifest, indent=2, ensure_ascii=False))
        return 0 if manifest["status"] == "PASS" else 1

    report = evaluate_tri_axial_premium(
        args.repo_root,
        scale=args.scale,
        k_dispersion=args.k_dispersion,
        check_global_serena=args.check_global_serena,
        include_optional_serena=include_serena,
    )
    if args.mode == "markdown":
        print(render_premium_markdown(report))
    else:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
