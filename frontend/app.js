"use strict";

// Same-origin research console for bacterial screening and saved pilot results.
(() => {
  const byId = id => document.getElementById(id);
  const setText = (id, value) => { byId(id).textContent = String(value); };
  const fixed = (value, digits) => Number(value).toFixed(digits);

  function element(tag, options = {}, children = []) {
    const node = document.createElement(tag);
    if (options.text !== undefined) node.textContent = String(options.text);
    for (const child of children) node.append(child);
    return node;
  }

  const listItems = (containerId, values) => {
    byId(containerId).replaceChildren(...values.map(value => element("li", { text: value })));
  };
  const factList = (containerId, entries) => {
    byId(containerId).replaceChildren(...entries.map(([term, value]) =>
      element("div", {}, [element("dt", { text: term }), element("dd", { text: value })])));
  };

  const pilotViews = new Map();
  let pilotRequest;

  function setupPilotViews() {
    const template = byId("pilot-template");
    for (const view of document.querySelectorAll("[data-pilot-view]")) {
      const domain = view.closest(".page").id;
      view.append(template.content.cloneNode(true));
      view.querySelector("[data-pilot-retry]").addEventListener("click", () => showPilot(domain));
      pilotViews.set(domain, view);
    }
  }

  async function fetchPilotResults() {
    const response = await fetch("/api/pilot-results", { headers: { Accept: "application/json" } });
    if (!response.ok) throw new Error("Pilot results unavailable");
    const data = await response.json();
    if (data.schema_version !== "helixguard-pilot-results-api-v1") throw new Error("Unexpected pilot results format");
    return data;
  }

  function renderPilot(view, rows, groupLabel) {
    const primary = rows[0];
    const summary = [
      ["Primary cohort", `${primary.n} records · ${primary.groups} ${groupLabel}`],
      ["DNABERT-S AUROC", fixed(primary.dnabert_s.auroc, 3)],
      ["4-mer baseline AUROC", fixed(primary.kmer4.auroc, 3)]
    ];
    view.querySelector(".pilot-summary").replaceChildren(...summary.map(([label, value]) =>
      element("div", {}, [element("dt", { text: label }), element("dd", { text: value })])));

    const metric = ({ auroc, interval95 }) => `${fixed(auroc, 3)} (${interval95.map(value => fixed(value, 3)).join("–")})`;
    const tableRows = rows.map(row => {
      const cohort = element("th", { text: row.label });
      cohort.scope = "row";
      const cells = [`${row.positives} / ${row.n - row.positives}`, `${row.groups} ${groupLabel}`, metric(row.dnabert_s), metric(row.kmer4)];
      return element("tr", {}, [cohort, ...cells.map(value => element("td", { text: value }))]);
    });
    view.querySelector("tbody").replaceChildren(...tableRows);
  }

  async function showPilot(domain) {
    const view = pilotViews.get(domain);
    if (!view || view.dataset.state === "ready" || view.dataset.state === "loading") return;

    const result = view.querySelector(".pilot-result");
    const status = view.querySelector(".pilot-status");
    const retry = view.querySelector("[data-pilot-retry]");
    view.dataset.state = "loading";
    status.textContent = "Loading saved results…";
    status.hidden = false;
    retry.hidden = true;
    try {
      pilotRequest ??= fetchPilotResults();
      const results = await pilotRequest;
      renderPilot(view, results[domain], domain === "virus" ? "families" : "genera");
      view.dataset.state = "ready";
      status.hidden = true;
      result.hidden = false;
    } catch {
      pilotRequest = undefined;
      view.dataset.state = "error";
      status.textContent = "Saved pilot results could not be loaded. Check that the local service is running and try again.";
      retry.hidden = false;
    }
  }

  // ---------- navigation ----------
  function setupNavigation() {
    const labels = { screen: "Bacterial screening", virus: "Viral pilot", fungi: "Fungal pilot", how: "System design", results: "Bacterial results" };
    const pages = Array.from(document.querySelectorAll(".page"));
    const links = Array.from(document.querySelectorAll("[data-route]"));
    let current = "";

    const render = focusHeading => {
      const requested = window.location.hash.slice(1);
      if (requested === "main-content" && current) return;
      const route = Object.hasOwn(labels, requested) ? requested : "screen";
      pages.forEach(page => { page.hidden = page.id !== route; });
      links.forEach(link => {
        if (link.dataset.route === route) link.setAttribute("aria-current", "page");
        else link.removeAttribute("aria-current");
      });
      document.title = `${labels[route]} · HelixGuard`;
      if (current !== route) {
        window.scrollTo({ top: 0, behavior: "auto" });
        if (focusHeading) byId(`${route}-title`).focus({ preventScroll: true });
        showPilot(route);
      }
      current = route;
    };
    window.addEventListener("hashchange", () => render(true));
    render(false);
  }

  // ---------- service health ----------
  async function checkHealth() {
    try {
      const response = await fetch("/api/health", { method: "GET", headers: { Accept: "application/json" }, cache: "no-store" });
      const body = await response.json();
      const ok = response.ok && body.status === "OK";
      setText("service-status", ok ? "Local service online" : "Service unavailable");
      byId("service-dot").className = `dot ${ok ? "online" : "offline"}`;
    } catch {
      setText("service-status", "Service unavailable");
      byId("service-dot").className = "dot offline";
    }
  }

  // ---------- screening ----------
  const VERDICT_LABEL = {
    PATHOGEN_CAPACITY_LIKELY: "Likely", PATHOGEN_CAPACITY_UNLIKELY: "Unlikely",
    PATHOGEN_CAPACITY_UNCERTAIN: "Uncertain", NO_RESULT_INPUT_NOT_SUPPORTED: "No result"
  };
  const TIER_CLASS = { HIGH: "blue-chip", MEDIUM: "neutral", LOW: "amber-chip" };
  // Neither channel overrides the other: the lean above is never changed by the evidence; only this review outcome is.
  const DISPOSITION_LABEL = {
    EVIDENCE_ALIGNED_RESEARCH_SCREEN_REVIEW: "Positive lean, evidence complete",
    CONFLICT_REVIEW: "Review flag: lean/evidence combination",
    INCOMPLETE_EVIDENCE_REVIEW: "No complete evidence supplied",
    NEURAL_UNCERTAIN_EVIDENCE_COMPLETE_REVIEW: "Lean uncertain, evidence complete",
    INPUT_NOT_SUPPORTED_NO_RESULT: "No result (input not supported)"
  };
  const DISPOSITION_MEANING = {
    EVIDENCE_ALIGNED_RESEARCH_SCREEN_REVIEW: "The neural lean is positive and the supplied annotation hierarchy is complete under the rule pack. This review outcome is not biological confirmation; expert review is still required.",
    CONFLICT_REVIEW: "Either the neural lean is negative while the annotation hierarchy is complete, or the verifier found invalid evidence. This is conservative review routing and does not establish a biological contradiction. The score is unchanged.",
    INCOMPLETE_EVIDENCE_REVIEW: "No complete, valid evidence hierarchy was supplied, so only the neural lean is available. This is the normal outcome when no annotation file is uploaded.",
    NEURAL_UNCERTAIN_EVIDENCE_COMPLETE_REVIEW: "The neural lean is uncertain while the supplied evidence forms a complete, valid mechanism hierarchy. The evidence is reported but does not resolve the uncertainty.",
    INPUT_NOT_SUPPORTED_NO_RESULT: "The input was outside the supported range, so no screening result was produced."
  };
  const readText = async input => (input.files.length ? input.files[0].text() : null);
  const readJson = async input => {
    const text = await readText(input);
    if (text === null) return null;
    const value = JSON.parse(text);
    if (value === null || typeof value !== "object" || Array.isArray(value)) throw new Error(`${input.id} must contain a JSON object`);
    return value;
  };

  function renderReport(report) {
    const noResult = report.verdict === "NO_RESULT_INPUT_NOT_SUPPORTED";
    const verdictNode = byId("verdict");
    verdictNode.dataset.verdict = report.verdict;
    setText("verdict", noResult ? "No result" : `Pathogen capacity: ${VERDICT_LABEL[report.verdict] || "No result"}`);
    const guardNode = byId("guard-message");
    const warningNode = byId("familiarity-warning");
    const tier = byId("tier");
    guardNode.hidden = !noResult;
    byId("familiarity-card").hidden = noResult;
    warningNode.hidden = true;

    if (noResult) {
      setText("probability", "No score was computed.");
      tier.textContent = "No score";
      tier.className = "chip amber-chip";
      setText("tier-reason", "The assembly did not pass the input checks.");
      guardNode.textContent = `Input not supported: ${report.input_guard.reason}.`;
      factList("model-facts", [["Model", "not run"], ["Input check", report.input_guard.status]]);
      factList("privacy-facts", [["Encrypted scoring", "not run"]]);
    } else {
      const { model, uncertainty, familiarity, ckks, confidence } = report;
      setText("probability", `Calibrated probability ${fixed(model.calibrated_probability, 3)} · operating threshold ${fixed(model.operating_threshold, 2)}`);
      tier.textContent = `${confidence.tier.toLowerCase()} · Exploratory confidence`;
      tier.className = `chip ${TIER_CLASS[confidence.tier] || "neutral"}`;
      setText("tier-reason", confidence.reason);
      setText("familiarity-band", familiarity.band.replace("_", " "));
      const genus = familiarity.nearest_training_genus ? ` · nearest genus ${familiarity.nearest_training_genus}` : "";
      setText("familiarity-detail", `Nearest training genome shares ${fixed(familiarity.nearest_training_containment * 100, 1)}% of its k-mer sketch${genus}`);
      if (familiarity.band === "UNFAMILIAR") {
        warningNode.textContent = "This genome has almost no close relative among the training genomes. Generalisation is limited and has not been independently validated; expert review is required.";
        warningNode.hidden = false;
      } else if (familiarity.band === "DISTANT") {
        warningNode.textContent = "This genome is only distantly related to the training genomes. Development discrimination was lower in this band; individual accuracy is not guaranteed.";
        warningNode.hidden = false;
      }
      factList("model-facts", [
        ["Raw probability", fixed(model.raw_probability, 3)],
        ["Calibrated probability", `${fixed(model.calibrated_probability, 3)} (${model.calibrator_method})`],
        ["Head disagreement (std, 20 heads)", fixed(uncertainty.std, 4)],
        ["5-95% interval", `${fixed(uncertainty.interval_5_95[0], 3)} to ${fixed(uncertainty.interval_5_95[1], 3)}`],
        ["Head vote agreement", fixed(uncertainty.vote_agreement, 2)],
        ["Windows used / device", `${report.features.windows_used} · ${report.features.device}`]
      ]);
      factList("privacy-facts", [
        ["Heads scored on ciphertext", String(ckks.head_count)],
        ["Max error vs plaintext benchmark", Number(ckks.max_abs_logit_error).toExponential(2)],
        ["Raw-logit sign agreement at zero", String(ckks.decision_agreement)],
        ["Server secret key", ckks.server_secret_key_present ? "PRESENT (INVALID)" : "NEVER PRESENT"],
        ["Server evaluation time", `${fixed(ckks.timings_ms.server_encrypted_evaluation, 0)} ms`],
        ["Total scoring time", `${fixed(ckks.timings_ms.scoring_total, 0)} ms`]
      ]);
    }
    factList("evidence-facts", [
      ["Evidence status", report.evidence.status],
      ["Gene events", String(report.evidence.events.length)],
      ["Rule check (PDA)", report.pda.status],
      ["Review outcome", DISPOSITION_LABEL[report.disposition] || report.disposition]
    ]);
    setText("disposition-note", DISPOSITION_MEANING[report.disposition] || "");
    listItems("limitations", report.limitations);
    byId("download-json").href = `/api/v2/analyses/${report.analysis_id}/report.json`;
    byId("download-markdown").href = `/api/v2/analyses/${report.analysis_id}/report.md`;
    byId("result").hidden = false;
  }

  function setupFileDrop() {
    const target = byId("fasta-drop");
    const input = byId("fasta");
    const progress = byId("progress");
    input.addEventListener("change", () => {
      const file = input.files[0];
      target.classList.toggle("has-file", Boolean(file));
      setText("fasta-name", file?.name || "Choose a FASTA file");
      setText("fasta-hint", file ? `${new Intl.NumberFormat().format(file.size)} bytes · ready for input checks` : "Browse or drop an assembled genome here.");
      progress.dataset.state = "ready";
      progress.textContent = "Ready for a local analysis.";
    });
    target.addEventListener("dragover", event => {
      event.preventDefault();
      if (!input.disabled) target.classList.add("is-dragging");
    });
    target.addEventListener("dragleave", event => {
      if (!target.contains(event.relatedTarget)) target.classList.remove("is-dragging");
    });
    target.addEventListener("drop", event => {
      event.preventDefault();
      target.classList.remove("is-dragging");
      if (input.disabled || !event.dataTransfer.files.length) return;
      if (event.dataTransfer.files.length !== 1) {
        progress.dataset.state = "error";
        progress.textContent = "Choose one FASTA file for each analysis.";
        return;
      }
      input.files = event.dataTransfer.files;
      input.dispatchEvent(new Event("change", { bubbles: true }));
    });
  }

  function setupForm() {
    byId("screen-form").addEventListener("submit", async event => {
      event.preventDefault();
      const progress = byId("progress");
      const submit = byId("submit");
      const fasta = byId("fasta");
      submit.disabled = true;
      fasta.disabled = true;
      byId("result").hidden = true;
      progress.dataset.state = "pending";
      progress.textContent = "Reading the FASTA file…";
      try {
        const payload = {
          schema_version: "helixguard-analysis-request-v1",
          record_id: byId("record-id").value.trim(),
          domain: "bacteria", molecule_type: "DNA",
          host_context: byId("host-context").value.trim(),
          fasta_text: await readText(fasta)
        };
        const accession = byId("accession").value.trim();
        const taxonName = byId("taxon-name").value.trim();
        if (accession) payload.accession = accession;
        if (taxonName) payload.taxon_name = taxonName;
        const gff = await readText(byId("gff"));
        const amr = await readText(byId("amr"));
        const metadata = await readJson(byId("evidence-metadata"));
        const mapping = await readJson(byId("role-mapping"));
        if (gff !== null) payload.pgap_gff3 = gff;
        if (amr !== null) payload.amrfinder_tsv = amr;
        if (metadata !== null) payload.annotation_metadata = metadata;
        if (mapping !== null) payload.evidence_role_mapping = mapping;

        progress.textContent = "Embedding on this machine → encrypted scoring with 21 heads → similarity check. The first run loads the model and can take a minute…";
        const response = await fetch("/api/v2/analyses", {
          method: "POST", headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify(payload)
        });
        const report = await response.json();
        if (!response.ok) throw new Error(report.message || "Analysis failed");
        renderReport(report);
        if (!byId("screen").hidden) byId("report-title").focus();
        progress.dataset.state = "ready";
        progress.textContent = "Report ready for expert review.";
      } catch (error) {
        progress.dataset.state = "error";
        progress.textContent = `Analysis stopped: ${error.message}`;
      } finally {
        submit.disabled = false;
        fasta.disabled = false;
      }
    });
  }

  setupPilotViews();
  setupNavigation();
  setupFileDrop();
  setupForm();
  checkHealth();
})();
