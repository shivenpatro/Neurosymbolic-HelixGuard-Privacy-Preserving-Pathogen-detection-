# HelixGuard localhost research prototype

Open `frontend/index.html` directly or through a static preview to use the viral and fungal FASTA quality checks and browse the saved pilot results. Start the HelixGuard Python service on `127.0.0.1` for live bacterial screening.

- **Bacteria** submits one bounded request to `POST /api/v2/analyses` and retrieves validated JSON and Markdown reports through allowlisted analysis IDs. The CLI defaults to v1.
- **Viruses** and **Fungi** check unaligned nucleotide FASTA files up to 64 MiB in the browser. For a walkthrough, choose **Use synthetic demo file**, select **Check FASTA**, and download the JSON or Markdown quality report. The separate pilot tables read a bundled snapshot of the [corrected evaluation receipt](../data/reports/pilot/pilot_permutation_null_post_hoc.json). The same aggregate results are available from `GET /api/pilot-results`.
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

Regenerate the bundled snapshot when the aggregate results change:

```powershell
& .\.venv\Scripts\python.exe -B .\tools\pilot\export_frontend_results.py
```

Static checks:

```powershell
node --check .\frontend\app.js
node .\frontend\smoke-check.mjs
```

Every scored result requires expert review. The v2 browser result includes a calibrated probability, exploratory tier, and evidence review disposition.

The three [cyanotype illustrations](art/) are served as local WebP assets. They depict a fictional DNA helix, capsid forms, and fungal hyphae. Their captions identify them as illustrations.
