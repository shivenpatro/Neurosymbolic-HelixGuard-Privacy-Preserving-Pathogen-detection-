# HelixGuard localhost research prototype

The browser UI is served by the Python service on `127.0.0.1`. Historical
capstone, evidence and governance views remain read-only. The Analyze FASTA
page sends one bounded JSON request to `POST /api/v1/analyses` and retrieves
schema-valid JSON/Markdown reports through allowlisted analysis IDs.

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

This is not a production or clinical interface. Every active result displays
`NOT_CALIBRATED`, `RESEARCH USE ONLY` and review-required status.
