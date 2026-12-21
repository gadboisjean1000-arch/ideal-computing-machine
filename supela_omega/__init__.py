# -*- coding: utf-8 -*-
"""Module Supela-K3-Omega complet (scripts durcis, Coq, IaC Cilium/Terraform, Passeport & Docs)."""

from .passport import (
    build_birth_certificate,
    build_compliance_passport,
    render_passport_markdown,
)
from .premium_ops import (
    evaluate_tri_axial_premium,
    export_premium_bundle,
    get_operational_toolkit_catalog,
    render_premium_markdown,
)
from .validator import validate_supela_omega
from .zenodo_deposit import (
    build_zenodo_deposit_archive,
    prepare_zenodo_upload,
    validate_zenodo_orcid_metadata,
    verify_orcid_checksum,
)

__all__ = [
    "build_birth_certificate",
    "build_compliance_passport",
    "build_zenodo_deposit_archive",
    "evaluate_tri_axial_premium",
    "export_premium_bundle",
    "get_operational_toolkit_catalog",
    "prepare_zenodo_upload",
    "render_passport_markdown",
    "render_premium_markdown",
    "validate_supela_omega",
    "validate_zenodo_orcid_metadata",
    "verify_orcid_checksum",
]
