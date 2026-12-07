"""MCP 2026-07-28 stdio JSON-RPC 2.0 server for ifc43-ids-openbim-gate."""

from __future__ import annotations

import json
import sys
from typing import Any, TextIO

from ifc43_ids_openbim_gate import __version__
from ifc43_ids_openbim_gate.engine import (
    check_ifc_schema_version,
    check_single_entity_dict,
    parse_ids_xml,
    parse_ifc,
    verify_ifc_against_ids,
)
from ifc43_ids_openbim_gate.license_guard import check_license

PROTOCOL_VERSION = "2026-07-28"
MAX_MESSAGE_BYTES = 4 * 1024 * 1024  # 4 MiB guard

TOOLS: list[dict[str, Any]] = [
    {
        "name": "ifc_verify_ids",
        "description": (
            "Verify a buildingSMART IFC 4.3 STEP or IFCXML model against an IDS 1.0 "
            "Information Delivery Specification XML."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "ifc": {"type": "string", "description": "IFC 4.3 STEP or IFCXML content."},
                "ids": {"type": "string", "description": "IDS 1.0 specification XML content."},
            },
            "required": ["ifc", "ids"],
        },
    },
    {
        "name": "ifc_inspect_model",
        "description": "Parse IFC 4.3 STEP/XML and return schema version, entity counts, and facet metadata.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "ifc": {"type": "string", "description": "IFC 4.3 STEP or IFCXML content."},
            },
            "required": ["ifc"],
        },
    },
    {
        "name": "ids_inspect_spec",
        "description": "Parse an IDS 1.0 XML specification and return applicability and requirement facets.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "ids": {"type": "string", "description": "IDS 1.0 specification XML content."},
            },
            "required": ["ids"],
        },
    },
    {
        "name": "ifc_check_schema_version",
        "description": "Validate IFC STEP/XML envelope and check IFC 4.3 (IFC4X3 / IFC4X3_ADD2) conformance.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "ifc": {"type": "string", "description": "IFC 4.3 STEP or IFCXML content."},
            },
            "required": ["ifc"],
        },
    },
    {
        "name": "ifc_check_entity_facets",
        "description": "Check a single JSON-described IFC entity against an IDS 1.0 specification XML.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "entity": {"type": "object", "description": "Normalized IFC entity JSON object."},
                "ids": {"type": "string", "description": "IDS 1.0 specification XML content."},
            },
            "required": ["entity", "ids"],
        },
    },
]


def _jsonrpc_result(req_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _jsonrpc_error(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def _tool_text_result(payload: dict[str, Any], *, is_error: bool = False) -> dict[str, Any]:
    return {
        "content": [{"type": "text", "text": json.dumps(payload)}],
        "isError": is_error,
    }


def _dispatch_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "ifc_verify_ids":
        report = verify_ifc_against_ids(str(args.get("ifc", "")), str(args.get("ids", "")))
        return _tool_text_result(report.to_dict(), is_error=not report.valid)

    if name == "ifc_inspect_model":
        model, findings = parse_ifc(str(args.get("ifc", "")))
        if model is None:
            return _tool_text_result({"valid": False, "findings": [f.to_dict() for f in findings]}, is_error=True)
        return _tool_text_result(
            {**model.summary_dict(), "entities": [e.to_dict() for e in model.entities]},
            is_error=False,
        )

    if name == "ids_inspect_spec":
        specs, findings = parse_ids_xml(str(args.get("ids", "")))
        has_err = bool(findings)
        return _tool_text_result(
            {
                "specification_count": len(specs),
                "specifications": [s.to_dict() for s in specs],
                "findings": [f.to_dict() for f in findings],
            },
            is_error=has_err,
        )

    if name == "ifc_check_schema_version":
        report = check_ifc_schema_version(str(args.get("ifc", "")))
        return _tool_text_result(report.to_dict(), is_error=not report.valid)

    if name == "ifc_check_entity_facets":
        entity_obj = dict(args.get("entity") or {})
        report = check_single_entity_dict(entity_obj, str(args.get("ids", "")))
        return _tool_text_result(report.to_dict(), is_error=not report.valid)

    raise KeyError(f"Unknown tool: {name}")


def handle_request(msg: dict[str, Any]) -> dict[str, Any] | None:
    """Handle a single JSON-RPC 2.0 MCP request."""
    method = msg.get("method")
    req_id = msg.get("id")

    if method == "notifications/initialized":
        return None

    if method == "initialize":
        return _jsonrpc_result(
            req_id,
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "ifc43-ids-openbim-gate", "version": __version__},
            },
        )

    if method == "ping":
        return _jsonrpc_result(req_id, {})

    if method == "tools/list":
        return _jsonrpc_result(req_id, {"tools": TOOLS})

    if method == "tools/call":
        lic = check_license()
        if not lic.authorized:
            return _jsonrpc_error(req_id, -32002, f"License required: {lic.reason}")

        params = msg.get("params")
        if not isinstance(params, dict):
            return _jsonrpc_error(req_id, -32602, "Invalid params: expected object.")
        tool_name = params.get("name")
        if not isinstance(tool_name, str):
            return _jsonrpc_error(req_id, -32602, "Invalid params: missing tool name.")
        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            return _jsonrpc_error(req_id, -32602, "Invalid params: arguments must be an object.")
        try:
            result = _dispatch_tool(tool_name, arguments)
        except KeyError as exc:
            return _jsonrpc_error(req_id, -32601, str(exc))
        except (ValueError, TypeError) as exc:
            return _jsonrpc_error(req_id, -32602, str(exc))
        return _jsonrpc_result(req_id, result)

    return _jsonrpc_error(req_id, -32601, f"Method not found: {method}")


def serve_stdio(stdin: TextIO = sys.stdin, stdout: TextIO = sys.stdout) -> int:
    """Run the MCP stdio JSON-RPC 2.0 loop with a 4 MiB line guard."""
    for raw_line in stdin:
        if len(raw_line.encode("utf-8", errors="replace")) > MAX_MESSAGE_BYTES:
            err = _jsonrpc_error(None, -32600, f"Message exceeds {MAX_MESSAGE_BYTES} bytes limit.")
            stdout.write(json.dumps(err) + "\n")
            stdout.flush()
            continue

        stripped = raw_line.strip()
        if not stripped:
            continue

        try:
            payload = json.loads(stripped)
        except json.JSONDecodeError as exc:
            err = _jsonrpc_error(None, -32700, f"Parse error: {exc}")
            stdout.write(json.dumps(err) + "\n")
            stdout.flush()
            continue

        if not isinstance(payload, dict):
            err = _jsonrpc_error(None, -32600, "Invalid Request: expected JSON object.")
            stdout.write(json.dumps(err) + "\n")
            stdout.flush()
            continue

        response = handle_request(payload)
        if response is not None:
            stdout.write(json.dumps(response) + "\n")
            stdout.flush()

    return 0


def main() -> int:
    """Entry point for ifc43-ids-openbim-gate-mcp."""
    return serve_stdio()


if __name__ == "__main__":
    raise SystemExit(main())
