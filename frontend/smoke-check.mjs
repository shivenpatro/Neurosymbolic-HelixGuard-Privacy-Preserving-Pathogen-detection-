import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = dirname(fileURLToPath(import.meta.url));
const requiredAssets = ["index.html", "styles.css", "app.js"];
const contents = {};

for (const asset of requiredAssets) {
  contents[asset] = await readFile(join(root, asset), "utf8");
  assert.ok(contents[asset].length > 0, `${asset} must not be empty`);
  console.log(`Readable asset: ${asset}`);
}

const html = contents["index.html"];
const styles = contents["styles.css"];
const script = contents["app.js"];
const ids = [...html.matchAll(/id="([^"]+)"/g)].map(match => match[1]);
assert.equal(new Set(ids).size, ids.length, "HTML IDs must be unique");

assert.match(html, /href="\.\/styles\.css"/, "Local stylesheet reference is missing");
assert.match(html, /src="\.\/app\.js"/, "Local script reference is missing");
assert.equal((styles.match(/\{/g) ?? []).length, (styles.match(/\}/g) ?? []).length, "CSS braces are unbalanced");
assert.doesNotMatch(styles, /url\(["']?https?:/i, "External stylesheet assets are not permitted");
assert.doesNotMatch(`${html}\n${styles}\n${script}`, /https?:\/\//i, "External URLs are not permitted in frontend assets");

const navRoutes = new Set([...html.matchAll(/data-route="([^"]+)"/g)].map(match => match[1]));
const pages = new Set([...html.matchAll(/<section id="([^"]+)" class="page"/g)].map(match => match[1]));
assert.deepEqual(navRoutes, pages, "Every navigation route must have one matching page");
assert.deepEqual([...navRoutes].sort(), ["analyze", "documentation", "governance", "integrated", "overview", "privacy", "review"], "Critical navigation routes changed unexpectedly");

const jsTargetIds = new Set([
  ...[...script.matchAll(/byId\("([A-Za-z0-9_-]+)"\)/g)].map(match => match[1]),
  ...[...script.matchAll(/getElementById\("([A-Za-z0-9_-]+)"\)/g)].map(match => match[1])
]);
for (const targetId of jsTargetIds) assert.ok(ids.includes(targetId), `JavaScript target #${targetId} is missing from index.html`);

const expectedEndpoints = [
  "/api/health", "/api/project-status", "/api/capstone-results", "/api/governance-summary", "/api/feature-contract",
  "/api/biological-vertical-slice",
  "/api/evidence-summary", "/api/evidence-demo", "/api/privacy-status",
  "/api/project-limitations", "/api/documents"
];
for (const endpoint of expectedEndpoints) assert.ok(script.includes(`"${endpoint}"`), `Missing fixed endpoint ${endpoint}`);
assert.match(script, /fetch\(path, \{ method: "GET"/, "Frontend data access must use GET");
assert.match(script, /fetch\("\/api\/v1\/analyses"/, "Bounded local analysis endpoint is missing");
assert.match(script, /method:\s*"POST"/, "Analysis submission must use POST");
assert.doesNotMatch(script, /method:\s*"(?:PUT|PATCH|DELETE)"/, "Frontend must not use unsupported mutation methods");
assert.match(html, /connect-src 'self'/, "CSP must allow only same-origin API connections");
assert.doesNotMatch(html, /connect-src \*/i, "CSP must not allow arbitrary connections");

const combined = `${html}\n${script}`;
assert.ok((combined.match(/DEMONSTRATION DATA/g) ?? []).length >= 4, "Demonstration labels are incomplete");
assert.match(combined, /NO_RESULT/, "No-result behavior is missing");
assert.match(script, /privacy\.biological_model_integration_status/, "Fitted-head CKKS status is not wired to the interface");
assert.match(script, /governance\.summary\.counts/, "Current capstone dataset counts are not wired to the interface");
assert.match(script, /metadataCounts\.matched_exact_accession_version/, "Source metadata reconciliation is not displayed");
assert.match(script, /renderIntegratedDemo\(state\.data\.evidenceDemo\.integrated_vertical_slice\)/, "Integrated synthetic vertical slice is not wired to the interface");
assert.match(script, /integrated-ckks-facts/, "Integrated CKKS facts are not displayed");
assert.match(script, /integrated-pda-trace/, "Pushdown verifier trace is not displayed");
assert.match(script, /integrated-cases/, "Neuro-symbolic reconciliation cases are not displayed");
assert.match(script, /governance\.splits\[key\]/, "Capstone split status is not displayed");
assert.match(script, /project\.governance_readiness/, "Capstone completion status is not displayed");
assert.match(script, /model_interface_status/, "Model-interface status is not displayed");
assert.match(script, /capstone\.fitted_head_ckks/, "Fitted-head CKKS result is not wired to the interface");
assert.match(html, /PASSED SYNTHETIC/, "Synthetic CKKS display boundary is missing");
assert.match(script, /capstone\.fitted_head_ckks/, "Biological fitted-head integration is missing");
assert.match(script, /biological\.formal_verifier_channel/, "Real biological PDA result is not wired to the interface");
assert.match(script, /biological\.privacy_channel/, "Real biological CKKS result is not wired to the interface");
assert.match(html, /held-out test/i, "Held-out test boundary is missing");
assert.match(html, /RESEARCH USE ONLY · NOT CALIBRATED/, "Uncalibrated research-use label is missing");

console.log(`Unique HTML IDs: ${ids.length}`);
console.log(`Navigation targets: ${[...navRoutes].join(", ")}`);
console.log(`JavaScript DOM targets: ${jsTargetIds.size}`);
console.log("Fixed same-origin API endpoints and claim boundaries: PASS");
console.log("Frontend structural smoke check: PASS");
