# -*- coding: utf-8 -*-
"""Formule du Bonus de Non-Compromission (B_NC) et compilateur d'emergences Supela-K3-Omega.

Nouvelle formule bornee et sans compensation entre dimensions, independante des equations
canoniques du Document_Maitre.md :

    B_NC = Gamma_K3 * B_max * D_NC * ((1 + eta * S_em) / (1 + eta))

ou :
- Gamma_K3 in {0, 1} : produit strict des portes hard fail-closed.
- D_NC in [0, 1]     : moyenne geometrique des K dimensions de non-compromission.
- S_em in [0, 1]     : synergie d'emergence amortie par la turbulence moyenne et sa dispersion.
"""

from __future__ import annotations

import argparse
import ast
import datetime
import hashlib
import io
import json
import math
import pathlib
import tokenize
import tomllib
from typing import Any, Mapping, Sequence

from supela_bench.validator import validate_bench
from supela_config.validator import validate_supela_config
from supela_omega.validator import validate_supela_omega

from .gates import generate_local_sbom
from .validator import validate_supela_cert


def _is_real_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _seal_payload(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _sha256_file(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _verify_manifest_integrity(
    repo_root: pathlib.Path, manifest_rel: str
) -> tuple[bool, dict[str, Any]]:
    manifest_path = repo_root / manifest_rel
    if not manifest_path.is_file():
        return False, {"manifest": manifest_rel, "error": "missing_manifest"}
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return False, {"manifest": manifest_rel, "error": f"invalid_json:{exc}"}

    files = manifest.get("files")
    if not isinstance(files, dict) or not files:
        return False, {"manifest": manifest_rel, "error": "empty_files"}

    missing: list[str] = []
    mismatched: list[str] = []
    for rel_path, expected_hash in files.items():
        target = repo_root / rel_path
        if not target.is_file():
            missing.append(rel_path)
            continue
        if _sha256_file(target) != expected_hash:
            mismatched.append(rel_path)

    ok = (not missing) and (not mismatched)
    return ok, {
        "manifest": manifest_rel,
        "file_count": len(files),
        "missing": missing,
        "mismatched": mismatched,
    }


def compute_non_compromise_bonus(
    hard_gates: Mapping[str, bool],
    dimensions: Mapping[str, float],
    emergences: Sequence[Mapping[str, Any]],
    max_bonus: float = 20.0,
    eta: float = 0.5,
) -> dict[str, Any]:
    """Calcule le Bonus de Non-Compromission (B_NC) en mode fail-closed et sans compensation."""
    errors: list[str] = []

    if not _is_real_number(max_bonus) or float(max_bonus) <= 0.0:
        errors.append("invalid_max_bonus_must_be_positive_finite")
    if not _is_real_number(eta) or float(eta) < 0.0:
        errors.append("invalid_eta_must_be_non_negative_finite")

    compromised_gates: list[str] = []
    if not isinstance(hard_gates, Mapping) or not hard_gates:
        errors.append("hard_gates_empty")
    else:
        for gate_name, gate_ok in hard_gates.items():
            if not isinstance(gate_ok, bool):
                errors.append(f"hard_gate_not_bool:{gate_name}")
            elif not gate_ok:
                compromised_gates.append(str(gate_name))

    zero_dimensions: list[str] = []
    dim_values: list[float] = []
    if not isinstance(dimensions, Mapping) or not dimensions:
        errors.append("dimensions_empty")
    else:
        for dim_name, raw_val in dimensions.items():
            if not _is_real_number(raw_val):
                errors.append(f"dimension_non_finite:{dim_name}")
                continue
            val = float(raw_val)
            if val < 0.0 or val > 1.0:
                errors.append(f"dimension_out_of_unit_interval:{dim_name}={val}")
                continue
            if val == 0.0:
                zero_dimensions.append(str(dim_name))
            dim_values.append(val)

    em_weights: list[float] = []
    em_scores: list[float] = []
    em_turbulences: list[float] = []
    if (
        not isinstance(emergences, Sequence)
        or isinstance(emergences, (str, bytes))
        or not emergences
    ):
        errors.append("emergences_empty")
    else:
        for idx, item in enumerate(emergences):
            if not isinstance(item, Mapping):
                errors.append(f"emergence_not_mapping:{idx}")
                continue
            em_id = str(item.get("id", f"idx_{idx}"))
            w_raw = item.get("weight")
            s_raw = item.get("score")
            t_raw = item.get("turbulence")

            if not _is_real_number(w_raw) or float(w_raw) <= 0.0:
                errors.append(f"emergence_invalid_weight:{em_id}={w_raw}")
                continue
            if not _is_real_number(s_raw) or float(s_raw) < 0.0 or float(s_raw) > 1.0:
                errors.append(f"emergence_invalid_score:{em_id}={s_raw}")
                continue
            if not _is_real_number(t_raw) or float(t_raw) < 0.0:
                errors.append(f"emergence_invalid_turbulence:{em_id}={t_raw}")
                continue

            em_weights.append(float(w_raw))
            em_scores.append(float(s_raw))
            em_turbulences.append(float(t_raw))

    if errors:
        result: dict[str, Any] = {
            "status": "FAIL_CLOSED",
            "errors": errors,
            "formula": "B_NC = Gamma_K3 * B_max * (prod d_k)^(1/K) * (1 + eta * S_em) / (1 + eta)",
            "gamma_k3": 0,
            "compromised_gates": compromised_gates,
            "zero_dimensions": zero_dimensions,
            "non_compromise_depth": 0.0,
            "mean_turbulence": 0.0,
            "std_turbulence": 0.0,
            "emergence_synergy": 0.0,
            "bonus_score": 0.0,
            "max_bonus": max_bonus,
            "normalized_bonus": 0.0,
            "hardware_ceiling_gap": float(max_bonus) if _is_real_number(max_bonus) else 0.0,
            "observed": {
                "hard_gates": dict(hard_gates) if isinstance(hard_gates, Mapping) else {},
                "dimensions": dict(dimensions) if isinstance(dimensions, Mapping) else {},
            },
            "inferred": [],
            "not_demonstrated": [
                "Calcul bloque en mode fail-closed suite a des entrees invalides."
            ],
        }
        result["k3_sha256"] = _seal_payload(result)
        return result

    gamma_k3 = 1 if not compromised_gates else 0

    if zero_dimensions:
        d_nc = 0.0
    else:
        d_nc = math.exp(sum(math.log(v) for v in dim_values) / len(dim_values))

    total_w = sum(em_weights)
    weighted_score = sum((w / total_w) * s for w, s in zip(em_weights, em_scores))
    mean_delta = sum(em_turbulences) / len(em_turbulences)
    var_delta = sum((d - mean_delta) ** 2 for d in em_turbulences) / len(em_turbulences)
    std_delta = math.sqrt(var_delta) if var_delta > 0.0 else 0.0

    s_em = weighted_score / (1.0 + mean_delta + std_delta)
    eta_f = float(eta)
    max_b_f = float(max_bonus)
    normalized_bonus = float(gamma_k3) * d_nc * ((1.0 + eta_f * s_em) / (1.0 + eta_f))
    bonus_score = round(max_b_f * normalized_bonus, 6)
    hardware_ceiling_gap = round(max_b_f - bonus_score, 6)

    status = "PASS" if (gamma_k3 == 1 and d_nc > 0.0) else "FAIL_CLOSED"
    not_demo = [
        "La fraction hardware_ceiling_gap reste verrouillee tant que les preuves materielles (TPM/HSM/Data Diode) et Niveau 3 ne sont pas produites."
    ]
    if compromised_gates:
        not_demo.append(
            f"Portes hard compromises annulant le bonus : {', '.join(compromised_gates)}"
        )
    if zero_dimensions:
        not_demo.append(
            f"Dimensions nulles annulant le facteur geometrique : {', '.join(zero_dimensions)}"
        )

    result = {
        "status": status,
        "errors": [],
        "formula": "B_NC = Gamma_K3 * B_max * (prod d_k)^(1/K) * (1 + eta * S_em) / (1 + eta)",
        "gamma_k3": gamma_k3,
        "compromised_gates": compromised_gates,
        "zero_dimensions": zero_dimensions,
        "non_compromise_depth": round(d_nc, 6),
        "mean_turbulence": round(mean_delta, 6),
        "std_turbulence": round(std_delta, 6),
        "emergence_synergy": round(s_em, 6),
        "bonus_score": bonus_score,
        "max_bonus": max_b_f,
        "normalized_bonus": round(normalized_bonus, 6),
        "hardware_ceiling_gap": hardware_ceiling_gap,
        "observed": {
            "hard_gates": dict(hard_gates),
            "dimensions": dict(dimensions),
            "emergence_count": len(em_scores),
            "eta": eta_f,
        },
        "inferred": [
            "Toute compromission d'une porte hard ou mise a zero d'une dimension annule B_NC sans compensation possible."
        ],
        "not_demonstrated": not_demo,
    }
    result["k3_sha256"] = _seal_payload(result)
    return result


_EVIDENCE_MANIFESTS: tuple[str, ...] = (
    "plus_core/INTEGRITY.json",
    "supela_config/INTEGRITY.json",
    "supela_bench/INTEGRITY.json",
    "supela_cert/INTEGRITY.json",
    "supela_omega/INTEGRITY.json",
)


def _decode_python_source(source: bytes) -> str | None:
    """Decode source bytes using Python's encoding cookie and UTF-8 BOM rules."""
    try:
        encoding, _ = tokenize.detect_encoding(io.BytesIO(source).readline)
        return source.decode(encoding)
    except (SyntaxError, LookupError, UnicodeError):
        return None


def _parse_python_bytes(path: pathlib.Path, source: bytes) -> ast.AST | None:
    """Parse one in-memory snapshot. The source is never executed."""
    text = _decode_python_source(source)
    if text is None:
        return None
    try:
        return ast.parse(text, filename=str(path))
    except SyntaxError:
        return None


def _assignment_is_true(node: ast.stmt, name: str) -> bool:
    value: ast.expr | None = None
    targets: list[ast.expr] = []
    if isinstance(node, ast.Assign):
        value = node.value
        targets = list(node.targets)
    elif isinstance(node, ast.AnnAssign):
        value = node.value
        targets = [node.target]
    if not isinstance(value, ast.Constant) or value.value is not True:
        return False
    return any(isinstance(target, ast.Name) and target.id == name for target in targets)


def _module_assigns_true(tree: ast.AST, name: str) -> bool:
    """True only for a module-level ``name = True``. Nested assignments do not count."""
    if not isinstance(tree, ast.Module):
        return False
    return any(_assignment_is_true(node, name) for node in tree.body)


def _is_docstring(stmt: ast.stmt) -> bool:
    return (
        isinstance(stmt, ast.Expr)
        and isinstance(stmt.value, ast.Constant)
        and isinstance(stmt.value.value, str)
    )


def _is_ellipsis(stmt: ast.stmt) -> bool:
    if not isinstance(stmt, ast.Expr):
        return False
    value = stmt.value
    if isinstance(value, ast.Constant):
        return value.value is Ellipsis
    return isinstance(value, ast.Ellipsis)


def _is_not_implemented_raise(stmt: ast.stmt) -> bool:
    if not isinstance(stmt, ast.Raise) or stmt.exc is None:
        return False
    exc = stmt.exc
    if isinstance(exc, ast.Call):
        exc = exc.func
    if isinstance(exc, ast.Name):
        return exc.id == "NotImplementedError"
    return isinstance(exc, ast.Attribute) and exc.attr == "NotImplementedError"


def _is_return_none(stmt: ast.stmt) -> bool:
    return isinstance(stmt, ast.Return) and (
        stmt.value is None or (isinstance(stmt.value, ast.Constant) and stmt.value.value is None)
    )


def _compound_statements(stmt: ast.stmt) -> list[ast.stmt] | None:
    if isinstance(stmt, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith)):
        return list(stmt.body) + list(stmt.orelse)
    if isinstance(stmt, ast.Try):
        parts = list(stmt.body) + list(stmt.orelse) + list(stmt.finalbody)
        for handler in stmt.handlers:
            parts.extend(handler.body)
        return parts
    if isinstance(stmt, ast.Match):
        parts: list[ast.stmt] = []
        for case in stmt.cases:
            parts.extend(case.body)
        return parts
    return None


def _statement_is_placeholder(stmt: ast.stmt) -> bool:
    if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return not _definition_is_real(stmt)
    compound = _compound_statements(stmt)
    if compound is not None:
        return all(_statement_is_placeholder(child) for child in compound) if compound else True
    return (
        isinstance(stmt, ast.Pass)
        or _is_docstring(stmt)
        or _is_ellipsis(stmt)
        or _is_not_implemented_raise(stmt)
        or _is_return_none(stmt)
    )


def _definition_is_real(node: ast.AST) -> bool:
    """True when a function or class body does more than document a placeholder."""
    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return False
    statements = list(node.body)
    if statements and _is_docstring(statements[0]):
        statements = statements[1:]
    if isinstance(node, ast.ClassDef):
        for stmt in statements:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)) and _definition_is_real(stmt):
                return True
            if not isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)) and not _statement_is_placeholder(stmt):
                return True
        return False
    return any(not _statement_is_placeholder(stmt) for stmt in statements)


def _module_has_real_definition(tree: ast.AST) -> bool:
    if not isinstance(tree, ast.Module):
        return False
    return any(_definition_is_real(node) for node in tree.body)


def _read_bytes(path: pathlib.Path) -> bytes | None:
    try:
        return path.read_bytes()
    except OSError:
        return None


def _nena_package(repo_root: pathlib.Path) -> pathlib.Path:
    return repo_root / "nena_v0_4_0" / "nena_core"


def _nena_sources(repo_root: pathlib.Path) -> list[pathlib.Path]:
    package = _nena_package(repo_root)
    if not package.is_dir():
        return []
    return sorted(path for path in package.rglob("*.py") if "__pycache__" not in path.parts)


def _test_imports_nena(tree: ast.AST) -> bool:
    """True when the test module imports nena_core. Comments and string literals do not count."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            if any(
                alias.name == "nena_core" or alias.name.startswith("nena_core.")
                for alias in node.names
            ):
                return True
        elif isinstance(node, ast.ImportFrom) and node.module:
            if node.module == "nena_core" or node.module.startswith("nena_core."):
                return True
    return False


def _tests_reference_nena(repo_root: pathlib.Path) -> bool:
    """If test modules exist, one must import nena_core. No tests means this check is skipped."""
    tests_dir = repo_root / "tests"
    if not tests_dir.is_dir():
        return True
    test_files = sorted(
        path for path in tests_dir.rglob("test_*.py") if "__pycache__" not in path.parts
    )
    if not test_files:
        return True
    for path in test_files:
        source = _read_bytes(path)
        if source is None:
            continue
        tree = _parse_python_bytes(path, source)
        if tree is not None and _test_imports_nena(tree):
            return True
    return False


def _nena_implementation_present(repo_root: pathlib.Path) -> bool:
    """True only from static source evidence. Repository code is not executed.

    A real implementation is a non-``__init__`` module with a function or class
    whose body is not only a docstring, ``pass``, ``...`` or ``raise NotImplementedError``.
    ``STUB = True`` or ``NOT_IMPLEMENTED = True`` forces False. A self-declared
    ``NENA_IMPLEMENTATION_PRESENT`` flag is ignored. Relative imports are syntax
    only and do not have to be loaded.
    """
    package = _nena_package(repo_root)
    init_path = package / "__init__.py"
    if not init_path.is_file():
        return False
    sources = _nena_sources(repo_root)
    for path in sources:
        source = _read_bytes(path)
        if source is None:
            return False
        tree = _parse_python_bytes(path, source)
        if tree is None:
            return False
        if _module_assigns_true(tree, "STUB") or _module_assigns_true(tree, "NOT_IMPLEMENTED"):
            return False
    real_module = False
    for path in sources:
        if path.name == "__init__.py":
            continue
        source = _read_bytes(path)
        if source is None:
            continue
        tree = _parse_python_bytes(path, source)
        if tree is not None and _module_has_real_definition(tree):
            real_module = True
            break
    if not real_module:
        return False
    return _tests_reference_nena(repo_root)


def _manifest_listed_files(repo_root: pathlib.Path) -> list[pathlib.Path]:
    listed: list[pathlib.Path] = []
    for rel in _EVIDENCE_MANIFESTS:
        manifest = repo_root / rel
        listed.append(manifest)
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            continue
        files = data.get("files")
        if not isinstance(files, dict):
            continue
        for name in files:
            if isinstance(name, str) and name:
                listed.append(repo_root / name)
    return listed


def _evidence_paths(repo_root: pathlib.Path) -> list[pathlib.Path]:
    """Files whose bytes the compilation treats as evidence."""
    paths = _manifest_listed_files(repo_root)
    paths.append(repo_root / "pyproject.toml")
    for rel in (
        "core/__init__.py",
        "plus_core/__init__.py",
        "supela_config/__init__.py",
        "supela_bench/__init__.py",
        "supela_cert/__init__.py",
        "supela_omega/__init__.py",
    ):
        paths.append(repo_root / rel)
    paths.extend(_nena_sources(repo_root))
    tests_dir = repo_root / "tests"
    if tests_dir.is_dir():
        paths.extend(
            sorted(path for path in tests_dir.rglob("test_*.py") if "__pycache__" not in path.parts)
        )
    unique: list[pathlib.Path] = []
    seen: set[str] = set()
    for path in paths:
        key = path.as_posix()
        if key not in seen:
            seen.add(key)
            unique.append(path)
    return unique


class _EvidenceUnreadable(Exception):
    def __init__(self, rel: str) -> None:
        self.rel = rel
        super().__init__(rel)


def _hash_evidence(paths: Sequence[pathlib.Path], repo_root: pathlib.Path) -> dict[str, str | None]:
    snapshot: dict[str, str | None] = {}
    root = repo_root.resolve()
    for path in paths:
        try:
            rel = path.resolve().relative_to(root).as_posix()
        except ValueError:
            rel = path.as_posix()
        if not path.is_file():
            snapshot[rel] = None
            continue
        try:
            snapshot[rel] = _sha256_file(path)
        except OSError as exc:
            raise _EvidenceUnreadable(rel) from exc
    return snapshot


def _changed_evidence(
    before: Mapping[str, str | None],
    after: Mapping[str, str | None],
) -> list[str]:
    changed = [rel for rel, digest in before.items() if after.get(rel) != digest]
    changed.extend(rel for rel in after if rel not in before)
    return sorted(set(changed))


def compile_supela_emergences(
    repo_root: pathlib.Path,
    max_bonus: float = 20.0,
    eta: float = 0.5,
) -> dict[str, Any]:
    """Compile les emergences inter-modules du depot Supela et calcule B_NC sur l'etat observe."""
    repo_root = pathlib.Path(repo_root).resolve()
    try:
        evidence_before = _hash_evidence(_evidence_paths(repo_root), repo_root)
    except _EvidenceUnreadable as exc:
        return _revision_fail_report(repo_root, [exc.rel])

    cfg_report = validate_supela_config(repo_root, check_integrity=True)
    bench_report = validate_bench(repo_root, check_integrity=True)
    cert_report = validate_supela_cert(repo_root, check_integrity=True)
    omega_report = validate_supela_omega(repo_root, check_integrity=True)
    sbom_report = generate_local_sbom(repo_root)
    plus_core_ok, _plus_core_details = _verify_manifest_integrity(
        repo_root, "plus_core/INTEGRITY.json"
    )

    pyproject_path = repo_root / "pyproject.toml"
    pyproject_data: dict[str, Any] = {}
    if pyproject_path.is_file():
        try:
            pyproject_data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError):
            pyproject_data = {}

    module_paths = {
        "core": repo_root / "core" / "__init__.py",
        "plus_core": repo_root / "plus_core" / "__init__.py",
        "nena_core": repo_root / "nena_v0_4_0" / "nena_core" / "__init__.py",
        "supela_config": repo_root / "supela_config" / "__init__.py",
        "supela_bench": repo_root / "supela_bench" / "__init__.py",
        "supela_cert": repo_root / "supela_cert" / "__init__.py",
        "supela_omega": repo_root / "supela_omega" / "__init__.py",
        "pyproject": pyproject_path,
    }
    module_snapshot = {name: p.is_file() for name, p in module_paths.items()}
    nena_implemented = _nena_implementation_present(repo_root)

    cfg_ok = cfg_report.get("status") == "PASS"
    bench_ok = bench_report.get("status") == "PASS"
    cert_ok = cert_report.get("status") == "PASS"
    omega_ok = omega_report.get("status") == "PASS"
    sbom_ok = sbom_report.get("status") == "PASS"

    cert_errors = cert_report.get("errors", [])
    zero_false_certified = not any(
        "fail_closed_invalid_evidence_status" in str(e) for e in cert_errors
    )
    github_main_ok = (
        cfg_report.get("observed", {}).get("repository_default_branch") == "main"
        and pyproject_data.get("tool", {}).get("supela", {}).get("default_branch") == "main"
    )
    native_tls_ok = pyproject_data.get("tool", {}).get("uv", {}).get("native-tls") is True

    core_deps = [
        str(d).lower()
        for d in pyproject_data.get("project", {}).get("dependencies", [])
    ]
    cp315_isolated = bool(core_deps) and not any(
        d.startswith("h5py") or d.startswith("pyeof") for d in core_deps
    )

    hard_gates: dict[str, bool] = {
        "plus_core_integrity_pass": plus_core_ok,
        "supela_config_pass": cfg_ok,
        "supela_bench_pass": bench_ok,
        "supela_cert_pass": cert_ok,
        "supela_omega_pass": omega_ok,
        "local_sbom_pass": sbom_ok,
        "zero_false_certified_claims": zero_false_certified,
        "github_main_canonical": github_main_ok,
    }

    dimensions: dict[str, float] = {
        "integrity_k3": 1.0 if (plus_core_ok and cfg_ok and bench_ok and cert_ok and omega_ok) else 0.0,
        "fail_closed_gates": 1.0 if (cert_ok and bench_ok) else 0.0,
        "epistemic_honesty": 1.0 if (cert_ok and zero_false_certified) else 0.0,
        "supply_chain_sbom": 0.75 if sbom_ok else 0.0,
        "portability_cp315": 1.0 if (cp315_isolated and native_tls_ok) else 0.0,
    }

    all_modules_present = all(module_snapshot.values())

    emergences: list[dict[str, Any]] = [
        {
            "id": "EMG-01",
            "title": "Unification Zero-Trust uv / TLS natif / GitHub main",
            "source_modules": ["pyproject.toml", "install_venv.ps1", "supela_config"],
            "weight": 0.20,
            "score": 1.0 if (cfg_ok and github_main_ok and native_tls_ok) else 0.0,
            "turbulence": 0.10 if (cfg_ok and github_main_ok) else 0.60,
            "evidence_status": "OBSERVED_SOFTWARE_COMPOSITION",
            "summary": "Unifie la resolution uv, le magasin TLS systeme et le pointage canonique sur origin/main.",
        },
        {
            "id": "EMG-02",
            "title": "Pont executable Certifiabilite -> Audit ISO 19011:2026 & SBOM K3",
            "source_modules": ["supela_cert", "supela_config", "VALIDATEURS.md"],
            "weight": 0.20,
            "score": 0.85 if (cert_ok and sbom_ok) else 0.0,
            "turbulence": 0.25,
            "evidence_status": "PARTIAL_HARDWARE_PENDING",
            "summary": "Relie portes OT/Gov/Mil, CCTP PROJET-OT-SEC-2026, RTM et SBOM local scelle SHA-256.",
        },
        {
            "id": "EMG-03",
            "title": "Garde-fou epistemique anti-inflation (Observe / Infere / Non demontre)",
            "source_modules": ["supela_cert", "supela_bench", "nena_v0_4_0/nena_core", "VALIDATEURS.md"],
            "weight": 0.20,
            "score": 1.0 if (cert_ok and bench_ok and zero_false_certified) else 0.0,
            "turbulence": 0.10,
            "evidence_status": "OBSERVED_SOFTWARE_COMPOSITION",
            "summary": "Bloque toute declaration CERTIFIED ou hardware non demontree hors-ligne.",
        },
        {
            "id": "EMG-04",
            "title": "Stabilite multi-echelle sensible a la dispersion",
            "source_modules": ["plus_core", "VR_Fractal_Omega.md", "supela_cert"],
            "weight": 0.15,
            "score": 0.90 if (module_snapshot["plus_core"] and cert_ok) else 0.0,
            "turbulence": 0.20,
            "evidence_status": "OBSERVED_SOFTWARE_COMPOSITION",
            "summary": "Transpose la penalisation par dispersion (mean + k*sigma / 1 + Delta + sigma_Delta) aux emergences certifiables.",
        },
        {
            "id": "EMG-05",
            "title": "Cloisons cryptographiques K3 independantes",
            "source_modules": [
                "plus_core/INTEGRITY.json",
                "supela_config/INTEGRITY.json",
                "supela_bench/INTEGRITY.json",
                "supela_cert/INTEGRITY.json",
                "supela_omega/INTEGRITY.json",
            ],
            "weight": 0.15,
            "score": 1.0 if (plus_core_ok and cfg_ok and bench_ok and cert_ok and omega_ok) else 0.0,
            "turbulence": 0.05 if (plus_core_ok and cfg_ok and bench_ok and cert_ok and omega_ok) else 0.60,
            "evidence_status": "OBSERVED_SOFTWARE_COMPOSITION",
            "summary": "Les 5 perimetres K3 conservent chacun leur propre scellement SHA-256 verifiable sans couplage destructif.",
        },
        {
            "id": "EMG-06",
            "title": "Portabilite Python pur multi-interpreteurs cp311-cp315",
            "source_modules": [
                "core",
                "plus_core",
                "nena_v0_4_0/nena_core",
                "supela_config",
                "supela_bench",
                "supela_cert",
                "supela_omega",
                "pyproject.toml",
            ],
            "weight": 0.10,
            "score": 0.95 if (nena_implemented and all_modules_present and cp315_isolated) else 0.0,
            "turbulence": 0.15,
            "included_in_bonus": bool(nena_implemented),
            "exclusion_reason": None if nena_implemented else "nena_core_not_implemented",
            "evidence_status": (
                "PARTIAL_HARDWARE_PENDING" if nena_implemented else "NOT_IMPLEMENTED_STUB"
            ),
            "summary": (
                "Isole h5py et pyEOF hors du socle central pour fonctionner de Python 3.11 a 3.15."
                if nena_implemented
                else "NENA n'est present que comme ancrage de paquet (STUB / NOT_IMPLEMENTED) : aucun credit EMG-06."
            ),
        },
    ]

    bonus_emergences = [item for item in emergences if item.get("included_in_bonus", True)]
    bonus_report = compute_non_compromise_bonus(
        hard_gates=hard_gates,
        dimensions=dimensions,
        emergences=bonus_emergences,
        max_bonus=max_bonus,
        eta=eta,
    )

    compiled: dict[str, Any] = {
        "schema": "supela-k3-emergence-compilation/v2",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "repo_root": str(repo_root),
        "status": bonus_report["status"],
        "non_compromise_bonus": bonus_report,
        "emergences": emergences,
        "bonus_emergence_ids": [item["id"] for item in bonus_emergences],
        "nena_core_implemented": nena_implemented,
        "module_snapshot": module_snapshot,
        "validator_statuses": {
            "plus_core_integrity": "PASS" if plus_core_ok else "FAIL_CLOSED",
            "supela_config": cfg_report.get("status"),
            "supela_bench": bench_report.get("status"),
            "supela_cert": cert_report.get("status"),
            "supela_omega": omega_report.get("status"),
            "local_sbom": sbom_report.get("status"),
        },
        "observed": {
            "all_modules_present": all_modules_present,
            "emergence_count": len(emergences),
            "bonus_score": bonus_report["bonus_score"],
            "max_bonus": bonus_report["max_bonus"],
            "hardware_ceiling_gap": bonus_report["hardware_ceiling_gap"],
        },
        "inferred": [
            "Les 6 emergences compiles capturent les proprietes systemiques issues de l'assemblage des modules Supela sans modifier les equations du Document_Maitre.md.",
            "L'ecart hardware_ceiling_gap > 0 reflete honnetement le plafond logiciel tant que les preuves materielles et d'audit tiers manquent.",
        ],
        "not_demonstrated": [
            "Preuves materielles cibles (TPM 2.0, HSM qualifie, Data Diode optique, PREEMPT_RT cyclictest < 1 ms)",
            "Signature code-signing et verification CVE en ligne sur le SBOM",
            "Synchronisation distante effective de la branche main sur GitHub",
            "Certification tierce partie Niveau 3 (ANSSI, IEC 62443, Common Criteria, ISO 19011:2026)",
        ],
        "rule4_metadata": {
            "status": "DRAFT",
            "proofs": [
                "Execution en direct de supela_config, supela_bench, supela_cert et generate_local_sbom",
                "Calcul deterministe du Bonus de Non-Compromission B_NC",
            ],
            "temporal_context_utc": "2026-12-05T00:00:00Z",
            "revision_conditions": [
                "Modification d'un manifeste INTEGRITY.json ou ajout d'un module Supela",
                "Obtention de preuves materielles FAT/SAT ou signature code-signing CI",
            ],
            "archiving_mode": "local-git-sha256-k3",
        },
    }
    try:
        evidence_after = _hash_evidence(_evidence_paths(repo_root), repo_root)
    except _EvidenceUnreadable as exc:
        return _revision_fail_report(repo_root, [exc.rel])
    changed = _changed_evidence(evidence_before, evidence_after)
    if changed:
        return _revision_fail_report(repo_root, changed)
    compiled["k3_sha256"] = _seal_payload(compiled)
    return compiled


def _revision_fail_report(repo_root: pathlib.Path, changed: Sequence[str]) -> dict[str, Any]:
    """Fail closed when evidence bytes moved during the compilation."""
    errors = [f"evidence_revision_changed:{rel}" for rel in changed]
    report: dict[str, Any] = {
        "schema": "supela-k3-emergence-compilation/v2",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "repo_root": str(repo_root),
        "status": "FAIL_CLOSED",
        "errors": errors,
        "emergences": [],
        "bonus_emergence_ids": [],
        "nena_core_implemented": False,
        "module_snapshot": {},
        "non_compromise_bonus": {
            "status": "FAIL_CLOSED",
            "errors": errors,
            "formula": "B_NC = Gamma_K3 * B_max * (prod d_k)^(1/K) * (1 + eta * S_em) / (1 + eta)",
            "bonus_score": 0.0,
            "max_bonus": 20.0,
            "normalized_bonus": 0.0,
            "hardware_ceiling_gap": 20.0,
            "observed": {"hard_gates": {}, "dimensions": {}},
        },
        "validator_statuses": {},
        "observed": {
            "all_modules_present": False,
            "emergence_count": 0,
            "bonus_score": 0.0,
            "max_bonus": 20.0,
            "hardware_ceiling_gap": 20.0,
        },
        "inferred": [],
        "not_demonstrated": [
            "Compilation invalidee : les octets d'evidence ont change pendant la mesure."
        ],
        "rule4_metadata": {
            "status": "DRAFT",
            "proofs": ["Comparaison SHA-256 des fichiers d'evidence au debut et a la fin"],
            "temporal_context_utc": "2026-12-09T00:00:00Z",
            "revision_conditions": ["Les octets d'evidence restent stables pendant la compilation"],
            "archiving_mode": "local-git-sha256-k3",
        },
    }
    report["k3_sha256"] = _seal_payload(report)
    return report


def render_emergence_markdown(compiled: dict[str, Any]) -> str:
    """Genere le rapport Markdown des emergences Supela et du Bonus de Non-Compromission."""
    bonus = compiled.get("non_compromise_bonus", {})
    hard_gates = bonus.get("observed", {}).get("hard_gates", {})
    dimensions = bonus.get("observed", {}).get("dimensions", {})
    emergences = compiled.get("emergences", [])

    lines: list[str] = [
        "# Compilation des Emergences Supela & Bonus de Non-Compromission ($B_{\\text{NC}}$)",
        "",
        f"- **Statut :** `{compiled.get('status')}`",
        f"- **Formule :** `{bonus.get('formula')}`",
        f"- **Score Bonus de Non-Compromission :** `{bonus.get('bonus_score')} / {bonus.get('max_bonus')}` (normalise `{bonus.get('normalized_bonus')}`)",
        f"- **Plafond verrouille par preuves materielles / Niveau 3 manquantes (`hardware_ceiling_gap`) :** `{bonus.get('hardware_ceiling_gap')}`",
        f"- **Profondeur geometrique ($D_{{\\text{{NC}}}}$) :** `{bonus.get('non_compromise_depth')}` | **Synergie amortie ($S_{{\\text{{em}}}}$) :** `{bonus.get('emergence_synergy')}`",
        f"- **Turbulence moyenne ($\\bar{{\\Delta}}$) :** `{bonus.get('mean_turbulence')}` | **Dispersion ($\\sigma_\\Delta$) :** `{bonus.get('std_turbulence')}`",
        "",
        "## Portes Hard Fail-Closed ($\\Gamma_{\\text{K3}}$)",
        "",
        "| Porte | Etat |",
        "| --- | --- |",
    ]
    for k, v in hard_gates.items():
        lines.append(f"| `{k}` | `{'PASS' if v else 'FAIL_CLOSED'}` |")

    lines.extend(
        [
            "",
            "## Dimensions de Non-Compromission ($d_k \\in [0, 1]$)",
            "",
            "| Dimension | Valeur observee |",
            "| --- | --- |",
        ]
    )
    for k, v in dimensions.items():
        lines.append(f"| `{k}` | `{v}` |")

    lines.extend(
        [
            "",
            "## Emergences Inter-Modules Compilees",
            "",
            "Le bonus n'utilise que les lignes `inclus = oui`. Une ligne `inclus = non` est exclue du denominateur ; la raison est dans la colonne suivante.",
            "",
            "| ID | Emergence | Modules sources | Poids | Score | Turbulence | Inclus dans B_NC | Raison d'exclusion | Statut preuve |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
    )
    for em in emergences:
        srcs = ", ".join(em.get("source_modules", []))
        included = bool(em.get("included_in_bonus", True))
        reason = em.get("exclusion_reason") or ""
        lines.append(
            f"| `{em.get('id')}` | {em.get('title')} | `{srcs}` | {em.get('weight')} | {em.get('score')} | {em.get('turbulence')} | `{'oui' if included else 'non'}` | `{reason}` | `{em.get('evidence_status')}` |"
        )
    excluded = [em for em in emergences if not em.get("included_in_bonus", True)]
    if excluded:
        lines.extend(["", "### Exclues du bonus", ""])
        for em in excluded:
            lines.append(
                f"- `{em.get('id')}` : `{em.get('exclusion_reason') or 'excluded'}` (poids `{em.get('weight')}` non compte)"
            )

    lines.extend(["", "## Separation Observe / Infere / Non demontre", ""])
    lines.append(f"- **Observe :** `{compiled.get('validator_statuses')}` | scellement K3 `{compiled.get('k3_sha256')}`")
    for inf in compiled.get("inferred", []):
        lines.append(f"- **Infere :** {inf}")
    for nd in compiled.get("not_demonstrated", []):
        lines.append(f"- **Non demontre :** {nd}")

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compilateur d'emergences Supela-K3-Omega et calculateur de Bonus de Non-Compromission."
    )
    parser.add_argument(
        "--format",
        choices=("json", "markdown"),
        default="json",
        help="Format de sortie.",
    )
    parser.add_argument(
        "--repo-root",
        type=pathlib.Path,
        default=pathlib.Path(__file__).resolve().parent.parent,
        help="Racine du depot Supela.",
    )
    parser.add_argument(
        "--max-bonus",
        type=float,
        default=20.0,
        help="Plafond maximal du bonus B_max.",
    )
    parser.add_argument(
        "--eta",
        type=float,
        default=0.5,
        help="Sensibilite a la synergie d'emergence eta.",
    )
    parser.add_argument(
        "--output",
        type=pathlib.Path,
        default=None,
        help="Chemin optionnel d'ecriture du rapport.",
    )
    args = parser.parse_args(argv)

    compiled = compile_supela_emergences(
        repo_root=args.repo_root,
        max_bonus=args.max_bonus,
        eta=args.eta,
    )
    content = (
        render_emergence_markdown(compiled)
        if args.format == "markdown"
        else json.dumps(compiled, indent=2, ensure_ascii=False)
    )
    if args.output is not None:
        args.output.write_text(content + "\n", encoding="utf-8")
    else:
        print(content)
    return 0 if compiled["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
