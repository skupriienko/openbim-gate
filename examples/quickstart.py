"""Quickstart example for openbim-gate."""

from openbim_gate import check_ifc_schema_version


def main() -> None:
    report = check_ifc_schema_version("IFC4X3_ADD2")
    print(f"Schema supported: {report.valid} | Findings: {len(report.findings)}")


if __name__ == "__main__":
    main()
