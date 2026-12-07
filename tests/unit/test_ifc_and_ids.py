"""Unit tests for IFC 4.3 STEP/XML parsing, IDS 1.0 facet checks, XXE guard, and license guard."""

from __future__ import annotations

import pytest

from ifc43_ids_openbim_gate.engine import (
    check_ifc_schema_version,
    parse_ifc_xml,
    verify_ifc_against_ids,
)
from ifc43_ids_openbim_gate.license_guard import check_license


def test_valid_ifc43_step_passes_ids(sample_ifc_step: str, sample_ids_xml: str) -> None:
    report = verify_ifc_against_ids(sample_ifc_step, sample_ids_xml)
    assert report.valid is True
    assert report.schema_version == "IFC4X3_ADD2"
    assert report.source_format == "STEP"
    assert report.entity_count == 1
    assert report.specification_count == 1


def test_ifcxml_parses_and_passes_ids(sample_ids_xml: str) -> None:
    ifcxml = """<?xml version="1.0" encoding="UTF-8"?>
    <ifcXML schema="IFC4X3_ADD2">
      <IfcWall id="w1" GlobalId="G1" Name="Wall-01" PredefinedType="STANDARD">
        <PropertySet Name="Pset_WallCommon">
          <Property Name="FireRating" NominalValue="REI60"/>
        </PropertySet>
        <Classification System="Uniclass" Identification="EF_25_10"/>
        <Material Name="Reinforced Concrete"/>
      </IfcWall>
    </ifcXML>"""
    model, findings = parse_ifc_xml(ifcxml)
    assert model is not None
    assert not findings
    report = verify_ifc_against_ids(ifcxml, sample_ids_xml)
    assert report.valid is True


def test_xxe_doctype_blocked_in_ids(sample_ifc_step: str, sample_ids_xml: str) -> None:
    xxe_ids = '<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>' + sample_ids_xml[38:]
    report = verify_ifc_against_ids(sample_ifc_step, xxe_ids)
    assert report.valid is False
    assert any(f.code == "OPENBIM_XXE_FORBIDDEN" for f in report.findings)


def test_check_ifc_schema_version_rejects_ifc2x3(sample_ifc_step: str) -> None:
    legacy = sample_ifc_step.replace("IFC4X3_ADD2", "IFC2X3")
    report = check_ifc_schema_version(legacy)
    assert report.valid is False
    assert any(f.code == "IFC_NOT_IFC43_SCHEMA" for f in report.findings)


def test_license_guard_enforcement(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("IFC_GATE_ENFORCE_LICENSE", "0")
    assert check_license().authorized is True

    monkeypatch.setenv("IFC_GATE_ENFORCE_LICENSE", "1")
    monkeypatch.delenv("IFC_GATE_LICENSE_KEY", raising=False)
    assert check_license().authorized is False

    monkeypatch.setenv("IFC_GATE_LICENSE_KEY", "ifc_gate_live_0123456789abcdef")
    assert check_license().authorized is True
