"""JSON-RPC 2.0 stdio Model Context Protocol (MCP) server for nbrain-dicom-sr-ihe-air."""
from __future__ import annotations

import json
import sys
from typing import Any

from .engine import (
    build_tid1500_dicomweb_sr,
    generate_dicom_uid,
    translate_tid1500_to_fhir_r4,
    validate_dicom_uid,
    validate_ihe_air_tid1500_sr,
)

TOOLS = [
    {
        "name": "build_ihe_air_tid1500_sr",
        "description": "Build a DICOMweb PS3.18 JSON Structured Report (TID 1500 & IHE AI Results AIR) from AI pathology findings and/or cephalometric measurements.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "patient_id": {"type": "string"},
                "study_instance_uid": {"type": "string"},
                "referenced_series_uid": {"type": "string"},
                "referenced_sop_uid": {"type": "string"},
                "algorithm_name": {"type": "string"},
                "algorithm_version": {"type": "string"},
                "findings": {"type": "array", "items": {"type": "object"}},
                "measurements": {"type": "array", "items": {"type": "object"}},
            },
            "required": [
                "patient_id",
                "study_instance_uid",
                "referenced_series_uid",
                "referenced_sop_uid",
                "algorithm_name",
                "algorithm_version",
            ],
        },
    },
    {
        "name": "validate_ihe_air_sr",
        "description": "Audit a DICOMweb Structured Report JSON against IHE AI Results (AIR) patient-safety rules and DICOM TID 1500 invariants.",
        "inputSchema": {
            "type": "object",
            "properties": {"sr_json": {"type": "object"}},
            "required": ["sr_json"],
        },
    },
    {
        "name": "translate_dicom_sr_to_fhir_r4",
        "description": "Translate an IHE AIR TID 1500 DICOMweb Structured Report into an HL7 FHIR R4 transaction Bundle (ImagingStudy + Device + Observations + preliminary DiagnosticReport).",
        "inputSchema": {
            "type": "object",
            "properties": {"sr_json": {"type": "object"}},
            "required": ["sr_json"],
        },
    },
    {
        "name": "validate_or_mint_dicom_uid",
        "description": "Validate an existing DICOM UID (PS3.5 <=64 chars, no leading zeros) or deterministically mint a 2.25.<UUIDv5-int> UID from a seed.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "uid": {"type": "string"},
                "seed": {"type": "string"},
            },
        },
    },
]


def handle_rpc(req: dict[str, Any]) -> dict[str, Any] | None:
    method = req.get("method")
    req_id = req.get("id")
    if method == "notifications/initialized":
        return None
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "nbrain-dicom-sr-ihe-air", "version": "1.0.0"},
            },
        }
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = req.get("params", {})
        name = params.get("name")
        args = params.get("arguments", {})
        try:
            if name == "build_ihe_air_tid1500_sr":
                out = build_tid1500_dicomweb_sr(
                    patient_id=args["patient_id"],
                    study_instance_uid=args["study_instance_uid"],
                    referenced_series_uid=args["referenced_series_uid"],
                    referenced_sop_uid=args["referenced_sop_uid"],
                    algorithm_name=args["algorithm_name"],
                    algorithm_version=args["algorithm_version"],
                    findings=args.get("findings", []),
                    measurements=args.get("measurements", []),
                )
            elif name == "validate_ihe_air_sr":
                out = validate_ihe_air_tid1500_sr(args["sr_json"])
            elif name == "translate_dicom_sr_to_fhir_r4":
                out = translate_tid1500_to_fhir_r4(args["sr_json"])
            elif name == "validate_or_mint_dicom_uid":
                if args.get("seed"):
                    minted = generate_dicom_uid(args["seed"])
                    out = validate_dicom_uid(minted)
                else:
                    out = validate_dicom_uid(args.get("uid", ""))
            else:
                raise ValueError(f"Unknown tool: {name}")
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}]},
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "isError": True,
                    "content": [{"type": "text", "text": json.dumps({"error": str(exc)})}],
                },
            }
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] in ("--version", "-v"):
        print("nbrain-dicom-sr-ihe-air 1.0.0")
        return
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        resp = handle_rpc(json.loads(line))
        if resp is not None:
            print(json.dumps(resp, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
