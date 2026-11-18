import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = dirname(fileURLToPath(import.meta.url));
const contents = {};
for (const asset of ["index.html", "styles.css", "pilot-snapshot.js", "app.js"]) {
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
assert.ok(html.indexOf('src="./pilot-snapshot.js"') >= 0 && html.indexOf('src="./pilot-snapshot.js"') < html.indexOf('src="./app.js"'),
  "The saved results must load before the app and work from a directory preview");
for (const study of ["dna", "viral", "fungal"]) {
  const asset = `art/${study}-cyanotype.webp`;
  assert.ok(html.includes(`src="./${asset}"`), `${study} illustration must use a relative path`);
  const file = await readFile(join(root, asset));
  assert.equal(file.subarray(8, 12).toString("ascii"), "WEBP", `${asset} must be a WebP image`);
}
assert.equal((styles.match(/\{/g) ?? []).length, (styles.match(/\}/g) ?? []).length, "CSS braces are unbalanced");
const withoutLocalLink = html.replace('href="http://127.0.0.1:4173/#screen"', '');
assert.doesNotMatch(`${withoutLocalLink}\n${styles}\n${script}`, /https?:\/\//i, "External URLs are not permitted in frontend assets");

const navRoutes = new Set([...html.matchAll(/data-route="([^"]+)"/g)].map(match => match[1]));
const pages = new Set([...html.matchAll(/<section id="([^"]+)" class="page"/g)].map(match => match[1]));
assert.deepEqual(navRoutes, pages, "Every navigation route must have one matching page");
assert.deepEqual([...navRoutes].sort(), ["fungi", "how", "results", "screen", "virus"], "Navigation must include all study domains");

const jsTargetIds = new Set([...script.matchAll(/byId\("([A-Za-z0-9_-]+)"\)/g)].map(match => match[1]));
for (const targetId of jsTargetIds) assert.ok(ids.includes(targetId), `JavaScript target #${targetId} is missing from index.html`);
for (const route of navRoutes) assert.ok(ids.includes(`${route}-title`), `page title #${route}-title is missing`);

// Only live bacterial screening requires the local API.
assert.match(script, /fetch\("\/api\/health"/, "Health check is missing");
assert.match(script, /HELIXGUARD_PILOT_SNAPSHOT/, "Pilot pages must read the bundled results");
assert.doesNotMatch(script, /fetch\("\/api\/pilot-results"/, "Pilot results must work without the local service");
assert.match(script, /fetch\("\/api\/v2\/analyses"/, "v2 analysis endpoint is missing");
assert.match(script, /method:\s*"POST"/, "Analysis submission must use POST");
assert.doesNotMatch(script, /method:\s*"(?:PUT|PATCH|DELETE)"/, "Unsupported mutation methods are not permitted");
assert.match(html, /connect-src 'self'/, "CSP must allow only same-origin connections");
assert.doesNotMatch(html, /connect-src \*/i, "CSP must not allow arbitrary connections");
for (const domain of ["virus", "fungi"]) {
  const section = html.split(`<section id="${domain}"`)[1].split("</section>")[0];
  assert.match(section, /data-pilot-view/, `${domain} is missing the saved results view`);
  assert.match(section, /data-sequence-check/, `${domain} is missing the local FASTA check`);
}
assert.match(html, /<template id="sequence-check-template">/, "The local FASTA check template is missing");
assert.match(html, /Use synthetic demo file/, "The recording fixture control is missing");
assert.match(script, /helixguard-sequence-quality-v1/, "Sequence quality reports must identify their type");
assert.equal([...script.matchAll(/method:\s*"POST"/g)].length, 1, "Only the existing bacterial flow submits files to the service");

// Result view contract.
for (const id of ["screen-form", "fasta", "record-id", "host-context", "submit", "progress", "result", "verdict", "probability",
  "tier", "tier-reason", "familiarity-band", "familiarity-detail", "familiarity-warning", "guard-message", "model-facts",
  "privacy-facts", "evidence-facts", "limitations", "download-json", "download-markdown"]) {
  assert.ok(ids.includes(id), `element #${id} is missing from index.html`);
}
assert.ok(html.indexOf('id="verdict"') < html.indexOf('id="model-facts"'), "headline must precede the detail panels");
assert.match(html, /Research screening, not a diagnosis; expert review advised\./, "disclaimer ribbon is missing");
assert.match(html, /Research prototype.*Expert review required/, "research-use guidance is missing");
assert.match(script, /NO_RESULT_INPUT_NOT_SUPPORTED/, "unsupported-input handling is missing");
assert.match(script, /familiarity\.band === "UNFAMILIAR"/, "unfamiliar-genome warning is missing");
assert.match(script, /familiarity\.band === "DISTANT"/, "distant-genome warning is missing");
assert.match(script, /Exploratory confidence/, "exploratory tier label is missing");
assert.match(html, /<tr><th scope="row">AUROC<\/th><td>0\.713<\/td><td>0\.792<\/td><td><strong>0\.814<\/strong>/, "holdout AUROC row changed");
assert.match(html, /v1 remains the CLI default/, "promotion outcome must be shown");
assert.doesNotMatch(`${html}\n${script}`, /\bdiagnos(?:is|e|tic) (?:positive|confirmed)|confirmed pathogen/i, "Diagnostic claims are not permitted");

console.log(`Unique HTML IDs: ${ids.length}`);
console.log(`Navigation targets: ${[...navRoutes].join(", ")}`);
console.log(`JavaScript DOM targets: ${jsTargetIds.size}`);
console.log("Frontend structural smoke check: PASS");
