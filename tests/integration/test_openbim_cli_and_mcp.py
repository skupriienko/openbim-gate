"""Integration tests for CLI commands and MCP 2026-07-28 stdio JSON-RPC 2.0 server."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from ifc43_ids_openbim_gate import cli
from ifc43_ids_openbim_gate.mcp_server import PROTOCOL_VERSION, serve_stdio


def test_cli_all_subcommands(
    tmp_path: Path,
    sample_ifc_step: str,
    sample_ids_xml: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ifc_file = tmp_path / "model.ifc"
    ids_file = tmp_path / "spec.ids"
    ifc_file.write_text(sample_ifc_step, encoding="utf-8")
    ids_file.write_text(sample_ids_xml, encoding="utf-8")

    assert cli.main(["healthcheck", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "ok"

    assert cli.main(["check-schema", str(ifc_file), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["valid"] is True

    assert cli.main(["inspect-ifc", str(ifc_file), "--json"]) == 0
    ifc_out = json.loads(capsys.readouterr().out)
    assert ifc_out["schema_version"] == "IFC4X3_ADD2"

    assert cli.main(["inspect-ids", str(ids_file), "--json"]) == 0
    ids_out = json.loads(capsys.readouterr().out)
    assert ids_out["specification_count"] == 1

    assert cli.main(["validate", str(ifc_file), "--ids", str(ids_file), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["valid"] is True


def test_mcp_stdio_full_session(sample_ifc_step: str, sample_ids_xml: str) -> None:
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": PROTOCOL_VERSION}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "ping"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "ifc_verify_ids", "arguments": {"ifc": sample_ifc_step, "ids": sample_ids_xml}},
        },
        {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {"name": "ifc_check_schema_version", "arguments": {"ifc": sample_ifc_step}},
        },
    ]
    stdin = io.StringIO("\n".join(json.dumps(r) for r in requests) + "\n")
    stdout = io.StringIO()
    assert serve_stdio(stdin=stdin, stdout=stdout) == 0

    responses = [json.loads(line) for line in stdout.getvalue().strip().splitlines()]
    assert len(responses) == 5
    assert responses[0]["result"]["protocolVersion"] == PROTOCOL_VERSION
    assert responses[1]["result"] == {}
    assert len(responses[2]["result"]["tools"]) >= 4

    val_payload = json.loads(responses[3]["result"]["content"][0]["text"])
    assert val_payload["valid"] is True

    sch_payload = json.loads(responses[4]["result"]["content"][0]["text"])
    assert sch_payload["schema_version"] == "IFC4X3_ADD2"
