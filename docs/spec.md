# `openbim-gate` Specification (v1.0.1)

## Overview

Stop BIM handover rejections before site coordination. Verifies IFC 4.3 STEP/XML models against buildingSMART IDS 1.0 Entity, PropertySet, Classification, and Material facets offline.

## Problem Statement

AEC teams fail client BIM handover gates when IFC 4.3 deliverables miss required IDS 1.0 PropertySets, Uniclass/OmniClass classifications, or material assignments. Discovering missing facets at milestone sign-off forces costly model rework.

## Public Python API (`openbim_gate`)

- `SUPPORTED_IFC43_SCHEMAS`
- `ClassificationFacet`
- `EntityFacet`
- `IdsSpecification`
- `IfcEntityRecord`
- `IfcModel`
- `LicenseStatus`
- `MaterialFacet`
- `PropertyFacet`
- `Severity`
- `ValidationFinding`
- `ValidationReport`
- `ValueConstraint`
- `__version__`
- `check_entity_facets`
- `check_ifc_schema_version`
- `check_license`
- `check_single_entity_dict`
- `parse_ids_xml`
- `parse_ifc`
- `parse_ifc_step`
- `parse_ifc_xml`
- `verify_ifc_against_ids`

## CLI Interface

Primary entrypoint: `openbim-gate`

Subcommands:

- `validate`
- `inspect-ifc`
- `inspect-ids`
- `check-schema`
- `healthcheck`

Exit codes:
- `0`: Validation passed or informational command succeeded.
- `1`: Validation failed (errors detected) or invalid arguments.

## MCP Server

Run `openbim-gate-mcp` for stdio Model Context Protocol integration.

## Security & Determinism

- Zero `#![forbid(unsafe_code)]` violations across Python and Rust sources.
- Zero hardcoded credentials or secret tokens.
- Offline-first deterministic validation by default.
