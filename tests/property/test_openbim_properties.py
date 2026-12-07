"""Property-based tests for IFC 4.3 schemas and IDS 1.0 pattern/enumeration constraints."""

from __future__ import annotations

from ifc43_ids_openbim_gate.engine import SUPPORTED_IFC43_SCHEMAS, check_ifc_schema_version, verify_ifc_against_ids


def test_property_all_ifc43_schemas_accepted(sample_ifc_step: str) -> None:
    for schema in sorted(SUPPORTED_IFC43_SCHEMAS):
        step = sample_ifc_step.replace("FILE_SCHEMA(('IFC4X3_ADD2'));", f"FILE_SCHEMA(('{schema}'));")
        report = check_ifc_schema_version(step)
        assert report.valid is True


def test_property_ids_pattern_accepts_all_fire_ratings(sample_ifc_step: str, sample_ids_xml: str) -> None:
    for rating in ("REI30", "REI60", "REI90", "REI120"):
        step = sample_ifc_step.replace("REI60", rating)
        report = verify_ifc_against_ids(step, sample_ids_xml)
        assert report.valid is True


def test_property_ids_enumeration_constraint_enforced(sample_ifc_step: str, sample_ids_xml: str) -> None:
    enum_ids = sample_ids_xml.replace(
        '<xs:pattern value="REI(30|60|90|120)"/>',
        '<xs:enumeration value="REI60"/><xs:enumeration value="REI90"/>',
    )
    assert verify_ifc_against_ids(sample_ifc_step, enum_ids).valid is True
    assert verify_ifc_against_ids(sample_ifc_step.replace("REI60", "REI30"), enum_ids).valid is False
