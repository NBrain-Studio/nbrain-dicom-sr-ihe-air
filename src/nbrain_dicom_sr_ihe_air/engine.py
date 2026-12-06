"""Core DICOM PS3.16 TID 1500, IHE AIR, and HL7 FHIR R4 translation engine."""
from __future__ import annotations

import re
import uuid
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

COMPREHENSIVE_3D_SR_SOP = "1.2.840.10008.5.1.4.1.1.88.33"
EXPLICIT_VR_LE_UID = "1.2.840.10008.1.2.1"
NBRAIN_NAMESPACE = uuid.UUID("6ba7b810-9dad-11d1-80b4-00c04fd430c8")

# Curated SNOMED-CT (SCT), RadLex (RID), and LOINC (LN) mappings for 14 CXR pathologies
CLINICAL_FINDING_ONTOLOGY: dict[str, dict[str, str]] = {
    "cardiomegaly": {"sct": "8186001", "rid": "RID1385", "loinc": "LP199957-4", "display": "Cardiomegaly"},
    "pneumothorax": {"sct": "36118008", "rid": "RID5352", "loinc": "LP74946-2", "display": "Pneumothorax"},
    "pleural_effusion": {"sct": "60046008", "rid": "RID34539", "loinc": "LP74913-2", "display": "Pleural effusion"},
    "consolidation": {"sct": "95436008", "rid": "RID28493", "loinc": "LP199962-4", "display": "Pulmonary consolidation"},
    "edema": {"sct": "19242006", "rid": "RID4872", "loinc": "LP75011-4", "display": "Pulmonary edema"},
    "pneumonia": {"sct": "233604007", "rid": "RID5350", "loinc": "LP74942-1", "display": "Pneumonia"},
    "atelectasis": {"sct": "46621007", "rid": "RID28493", "loinc": "LP72456-4", "display": "Atelectasis"},
    "lung_lesion": {"sct": "301232003", "rid": "RID3874", "loinc": "LP208441-8", "display": "Lung nodule or mass"},
    "fracture": {"sct": "33737001", "rid": "RID4650", "loinc": "LP72969-6", "display": "Rib fracture"},
    "enlarged_cardiomediastinum": {"sct": "443484009", "rid": "RID1384", "loinc": "LP199960-8", "display": "Widened mediastinum"},
    "lung_opacity": {"sct": "263854007", "rid": "RID28530", "loinc": "LP208442-6", "display": "Pulmonary opacity"},
    "pleural_other": {"sct": "41975002", "rid": "RID1362", "loinc": "LP74914-0", "display": "Pleural thickening"},
    "support_devices": {"sct": "405620001", "rid": "RID5568", "loinc": "LP208445-9", "display": "Medical support device"},
    "no_finding": {"sct": "17621005", "rid": "RID13173", "loinc": "LP74500-7", "display": "Normal chest radiograph"},
}

CEPHALOMETRIC_ONTOLOGY: dict[str, dict[str, str]] = {
    "SNA": {"loinc": "81236-2", "sct": "399720008", "unit": "deg", "display": "SNA angle (Sella-Nasion-Subspinale)"},
    "SNB": {"loinc": "81237-0", "sct": "399695003", "unit": "deg", "display": "SNB angle (Sella-Nasion-Supramentale)"},
    "ANB": {"loinc": "81238-8", "sct": "399754004", "unit": "deg", "display": "ANB skeletal discrepancy angle"},
    "FMA": {"loinc": "81239-6", "sct": "248315007", "unit": "deg", "display": "Frankfort-mandibular plane angle"},
    "IMPA": {"loinc": "81240-4", "sct": "248316008", "unit": "deg", "display": "Incisor-mandibular plane angle"},
    "SN_GOGN": {"loinc": "81241-2", "sct": "248317004", "unit": "deg", "display": "SN to Go-Gn mandibular plane angle"},
}

_UID_RE = re.compile(r"^[0-9]+(\.[0-9]+)+$")


def _to_decimal(val: str | int | Decimal, field_name: str) -> Decimal:
    if isinstance(val, float):
        raise TypeError(f"{field_name} must be Decimal, str, or int (IEEE-754 float rejected)")
    try:
        return Decimal(str(val))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Invalid numeric value for {field_name}: {val!r}") from exc


def generate_dicom_uid(seed: str) -> str:
    """Mint a deterministic PS3.5 Section B.2 2.25.<UUIDv5-int> DICOM UID (<=64 chars)."""
    if not seed or not seed.strip():
        raise ValueError("seed must be non-empty")
    u = uuid.uuid5(NBRAIN_NAMESPACE, seed.strip())
    uid = f"2.25.{u.int}"
    return uid[:64]


def validate_dicom_uid(uid: str) -> dict[str, Any]:
    """Validate DICOM UID syntax per DICOM PS3.5 Section 9 (<=64 chars, no leading 0 components)."""
    errors: list[str] = []
    if not isinstance(uid, str) or not uid:
        return {"valid": False, "uid": uid, "errors": ["UID must be a non-empty string"]}
    if len(uid) > 64:
        errors.append(f"UID exceeds 64 characters (got {len(uid)})")
    if not _UID_RE.match(uid):
        errors.append("UID may contain only digits 0-9 separated by single dots")
    else:
        for comp in uid.split("."):
            if len(comp) > 1 and comp.startswith("0"):
                errors.append(f"UID component {comp!r} contains illegal leading zero per PS3.5")
    return {"valid": len(errors) == 0, "uid": uid, "length": len(uid), "errors": errors}


def _dicom_code_item(code_value: str, scheme: str, meaning: str) -> dict[str, Any]:
    return {
        "00080100": {"vr": "SH", "Value": [code_value]},
        "00080102": {"vr": "SH", "Value": [scheme]},
        "00080104": {"vr": "LO", "Value": [meaning]},
    }


def build_tid1500_dicomweb_sr(
    *,
    patient_id: str,
    study_instance_uid: str,
    referenced_series_uid: str,
    referenced_sop_uid: str,
    algorithm_name: str,
    algorithm_version: str,
    findings: list[dict[str, Any]],
    measurements: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build a DICOMweb JSON (application/dicom+json) Comprehensive 3D SR conforming to TID 1500 & IHE AIR."""
    for label, uid_val in [
        ("study_instance_uid", study_instance_uid),
        ("referenced_series_uid", referenced_series_uid),
        ("referenced_sop_uid", referenced_sop_uid),
    ]:
        chk = validate_dicom_uid(uid_val)
        if not chk["valid"]:
            raise ValueError(f"Invalid {label}: {chk['errors']}")

    if not findings and not measurements:
        raise ValueError("At least one AI finding or quantitative measurement is required")

    sr_series_uid = generate_dicom_uid(f"sr-series:{study_instance_uid}:{algorithm_name}:{algorithm_version}")
    sr_sop_uid = generate_dicom_uid(f"sr-sop:{study_instance_uid}:{referenced_sop_uid}:{algorithm_name}:{algorithm_version}")

    measurement_groups: list[dict[str, Any]] = []

    # TID 1001 Observer Context (Device / AI Algorithm)
    observer_items = [
        {
            "0040A010": {"vr": "CS", "Value": ["HAS OBS CONTEXT"]},
            "0040A040": {"vr": "CS", "Value": ["CODE"]},
            "0040A043": {"vr": "SQ", "Value": [_dicom_code_item("121005", "DCM", "Observer Type")]},
            "0040A168": {"vr": "SQ", "Value": [_dicom_code_item("121007", "DCM", "Device")]},
        },
        {
            "0040A010": {"vr": "CS", "Value": ["HAS OBS CONTEXT"]},
            "0040A040": {"vr": "CS", "Value": ["TEXT"]},
            "0040A043": {"vr": "SQ", "Value": [_dicom_code_item("111001", "DCM", "Algorithm Name")]},
            "0040A160": {"vr": "UT", "Value": [algorithm_name]},
        },
        {
            "0040A010": {"vr": "CS", "Value": ["HAS OBS CONTEXT"]},
            "0040A040": {"vr": "CS", "Value": ["TEXT"]},
            "0040A043": {"vr": "SQ", "Value": [_dicom_code_item("111003", "DCM", "Algorithm Version")]},
            "0040A160": {"vr": "UT", "Value": [algorithm_version]},
        },
    ]

    for idx, f in enumerate(findings):
        key = str(f.get("key", "")).strip().lower()
        if key not in CLINICAL_FINDING_ONTOLOGY:
            raise ValueError(f"Unsupported pathology key: {key!r}")
        ont = CLINICAL_FINDING_ONTOLOGY[key]
        prob = _to_decimal(f["probability"], f"findings[{idx}].probability")
        if prob < Decimal("0") or prob > Decimal("1"):
            raise ValueError(f"Probability must be in [0, 1], got {prob}")
        prob_q = prob.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

        tracking_uid = generate_dicom_uid(f"track:{sr_sop_uid}:finding:{idx}:{key}")
        group_children: list[dict[str, Any]] = [
            {
                "0040A010": {"vr": "CS", "Value": ["HAS OBS CONTEXT"]},
                "0040A040": {"vr": "CS", "Value": ["TEXT"]},
                "0040A043": {"vr": "SQ", "Value": [_dicom_code_item("112039", "DCM", "Tracking Identifier")]},
                "0040A160": {"vr": "UT", "Value": [f"AI-FINDING-{idx + 1}:{key}"]},
            },
            {
                "0040A010": {"vr": "CS", "Value": ["HAS OBS CONTEXT"]},
                "0040A040": {"vr": "CS", "Value": ["UIDREF"]},
                "0040A043": {"vr": "SQ", "Value": [_dicom_code_item("112040", "DCM", "Tracking Unique Identifier")]},
                "0040A124": {"vr": "UI", "Value": [tracking_uid]},
            },
            {
                "0040A010": {"vr": "CS", "Value": ["CONTAINS"]},
                "0040A040": {"vr": "CS", "Value": ["CODE"]},
                "0040A043": {"vr": "SQ", "Value": [_dicom_code_item("121071", "DCM", "Finding")]},
                "0040A168": {"vr": "SQ", "Value": [_dicom_code_item(ont["sct"], "SCT", ont["display"])]},
            },
            {
                "0040A010": {"vr": "CS", "Value": ["CONTAINS"]},
                "0040A040": {"vr": "CS", "Value": ["NUM"]},
                "0040A043": {"vr": "SQ", "Value": [_dicom_code_item("111047", "DCM", "Probability of cancer or finding")]},
                "0040A300": {
                    "vr": "SQ",
                    "Value": [
                        {
                            "0040A30A": {"vr": "DS", "Value": [str(prob_q)]},
                            "004008EA": {"vr": "SQ", "Value": [_dicom_code_item("1", "UCUM", "ratio")]},
                        }
                    ],
                },
                "0040DB73": {"vr": "LO", "Value": [ont["rid"]]},
            },
        ]

        bbox = f.get("bbox_px")
        if bbox is not None:
            if not isinstance(bbox, list) or len(bbox) != 4:
                raise ValueError("bbox_px must be [x1, y1, x2, y2]")
            coords = [float(_to_decimal(c, "bbox_coord")) for c in bbox]
            group_children.append(
                {
                    "0040A010": {"vr": "CS", "Value": ["CONTAINS"]},
                    "0040A040": {"vr": "CS", "Value": ["SCOORD"]},
                    "0040A043": {"vr": "SQ", "Value": [_dicom_code_item("111030", "DCM", "Image Region")]},
                    "00700023": {"vr": "CS", "Value": ["POLYLINE"]},
                    "00700022": {"vr": "FL", "Value": coords},
                }
            )

        measurement_groups.append(
            {
                "0040A010": {"vr": "CS", "Value": ["CONTAINS"]},
                "0040A040": {"vr": "CS", "Value": ["CONTAINER"]},
                "0040A043": {"vr": "SQ", "Value": [_dicom_code_item("125007", "DCM", "Measurement Group")]},
                "0040A730": {"vr": "SQ", "Value": group_children},
            }
        )

    for m_idx, m in enumerate(measurements or []):
        m_key = str(m.get("metric", "")).strip().upper()
        if m_key not in CEPHALOMETRIC_ONTOLOGY:
            raise ValueError(f"Unsupported measurement metric: {m_key!r}")
        m_ont = CEPHALOMETRIC_ONTOLOGY[m_key]
        val_dec = _to_decimal(m["value"], f"measurements[{m_idx}].value").quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        tracking_uid = generate_dicom_uid(f"track:{sr_sop_uid}:meas:{m_idx}:{m_key}")
        measurement_groups.append(
            {
                "0040A010": {"vr": "CS", "Value": ["CONTAINS"]},
                "0040A040": {"vr": "CS", "Value": ["CONTAINER"]},
                "0040A043": {"vr": "SQ", "Value": [_dicom_code_item("125007", "DCM", "Measurement Group")]},
                "0040A730": {
                    "vr": "SQ",
                    "Value": [
                        {
                            "0040A010": {"vr": "CS", "Value": ["HAS OBS CONTEXT"]},
                            "0040A040": {"vr": "CS", "Value": ["UIDREF"]},
                            "0040A043": {"vr": "SQ", "Value": [_dicom_code_item("112040", "DCM", "Tracking Unique Identifier")]},
                            "0040A124": {"vr": "UI", "Value": [tracking_uid]},
                        },
                        {
                            "0040A010": {"vr": "CS", "Value": ["CONTAINS"]},
                            "0040A040": {"vr": "CS", "Value": ["NUM"]},
                            "0040A043": {"vr": "SQ", "Value": [_dicom_code_item(m_ont["loinc"], "LN", m_ont["display"])]},
                            "0040A300": {
                                "vr": "SQ",
                                "Value": [
                                    {
                                        "0040A30A": {"vr": "DS", "Value": [str(val_dec)]},
                                        "004008EA": {"vr": "SQ", "Value": [_dicom_code_item(m_ont["unit"], "UCUM", m_ont["unit"])]},
                                    }
                                ],
                            },
                        },
                    ],
                },
            }
        )

    imaging_measurements_container = {
        "0040A010": {"vr": "CS", "Value": ["CONTAINS"]},
        "0040A040": {"vr": "CS", "Value": ["CONTAINER"]},
        "0040A043": {"vr": "SQ", "Value": [_dicom_code_item("126010", "DCM", "Imaging Measurements")]},
        "0040A730": {"vr": "SQ", "Value": measurement_groups},
    }

    return {
        "00080016": {"vr": "UI", "Value": [COMPREHENSIVE_3D_SR_SOP]},
        "00080018": {"vr": "UI", "Value": [sr_sop_uid]},
        "00080060": {"vr": "CS", "Value": ["SR"]},
        "00100020": {"vr": "LO", "Value": [patient_id]},
        "0020000D": {"vr": "UI", "Value": [study_instance_uid]},
        "0020000E": {"vr": "UI", "Value": [sr_series_uid]},
        "00081199": {
            "vr": "SQ",
            "Value": [
                {
                    "0020000E": {"vr": "UI", "Value": [referenced_series_uid]},
                    "00081155": {"vr": "UI", "Value": [referenced_sop_uid]},
                }
            ],
        },
        # IHE AI Results (AIR) mandatory flags for autonomous AI output:
        "0040A491": {"vr": "CS", "Value": ["COMPLETE"]},
        "0040A493": {"vr": "CS", "Value": ["UNVERIFIED"]},
        "0040A040": {"vr": "CS", "Value": ["CONTAINER"]},
        "0040A043": {"vr": "SQ", "Value": [_dicom_code_item("126000", "DCM", "Imaging Measurement Report")]},
        "0040A504": {
            "vr": "SQ",
            "Value": [
                {
                    "00080105": {"vr": "CS", "Value": ["DCMR"]},
                    "0040DB00": {"vr": "CS", "Value": ["1500"]},
                }
            ],
        },
        "0040A730": {"vr": "SQ", "Value": observer_items + [imaging_measurements_container]},
    }


def validate_ihe_air_tid1500_sr(sr_json: dict[str, Any]) -> dict[str, Any]:
    """Audit a DICOMweb SR JSON object against IHE AI Results (AIR) & TID 1500 rules."""
    errors: list[str] = []

    def _first(tag: str) -> Any:
        node = sr_json.get(tag)
        if isinstance(node, dict) and isinstance(node.get("Value"), list) and node["Value"]:
            return node["Value"][0]
        return None

    modality = _first("00080060")
    if modality != "SR":
        errors.append(f"Modality (0008,0060) must be 'SR', got {modality!r}")

    sop_class = _first("00080016")
    if sop_class != COMPREHENSIVE_3D_SR_SOP:
        errors.append(f"SOPClassUID (0008,0016) must be Comprehensive 3D SR ({COMPREHENSIVE_3D_SR_SOP}), got {sop_class!r}")

    for tag, name in [("00080018", "SOPInstanceUID"), ("0020000D", "StudyInstanceUID"), ("0020000E", "SeriesInstanceUID")]:
        val = _first(tag)
        chk = validate_dicom_uid(str(val or ""))
        if not chk["valid"]:
            errors.append(f"Invalid {name} ({tag}): {chk['errors']}")

    completion = _first("0040A491")
    if completion != "COMPLETE":
        errors.append(f"IHE AIR requires CompletionFlag (0040,A491) == 'COMPLETE', got {completion!r}")

    verification = _first("0040A493")
    content_seq = sr_json.get("0040A730", {}).get("Value", [])
    is_device_observer = False
    for item in content_seq:
        cval = item.get("0040A168", {}).get("Value", [{}])[0].get("00080100", {}).get("Value", [None])[0]
        if cval == "121007":
            is_device_observer = True
    if is_device_observer and verification != "UNVERIFIED":
        errors.append("IHE AIR patient-safety violation: autonomous Device/AI SR must carry VerificationFlag (0040,A493) == 'UNVERIFIED'")

    tid = sr_json.get("0040A504", {}).get("Value", [{}])[0].get("0040DB00", {}).get("Value", [None])[0]
    if tid != "1500":
        errors.append(f"ContentTemplateSequence (0040,A504) must declare TID '1500', got {tid!r}")

    return {
        "valid": len(errors) == 0,
        "profile": "IHE-AIR / DICOM-TID-1500",
        "is_device_observer": is_device_observer,
        "verification_flag": verification,
        "errors": errors,
    }


def translate_tid1500_to_fhir_r4(sr_json: dict[str, Any]) -> dict[str, Any]:
    """Translate a valid IHE AIR TID 1500 DICOMweb SR into an HL7 FHIR R4 transaction Bundle."""
    audit = validate_ihe_air_tid1500_sr(sr_json)
    if not audit["valid"]:
        raise ValueError(f"Cannot translate non-compliant DICOM SR: {audit['errors']}")

    patient_id = sr_json["00100020"]["Value"][0]
    study_uid = sr_json["0020000D"]["Value"][0]
    sr_sop_uid = sr_json["00080018"]["Value"][0]

    alg_name = "Unknown-AI"
    alg_ver = "1.0"
    observations: list[dict[str, Any]] = []
    obs_refs: list[dict[str, str]] = []

    content_seq = sr_json["0040A730"]["Value"]
    groups: list[dict[str, Any]] = []
    for item in content_seq:
        concept = item.get("0040A043", {}).get("Value", [{}])[0].get("00080100", {}).get("Value", [None])[0]
        if concept == "111001":
            alg_name = item["0040A160"]["Value"][0]
        elif concept == "111003":
            alg_ver = item["0040A160"]["Value"][0]
        elif concept == "126010":
            groups = item.get("0040A730", {}).get("Value", [])

    study_res_id = f"imgstudy-{uuid.uuid5(NBRAIN_NAMESPACE, study_uid).hex[:12]}"
    dev_res_id = f"device-{uuid.uuid5(NBRAIN_NAMESPACE, f'{alg_name}:{alg_ver}').hex[:12]}"
    rep_res_id = f"diagreport-{uuid.uuid5(NBRAIN_NAMESPACE, sr_sop_uid).hex[:12]}"

    for idx, grp in enumerate(groups):
        children = grp.get("0040A730", {}).get("Value", [])
        obs_id = f"obs-{idx + 1}-{uuid.uuid5(NBRAIN_NAMESPACE, f'{sr_sop_uid}:{idx}').hex[:8]}"
        finding_code = None
        num_val = None
        num_unit = None
        num_concept = None
        for ch in children:
            vt = ch.get("0040A040", {}).get("Value", [None])[0]
            if vt == "CODE":
                finding_code = ch["0040A168"]["Value"][0]
            elif vt == "NUM":
                num_concept = ch["0040A043"]["Value"][0]
                mv = ch["0040A300"]["Value"][0]
                num_val = Decimal(mv["0040A30A"]["Value"][0])
                num_unit = mv["004008EA"]["Value"][0]["00080100"]["Value"][0]

        if finding_code is not None:
            code_sys = "http://snomed.info/sct"
            code_val = finding_code["00080100"]["Value"][0]
            code_disp = finding_code["00080104"]["Value"][0]
        elif num_concept is not None:
            code_sys = "http://loinc.org"
            code_val = num_concept["00080100"]["Value"][0]
            code_disp = num_concept["00080104"]["Value"][0]
        else:
            continue

        obs_resource: dict[str, Any] = {
            "resourceType": "Observation",
            "id": obs_id,
            "status": "preliminary",
            "category": [
                {
                    "coding": [
                        {
                            "system": "http://terminology.hl7.org/CodeSystem/observation-category",
                            "code": "imaging",
                            "display": "Imaging",
                        }
                    ]
                }
            ],
            "code": {"coding": [{"system": code_sys, "code": code_val, "display": code_disp}]},
            "subject": {"reference": f"Patient/{patient_id}"},
            "device": {"reference": f"Device/{dev_res_id}"},
            "derivedFrom": [{"reference": f"ImagingStudy/{study_res_id}"}],
        }
        if num_val is not None:
            obs_resource["valueQuantity"] = {
                "value": float(num_val),
                "unit": num_unit or "1",
                "system": "http://unitsofmeasure.org",
                "code": num_unit or "1",
            }
        observations.append(obs_resource)
        obs_refs.append({"reference": f"Observation/{obs_id}"})

    entries: list[dict[str, Any]] = [
        {
            "fullUrl": f"urn:uuid:{uuid.uuid5(NBRAIN_NAMESPACE, study_res_id)}",
            "resource": {
                "resourceType": "ImagingStudy",
                "id": study_res_id,
                "status": "available",
                "identifier": [{"system": "urn:dicom:uid", "value": f"urn:oid:{study_uid}"}],
                "subject": {"reference": f"Patient/{patient_id}"},
            },
            "request": {"method": "PUT", "url": f"ImagingStudy/{study_res_id}"},
        },
        {
            "fullUrl": f"urn:uuid:{uuid.uuid5(NBRAIN_NAMESPACE, dev_res_id)}",
            "resource": {
                "resourceType": "Device",
                "id": dev_res_id,
                "deviceName": [{"name": alg_name, "type": "model-name"}],
                "version": [{"value": alg_ver}],
            },
            "request": {"method": "PUT", "url": f"Device/{dev_res_id}"},
        },
    ]

    for obs in observations:
        entries.append(
            {
                "fullUrl": f"urn:uuid:{uuid.uuid5(NBRAIN_NAMESPACE, obs['id'])}",
                "resource": obs,
                "request": {"method": "PUT", "url": f"Observation/{obs['id']}"},
            }
        )

    entries.append(
        {
            "fullUrl": f"urn:uuid:{uuid.uuid5(NBRAIN_NAMESPACE, rep_res_id)}",
            "resource": {
                "resourceType": "DiagnosticReport",
                "id": rep_res_id,
                "status": "preliminary",
                "category": [
                    {
                        "coding": [
                            {
                                "system": "http://terminology.hl7.org/CodeSystem/v2-0074",
                                "code": "RAD",
                                "display": "Radiology",
                            }
                        ]
                    }
                ],
                "code": {
                    "coding": [
                        {
                            "system": "http://loinc.org",
                            "code": "18748-4",
                            "display": "Diagnostic imaging study",
                        }
                    ]
                },
                "subject": {"reference": f"Patient/{patient_id}"},
                "imagingStudy": [{"reference": f"ImagingStudy/{study_res_id}"}],
                "result": obs_refs,
            },
            "request": {"method": "PUT", "url": f"DiagnosticReport/{rep_res_id}"},
        }
    )

    return {
        "resourceType": "Bundle",
        "type": "transaction",
        "entry": entries,
    }
