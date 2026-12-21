# -*- coding: utf-8 -*-
"""Pont souverain et validateur Zero-Trust Supela-K3-Omega pour Serena MCP x Arborescence.

100% stdlib-only (sans PyYAML ni dependance externe) et sans import circulaire
avec les autres modules Supela afin de fonctionner dans l'etape CI stdlib-only.

Applique VALIDATEURS.md et la Regle 4 du Document_Maitre.md :
- Confinement Zero-Bash (`execute_shell_command` exclu, `activation_command` vide).
- Socle 0$ FOSS (`language_backend: LSP` dans le depot versionne).
- Zero secret dans le depot (`auth_secret` interdit en depot, redacte en inspection locale).
- Separation explicite `observed`, `inferred` et `not_demonstrated`.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tomllib
from typing import Any
from urllib.parse import urlsplit

ALLOWED_STATUSES: frozenset[str] = frozenset(
    {
        "DRAFT",
        "IN-CHAOS",
        "VERIFIED",
        "SIGNED",
        "CANONICAL",
        "REJECTED",
        "SUSPENDED",
    }
)
ALLOWED_BACKENDS: frozenset[str] = frozenset({"LSP", "JetBrains"})
ALLOWED_CLIENTS: frozenset[str] = frozenset(
    {"antigravity", "claude-code", "vibe", "uvx-arborescence"}
)
ALLOWED_LOOPBACK_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "localhost", "::1"})
ALLOWED_DIFF_STYLES: frozenset[str] = frozenset({"three-dot", "two-dot"})
PROTECTED_BRANCHES: frozenset[str] = frozenset({"main", "master"})
K3_MANIFEST_PREFIXES: tuple[str, ...] = (
    "plus_core/",
    "supela_config/",
    "supela_bench/",
    "supela_cert/",
    "supela_omega/",
)

CANONICAL_ARBORESCENCE_BASE = "https://github.com/gadboisjean1000-arch/Arborescence"
CANONICAL_ARBORESCENCE_GIT_SPEC = (
    "git+https://github.com/gadboisjean1000-arch/Arborescence.git@main"
)
CANONICAL_PROJECT_NAME = "supela-k3-workspace"
RECOMMENDED_SERENA_PYTHON = "3.13"

_URL_CREDS_RE = re.compile(
    r"(?:git\+)?(?:https?|socks5h?)://[^/\s:@]+:[^/\s@]+@[^\s]+",
    re.IGNORECASE,
)
_AUTH_SECRET_KEY_RE = re.compile(r"^\s*auth_secret\s*:", re.MULTILINE)
_GIT_REF_RE = re.compile(r"^[A-Za-z0-9._/@^~-]+$")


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


def _has_plaintext_credentials_url(url: str) -> bool:
    cleaned = url.strip()
    if cleaned.startswith("git+"):
        cleaned = cleaned[4:]
    parsed = urlsplit(cleaned)
    return bool(
        parsed.username is not None
        or parsed.password is not None
        or "@" in parsed.netloc
    )


def _strip_yaml_comment(raw: str) -> str:
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(raw):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if idx == 0 or raw[idx - 1].isspace():
                return raw[:idx].rstrip()
    return raw.rstrip()


def _parse_yaml_scalar(token: str) -> Any:
    val = token.strip()
    if val == "" or val.lower() in {"null", "~", "none"}:
        return None
    if val.lower() == "true":
        return True
    if val.lower() == "false":
        return False
    if val == "[]":
        return []
    if val == "{}":
        return {}
    if val.startswith("[") and val.endswith("]"):
        inner = val[1:-1].strip()
        if not inner:
            return []
        items: list[Any] = []
        current: list[str] = []
        in_single = False
        in_double = False
        escaped = False
        for ch in inner:
            if escaped:
                current.append(ch)
                escaped = False
                continue
            if ch == "\\" and in_double:
                current.append(ch)
                escaped = True
                continue
            if ch == "'" and not in_double:
                in_single = not in_single
                current.append(ch)
            elif ch == '"' and not in_single:
                in_double = not in_double
                current.append(ch)
            elif ch == "," and not in_single and not in_double:
                items.append(_parse_yaml_scalar("".join(current)))
                current = []
            else:
                current.append(ch)
        if current:
            items.append(_parse_yaml_scalar("".join(current)))
        return items
    if (val.startswith('"') and val.endswith('"')) or (
        val.startswith("'") and val.endswith("'")
    ):
        quote = val[0]
        body = val[1:-1]
        if quote == '"':
            return (
                body.replace('\\"', '"')
                .replace("\\\\", "\\")
                .replace("\\n", "\n")
                .replace("\\t", "\t")
            )
        return body.replace("''", "'")
    if re.fullmatch(r"-?\d+", val):
        return int(val)
    return val


def _parse_simple_yaml(text: str) -> dict[str, Any]:
    """Parseur YAML minimal deterministe (stdlib-only) pour fichiers Serena."""
    result: dict[str, Any] = {}
    lines = text.splitlines()
    idx = 0
    total = len(lines)

    while idx < total:
        raw_line = lines[idx]
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            idx += 1
            continue

        indent = len(raw_line) - len(raw_line.lstrip(" "))
        if indent > 0:
            idx += 1
            continue

        cleaned = _strip_yaml_comment(raw_line)
        if ":" not in cleaned:
            raise ValueError(f"yaml_invalid_top_level_line:{idx + 1}")

        key_part, val_part = cleaned.split(":", 1)
        key = key_part.strip()
        if not key or not re.fullmatch(r"[A-Za-z0-9_.-]+", key):
            raise ValueError(f"yaml_invalid_key:{idx + 1}")

        val_str = val_part.strip()
        if val_str in {"|", "|-", "|+", ">", ">-", ">+"}:
            block_lines: list[str] = []
            idx += 1
            block_indent: int | None = None
            while idx < total:
                nxt = lines[idx]
                if not nxt.strip():
                    block_lines.append("")
                    idx += 1
                    continue
                nxt_indent = len(nxt) - len(nxt.lstrip(" "))
                if nxt_indent == 0:
                    break
                if block_indent is None:
                    block_indent = nxt_indent
                block_lines.append(nxt[min(block_indent, nxt_indent) :])
                idx += 1
            joined = (
                "\n".join(block_lines).strip()
                if val_str.startswith("|")
                else " ".join(part.strip() for part in block_lines if part.strip())
            )
            result[key] = joined
            continue

        if val_str != "":
            result[key] = _parse_yaml_scalar(val_str)
            idx += 1
            continue

        idx += 1
        list_items: list[Any] = []
        nested_map: dict[str, Any] = {}
        saw_list = False
        saw_map = False
        while idx < total:
            nxt = lines[idx]
            nxt_stripped = nxt.strip()
            if not nxt_stripped or nxt_stripped.startswith("#"):
                idx += 1
                continue
            nxt_indent = len(nxt) - len(nxt.lstrip(" "))
            if nxt_indent == 0 and not nxt_stripped.startswith("-"):
                break
            nxt_clean = _strip_yaml_comment(nxt).strip()
            if nxt_clean.startswith("- ") or nxt_clean == "-":
                saw_list = True
                item_raw = nxt_clean[1:].strip()
                list_items.append(_parse_yaml_scalar(item_raw))
                idx += 1
                continue
            if nxt_indent > 0 and ":" in nxt_clean:
                saw_map = True
                sub_k, sub_v = nxt_clean.split(":", 1)
                nested_map[sub_k.strip()] = _parse_yaml_scalar(sub_v.strip())
                idx += 1
                continue
            break

        if saw_list:
            result[key] = list_items
        elif saw_map:
            result[key] = nested_map
        else:
            result[key] = None

    return result


def inspect_global_serena_config(
    global_config_path: pathlib.Path | None = None,
    repo_root: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Audit lecture seule et redacte de ~/.serena/serena_config.yml."""
    cfg_path = (
        pathlib.Path(global_config_path)
        if global_config_path is not None
        else pathlib.Path.home() / ".serena" / "serena_config.yml"
    )
    errors: list[str] = []
    inferred: list[str] = []
    not_demonstrated: list[str] = [
        "Disponibilite active du serveur MCP Serena ou du tableau de bord HTTP sur 127.0.0.1:24282",
        "Presence et licence du plugin payant Serena JetBrains dans un IDE JetBrains",
    ]
    observed: dict[str, Any] = {
        "config_path": str(cfg_path),
        "exists": False,
        "auth_secret_present": False,
        "auth_secret_redacted": True,
        "language_backend": None,
        "agent_interface": None,
        "web_dashboard": None,
        "web_dashboard_listen_address": None,
        "projects_count": 0,
        "project_registered": False,
        "serena_binary_in_path": shutil.which("serena") is not None,
    }

    if not cfg_path.is_file():
        not_demonstrated.append(
            f"Fichier global Serena absent sur cet hote ({cfg_path.name} non present)."
        )
    else:
        observed["exists"] = True
        try:
            raw_text = cfg_path.read_text(encoding="utf-8")
            parsed = _parse_simple_yaml(raw_text)
        except (OSError, ValueError) as exc:
            errors.append(f"global_serena_config_unreadable:{type(exc).__name__}")
            parsed = {}

        if parsed:
            raw_secret = parsed.get("auth_secret")
            observed["auth_secret_present"] = bool(
                isinstance(raw_secret, str) and raw_secret.strip()
            )
            backend = parsed.get("language_backend")
            agent_iface = parsed.get("agent_interface")
            listen_addr = parsed.get("web_dashboard_listen_address")
            web_dash = parsed.get("web_dashboard")
            projects = parsed.get("projects")

            observed["language_backend"] = backend
            observed["agent_interface"] = agent_iface
            observed["web_dashboard"] = web_dash
            observed["web_dashboard_listen_address"] = listen_addr

            if backend is not None and backend not in ALLOWED_BACKENDS:
                errors.append(f"fail_closed_global_invalid_backend:{backend}")

            if agent_iface is not None and agent_iface != "tools":
                errors.append(
                    f"fail_closed_global_agent_interface_not_tools:{agent_iface}"
                )

            if listen_addr is not None:
                if (
                    not isinstance(listen_addr, str)
                    or listen_addr.strip().lower() not in ALLOWED_LOOPBACK_HOSTS
                ):
                    errors.append(
                        f"fail_closed_dashboard_non_loopback_bind:{listen_addr}"
                    )

            if isinstance(projects, list):
                observed["projects_count"] = len(projects)
                if repo_root is not None:
                    resolved_root = str(pathlib.Path(repo_root).resolve()).lower()
                    observed["project_registered"] = any(
                        isinstance(p, str)
                        and str(pathlib.Path(p).resolve()).lower() == resolved_root
                        for p in projects
                    )

            if backend == "LSP":
                inferred.append(
                    "Le backend global Serena est sur LSP (0$ FOSS, ~29 outils exposes sans plugin JetBrains payant)."
                )
            elif backend == "JetBrains":
                inferred.append(
                    "Le backend global Serena est sur JetBrains (registre etendu ~53 outils ; requiert le plugin IDE JetBrains actif)."
                )

    report: dict[str, Any] = {
        "schema": "supela-serena-global-audit/v1",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "PASS" if not errors else "FAIL_CLOSED",
        "errors": errors,
        "observed": observed,
        "inferred": inferred,
        "not_demonstrated": not_demonstrated,
        "rule4_metadata": {
            "status": "DRAFT",
            "proofs": [
                "Inspection lecture seule de serena_config.yml avec redaction integrale d'auth_secret",
                "Verification fail-closed du bind loopback du tableau de bord",
            ],
            "temporal_context_utc": "2026-12-06T00:00:00Z",
            "revision_conditions": [
                "Modification locale de ~/.serena/serena_config.yml",
                "Changement de backend LSP <-> JetBrains ou de version Serena",
            ],
            "archiving_mode": "local-git-sha256-k3",
        },
    }
    report["k3_sha256"] = _seal_payload(report)
    return report


def validate_serena_integration(
    repo_root: pathlib.Path,
    check_global_config: bool = False,
    global_config_path: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Valide en mode fail-closed l'integration Serena MCP x Arborescence dans Supela."""
    repo_root = pathlib.Path(repo_root).resolve()
    profile_path = repo_root / "supela_config" / "serena_profile.toml"
    project_yml_path = repo_root / ".serena" / "project.yml"
    memories_dir = repo_root / ".serena" / "memories"
    gitignore_path = repo_root / ".gitignore"

    errors: list[str] = []
    inferred: list[str] = []
    not_demonstrated: list[str] = [
        "Execution en direct d'un serveur LSP Python par Serena sur la machine cible",
        "Connexion MCP active entre un client (Antigravity, Claude Code, Mistral Vibe) et le serveur Serena",
        "Disponibilite reseau de https://github.com/gadboisjean1000-arch/Arborescence (non testee hors-ligne)",
    ]
    observed: dict[str, Any] = {
        "repo_root": str(repo_root),
        "python_version": sys.version.split()[0],
        "profile_exists": profile_path.is_file(),
        "project_yml_exists": project_yml_path.is_file(),
        "memories_dir_exists": memories_dir.is_dir(),
        "excluded_tools": [],
        "memories_present": {},
    }

    # 1. Chargement et validation de supela_config/serena_profile.toml
    profile: dict[str, Any] = {}
    if not profile_path.is_file():
        errors.append(f"serena_profile_missing:{profile_path.name}")
    else:
        try:
            profile = tomllib.loads(profile_path.read_text(encoding="utf-8"))
            observed["profile_sha256"] = _sha256_file(profile_path)
        except (OSError, tomllib.TOMLDecodeError) as exc:
            errors.append(f"serena_profile_parse_error:{exc}")

    meta = profile.get("meta", {})
    axes = profile.get("axes", {})
    source_repo = profile.get("source_repo", {})
    confinement = profile.get("confinement", {})
    backends = profile.get("backends", {})

    status_val = meta.get("status")
    temporal_val = meta.get("temporal_context_utc")
    revision_val = meta.get("revision_conditions")
    archiving_val = meta.get("archiving_mode")

    if profile:
        if status_val not in ALLOWED_STATUSES:
            errors.append(f"rule4_invalid_status:{status_val}")
        if not isinstance(temporal_val, str) or not temporal_val.strip():
            errors.append("rule4_missing_temporal_context_utc")
        if not isinstance(revision_val, list) or not revision_val:
            errors.append("rule4_missing_revision_conditions")
        if not isinstance(archiving_val, str) or not archiving_val.strip():
            errors.append("rule4_missing_archiving_mode")

        for axis_name in ("vr_terre", "vr_mer", "vr_ciel"):
            axis_val = axes.get(axis_name)
            if not isinstance(axis_val, str) or not axis_val.strip():
                errors.append(f"missing_axis_definition:{axis_name}")

        fork_url = source_repo.get("fork_url", "")
        fork_spec = source_repo.get("fork_git_install_spec", "")
        if not isinstance(fork_url, str) or not fork_url.startswith(
            CANONICAL_ARBORESCENCE_BASE
        ):
            errors.append("invariant_violation:source_repo.fork_url_invalid")
        elif _has_plaintext_credentials_url(fork_url):
            errors.append("fail_closed_plaintext_credentials_in_fork_url")

        if (
            not isinstance(fork_spec, str)
            or not fork_spec.startswith(f"git+{CANONICAL_ARBORESCENCE_BASE}")
            or not fork_spec.endswith("@main")
        ):
            errors.append("invariant_violation:source_repo.fork_git_install_spec_invalid")
        elif _has_plaintext_credentials_url(fork_spec):
            errors.append("fail_closed_plaintext_credentials_in_fork_git_spec")

        if source_repo.get("lsp_cost_usd") != 0:
            errors.append("fail_closed_lsp_cost_must_be_zero")
        if source_repo.get("recommended_python") != RECOMMENDED_SERENA_PYTHON:
            errors.append("invariant_violation:recommended_python_must_be_3.13")

        for flag in (
            "fail_closed",
            "forbid_shell_tool",
            "forbid_activation_command",
            "require_gitignore_enabled",
            "forbid_auth_secret_in_repo",
            "forbid_plaintext_credentials",
            "usage_reporting_opt_out",
        ):
            if confinement.get(flag) is not True:
                errors.append(f"invariant_violation:confinement.{flag}_must_be_true")

        if backends.get("default") != "LSP":
            errors.append("invariant_violation:backends.default_must_be_LSP")

    required_excluded_tools = list(
        confinement.get("required_excluded_tools", ["execute_shell_command"])
    )
    required_added_modes = list(
        confinement.get("required_added_modes", ["no-onboarding"])
    )
    required_ignored_paths = list(
        confinement.get(
            "required_ignored_paths",
            [".venv/**", ".venv_*/**", "**/__pycache__/**", "quarantine/**"],
        )
    )
    required_ro_patterns = list(
        confinement.get("required_read_only_memory_patterns", ["supela_canonical_.*"])
    )
    required_memories = list(
        confinement.get(
            "required_memories",
            [
                "supela_canonical_architecture.md",
                "supela_canonical_k3_invariants.md",
                "supela_canonical_commands.md",
            ],
        )
    )

    # 2. Validation de .serena/project.yml
    if not project_yml_path.is_file():
        errors.append("missing_serena_project_yml")
    else:
        raw_project_text = project_yml_path.read_text(encoding="utf-8")
        observed["project_yml_sha256"] = _sha256_file(project_yml_path)

        if _AUTH_SECRET_KEY_RE.search(raw_project_text):
            errors.append("fail_closed_auth_secret_in_repo:.serena/project.yml")
        if _URL_CREDS_RE.search(raw_project_text):
            errors.append("fail_closed_plaintext_credentials_in_repo:.serena/project.yml")

        try:
            proj = _parse_simple_yaml(raw_project_text)
        except ValueError as exc:
            errors.append(f"serena_project_yml_parse_error:{exc}")
            proj = {}

        if proj:
            if proj.get("project_name") != CANONICAL_PROJECT_NAME:
                errors.append(
                    f"invalid_serena_project_name:{proj.get('project_name')}"
                )

            lang_servers = proj.get("language_servers")
            if not isinstance(lang_servers, list) or "python" not in lang_servers:
                errors.append("serena_language_servers_missing_python")

            backend_val = proj.get("language_backend")
            observed["project_language_backend"] = backend_val
            if backend_val != "LSP":
                errors.append(
                    f"fail_closed_repo_language_backend_must_be_LSP:{backend_val}"
                )

            if proj.get("ignore_all_files_in_gitignore") is not True:
                errors.append("fail_closed_ignore_all_files_in_gitignore_must_be_true")

            activation_cmd = proj.get("activation_command")
            if activation_cmd is not None and str(activation_cmd).strip() != "":
                errors.append("fail_closed_activation_command_must_be_empty")

            excluded = proj.get("excluded_tools")
            excluded_list = excluded if isinstance(excluded, list) else []
            observed["excluded_tools"] = excluded_list
            for req_tool in required_excluded_tools:
                if req_tool not in excluded_list:
                    errors.append(f"fail_closed_missing_excluded_tool:{req_tool}")

            ignored = proj.get("ignored_paths")
            ignored_list = ignored if isinstance(ignored, list) else []
            for req_path in required_ignored_paths:
                if req_path not in ignored_list:
                    errors.append(f"missing_required_ignored_path:{req_path}")

            ro_patterns = proj.get("read_only_memory_patterns")
            ro_list = ro_patterns if isinstance(ro_patterns, list) else []
            for req_pat in required_ro_patterns:
                if req_pat not in ro_list:
                    errors.append(f"missing_read_only_memory_pattern:{req_pat}")

            added_modes = proj.get("added_modes")
            added_modes_list = added_modes if isinstance(added_modes, list) else []
            observed["added_modes"] = added_modes_list
            for req_mode in required_added_modes:
                if req_mode not in added_modes_list:
                    errors.append(f"missing_required_added_mode:{req_mode}")

            initial_prompt = proj.get("initial_prompt")
            embeds_k3 = isinstance(initial_prompt, str) and (
                'embed_memory("supela_canonical_k3_invariants")' in initial_prompt
                or "embed_memory('supela_canonical_k3_invariants')" in initial_prompt
            )
            observed["embeds_k3_invariants"] = embeds_k3
            if not embeds_k3:
                errors.append("missing_embedded_canonical_k3_memory")

    # 3. Validation des memoires canoniques (.serena/memories/)
    memories_present: dict[str, bool] = {}
    for mem_name in required_memories:
        mem_path = memories_dir / mem_name
        if not mem_path.is_file():
            memories_present[mem_name] = False
            errors.append(f"missing_canonical_memory:{mem_name}")
            continue
        mem_text = mem_path.read_text(encoding="utf-8")
        is_non_empty = len(mem_text.strip()) > 0
        memories_present[mem_name] = is_non_empty
        if not is_non_empty:
            errors.append(f"empty_canonical_memory:{mem_name}")
        if _AUTH_SECRET_KEY_RE.search(mem_text):
            errors.append(f"fail_closed_auth_secret_in_repo:.serena/memories/{mem_name}")
        if _URL_CREDS_RE.search(mem_text):
            errors.append(
                f"fail_closed_plaintext_credentials_in_repo:.serena/memories/{mem_name}"
            )
    observed["memories_present"] = memories_present

    # 4. Hygiene .gitignore pour le runtime Serena
    if not gitignore_path.is_file():
        errors.append("missing_gitignore")
    else:
        gi_lines = {
            line.strip()
            for line in gitignore_path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        }
        observed["gitignore_serena_cache"] = ".serena/cache/" in gi_lines
        observed["gitignore_serena_local"] = ".serena/project.local.yml" in gi_lines
        if ".serena/cache/" not in gi_lines:
            errors.append("gitignore_missing_serena_cache")
        if ".serena/project.local.yml" not in gi_lines:
            errors.append("gitignore_missing_serena_project_local_yml")

    # 5. Audit global optionnel (~/.serena/serena_config.yml)
    if check_global_config:
        global_report = inspect_global_serena_config(
            global_config_path=global_config_path,
            repo_root=repo_root,
        )
        observed["global_config"] = global_report["observed"]
        if global_report["status"] != "PASS":
            errors.extend(global_report["errors"])

    if not errors:
        inferred.append(
            "La configuration Serena MCP (.serena/project.yml, memoires canoniques et profil TOML) respecte le confinement Zero-Bash, le socle 0$ LSP et la Regle 4."
        )

    report: dict[str, Any] = {
        "schema": "supela-serena-integration/v1",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "PASS" if not errors else "FAIL_CLOSED",
        "errors": errors,
        "observed": observed,
        "inferred": inferred,
        "not_demonstrated": not_demonstrated,
        "rule4_metadata": {
            "status": status_val or "DRAFT",
            "proofs": [
                "Validation TOML du profil supela_config/serena_profile.toml",
                "Controle fail-closed Zero-Bash et zero-secret de .serena/project.yml et .serena/memories/",
                "Verification d'hygiene .gitignore (.serena/cache/, .serena/project.local.yml)",
            ],
            "temporal_context_utc": temporal_val or "2026-12-06T00:00:00Z",
            "revision_conditions": revision_val
            if isinstance(revision_val, list)
            else [],
            "archiving_mode": archiving_val or "local-git-sha256-k3",
        },
    }
    report["k3_sha256"] = _seal_payload(report)
    return report


def generate_mcp_client_config(
    repo_root: pathlib.Path,
    client: str = "antigravity",
    backend: str = "LSP",
    use_arborescence_uvx: bool = False,
) -> dict[str, Any]:
    """Genere un snippet MCP fail-closed (sans secret) pour connecter Serena a Supela."""
    if client not in ALLOWED_CLIENTS:
        raise ValueError(
            f"Client MCP inconnu '{client}'. Attendus: {sorted(ALLOWED_CLIENTS)}"
        )
    if backend not in ALLOWED_BACKENDS:
        raise ValueError(
            f"Backend Serena inconnu '{backend}'. Attendus: {sorted(ALLOWED_BACKENDS)}"
        )

    abs_root = str(pathlib.Path(repo_root).resolve())
    uvx_mode = use_arborescence_uvx or (client == "uvx-arborescence")
    context = "claude-code" if client == "claude-code" else "ide"
    env_vars = {"SERENA_USAGE_REPORTING": "false"}

    if uvx_mode:
        command = "uvx"
        args = [
            "--python",
            RECOMMENDED_SERENA_PYTHON,
            "--from",
            CANONICAL_ARBORESCENCE_GIT_SPEC,
            "serena",
            "start-mcp-server",
            "--context",
            context,
            "--project",
            abs_root,
        ]
    else:
        command = "serena"
        args = [
            "start-mcp-server",
            "--context",
            context,
            "--project",
            abs_root,
        ]

    confinement_notes = [
        "execute_shell_command est exclu automatiquement par .serena/project.yml (Zero-Bash).",
        f"Contexte single-project officiel '{context}' selectionne avec --project.",
        "SERENA_USAGE_REPORTING=false desactive la telemetrie anonyme au demarrage.",
        "Serena/Arborescence requiert Python >=3.11, <3.15 : Python 3.13 est epingle pour uvx.",
        "Aucun secret ni auth_secret n'est inclus dans cette configuration.",
    ]
    if backend == "JetBrains":
        confinement_notes.append(
            "Le backend JetBrains (plugin payant, ~53 outils) doit etre active localement dans ~/.serena/serena_config.yml ou .serena/project.local.yml (ignore par Git)."
        )
    else:
        confinement_notes.append(
            "Le backend LSP (0$ FOSS, ~29 outils) est actif par defaut dans .serena/project.yml."
        )

    entry = {"command": command, "args": args, "env": env_vars}
    config_snippet: dict[str, Any]
    cli_command: str

    if client == "claude-code":
        cli_command = (
            f"claude mcp add -e SERENA_USAGE_REPORTING=false serena-supela -- {command} "
            + " ".join(args)
        )
        config_snippet = {"mcpServers": {"serena-supela": entry}}
    elif client == "vibe":
        cli_command = f"{command} " + " ".join(args)
        config_snippet = {
            "mcp_servers": [
                {
                    "name": "serena-supela",
                    "transport": "stdio",
                    "command": command,
                    "args": args,
                    "env": env_vars,
                }
            ]
        }
    else:
        cli_command = f"{command} " + " ".join(args)
        config_snippet = {"mcpServers": {"serena-supela": entry}}

    payload: dict[str, Any] = {
        "schema": "supela-serena-client-config/v1",
        "client": client,
        "context": context,
        "backend": backend,
        "source_repo": CANONICAL_ARBORESCENCE_BASE,
        "python_pin": RECOMMENDED_SERENA_PYTHON,
        "repo_root": abs_root,
        "env": env_vars,
        "cli_command": cli_command,
        "config_snippet": config_snippet,
        "confinement_notes": confinement_notes,
    }
    payload["k3_sha256"] = _seal_payload(payload)
    return payload


def _validate_git_ref(ref: str) -> bool:
    """Valide une reference Git en mode fail-closed (zero injection d'option)."""
    if not isinstance(ref, str) or not ref:
        return False
    if ref.startswith("-") or ".." in ref or "@{" in ref:
        return False
    return bool(_GIT_REF_RE.fullmatch(ref))


def _run_git_readonly(
    repo_root: pathlib.Path, args: list[str]
) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    return subprocess.run(
        ["git", "--no-pager", "-C", str(repo_root), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        check=False,
    )


def inspect_git_branch_diff(
    repo_root: pathlib.Path,
    base_ref: str = "HEAD",
    head_ref: str = "HEAD",
    diff_style: str = "three-dot",
) -> dict[str, Any]:
    """Inspecte les branches et diffs Git (3 points A...B vs 2 points A..B) en lecture seule."""
    repo_root = pathlib.Path(repo_root).resolve()
    errors: list[str] = []
    inferred: list[str] = []
    not_demonstrated: list[str] = [
        "Regles de protection de branche configurees cote GitHub (require PR, status checks, signed commits)",
        "Signature GPG/SSH distante des commits sur origin sans verification reseau",
    ]
    observed: dict[str, Any] = {
        "repo_root": str(repo_root),
        "base_ref": base_ref,
        "head_ref": head_ref,
        "diff_style": diff_style,
        "current_branch": None,
        "on_protected_branch": False,
        "base_sha": None,
        "head_sha": None,
        "merge_base_sha": None,
        "base_synced_with_merge_base": False,
        "changed_files": [],
        "changed_count": 0,
        "impacted_k3_scopes": [],
    }

    if diff_style not in ALLOWED_DIFF_STYLES:
        errors.append(f"fail_closed_invalid_diff_style:{diff_style}")
    if not _validate_git_ref(base_ref):
        errors.append(f"fail_closed_invalid_git_ref:base:{base_ref}")
    if not _validate_git_ref(head_ref):
        errors.append(f"fail_closed_invalid_git_ref:head:{head_ref}")

    git_bin = shutil.which("git")
    if not git_bin:
        errors.append("git_binary_missing")
    elif not (repo_root / ".git").exists():
        errors.append(f"git_repo_missing:{repo_root}")

    if not errors:
        branch_proc = _run_git_readonly(
            repo_root, ["rev-parse", "--abbrev-ref", "HEAD"]
        )
        if branch_proc.returncode == 0:
            cur_branch = branch_proc.stdout.strip()
            observed["current_branch"] = cur_branch
            observed["on_protected_branch"] = (
                cur_branch.lower() in PROTECTED_BRANCHES
            )

        base_proc = _run_git_readonly(
            repo_root, ["rev-parse", "--verify", "--end-of-options", base_ref]
        )
        if base_proc.returncode != 0:
            errors.append(f"git_ref_not_found:{base_ref}")
        else:
            observed["base_sha"] = base_proc.stdout.strip()

        head_proc = _run_git_readonly(
            repo_root, ["rev-parse", "--verify", "--end-of-options", head_ref]
        )
        if head_proc.returncode != 0:
            errors.append(f"git_ref_not_found:{head_ref}")
        else:
            observed["head_sha"] = head_proc.stdout.strip()

    if not errors:
        mb_proc = _run_git_readonly(
            repo_root, ["merge-base", base_ref, head_ref]
        )
        if mb_proc.returncode == 0:
            merge_base_sha = mb_proc.stdout.strip()
            observed["merge_base_sha"] = merge_base_sha
            observed["base_synced_with_merge_base"] = (
                merge_base_sha == observed["base_sha"]
            )
        else:
            not_demonstrated.append(
                f"Aucun ancetre commun (merge-base) entre '{base_ref}' et '{head_ref}'."
            )

        range_expr = (
            f"{base_ref}...{head_ref}"
            if diff_style == "three-dot"
            else f"{base_ref}..{head_ref}"
        )
        diff_proc = _run_git_readonly(
            repo_root, ["diff", "--name-status", range_expr, "--"]
        )
        if diff_proc.returncode != 0:
            errors.append(
                f"git_diff_failed:{diff_proc.stderr.strip() or diff_proc.returncode}"
            )
        else:
            changed_files: list[dict[str, str]] = []
            impacted_scopes: set[str] = set()
            for line in diff_proc.stdout.splitlines():
                stripped = line.strip()
                if not stripped:
                    continue
                parts = stripped.split("\t")
                status_code = parts[0]
                file_path = parts[-1]
                changed_files.append({"status": status_code, "path": file_path})
                for prefix in K3_MANIFEST_PREFIXES:
                    if file_path.startswith(prefix):
                        impacted_scopes.add(prefix.rstrip("/"))
                if file_path in {"pyproject.toml", "BINDER.md", "install_venv.ps1"}:
                    impacted_scopes.add("supela_config")
                elif file_path == "publish_supela_local.ps1":
                    impacted_scopes.add("supela_omega")
            observed["changed_files"] = changed_files
            observed["changed_count"] = len(changed_files)
            observed["impacted_k3_scopes"] = sorted(impacted_scopes)

    if not errors:
        if diff_style == "three-dot":
            inferred.append(
                "La comparaison a 3 points (A...B) isole uniquement les changements introduits par la branche head depuis la base de fusion (equivalent vue PR GitHub)."
            )
        else:
            inferred.append(
                "La comparaison a 2 points (A..B) compare directement les pointes actuelles de base et head."
            )
        if observed["base_synced_with_merge_base"]:
            inferred.append(
                "La branche base correspond au merge-base : les comparaisons a 2 points et a 3 points sont identiques."
            )

    report: dict[str, Any] = {
        "schema": "supela-git-branch-diff/v1",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "PASS" if not errors else "FAIL_CLOSED",
        "errors": errors,
        "observed": observed,
        "inferred": inferred,
        "not_demonstrated": not_demonstrated,
        "rule4_metadata": {
            "status": "DRAFT",
            "proofs": [
                "Validation fail-closed des references Git sans injection d'options",
                "Execution lecture seule git --no-pager avec GIT_TERMINAL_PROMPT=0",
            ],
            "temporal_context_utc": "2026-12-06T00:00:00Z",
            "revision_conditions": [
                "Nouveau commit sur la branche de travail ou mise a jour de la branche de base",
                "Evolution de la cartographie des manifestes INTEGRITY.json",
            ],
            "archiving_mode": "local-git-sha256-k3",
        },
    }
    report["k3_sha256"] = _seal_payload(report)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Pont et validateur Zero-Trust Supela-K3-Omega pour Serena MCP x Arborescence."
    )
    parser.add_argument(
        "--mode",
        choices=("validate", "inspect-global", "client-config", "git-diff"),
        default="validate",
        help="Mode d'execution (defaut: validate).",
    )
    parser.add_argument(
        "--repo-root",
        type=pathlib.Path,
        default=pathlib.Path(__file__).resolve().parent.parent,
        help="Racine du depot Supela.",
    )
    parser.add_argument(
        "--global-config",
        type=pathlib.Path,
        default=None,
        help="Chemin optionnel vers serena_config.yml global.",
    )
    parser.add_argument(
        "--check-global",
        action="store_true",
        help="Inclut l'audit lecture seule de ~/.serena/serena_config.yml lors de --mode validate.",
    )
    parser.add_argument(
        "--client",
        choices=tuple(sorted(ALLOWED_CLIENTS)),
        default="antigravity",
        help="Client MCP cible pour --mode client-config.",
    )
    parser.add_argument(
        "--backend",
        choices=tuple(sorted(ALLOWED_BACKENDS)),
        default="LSP",
        help="Backend documente pour --mode client-config.",
    )
    parser.add_argument(
        "--base",
        default="HEAD",
        help="Reference Git de base pour --mode git-diff (defaut: HEAD).",
    )
    parser.add_argument(
        "--head",
        default="HEAD",
        help="Reference Git cible pour --mode git-diff (defaut: HEAD).",
    )
    parser.add_argument(
        "--diff-style",
        choices=tuple(sorted(ALLOWED_DIFF_STYLES)),
        default="three-dot",
        help="Style de diff Git : three-dot (A...B, vue PR) ou two-dot (A..B).",
    )
    args = parser.parse_args(argv)

    if args.mode == "validate":
        report = validate_serena_integration(
            repo_root=args.repo_root,
            check_global_config=args.check_global,
            global_config_path=args.global_config,
        )
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0 if report["status"] == "PASS" else 1

    if args.mode == "inspect-global":
        report = inspect_global_serena_config(
            global_config_path=args.global_config,
            repo_root=args.repo_root,
        )
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0 if report["status"] == "PASS" else 1

    if args.mode == "git-diff":
        report = inspect_git_branch_diff(
            repo_root=args.repo_root,
            base_ref=args.base,
            head_ref=args.head,
            diff_style=args.diff_style,
        )
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0 if report["status"] == "PASS" else 1

    cfg = generate_mcp_client_config(
        repo_root=args.repo_root,
        client=args.client,
        backend=args.backend,
    )
    print(json.dumps(cfg, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
