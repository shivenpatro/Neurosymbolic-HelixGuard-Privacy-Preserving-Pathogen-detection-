# HelixGuard localhost research prototype

The browser console is served by the Python service on `127.0.0.1`.

- **Bacteria** submits one bounded request to `POST /api/v2/analyses` and retrieves validated JSON and Markdown reports through allowlisted analysis IDs. The CLI defaults to v1.
- **Viruses** and **Fungi** use the read-only `GET /api/pilot-results` endpoint. It reads the [corrected evaluation receipt](../data/reports/pilot/pilot_permutation_null_post_hoc.json) and returns cohort counts, DNABERT-S and 4-mer AUROC, and their 95% intervals. Sample-level inference is available for bacterial assemblies.
- **System design** and **Bacterial results** explain the bacterial architecture, the one-time holdout, and the failed v2 promotion gate.

The UI never supplies server filesystem paths. Raw FASTA is processed in the
trusted local application and is not persisted by default. Only CKKS
ciphertext, a public/evaluation context and version identifiers cross into the
separate scorer process.

Start the service from the repository root:

```powershell
& .\.venv\Scripts\python.exe -B .\src\helixguard\application\server.py --port 4173
```

Open `http://127.0.0.1:4173/`.

Static checks:

```powershell
node --check .\frontend\app.js
node .\frontend\smoke-check.mjs
```

Every scored result requires expert review. The v2 browser result includes a calibrated probability, exploratory tier, and evidence review disposition.

The three [cyanotype illustrations](art/) are served as local WebP assets. They depict a fictional DNA helix, capsid forms, and fungal hyphae. Their captions identify them as illustrations.
