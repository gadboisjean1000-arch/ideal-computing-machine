# -*- coding: utf-8 -*-
"""Executeur local deterministe Supela-Bench avec journal JSONL scelle K3."""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any


def seal_trajectory_record(record: dict[str, Any]) -> dict[str, Any]:
    """Calcule le SHA-256 canonique (k3_sha256) sur une trajectoire et l'attache."""
    body = {k: v for k, v in record.items() if k != "k3_sha256"}
    canonical = json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")
    sealed = dict(body)
    sealed["k3_sha256"] = hashlib.sha256(canonical).hexdigest()
    return sealed


def _run_task_tests(test_file: pathlib.Path, app_dir: pathlib.Path) -> tuple[int, str]:
    env = os.environ.copy()
    env["SUPELA_TASK_APP_DIR"] = str(app_dir)
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", str(test_file), "-v"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    output = (proc.stdout + "\n" + proc.stderr).strip()
    return proc.returncode, output


def run_local_oracle(
    task_dir: pathlib.Path,
    audit_log: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Execute la boucle oracle locale (etat casse -> solve_local.py -> verification)."""
    task_dir = pathlib.Path(task_dir).resolve()
    workspace_src = task_dir / "environment" / "workspace"
    test_file = task_dir / "tests" / "test_outputs.py"
    solve_local = task_dir / "solution" / "solve_local.py"

    started_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
    t0 = time.monotonic()

    if not workspace_src.is_dir() or not test_file.is_file() or not solve_local.is_file():
        record = seal_trajectory_record(
            {
                "task_id": task_dir.name,
                "started_utc": started_utc,
                "duration_ms": 0,
                "initial_reward": None,
                "final_reward": 0,
                "status": "FAIL_CLOSED",
                "errors": ["missing_oracle_artifacts"],
                "observed": {"task_dir": str(task_dir)},
                "inferred": [],
                "not_demonstrated": ["Execution oracle incomplete"],
            }
        )
        return record

    errors: list[str] = []
    with tempfile.TemporaryDirectory() as tmpdir:
        app_dir = pathlib.Path(tmpdir) / "app"
        shutil.copytree(workspace_src, app_dir)

        init_rc, _ = _run_task_tests(test_file, app_dir)
        initial_reward = 1 if init_rc == 0 else 0
        if initial_reward != 0:
            errors.append("initial_state_already_passing_expected_failure")

        solve_proc = subprocess.run(
            [sys.executable, str(solve_local), str(app_dir)],
            capture_output=True,
            text=True,
            check=False,
        )
        if solve_proc.returncode != 0:
            errors.append(f"solve_local_failed:{solve_proc.returncode}")

        final_rc, _ = _run_task_tests(test_file, app_dir)
        final_reward = 1 if final_rc == 0 else 0
        if final_reward != 1:
            errors.append("final_state_tests_failed")

    duration_ms = int((time.monotonic() - t0) * 1000)
    passed = (initial_reward == 0) and (final_reward == 1) and (not errors)

    record = seal_trajectory_record(
        {
            "task_id": task_dir.name,
            "started_utc": started_utc,
            "duration_ms": duration_ms,
            "initial_reward": initial_reward,
            "final_reward": final_reward,
            "status": "PASS" if passed else "FAIL_CLOSED",
            "errors": errors,
            "observed": {
                "python_version": sys.version.split()[0],
                "initial_tests_rc": init_rc,
                "solve_rc": solve_proc.returncode,
                "final_tests_rc": final_rc,
            },
            "inferred": [
                "L'etat initial echoue bien aux assertions de securite et la solution oracle locale resout la tache sans regression."
                if passed
                else "La trajectoire oracle locale ne respecte pas la transition 0 -> 1 attendue."
            ],
            "not_demonstrated": [
                "Execution dans le conteneur Docker Harbor isole (Dockerfile / test.sh)",
                "Evaluation d'un agent LLM externe sur la tache",
            ],
        }
    )

    if audit_log is not None:
        audit_path = pathlib.Path(audit_log)
        audit_path.parent.mkdir(parents=True, exist_ok=True)
        with audit_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    return record


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Executeur oracle local Supela-Bench."
    )
    parser.add_argument(
        "--task",
        required=True,
        help="Identifiant de la tache sous supela_bench/tasks/.",
    )
    parser.add_argument(
        "--repo-root",
        type=pathlib.Path,
        default=pathlib.Path(__file__).resolve().parent.parent,
        help="Racine du depot Supela.",
    )
    parser.add_argument(
        "--audit-log",
        type=pathlib.Path,
        default=None,
        help="Chemin optionnel d'un fichier JSONL pour archiver la trajectoire scellee.",
    )
    args = parser.parse_args(argv)
    task_dir = args.repo_root / "supela_bench" / "tasks" / args.task
    record = run_local_oracle(task_dir=task_dir, audit_log=args.audit_log)
    print(json.dumps(record, indent=2, ensure_ascii=False))
    return 0 if record["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
