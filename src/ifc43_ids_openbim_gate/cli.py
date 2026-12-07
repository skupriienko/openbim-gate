"""Command-line interface for ifc43-ids-openbim-gate."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ifc43_ids_openbim_gate import __version__
from ifc43_ids_openbim_gate.engine import (
    check_ifc_schema_version,
    parse_ids_xml,
    parse_ifc,
    verify_ifc_against_ids,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ifc43-ids-openbim-gate",
        description="buildingSMART IFC 4.3 STEP/XML & IDS 1.0 OpenBIM Facet Verifier",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate", help="Verify an IFC 4.3 STEP/XML model against an IDS 1.0 spec")
    p_val.add_argument("ifc_path", type=Path, help="Path to IFC (.ifc or .ifcxml) file")
    p_val.add_argument("--ids", type=Path, required=True, help="Path to IDS 1.0 (.ids) XML file")
    p_val.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")

    p_ifc = sub.add_parser("inspect-ifc", help="Inspect IFC 4.3 STEP/XML entities, psets, and materials")
    p_ifc.add_argument("ifc_path", type=Path, help="Path to IFC file")
    p_ifc.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")

    p_ids = sub.add_parser("inspect-ids", help="Inspect an IDS 1.0 XML specification")
    p_ids.add_argument("ids_path", type=Path, help="Path to IDS XML file")
    p_ids.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")

    p_sch = sub.add_parser("check-schema", help="Check IFC 4.3 schema conformance")
    p_sch.add_argument("ifc_path", type=Path, help="Path to IFC file")
    p_sch.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")

    p_hc = sub.add_parser("healthcheck", help="Check CLI readiness")
    p_hc.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")

    return parser


def main(argv: list[str] | None = None) -> int:
    """Entry point for ifc43-ids-openbim-gate CLI."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "healthcheck":
        payload = {"status": "ok", "version": __version__, "standards": ["IFC4X3_ADD2", "IDS 1.0"]}
        if args.as_json:
            print(json.dumps(payload))
        else:
            print(f"ifc43-ids-openbim-gate {__version__} OK (IFC4X3_ADD2 / IDS 1.0)")
        return 0

    if args.command == "inspect-ids":
        ids_path: Path = args.ids_path
        if not ids_path.is_file():
            print(f"Error: file not found: {ids_path}", file=sys.stderr)
            return 2
        specs, findings = parse_ids_xml(ids_path.read_bytes())
        if args.as_json:
            print(
                json.dumps(
                    {
                        "specification_count": len(specs),
                        "specifications": [s.to_dict() for s in specs],
                        "findings": [f.to_dict() for f in findings],
                    }
                )
            )
        else:
            print(f"IDS 1.0 Specifications: {len(specs)}")
            for spec in specs:
                print(f"  - {spec.name} ({', '.join(spec.ifc_versions)})")
        return 0 if not findings else 1

    ifc_path: Path = args.ifc_path
    if not ifc_path.is_file():
        print(f"Error: file not found: {ifc_path}", file=sys.stderr)
        return 2
    ifc_bytes = ifc_path.read_bytes()

    if args.command == "inspect-ifc":
        model, findings = parse_ifc(ifc_bytes)
        if model is None:
            if args.as_json:
                print(json.dumps({"valid": False, "findings": [f.to_dict() for f in findings]}))
            else:
                print("Failed to parse IFC model.")
            return 1
        if args.as_json:
            print(json.dumps({**model.summary_dict(), "entities": [e.to_dict() for e in model.entities]}))
        else:
            print(f"{model.source_format} ({model.schema_version}): {len(model.entities)} entities")
        return 0

    if args.command == "check-schema":
        report = check_ifc_schema_version(ifc_bytes)
        if args.as_json:
            print(json.dumps(report.to_dict()))
        else:
            state = "PASS" if report.valid else "FAIL"
            print(f"IFC Schema Check: {state} ({report.schema_version})")
        return 0 if report.valid else 1

    if args.command == "validate":
        ids_file: Path = args.ids
        if not ids_file.is_file():
            print(f"Error: file not found: {ids_file}", file=sys.stderr)
            return 2
        report = verify_ifc_against_ids(ifc_bytes, ids_file.read_bytes())
        if args.as_json:
            print(json.dumps(report.to_dict()))
        else:
            state = "PASS" if report.valid else "FAIL"
            print(
                f"IFC 4.3 + IDS 1.0 Gate: {state} "
                f"(errors={report.error_count}, warnings={report.warning_count})"
            )
            for finding in report.findings:
                print(f"  [{finding.severity.value.upper()}] {finding.code}: {finding.message}")
        return 0 if report.valid else 1

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
