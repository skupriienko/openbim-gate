---
name: ifc43-ids-openbim-gate
description: Zero-dependency buildingSMART IFC 4.3 STEP/XML & Information Delivery Specification (IDS 1.0) OpenBIM Facet (Entity/PropertySet/Classification/Material) Verifier.
---

# Skill: buildingSMART IFC 4.3 & IDS 1.0 OpenBIM Gate

Use `ifc43-ids-openbim-gate` to parse IFC 4.3 STEP (`ISO-10303-21`) or IFCXML models and verify Entity, PropertySet, Classification, and Material facets against buildingSMART IDS 1.0 XML specifications.

## CLI Commands

```bash
# 1. Verify an IFC 4.3 model against an IDS 1.0 specification
ifc43-ids-openbim-gate validate model.ifc --ids spec.ids --json

# 2. Inspect IFC 4.3 STEP or IFCXML entities, psets, classifications, materials
ifc43-ids-openbim-gate inspect-ifc model.ifc --json

# 3. Inspect an IDS 1.0 XML specification
ifc43-ids-openbim-gate inspect-ids spec.ids --json

# 4. Check IFC schema version (IFC4X3 / IFC4X3_ADD2)
ifc43-ids-openbim-gate check-schema model.ifc --json

# 5. Start MCP 2026-07-28 stdio server
ifc43-ids-openbim-gate-mcp
```
