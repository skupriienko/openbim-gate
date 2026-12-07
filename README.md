# ifc43-ids-openbim-gate

Zero-dependency **buildingSMART IFC 4.3 STEP/XML** & **Information Delivery Specification (IDS 1.0)** OpenBIM Facet (**Entity / PropertySet / Classification / Material**) Verifier.

## Features

- **IFC 4.3 STEP (`ISO-10303-21`) & IFCXML Parser**: Parses `FILE_SCHEMA` (`IFC4X3_ADD2`, `IFC4X3`, `IFC4`, `IFC2X3`), entities (`IFCWALL`, `IFCSLAB`, etc.), `IFCPROPERTYSET` / `IFCPROPERTYSINGLEVALUE` via `IFCRELDEFINESBYPROPERTIES`, `IFCCLASSIFICATIONREFERENCE` via `IFCRELASSOCIATESCLASSIFICATION`, and `IFCMATERIAL` / `IFCMATERIALLAYERSET` via `IFCRELASSOCIATESMATERIAL`.
- **IDS 1.0 Facet Verifier**: Evaluates `entity`, `property`, `classification`, and `material` applicability and requirement facets, supporting exact `simpleValue`, `xs:pattern` regex, and `xs:enumeration` restrictions.
- **XXE & Size Guards**: Blocks `<!DOCTYPE` / `<!ENTITY` XML payloads and enforces a 16 MiB XML / 4 MiB MCP frame guard.
- **MCP 2026-07-28 Stdio Server**: Exposes 5 deterministic JSON-RPC 2.0 tools over stdio.

## Usage

Requires Python `>= 3.11` with zero third-party runtime dependencies.

```bash
ifc43-ids-openbim-gate validate model.ifc --ids spec.ids --json
ifc43-ids-openbim-gate inspect-ifc model.ifc --json
ifc43-ids-openbim-gate-mcp
```

## Licensing

- **Core**: Apache License, Version 2.0 ([LICENSE](LICENSE)).
- **Enterprise / Commercial**: Common Paper SLA v1.0 ([LICENSE-COMMERCIAL.md](LICENSE-COMMERCIAL.md)).
