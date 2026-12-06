---
name: nbrain-dicom-sr-ihe-air
description: DICOM PS3.16 TID 1500 Structured Reporting, IHE AI Results (AIR) & HL7 FHIR R4 translator MCP
---

# `nbrain-dicom-sr-ihe-air` Agent Skill

Use this skill whenever an AI agent or backend service must deterministically execute or audit `nbrain-dicom-sr-ihe-air` workflows without hallucinating regulatory formulas or clinical codes.

## MCP Tools
- `build_ihe_air_tid1500_sr`
- `validate_ihe_air_sr`
- `translate_dicom_sr_to_fhir_r4`
- `validate_or_mint_dicom_uid`

## Quick CLI / MCP Invocation
```bash
python -m nbrain_dicom_sr_ihe_air.mcp_server
```
