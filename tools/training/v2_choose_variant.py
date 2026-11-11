#!/usr/bin/env python3
"""Choose the LoRA variant by selection-set AUROC, then macro-F1, then MCC (protocol v2, section 6)."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    rows = []
    for variant in ("A", "B", "C"):
        path = ROOT / f"outputs/v2_lora_{variant}/training_receipt.json"
        if not path.is_file():
            continue
        r = json.loads(path.read_text(encoding="utf-8"))
        s = r["best"]["selection"]
        rows.append({"variant": variant, "best_epoch": r["best"]["epoch"], "epochs_run": r["epochs_run"],
                     "trainable_parameters": r["trainable_lora_parameters"], "minutes": round(r["minutes"], 1),
                     "selection_auroc": s["auroc"], "selection_macro_f1": s["macro_f1"], "selection_mcc": s["mcc"],
                     "adapter": f"outputs/v2_lora_{variant}/best_adapter.pt",
                     "adapter_sha256": r["best_adapter_sha256"]})
    if not rows:
        print("no variant receipts found", file=sys.stderr)
        return 2
    rows.sort(key=lambda x: (x["selection_auroc"], x["selection_macro_f1"], x["selection_mcc"]), reverse=True)
    out = {"rule": "selection-set AUROC, then macro-F1, then MCC", "winner": rows[0]["variant"], "variants": rows,
           "v2a_frozen_selection_auroc_64_windows": json.loads(
               (ROOT / "outputs/v2_heads/base_w64_mean/metrics.json").read_text(encoding="utf-8"))["selection"]["at_0_5"]["auroc"],
           "holdout_used": False}
    (ROOT / "outputs/v2_lora_winner.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
