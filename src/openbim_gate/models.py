"""Data models for buildingSMART IFC 4.3 STEP/XML and IDS 1.0 OpenBIM Gate."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any


class Severity(StrEnum):
    """Validation finding severity."""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass(frozen=True, slots=True)
class ValueConstraint:
    """IDS 1.0 value constraint (simpleValue, xs:pattern, or xs:enumeration)."""

    kind: str  # "exact" | "pattern" | "enumeration" | "any"
    values: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        """Serialize constraint."""
        return {"kind": self.kind, "values": list(self.values)}


@dataclass(frozen=True, slots=True)
class EntityFacet:
    """IDS 1.0 Entity facet."""

    name: ValueConstraint
    predefined_type: ValueConstraint | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize entity facet."""
        return {
            "name": self.name.to_dict(),
            "predefined_type": self.predefined_type.to_dict() if self.predefined_type else None,
        }


@dataclass(frozen=True, slots=True)
class PropertyFacet:
    """IDS 1.0 Property facet."""

    property_set: ValueConstraint
    base_name: ValueConstraint
    data_type: str | None = None
    value: ValueConstraint | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize property facet."""
        return {
            "property_set": self.property_set.to_dict(),
            "base_name": self.base_name.to_dict(),
            "data_type": self.data_type,
            "value": self.value.to_dict() if self.value else None,
        }


@dataclass(frozen=True, slots=True)
class ClassificationFacet:
    """IDS 1.0 Classification facet."""

    system: ValueConstraint
    value: ValueConstraint | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize classification facet."""
        return {
            "system": self.system.to_dict(),
            "value": self.value.to_dict() if self.value else None,
        }


@dataclass(frozen=True, slots=True)
class MaterialFacet:
    """IDS 1.0 Material facet."""

    value: ValueConstraint | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize material facet."""
        return {"value": self.value.to_dict() if self.value else None}


@dataclass(frozen=True, slots=True)
class IdsSpecification:
    """Single IDS 1.0 specification with applicability and requirements."""

    name: str
    ifc_versions: tuple[str, ...]
    applicability_entities: tuple[EntityFacet, ...] = ()
    applicability_classifications: tuple[ClassificationFacet, ...] = ()
    applicability_materials: tuple[MaterialFacet, ...] = ()
    req_entities: tuple[EntityFacet, ...] = ()
    req_properties: tuple[PropertyFacet, ...] = ()
    req_classifications: tuple[ClassificationFacet, ...] = ()
    req_materials: tuple[MaterialFacet, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        """Serialize IDS specification."""
        return {
            "name": self.name,
            "ifc_versions": list(self.ifc_versions),
            "applicability_entities": [e.to_dict() for e in self.applicability_entities],
            "req_entities": [e.to_dict() for e in self.req_entities],
            "req_properties": [p.to_dict() for p in self.req_properties],
            "req_classifications": [c.to_dict() for c in self.req_classifications],
            "req_materials": [m.to_dict() for m in self.req_materials],
        }


@dataclass(slots=True)
class IfcEntityRecord:
    """Normalized IFC entity with resolved PropertySets, Classifications, and Materials."""

    step_id: str
    ifc_type: str
    global_id: str | None
    name: str | None
    predefined_type: str | None
    property_sets: dict[str, dict[str, str]] = field(default_factory=dict)
    classifications: list[tuple[str, str]] = field(default_factory=list)
    materials: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Serialize IFC entity record."""
        return {
            "step_id": self.step_id,
            "ifc_type": self.ifc_type,
            "global_id": self.global_id,
            "name": self.name,
            "predefined_type": self.predefined_type,
            "property_sets": self.property_sets,
            "classifications": [list(c) for c in self.classifications],
            "materials": self.materials,
        }


@dataclass(frozen=True, slots=True)
class IfcModel:
    """Parsed IFC 4.3 STEP or IFCXML model."""

    source_format: str  # "STEP" | "IFCXML"
    schema_version: str | None
    entities: list[IfcEntityRecord]

    def summary_dict(self) -> dict[str, Any]:
        """Return compact summary dictionary."""
        type_counts: dict[str, int] = {}
        for ent in self.entities:
            type_counts[ent.ifc_type] = type_counts.get(ent.ifc_type, 0) + 1
        return {
            "source_format": self.source_format,
            "schema_version": self.schema_version,
            "entity_count": len(self.entities),
            "type_counts": type_counts,
        }


@dataclass(frozen=True, slots=True)
class ValidationFinding:
    """Single deterministic validation finding."""

    code: str
    severity: Severity
    message: str
    spec_name: str | None = None
    entity_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize finding."""
        return asdict(self)


@dataclass(frozen=True, slots=True)
class ValidationReport:
    """Complete IFC 4.3 + IDS 1.0 verification report."""

    valid: bool
    schema_version: str | None
    source_format: str | None
    entity_count: int
    specification_count: int
    findings: list[ValidationFinding] = field(default_factory=list)

    @property
    def error_count(self) -> int:
        """Return count of error-level findings."""
        return sum(1 for f in self.findings if f.severity == Severity.ERROR)

    @property
    def warning_count(self) -> int:
        """Return count of warning-level findings."""
        return sum(1 for f in self.findings if f.severity == Severity.WARNING)

    def to_dict(self) -> dict[str, Any]:
        """Serialize report to a JSON-compatible dictionary."""
        return {
            "valid": self.valid,
            "schema_version": self.schema_version,
            "source_format": self.source_format,
            "entity_count": self.entity_count,
            "specification_count": self.specification_count,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "findings": [f.to_dict() for f in self.findings],
        }
