"""buildingSMART IFC 4.3 STEP/XML & IDS 1.0 OpenBIM Facet Verifier."""

from __future__ import annotations

from ifc43_ids_openbim_gate.engine import (
    SUPPORTED_IFC43_SCHEMAS,
    check_entity_facets,
    check_ifc_schema_version,
    check_single_entity_dict,
    parse_ids_xml,
    parse_ifc,
    parse_ifc_step,
    parse_ifc_xml,
    verify_ifc_against_ids,
)
from ifc43_ids_openbim_gate.license_guard import LicenseStatus, check_license
from ifc43_ids_openbim_gate.models import (
    ClassificationFacet,
    EntityFacet,
    IdsSpecification,
    IfcEntityRecord,
    IfcModel,
    MaterialFacet,
    PropertyFacet,
    Severity,
    ValidationFinding,
    ValidationReport,
    ValueConstraint,
)

__version__ = "1.0.0"

__all__ = [
    "SUPPORTED_IFC43_SCHEMAS",
    "ClassificationFacet",
    "EntityFacet",
    "IdsSpecification",
    "IfcEntityRecord",
    "IfcModel",
    "LicenseStatus",
    "MaterialFacet",
    "PropertyFacet",
    "Severity",
    "ValidationFinding",
    "ValidationReport",
    "ValueConstraint",
    "__version__",
    "check_entity_facets",
    "check_ifc_schema_version",
    "check_license",
    "check_single_entity_dict",
    "parse_ids_xml",
    "parse_ifc",
    "parse_ifc_step",
    "parse_ifc_xml",
    "verify_ifc_against_ids",
]
