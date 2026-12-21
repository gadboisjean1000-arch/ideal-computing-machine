"""Module souverain Supela-Bench compatible Harbor et cline-bench."""

from __future__ import annotations

from typing import Any

__all__ = [
    "validate_task",
    "validate_bench",
    "run_local_oracle",
    "seal_trajectory_record",
    "call_mistral_chat",
]


def __getattr__(name: str) -> Any:
    if name in ("validate_task", "validate_bench"):
        from . import validator

        return getattr(validator, name)
    if name in ("run_local_oracle", "seal_trajectory_record"):
        from . import runner

        return getattr(runner, name)
    if name == "call_mistral_chat":
        from . import mistral_adapter

        return getattr(mistral_adapter, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
