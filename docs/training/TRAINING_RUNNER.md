# HelixGuard capstone training workflow

## Active experiment

HelixGuard uses one academic capstone workflow.

Development fitting is implemented by
`tools/training/run_capstone_experiment.py`. It reads the frozen capstone
feature bundles, fits regularized logistic heads on 554 training records, and
selects L2 strength and the decision threshold on 191 validation records. It
rejects test rows and records `sealed_test_accessed: false` in the training
receipt.

The training configuration SHA-256 is
`119a66915a0f38579dbe06c5a56bd6728562a6cc13433ce164af7f6e60ff21ea`.

Final held-out evaluation is implemented by
`tools/training/evaluate_capstone_test_once.py`. It applies the already frozen
normalization, weights, biases and thresholds to the 188-record test split.
The output directory is overwrite-protected as a scientific reproducibility
safeguard.

```powershell
& .\.venv\Scripts\python.exe -B tools\training\run_capstone_experiment.py
& .\.venv\Scripts\python.exe -B tools\training\evaluate_capstone_test_once.py
```

The fitted DNABERT-S head is also checked with genuine CKKS arithmetic in a
separate local server process:

```powershell
& .\.venv-ckks\Scripts\python.exe -B tools\demo\run_capstone_ckks_integration.py
```

Authoritative outputs are:

- `outputs/capstone_experiment_v1/training_receipt.json`
- `outputs/capstone_final_evaluation_v1/final_evaluation_receipt.json`
- `data/reports/capstone_ckks_integration_receipt.json`
- `data/reports/CAPSTONE_FINAL_RESULTS.md`
- `data/reports/CAPSTONE_VALIDATION_SHIFT_ANALYSIS.md`

The frozen split, hashes, no-test-during-selection rule, overwrite refusal and
ban on post-test tuning remain active because they protect the scientific
credibility of the reported results.
