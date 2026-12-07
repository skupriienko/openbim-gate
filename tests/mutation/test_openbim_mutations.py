"""Mutation tests verifying missing/tampered PropertySet, Classification, and Material facets fail."""

from __future__ import annotations

from ifc43_ids_openbim_gate.engine import verify_ifc_against_ids


def test_mutation_invalid_fire_rating_property_detected(sample_ifc_step: str, sample_ids_xml: str) -> None:
    mutated = sample_ifc_step.replace("REI60", "REI15")
    report = verify_ifc_against_ids(mutated, sample_ids_xml)
    assert report.valid is False
    assert any(f.code == "IDS_PROPERTY_MISSING_OR_INVALID" for f in report.findings)


def test_mutation_invalid_classification_detected(sample_ifc_step: str, sample_ids_xml: str) -> None:
    mutated = sample_ifc_step.replace("EF_25_10", "XX_99_00")
    report = verify_ifc_against_ids(mutated, sample_ids_xml)
    assert report.valid is False
    assert any(f.code == "IDS_CLASSIFICATION_MISSING_OR_INVALID" for f in report.findings)


def test_mutation_invalid_material_detected(sample_ifc_step: str, sample_ids_xml: str) -> None:
    mutated = sample_ifc_step.replace("Reinforced Concrete", "Timber")
    report = verify_ifc_against_ids(mutated, sample_ids_xml)
    assert report.valid is False
    assert any(f.code == "IDS_MATERIAL_MISSING_OR_INVALID" for f in report.findings)


def test_mutation_missing_step_footer_detected(sample_ifc_step: str, sample_ids_xml: str) -> None:
    mutated = sample_ifc_step.replace("END-ISO-10303-21;", "")
    report = verify_ifc_against_ids(mutated, sample_ids_xml)
    assert report.valid is False
    assert any(f.code == "IFC_STEP_INVALID_ENVELOPE" for f in report.findings)
