import json
import unittest

from nbrain_dicom_sr_ihe_air import (
    build_tid1500_dicomweb_sr,
    generate_dicom_uid,
    translate_tid1500_to_fhir_r4,
    validate_dicom_uid,
    validate_ihe_air_tid1500_sr,
)
from nbrain_dicom_sr_ihe_air.mcp_server import handle_rpc


class TestDicomSrIheAir(unittest.TestCase):
    def test_uid_minting_and_leading_zero_rejection(self):
        uid = generate_dicom_uid("nabd-masr-study-001")
        self.assertTrue(uid.startswith("2.25."))
        self.assertLessEqual(len(uid), 64)
        self.assertTrue(validate_dicom_uid(uid)["valid"])
        self.assertFalse(validate_dicom_uid("1.2.840.01.99")["valid"])
        self.assertFalse(validate_dicom_uid("2.25." + "9" * 65)["valid"])

    def test_tid1500_ihe_air_and_fhir_translation(self):
        study_uid = generate_dicom_uid("study-cxr-101")
        series_uid = generate_dicom_uid("series-cxr-101")
        sop_uid = generate_dicom_uid("sop-cxr-101")
        sr = build_tid1500_dicomweb_sr(
            patient_id="PAT-EG-0091",
            study_instance_uid=study_uid,
            referenced_series_uid=series_uid,
            referenced_sop_uid=sop_uid,
            algorithm_name="NabdMasr-CXR14",
            algorithm_version="2.4.0",
            findings=[
                {"key": "pneumothorax", "probability": "0.9425", "bbox_px": ["120", "85", "310", "290"]},
                {"key": "cardiomegaly", "probability": "0.8120"},
            ],
            measurements=[{"metric": "SNA", "value": "82.40"}, {"metric": "ANB", "value": "2.60"}],
        )
        audit = validate_ihe_air_tid1500_sr(sr)
        self.assertTrue(audit["valid"], audit["errors"])
        self.assertEqual(audit["verification_flag"], "UNVERIFIED")

        bundle = translate_tid1500_to_fhir_r4(sr)
        self.assertEqual(bundle["resourceType"], "Bundle")
        types = [e["resource"]["resourceType"] for e in bundle["entry"]]
        self.assertEqual(types.count("ImagingStudy"), 1)
        self.assertEqual(types.count("Device"), 1)
        self.assertEqual(types.count("Observation"), 4)
        self.assertEqual(types.count("DiagnosticReport"), 1)
        diag = bundle["entry"][-1]["resource"]
        self.assertEqual(diag["status"], "preliminary")

    def test_ihe_air_blocks_verified_ai_spoofing_and_float(self):
        study_uid = generate_dicom_uid("study-2")
        series_uid = generate_dicom_uid("series-2")
        sop_uid = generate_dicom_uid("sop-2")
        with self.assertRaises(TypeError):
            build_tid1500_dicomweb_sr(
                patient_id="P2",
                study_instance_uid=study_uid,
                referenced_series_uid=series_uid,
                referenced_sop_uid=sop_uid,
                algorithm_name="NabdMasr",
                algorithm_version="1.0",
                findings=[{"key": "edema", "probability": 0.75}],
            )
        sr = build_tid1500_dicomweb_sr(
            patient_id="P2",
            study_instance_uid=study_uid,
            referenced_series_uid=series_uid,
            referenced_sop_uid=sop_uid,
            algorithm_name="NabdMasr",
            algorithm_version="1.0",
            findings=[{"key": "edema", "probability": "0.75"}],
        )
        sr["0040A493"]["Value"] = ["VERIFIED"]
        bad_audit = validate_ihe_air_tid1500_sr(sr)
        self.assertFalse(bad_audit["valid"])
        self.assertTrue(any("UNVERIFIED" in e for e in bad_audit["errors"]))

    def test_mcp_rpc_roundtrip(self):
        init = handle_rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        self.assertEqual(init["result"]["serverInfo"]["name"], "nbrain-dicom-sr-ihe-air")
        mint = handle_rpc(
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": "validate_or_mint_dicom_uid", "arguments": {"seed": "ceph-test"}},
            }
        )
        parsed = json.loads(mint["result"]["content"][0]["text"])
        self.assertTrue(parsed["valid"])


if __name__ == "__main__":
    unittest.main()
