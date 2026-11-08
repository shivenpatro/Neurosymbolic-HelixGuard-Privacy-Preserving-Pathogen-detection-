# HelixGuard offline administrative workbench

This workbench records administrative evidence and accountable human decisions. It does not access sequence archives, generate biological features, load DNABERT-S, train a classifier, or expose a write API.

Run commands from the repository root with `.venv\Scripts\python.exe tools\governance\administrative_workflow.py`.

## Operating sequence

1. `generate` — refresh all outstanding CSV packets under `data/governance/workbench/templates/`.
2. Complete a copied packet outside the generated template directory. Retain every stable identifier and evidence fingerprint.
3. Import it using the matching command:
   - `import-acquisition --input <csv>` (all outstanding development records by default; add `--allow-partial` for an explicitly partial batch)
   - `import-reviews --input <csv>`
   - `import-feature-contracts --input <csv>`
   - `import-protocol --input <csv>`
   - `import-eligibility --input <csv>`
   - `import-training-authorization --input <csv>`
   - `import-custody --input <csv>`
4. `refresh` — rebuild observations, materialize persistent approvals, regenerate Phase 2 and readiness reports, then recreate outstanding packets.
5. `status` — print the current authoritative administrative summary.

Imports reject unknown subjects, duplicate identifiers, stale evidence fingerprints, incomplete evidence references, invalid supersession links, partition/accession drift, self-authorization, and attempts to use the development intake for sealed-test records. Human decisions and histories remain separate from regenerated observations.

The GET-only research console reads the regenerated reports. It does not accept administrative writes.

Final eligibility intake requires the independent taxonomy, BioSample and homology reviews to be COMPLETE, applicable metadata and BioProject decisions to be accepted, and all six Feature Contracts to be current and approved. Quarantined records remain excluded from this intake pending a separate accountable resolution. An additional-evidence request does not count as a closed case.

Protocol approvals count only while they match the frozen package. Approved versions are retained under `protocol_versions/`. All seven EV-01–EV-07 rows must bind the same SHA-256 of a fully completed training configuration; `templates/training_configuration.json` is an intentionally incomplete packet and is not an approved configuration. Training authorization must match the current manifest, eligibility ledger, Feature Contract register and approved protocol; the older evaluation-tracker-only binding is insufficient. The fitting runner independently checks that the supplied configuration matches the frozen hash. These commands validate administrative consistency; an accountable operator must check the authenticity of submitted evidence and reviewer identity.
