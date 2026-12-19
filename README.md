# `openbim-gate`

![Version](https://img.shields.io/badge/version-1.0.1-blue)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](https://www.python.org/downloads/)

**buildingSMART IFC 4.3 & IDS 1.0 OpenBIM Verifier** — Stop BIM handover rejections before site coordination. Verifies IFC 4.3 STEP/XML models against buildingSMART IDS 1.0 Entity, PropertySet, Classification, and Material facets offline.

## Why This Exists

AEC teams fail client BIM handover gates when IFC 4.3 deliverables miss required IDS 1.0 PropertySets, Uniclass/OmniClass classifications, or material assignments. Discovering missing facets at milestone sign-off forces costly model rework.

## Quickstart & Verified Examples

Install editable or from source in Python 3.11+:

```bash
pip install -e .
openbim-gate healthcheck --json
python examples/quickstart.py
```

Key capabilities:

- **Zero Runtime Python Dependencies:** Runs on Python `>=3.11` standard library.
- **Deterministic Validation:** Repeatable pass/fail outputs suited for CI/CD gates and pre-flight audits.
- **MCP Server (`openbim-gate-mcp`):** Exposes deterministic validation tools over stdio MCP.

## Technical Architecture & Specialist Reference

See [docs/spec.md](docs/spec.md) for the full technical specification, schema rules, and exit codes.

- `src/openbim_gate/__init__.py`: Public Python API (23 exported symbols).
- `src/openbim_gate/cli.py`: CLI entrypoint supporting `validate, inspect-ifc, inspect-ids, check-schema, healthcheck` subcommands.
- `src/openbim_gate/mcp_server.py`: Stdio MCP server entrypoint (`openbim-gate-mcp`).
- `examples/quickstart.py`: Runnable end-to-end verification script.
- `tests/`: Unit, integration, property, and mutation/fuzz test suites.

## When NOT to Use

- **Not a 3D Geometry Kernel:** Audits IFC 4.3 STEP/XML metadata and IDS 1.0 facets rather than rendering 3D meshes or clash geometry.
- **Not an Authoring Tool Plugin:** Runs standalone in Python CI/CD pipelines without Revit, Archicad, or Blender.
- **Not a bSDD Online Client:** Evaluates local IDS XML specifications deterministically offline.

## Maintainer

Serhii Kupriienko (@skupriienko) — https://github.com/skupriienko · https://skupriienko.github.io/
