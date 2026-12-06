# AGENTS.md — `nbrain-dicom-sr-ihe-air`

## Purpose
DICOM PS3.16 TID 1500 Structured Reporting, IHE AI Results (AIR) & HL7 FHIR R4 translator MCP

## Architecture & Invariants
- Package root: `src/nbrain_dicom_sr_ihe_air/` (pure Python 3.10+ stdlib, zero external dependencies).
- MCP Server: `python -m nbrain_dicom_sr_ihe_air.mcp_server` (JSON-RPC 2.0 over `stdio`).
- Exposed MCP Tools:
- `build_ihe_air_tid1500_sr`
- `validate_ihe_air_sr`
- `translate_dicom_sr_to_fhir_r4`
- `validate_or_mint_dicom_uid`

## Verification Command
```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```
