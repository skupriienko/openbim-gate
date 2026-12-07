"""Fuzz tests for malformed STEP/XML inputs and MCP 4 MiB frame guard."""

from __future__ import annotations

import io
import json

from ifc43_ids_openbim_gate.engine import parse_ids_xml, parse_ifc
from ifc43_ids_openbim_gate.mcp_server import MAX_MESSAGE_BYTES, serve_stdio


def test_fuzz_malformed_step_and_ids_never_crash() -> None:
    for payload in ("", "   ", "ISO-10303-21;", "<ids>", "<not-ids/>", "\x00\xff"):
        model, m_findings = parse_ifc(payload)
        assert model is None or isinstance(m_findings, list)
        specs, s_findings = parse_ids_xml(payload)
        assert isinstance(specs, list)
        assert isinstance(s_findings, list)


def test_fuzz_mcp_4mib_guard_and_bad_json() -> None:
    oversized = "x" * (MAX_MESSAGE_BYTES + 128)
    stdin = io.StringIO(oversized + "\n{bad-json}\n[]\n")
    stdout = io.StringIO()
    assert serve_stdio(stdin=stdin, stdout=stdout) == 0
    lines = [json.loads(line) for line in stdout.getvalue().strip().splitlines()]
    assert len(lines) == 3
    assert lines[0]["error"]["code"] == -32600
    assert lines[1]["error"]["code"] == -32700
    assert lines[2]["error"]["code"] == -32600
