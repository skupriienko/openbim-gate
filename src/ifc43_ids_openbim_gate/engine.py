"""Core buildingSMART IFC 4.3 STEP/XML & IDS 1.0 OpenBIM Facet Verifier engine."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Any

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

MAX_PAYLOAD_BYTES = 16 * 1024 * 1024  # 16 MiB
SUPPORTED_IFC43_SCHEMAS = frozenset({"IFC4X3", "IFC4X3_ADD1", "IFC4X3_ADD2"})

_XXE_RE = re.compile(r"<!\s*(DOCTYPE|ENTITY)\b", re.IGNORECASE)
_FILE_SCHEMA_RE = re.compile(r"FILE_SCHEMA\s*\(\s*\(\s*'([^']+)'", re.IGNORECASE)
_STEP_ENTITY_RE = re.compile(r"^\s*(#\d+)\s*=\s*([A-Z0-9_]+)\s*\((.*)\)\s*;\s*$", re.DOTALL | re.IGNORECASE)


def _local_name(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def _find_child(parent: ET.Element, name: str) -> ET.Element | None:
    for child in parent:
        if _local_name(child.tag) == name:
            return child
    return None


def _find_children(parent: ET.Element, name: str) -> list[ET.Element]:
    return [child for child in parent if _local_name(child.tag) == name]


def _parse_xml_safe(xml_data: str | bytes) -> tuple[ET.Element | None, list[ValidationFinding]]:
    xml_bytes = xml_data.encode("utf-8") if isinstance(xml_data, str) else xml_data
    findings: list[ValidationFinding] = []
    if len(xml_bytes) > MAX_PAYLOAD_BYTES:
        findings.append(
            ValidationFinding(
                code="OPENBIM_XML_TOO_LARGE",
                severity=Severity.ERROR,
                message=f"XML payload exceeds {MAX_PAYLOAD_BYTES} bytes limit.",
            )
        )
        return None, findings

    text_check = xml_bytes.decode("utf-8", errors="replace")
    if _XXE_RE.search(text_check):
        findings.append(
            ValidationFinding(
                code="OPENBIM_XXE_FORBIDDEN",
                severity=Severity.ERROR,
                message="XML DOCTYPE/ENTITY declarations are forbidden (XXE protection).",
            )
        )
        return None, findings

    try:
        root = ET.fromstring(xml_bytes)  # noqa: S314
    except ET.ParseError as exc:
        findings.append(
            ValidationFinding(
                code="OPENBIM_XML_MALFORMED",
                severity=Severity.ERROR,
                message=f"Malformed XML: {exc}",
            )
        )
        return None, findings

    return root, findings


def _split_step_args(arg_str: str) -> list[str]:
    """Split top-level comma-separated STEP arguments respecting quotes and parentheses."""
    args: list[str] = []
    buf: list[str] = []
    depth = 0
    in_quote = False
    i = 0
    while i < len(arg_str):
        ch = arg_str[i]
        if ch == "'":
            if in_quote and i + 1 < len(arg_str) and arg_str[i + 1] == "'":
                buf.append("''")
                i += 2
                continue
            in_quote = not in_quote
            buf.append(ch)
        elif not in_quote:
            if ch == "(":
                depth += 1
                buf.append(ch)
            elif ch == ")":
                depth = max(0, depth - 1)
                buf.append(ch)
            elif ch == "," and depth == 0:
                args.append("".join(buf).strip())
                buf = []
                i += 1
                continue
            else:
                buf.append(ch)
        else:
            buf.append(ch)
        i += 1
    if buf or arg_str.endswith(","):
        args.append("".join(buf).strip())
    return args


def _unquote_step(val: str) -> str | None:
    s = val.strip()
    if s == "$" or s == "*":
        return None
    if len(s) >= 2 and s.startswith("'") and s.endswith("'"):
        return s[1:-1].replace("''", "'")
    if len(s) >= 2 and s.startswith(".") and s.endswith("."):
        return s[1:-1]
    # Handle typed wrappers like IFCTEXT('FireRating') or IFCLABEL('A')
    if "(" in s and s.endswith(")"):
        inner = s[s.find("(") + 1 : -1].strip()
        return _unquote_step(inner)
    return s


def _extract_step_refs(val: str) -> list[str]:
    return re.findall(r"#\d+", val)


def parse_ifc_step(text: str) -> tuple[IfcModel | None, list[ValidationFinding]]:
    """Parse an ISO-10303-21 STEP IFC file into an IfcModel."""
    findings: list[ValidationFinding] = []
    if "ISO-10303-21;" not in text or "END-ISO-10303-21;" not in text:
        findings.append(
            ValidationFinding(
                code="IFC_STEP_INVALID_ENVELOPE",
                severity=Severity.ERROR,
                message="STEP file must contain ISO-10303-21; header and END-ISO-10303-21; footer.",
            )
        )
        return None, findings

    schema_match = _FILE_SCHEMA_RE.search(text)
    schema_version = schema_match.group(1).upper() if schema_match else None
    if schema_version is None:
        findings.append(
            ValidationFinding(
                code="IFC_MISSING_FILE_SCHEMA",
                severity=Severity.ERROR,
                message="Missing FILE_SCHEMA in STEP HEADER.",
            )
        )

    raw_entities: dict[str, tuple[str, list[str]]] = {}
    # Join multi-line STEP statements cleanly by splitting on ';' outside quotes
    data_idx = text.find("DATA;")
    end_data_idx = text.find("ENDSEC;", data_idx) if data_idx != -1 else -1
    if data_idx != -1 and end_data_idx != -1:
        data_block = text[data_idx + 5 : end_data_idx]
        for stmt in data_block.split(";"):
            candidate = stmt.strip()
            if not candidate:
                continue
            m = _STEP_ENTITY_RE.match(candidate + ";")
            if m:
                step_id, ifc_type, arg_str = m.group(1), m.group(2).upper(), m.group(3)
                raw_entities[step_id] = (ifc_type, _split_step_args(arg_str))

    # Build property sets, classifications, and materials maps
    prop_single_values: dict[str, tuple[str, str]] = {}
    prop_sets: dict[str, tuple[str, dict[str, str]]] = {}
    class_refs: dict[str, tuple[str, str]] = {}
    materials: dict[str, str] = {}
    material_layers: dict[str, str] = {}
    material_layer_sets: dict[str, list[str]] = {}
    material_usages: dict[str, list[str]] = {}

    for step_id, (ifc_type, args) in raw_entities.items():
        if ifc_type == "IFCPROPERTYSINGLEVALUE" and len(args) >= 3:
            p_name = _unquote_step(args[0]) or ""
            p_val = _unquote_step(args[2]) or ""
            if p_name:
                prop_single_values[step_id] = (p_name, p_val)
        elif ifc_type == "IFCCLASSIFICATIONREFERENCE" and len(args) >= 3:
            c_val = _unquote_step(args[1]) or _unquote_step(args[2]) or ""
            c_sys = _unquote_step(args[2]) or ""
            if len(args) >= 4 and args[3].startswith("#"):
                src_refs = _extract_step_refs(args[3])
                if src_refs and src_refs[0] in raw_entities:
                    _, src_args = raw_entities[src_refs[0]]
                    if len(src_args) >= 3:
                        c_sys = _unquote_step(src_args[2]) or c_sys
            class_refs[step_id] = (c_sys, c_val)
        elif ifc_type == "IFCMATERIAL" and len(args) >= 1:
            mat_name = _unquote_step(args[0])
            if mat_name:
                materials[step_id] = mat_name

    for step_id, (ifc_type, args) in raw_entities.items():
        if ifc_type == "IFCMATERIALLAYER" and len(args) >= 1:
            for ref in _extract_step_refs(args[0]):
                if ref in materials:
                    material_layers[step_id] = materials[ref]
        elif ifc_type == "IFCPROPERTYSET" and len(args) >= 5:
            pset_name = _unquote_step(args[2]) or ""
            props: dict[str, str] = {}
            for ref in _extract_step_refs(args[4]):
                if ref in prop_single_values:
                    k, v = prop_single_values[ref]
                    props[k] = v
            if pset_name:
                prop_sets[step_id] = (pset_name, props)

    for step_id, (ifc_type, args) in raw_entities.items():
        if ifc_type == "IFCMATERIALLAYERSET" and len(args) >= 1:
            mats = [material_layers[r] for r in _extract_step_refs(args[0]) if r in material_layers]
            material_layer_sets[step_id] = mats

    for step_id, (ifc_type, args) in raw_entities.items():
        if ifc_type == "IFCMATERIALLAYERSETUSAGE" and len(args) >= 1:
            for r in _extract_step_refs(args[0]):
                if r in material_layer_sets:
                    material_usages[step_id] = material_layer_sets[r]

    # Build entity records for product/element entities (excluding relationships/metadata)
    skip_types = {
        "IFCPROPERTYSINGLEVALUE",
        "IFCPROPERTYSET",
        "IFCRELDEFINESBYPROPERTIES",
        "IFCCLASSIFICATION",
        "IFCCLASSIFICATIONREFERENCE",
        "IFCRELASSOCIATESCLASSIFICATION",
        "IFCMATERIAL",
        "IFCMATERIALLAYER",
        "IFCMATERIALLAYERSET",
        "IFCMATERIALLAYERSETUSAGE",
        "IFCRELASSOCIATESMATERIAL",
        "IFCOWNERHISTORY",
    }
    entity_map: dict[str, IfcEntityRecord] = {}
    for step_id, (ifc_type, args) in raw_entities.items():
        if ifc_type in skip_types or not ifc_type.startswith("IFC"):
            continue
        global_id = _unquote_step(args[0]) if len(args) > 0 else None
        name = _unquote_step(args[2]) if len(args) > 2 else None
        # PredefinedType is typically the last enum argument on IFC4X3 product types
        predefined: str | None = None
        if args and args[-1].startswith(".") and args[-1].endswith("."):
            predefined = _unquote_step(args[-1])
        entity_map[step_id] = IfcEntityRecord(
            step_id=step_id,
            ifc_type=ifc_type,
            global_id=global_id,
            name=name,
            predefined_type=predefined,
        )

    # Resolve relationships
    for _, (ifc_type, args) in raw_entities.items():
        if ifc_type == "IFCRELDEFINESBYPROPERTIES" and len(args) >= 6:
            related = _extract_step_refs(args[4])
            prop_refs = _extract_step_refs(args[5])
            for obj_ref in related:
                if obj_ref in entity_map:
                    for p_ref in prop_refs:
                        if p_ref in prop_sets:
                            pset_name, props = prop_sets[p_ref]
                            entity_map[obj_ref].property_sets.setdefault(pset_name, {}).update(props)
        elif ifc_type == "IFCRELASSOCIATESCLASSIFICATION" and len(args) >= 6:
            related = _extract_step_refs(args[4])
            cls_refs = _extract_step_refs(args[5])
            for obj_ref in related:
                if obj_ref in entity_map:
                    for c_ref in cls_refs:
                        if c_ref in class_refs:
                            entity_map[obj_ref].classifications.append(class_refs[c_ref])
        elif ifc_type == "IFCRELASSOCIATESMATERIAL" and len(args) >= 6:
            related = _extract_step_refs(args[4])
            mat_refs = _extract_step_refs(args[5])
            for obj_ref in related:
                if obj_ref in entity_map:
                    for m_ref in mat_refs:
                        if m_ref in materials:
                            entity_map[obj_ref].materials.append(materials[m_ref])
                        elif m_ref in material_layer_sets:
                            entity_map[obj_ref].materials.extend(material_layer_sets[m_ref])
                        elif m_ref in material_usages:
                            entity_map[obj_ref].materials.extend(material_usages[m_ref])

    return IfcModel(source_format="STEP", schema_version=schema_version, entities=list(entity_map.values())), findings


def parse_ifc_xml(xml_data: str | bytes) -> tuple[IfcModel | None, list[ValidationFinding]]:
    """Parse an IFCXML document into an IfcModel."""
    root, findings = _parse_xml_safe(xml_data)
    if root is None:
        return None, findings

    schema_version: str | None = None
    header = _find_child(root, "header")
    if header is not None:
        fs = _find_child(header, "file_schema")
        if fs is not None:
            item = _find_child(fs, "item")
            if item is not None and item.text:
                schema_version = item.text.strip().upper()
    if schema_version is None:
        schema_version = root.attrib.get("schema", "IFC4X3_ADD2").upper()

    entities: list[IfcEntityRecord] = []
    for idx, el in enumerate(root.iter(), start=1):
        tag = _local_name(el.tag)
        if not tag.startswith("Ifc") or tag in ("IfcPropertySet", "IfcPropertySingleValue", "IfcMaterial"):
            continue
        ent = IfcEntityRecord(
            step_id=el.attrib.get("id", f"xml-{idx}"),
            ifc_type=tag.upper(),
            global_id=el.attrib.get("GlobalId"),
            name=el.attrib.get("Name"),
            predefined_type=el.attrib.get("PredefinedType"),
        )
        for child in el:
            c_tag = _local_name(child.tag)
            if c_tag == "PropertySet":
                pset_name = child.attrib.get("Name", "")
                props = {
                    p.attrib.get("Name", ""): p.attrib.get("NominalValue", p.text or "")
                    for p in child
                    if p.attrib.get("Name")
                }
                if pset_name:
                    ent.property_sets[pset_name] = props
            elif c_tag == "Classification":
                sys_name = child.attrib.get("System", "")
                val = child.attrib.get("Identification", "")
                ent.classifications.append((sys_name, val))
            elif c_tag == "Material" and child.attrib.get("Name"):
                ent.materials.append(child.attrib["Name"])
        entities.append(ent)

    return IfcModel(source_format="IFCXML", schema_version=schema_version, entities=entities), findings


def parse_ifc(ifc_data: str | bytes) -> tuple[IfcModel | None, list[ValidationFinding]]:
    """Auto-detect STEP vs IFCXML and parse into an IfcModel."""
    text = ifc_data.decode("utf-8", errors="replace") if isinstance(ifc_data, bytes) else ifc_data
    stripped = text.lstrip()
    if stripped.startswith("<"):
        return parse_ifc_xml(text)
    return parse_ifc_step(text)


def _parse_ids_value(el: ET.Element | None) -> ValueConstraint | None:
    if el is None:
        return None
    sv = _find_child(el, "simpleValue")
    if sv is not None:
        return ValueConstraint(kind="exact", values=((sv.text or "").strip(),))
    restriction = _find_child(el, "restriction")
    if restriction is not None:
        patterns = [p.attrib["value"] for p in _find_children(restriction, "pattern") if "value" in p.attrib]
        if patterns:
            return ValueConstraint(kind="pattern", values=tuple(patterns))
        enums = [e.attrib["value"] for e in _find_children(restriction, "enumeration") if "value" in e.attrib]
        if enums:
            return ValueConstraint(kind="enumeration", values=tuple(enums))
    return ValueConstraint(kind="any", values=())


def parse_ids_xml(ids_data: str | bytes) -> tuple[list[IdsSpecification], list[ValidationFinding]]:
    """Parse a buildingSMART IDS 1.0 XML specification."""
    root, findings = _parse_xml_safe(ids_data)
    if root is None:
        return [], findings

    if _local_name(root.tag) != "ids":
        findings.append(
            ValidationFinding(
                code="IDS_INVALID_ROOT",
                severity=Severity.ERROR,
                message=f"IDS root element must be 'ids', got '{_local_name(root.tag)}'.",
            )
        )
        return [], findings

    specs: list[IdsSpecification] = []
    specs_el = _find_child(root, "specifications")
    if specs_el is None:
        findings.append(
            ValidationFinding(
                code="IDS_MISSING_SPECIFICATIONS",
                severity=Severity.ERROR,
                message="IDS document is missing <specifications> element.",
            )
        )
        return [], findings

    for spec_el in _find_children(specs_el, "specification"):
        spec_name = spec_el.attrib.get("name", "UnnamedSpecification")
        ifc_ver_raw = spec_el.attrib.get("ifcVersion", "")
        ifc_versions = tuple(v.strip().upper() for v in ifc_ver_raw.split() if v.strip())

        app_entities: list[EntityFacet] = []
        app_classes: list[ClassificationFacet] = []
        app_mats: list[MaterialFacet] = []
        app_el = _find_child(spec_el, "applicability")
        if app_el is not None:
            for ent_el in _find_children(app_el, "entity"):
                name_c = _parse_ids_value(_find_child(ent_el, "name"))
                if name_c is not None:
                    app_entities.append(
                        EntityFacet(
                            name=name_c,
                            predefined_type=_parse_ids_value(_find_child(ent_el, "predefinedType")),
                        )
                    )
            for cl_el in _find_children(app_el, "classification"):
                sys_c = _parse_ids_value(_find_child(cl_el, "system"))
                if sys_c is not None:
                    app_classes.append(
                        ClassificationFacet(system=sys_c, value=_parse_ids_value(_find_child(cl_el, "value")))
                    )
            for m_el in _find_children(app_el, "material"):
                app_mats.append(MaterialFacet(value=_parse_ids_value(_find_child(m_el, "value"))))

        req_entities: list[EntityFacet] = []
        req_props: list[PropertyFacet] = []
        req_classes: list[ClassificationFacet] = []
        req_mats: list[MaterialFacet] = []
        req_el = _find_child(spec_el, "requirements")
        if req_el is not None:
            for ent_el in _find_children(req_el, "entity"):
                name_c = _parse_ids_value(_find_child(ent_el, "name"))
                if name_c is not None:
                    req_entities.append(
                        EntityFacet(
                            name=name_c,
                            predefined_type=_parse_ids_value(_find_child(ent_el, "predefinedType")),
                        )
                    )
            for p_el in _find_children(req_el, "property"):
                pset_c = _parse_ids_value(_find_child(p_el, "propertySet"))
                base_c = _parse_ids_value(_find_child(p_el, "baseName"))
                if pset_c is not None and base_c is not None:
                    req_props.append(
                        PropertyFacet(
                            property_set=pset_c,
                            base_name=base_c,
                            data_type=p_el.attrib.get("dataType"),
                            value=_parse_ids_value(_find_child(p_el, "value")),
                        )
                    )
            for cl_el in _find_children(req_el, "classification"):
                sys_c = _parse_ids_value(_find_child(cl_el, "system"))
                if sys_c is not None:
                    req_classes.append(
                        ClassificationFacet(system=sys_c, value=_parse_ids_value(_find_child(cl_el, "value")))
                    )
            for m_el in _find_children(req_el, "material"):
                req_mats.append(MaterialFacet(value=_parse_ids_value(_find_child(m_el, "value"))))

        specs.append(
            IdsSpecification(
                name=spec_name,
                ifc_versions=ifc_versions,
                applicability_entities=tuple(app_entities),
                applicability_classifications=tuple(app_classes),
                applicability_materials=tuple(app_mats),
                req_entities=tuple(req_entities),
                req_properties=tuple(req_props),
                req_classifications=tuple(req_classes),
                req_materials=tuple(req_mats),
            )
        )

    return specs, findings


def _matches_constraint(actual: str | None, constraint: ValueConstraint, *, case_insensitive: bool = False) -> bool:
    if constraint.kind == "any":
        return actual is not None and actual != ""
    if actual is None:
        return False
    target = actual.upper() if case_insensitive else actual
    if constraint.kind == "exact":
        return any((v.upper() if case_insensitive else v) == target for v in constraint.values)
    if constraint.kind == "enumeration":
        return any((v.upper() if case_insensitive else v) == target for v in constraint.values)
    if constraint.kind == "pattern":
        flags = re.IGNORECASE if case_insensitive else 0
        return any(re.fullmatch(pat, actual, flags=flags) is not None for pat in constraint.values)
    return False


def _entity_is_applicable(ent: IfcEntityRecord, spec: IdsSpecification) -> bool:
    if spec.applicability_entities:
        matched_ent = False
        for ef in spec.applicability_entities:
            if _matches_constraint(ent.ifc_type, ef.name, case_insensitive=True) and (
                ef.predefined_type is None
                or _matches_constraint(ent.predefined_type, ef.predefined_type, case_insensitive=True)
            ):
                matched_ent = True
                break
        if not matched_ent:
            return False

    if spec.applicability_classifications:
        matched_cls = any(
            _matches_constraint(sys_name, cf.system)
            and (cf.value is None or _matches_constraint(val, cf.value))
            for cf in spec.applicability_classifications
            for sys_name, val in ent.classifications
        )
        if not matched_cls:
            return False

    if spec.applicability_materials:
        matched_mat = any(
            mf.value is None or _matches_constraint(mat, mf.value)
            for mf in spec.applicability_materials
            for mat in ent.materials
        )
        if not matched_mat:
            return False

    return True


def check_entity_facets(ent: IfcEntityRecord, spec: IdsSpecification) -> list[ValidationFinding]:
    """Verify a single applicable IfcEntityRecord against all IDS requirement facets."""
    findings: list[ValidationFinding] = []

    for ef in spec.req_entities:
        if not _matches_constraint(ent.ifc_type, ef.name, case_insensitive=True):
            findings.append(
                ValidationFinding(
                    code="IDS_ENTITY_MISMATCH",
                    severity=Severity.ERROR,
                    message=f"Entity {ent.step_id} ({ent.ifc_type}) failed required entity name {ef.name.values}.",
                    spec_name=spec.name,
                    entity_id=ent.step_id,
                )
            )
        if ef.predefined_type is not None and not _matches_constraint(
            ent.predefined_type, ef.predefined_type, case_insensitive=True
        ):
            findings.append(
                ValidationFinding(
                    code="IDS_PREDEFINED_TYPE_MISMATCH",
                    severity=Severity.ERROR,
                    message=(
                        f"Entity {ent.step_id} ({ent.ifc_type}) PredefinedType='{ent.predefined_type}' "
                        f"failed {ef.predefined_type.values}."
                    ),
                    spec_name=spec.name,
                    entity_id=ent.step_id,
                )
            )

    for pf in spec.req_properties:
        matched_prop = False
        for pset_name, props in ent.property_sets.items():
            if not _matches_constraint(pset_name, pf.property_set):
                continue
            for prop_name, prop_val in props.items():
                if not _matches_constraint(prop_name, pf.base_name):
                    continue
                if pf.value is None or _matches_constraint(prop_val, pf.value):
                    matched_prop = True
                    break
            if matched_prop:
                break
        if not matched_prop:
            findings.append(
                ValidationFinding(
                    code="IDS_PROPERTY_MISSING_OR_INVALID",
                    severity=Severity.ERROR,
                    message=(
                        f"Entity {ent.step_id} ({ent.ifc_type}) missing or invalid property "
                        f"{pf.property_set.values}.{pf.base_name.values}."
                    ),
                    spec_name=spec.name,
                    entity_id=ent.step_id,
                )
            )

    for cf in spec.req_classifications:
        matched_cls = any(
            _matches_constraint(sys_name, cf.system)
            and (cf.value is None or _matches_constraint(val, cf.value))
            for sys_name, val in ent.classifications
        )
        if not matched_cls:
            findings.append(
                ValidationFinding(
                    code="IDS_CLASSIFICATION_MISSING_OR_INVALID",
                    severity=Severity.ERROR,
                    message=(
                        f"Entity {ent.step_id} ({ent.ifc_type}) missing required classification "
                        f"system={cf.system.values}."
                    ),
                    spec_name=spec.name,
                    entity_id=ent.step_id,
                )
            )

    for mf in spec.req_materials:
        if not ent.materials:
            matched_mat = False
        elif mf.value is None:
            matched_mat = True
        else:
            matched_mat = any(_matches_constraint(mat, mf.value) for mat in ent.materials)
        if not matched_mat:
            findings.append(
                ValidationFinding(
                    code="IDS_MATERIAL_MISSING_OR_INVALID",
                    severity=Severity.ERROR,
                    message=(
                        f"Entity {ent.step_id} ({ent.ifc_type}) missing required material "
                        f"{mf.value.values if mf.value else '*'}."
                    ),
                    spec_name=spec.name,
                    entity_id=ent.step_id,
                )
            )

    return findings


def check_ifc_schema_version(ifc_data: str | bytes) -> ValidationReport:
    """Check whether an IFC STEP or IFCXML file conforms to IFC 4.3 (IFC4X3 / IFC4X3_ADD2)."""
    model, findings = parse_ifc(ifc_data)
    if model is None:
        return ValidationReport(
            valid=False,
            schema_version=None,
            source_format=None,
            entity_count=0,
            specification_count=0,
            findings=findings,
        )

    if model.schema_version not in SUPPORTED_IFC43_SCHEMAS:
        findings.append(
            ValidationFinding(
                code="IFC_NOT_IFC43_SCHEMA",
                severity=Severity.ERROR,
                message=f"Expected IFC 4.3 schema ({sorted(SUPPORTED_IFC43_SCHEMAS)}), got '{model.schema_version}'.",
            )
        )

    return ValidationReport(
        valid=not any(f.severity == Severity.ERROR for f in findings),
        schema_version=model.schema_version,
        source_format=model.source_format,
        entity_count=len(model.entities),
        specification_count=0,
        findings=findings,
    )


def verify_ifc_against_ids(ifc_data: str | bytes, ids_data: str | bytes) -> ValidationReport:
    """Verify an IFC 4.3 STEP/XML model against a buildingSMART IDS 1.0 specification."""
    model, ifc_findings = parse_ifc(ifc_data)
    specs, ids_findings = parse_ids_xml(ids_data)
    findings: list[ValidationFinding] = [*ifc_findings, *ids_findings]

    if model is None:
        return ValidationReport(
            valid=False,
            schema_version=None,
            source_format=None,
            entity_count=0,
            specification_count=len(specs),
            findings=findings,
        )

    if model.schema_version not in SUPPORTED_IFC43_SCHEMAS:
        findings.append(
            ValidationFinding(
                code="IFC_NOT_IFC43_SCHEMA",
                severity=Severity.WARNING,
                message=f"Model schema '{model.schema_version}' is not IFC 4.3 ({sorted(SUPPORTED_IFC43_SCHEMAS)}).",
            )
        )

    for spec in specs:
        if spec.ifc_versions and not any(v in SUPPORTED_IFC43_SCHEMAS for v in spec.ifc_versions):
            findings.append(
                ValidationFinding(
                    code="IDS_SPEC_NOT_IFC43",
                    severity=Severity.WARNING,
                    message=f"Specification '{spec.name}' targets {spec.ifc_versions}, not IFC4X3.",
                    spec_name=spec.name,
                )
            )
        applicable = [ent for ent in model.entities if _entity_is_applicable(ent, spec)]
        for ent in applicable:
            findings.extend(check_entity_facets(ent, spec))

    return ValidationReport(
        valid=not any(f.severity == Severity.ERROR for f in findings),
        schema_version=model.schema_version,
        source_format=model.source_format,
        entity_count=len(model.entities),
        specification_count=len(specs),
        findings=findings,
    )


def check_single_entity_dict(entity_dict: dict[str, Any], spec_xml: str) -> ValidationReport:
    """Verify a single JSON-described IFC entity against an IDS 1.0 specification XML."""
    specs, findings = parse_ids_xml(spec_xml)
    ent = IfcEntityRecord(
        step_id=str(entity_dict.get("step_id", "#1")),
        ifc_type=str(entity_dict.get("ifc_type", "")).upper(),
        global_id=entity_dict.get("global_id"),
        name=entity_dict.get("name"),
        predefined_type=entity_dict.get("predefined_type"),
        property_sets=dict(entity_dict.get("property_sets") or {}),
        classifications=[tuple(c) for c in (entity_dict.get("classifications") or [])],
        materials=list(entity_dict.get("materials") or []),
    )
    for spec in specs:
        if _entity_is_applicable(ent, spec):
            findings.extend(check_entity_facets(ent, spec))
    return ValidationReport(
        valid=not any(f.severity == Severity.ERROR for f in findings),
        schema_version="IFC4X3_ADD2",
        source_format="JSON",
        entity_count=1,
        specification_count=len(specs),
        findings=findings,
    )
