#!/usr/bin/env python3
"""Run the real bacterial model + CKKS + T3SS PDA vertical slice."""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.biological import (  # noqa: E402
    BiologicalPDA,
    BiologicalRulePack,
    reconcile_biological_channels,
)
from helixguard.model_interface import biological_result_envelope  # noqa: E402
from helixguard.privacy.capstone_integration import run as run_ckks  # noqa: E402


ACCESSION = "GCF_002242285.1"
EVENTS_PATH = ROOT / "data/evidence/bundles/GCF_002242285.1_spi1_t3ss_events_v1.json"
EVIDENCE_RECEIPT_PATH = ROOT / "data/evidence/bundles/GCF_002242285.1_spi1_t3ss_receipt_v1.json"
RULE_PATH = ROOT / "configs/evidence/t3ss_spi1_ncbi_pgap_research_v1.json"
FEATURE_DIR = ROOT / "data/features/capstone_v1/development_dnabert_s_w16"
OUTPUT_JSON = ROOT / "data/reports/GCF_002242285.1_bacterial_vertical_slice_v1.json"
OUTPUT_MD = ROOT / "data/reports/GCF_002242285.1_bacterial_vertical_slice_v1.md"
CKKS_OUTPUT = ROOT / "data/reports/GCF_002242285.1_ckks_receipt_v1.json"


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def markdown(payload: dict) -> str:
    result = payload["reconciliation"]
    neural = result["neural_channel"]
    verifier = result["formal_verifier_channel"]
    privacy = result["privacy_channel"]
    return f"""# HelixGuard real bacterial vertical slice

**Record:** `{payload['record']['accession']}`  
**Organism:** {payload['record']['organism']}  
**Data role:** {payload['record']['split']} (`training_member = true`)  
**Disposition:** `{result['disposition']}`

## End-to-end outcome

The cached representation produced by pinned DNABERT-S from the real genome was
scored by the fitted logistic head through a separate-process CKKS boundary.
The client-decrypted raw logistic probability was **{neural['score']:.6f}** at
the validation-selected threshold **{payload['model_response']['output']['threshold_reference']}**.
The encrypted and plaintext decisions agree, with absolute logit error
**{privacy['absolute_logit_error']:.3e}**, and the evaluation server had no
secret key.

Independently, {verifier['events_processed']} NCBI PGAP-derived events passed the
full biological PDA as **{verifier['status']}**. It found the export apparatus,
basal body, needle/inner rod and cytoplasmic ATPase roles at stack depth
{verifier['maximum_stack_depth']}.

The channels are concordant for this demonstration, but the output remains
`REVIEW_REQUIRED` because the score is not yet calibrated and this record was
part of training. It demonstrates working integration, not independent model
performance.

## Channel preservation

| Channel | Result | Independent identity |
|---|---|---|
| Neural | `{neural['decision']}`; raw score {neural['score']:.6f} | Fitted head SHA-256 `{payload['model_response']['component_identity']['classifier_artifact_sha256']}` |
| Biological evidence | Source-bound T3SS hierarchy | PGAP `{result['biological_evidence_channel']['annotation_release']}` |
| Full PDA | `{verifier['status']}` | Rule `{verifier['rule_id']}` |
| Privacy | `{privacy['status']}` | CKKS prediction agreement `{privacy['prediction_agreement']}`; server secret `{privacy['server_secret_key_present']}` |

## Reproducibility

- Original genome sequence SHA-256: `{payload['record']['sequence_sha256']}`
- Development feature matrix SHA-256: `{payload['record']['feature_matrix_sha256']}`
- Evidence event bundle SHA-256: `{payload['artifacts']['events_sha256']}`
- Evidence receipt SHA-256: `{payload['artifacts']['evidence_receipt_sha256']}`
- CKKS receipt SHA-256: `{payload['artifacts']['ckks_receipt_sha256']}`

## Claim boundary

{result['claim_boundary']} The source PathogenFinder2 label is shown only as the
training target provenance. It is not derived from the T3SS evidence, and this
training-member result must not be reported as accuracy or generalization.
"""


def main() -> int:
    for path in (EVENTS_PATH, EVIDENCE_RECEIPT_PATH, RULE_PATH, FEATURE_DIR / "records.csv"):
        if not path.is_file():
            raise FileNotFoundError(path)
    events = json.loads(EVENTS_PATH.read_text(encoding="utf-8"))
    evidence_receipt = json.loads(EVIDENCE_RECEIPT_PATH.read_text(encoding="utf-8"))
    rule = BiologicalRulePack.from_dict(json.loads(RULE_PATH.read_text(encoding="utf-8")))
    pda_result = BiologicalPDA(rule).verify(events)
    if pda_result.status != "FORMALLY_COMPLETE":
        raise RuntimeError(f"real biological bundle is not complete: {pda_result.status}")

    with (FEATURE_DIR / "records.csv").open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    matches = [row for row in rows if row["accession"] == ACCESSION]
    if len(matches) != 1:
        raise RuntimeError("expected exactly one feature record")
    record = matches[0]
    feature_receipt = json.loads((FEATURE_DIR / "receipt.json").read_text(encoding="utf-8"))

    ckks = run_ckks(accession=ACCESSION)
    CKKS_OUTPUT.write_text(json.dumps(ckks, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    model_response = biological_result_envelope(
        request_id=f"HELIXGUARD-{ACCESSION}-V1",
        accession=ACCESSION,
        split=record["proposed_split"],
        score=float(ckks["ckks_probability"]),
        threshold=float(ckks["threshold"]),
        head_sha256=ckks["artifact_identity"]["head_sha256"],
        sequence_sha256=record["sequence_sha256"],
        evidence_references=[
            str(EVENTS_PATH.relative_to(ROOT)).replace("\\", "/"),
            str(EVIDENCE_RECEIPT_PATH.relative_to(ROOT)).replace("\\", "/"),
        ],
        run_reference=str(OUTPUT_JSON.relative_to(ROOT)).replace("\\", "/"),
    )
    reconciliation = reconcile_biological_channels(
        model_response=model_response,
        ckks_receipt=ckks,
        pda_result=pda_result,
        evidence_receipt=evidence_receipt,
    )
    payload = {
        "schema_version": "helixguard-real-bacterial-vertical-slice-v1",
        "scope": "bacteria_only_capstone_research_demonstration",
        "record": {
            "accession": ACCESSION,
            "organism": evidence_receipt["organism"],
            "biosample": evidence_receipt["biosample"],
            "split": record["proposed_split"],
            "training_member": True,
            "source_label": record["source_label"],
            "mapped_label": record["mapped_label"],
            "sequence_sha256": record["sequence_sha256"],
            "feature_matrix_sha256": feature_receipt["features_sha256"],
        },
        "pipeline": [
            "real bacterial genome artifact",
            "cached pinned DNABERT-S 16-window representation",
            "train-derived standardization",
            "CKKS-encrypted fitted linear-head evaluation in a separate process",
            "client decryption and fidelity check",
            "independent NCBI PGAP annotation event bundle",
            "full mechanism-aware PDA",
            "channel-preserving research reconciliation",
        ],
        "model_response": model_response,
        "ckks_receipt": ckks,
        "pda_result": pda_result.to_dict(),
        "reconciliation": reconciliation,
        "artifacts": {
            "events_path": str(EVENTS_PATH.relative_to(ROOT)).replace("\\", "/"),
            "events_sha256": digest(EVENTS_PATH),
            "evidence_receipt_path": str(EVIDENCE_RECEIPT_PATH.relative_to(ROOT)).replace("\\", "/"),
            "evidence_receipt_sha256": digest(EVIDENCE_RECEIPT_PATH),
            "ckks_receipt_path": str(CKKS_OUTPUT.relative_to(ROOT)).replace("\\", "/"),
            "ckks_receipt_sha256": digest(CKKS_OUTPUT),
        },
    }
    OUTPUT_JSON.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    OUTPUT_MD.write_text(markdown(payload), encoding="utf-8")
    print(json.dumps({
        "status": "REAL_BACTERIAL_VERTICAL_SLICE_PASSED",
        "accession": ACCESSION,
        "raw_probability": model_response["output"]["score"],
        "decision": model_response["output"]["decision"],
        "pda_status": pda_result.status,
        "privacy_status": reconciliation["privacy_channel"]["status"],
        "disposition": reconciliation["disposition"],
        "report": str(OUTPUT_MD),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
