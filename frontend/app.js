"use strict";

// HelixGuard screening console. Same-origin only: GET /api/health and one bounded POST /api/v2/analyses.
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

  // ---------- navigation ----------
  function setupNavigation() {
    const labels = { screen: "Screen a genome", how: "How it works", results: "Model & results" };
    const pages = Array.from(document.querySelectorAll(".page"));
    const links = Array.from(document.querySelectorAll("[data-route]"));
    const sidebar = byId("sidebar");
    const menuButton = byId("menu-button");
    let current = "";

    const toggleMenu = open => {
      sidebar.classList.toggle("is-open", open);
      menuButton.setAttribute("aria-expanded", String(open));
    };
    const render = focusHeading => {
      const requested = window.location.hash.slice(1);
      const route = Object.hasOwn(labels, requested) ? requested : "screen";
      pages.forEach(page => { page.hidden = page.id !== route; });
      links.forEach(link => {
        if (link.dataset.route === route) link.setAttribute("aria-current", "page");
        else link.removeAttribute("aria-current");
      });
      setText("current-page", labels[route]);
      document.title = `${labels[route]} · HelixGuard`;
      toggleMenu(false);
      if (current !== route) {
        window.scrollTo({ top: 0, behavior: "auto" });
        if (focusHeading) byId(`${route}-title`).focus({ preventScroll: true });
      }
      current = route;
    };
    menuButton.addEventListener("click", () => toggleMenu(menuButton.getAttribute("aria-expanded") !== "true"));
    document.addEventListener("keydown", event => { if (event.key === "Escape") toggleMenu(false); });
    window.addEventListener("hashchange", () => render(true));
    render(false);
  }

  // ---------- service health ----------
  async function checkHealth() {
    try {
      const response = await fetch("/api/health", { method: "GET", headers: { Accept: "application/json" }, cache: "no-store" });
      const body = await response.json();
      const ok = response.ok && body.status === "OK";
      setText("service-status", ok ? "ONLINE · LOCAL ONLY" : "UNAVAILABLE");
      byId("service-dot").className = `dot ${ok ? "teal" : "amber"}`;
    } catch (error) {
      setText("service-status", "UNAVAILABLE");
      byId("service-dot").className = "dot amber";
    }
  }

  // ---------- screening ----------
  const VERDICT_LABEL = {
    PATHOGEN_CAPACITY_LIKELY: "LIKELY", PATHOGEN_CAPACITY_UNLIKELY: "UNLIKELY",
    PATHOGEN_CAPACITY_UNCERTAIN: "UNCERTAIN", NO_RESULT_INPUT_NOT_SUPPORTED: "NO RESULT"
  };
  const TIER_CLASS = { HIGH: "teal-chip", MEDIUM: "neutral", LOW: "amber-chip" };
  // Neither channel overrides the other: the lean above is never changed by the evidence; only this review outcome is.
  const DISPOSITION_LABEL = {
    EVIDENCE_ALIGNED_RESEARCH_SCREEN_REVIEW: "Neural lean and evidence agree",
    CONFLICT_REVIEW: "Channels disagree or evidence invalid",
    INCOMPLETE_EVIDENCE_REVIEW: "No complete evidence supplied",
    NEURAL_UNCERTAIN_EVIDENCE_COMPLETE_REVIEW: "Lean uncertain, evidence complete",
    INPUT_NOT_SUPPORTED_NO_RESULT: "No result (input not supported)"
  };
  const DISPOSITION_MEANING = {
    EVIDENCE_ALIGNED_RESEARCH_SCREEN_REVIEW: "The neural lean is positive and the supplied gene evidence forms a complete, valid mechanism hierarchy. The channels agree; expert review is still required.",
    CONFLICT_REVIEW: "Either the neural lean is negative while the mechanism hierarchy is complete, or the verifier found a violation or contradiction in the evidence. The score is not changed; the case is flagged for review.",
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
    setText("verdict", `Pathogen capacity: ${VERDICT_LABEL[report.verdict] || "NO RESULT"}`);
    const guardNode = byId("guard-message");
    const warningNode = byId("familiarity-warning");
    const tier = byId("tier");
    guardNode.hidden = !noResult;
    byId("familiarity-card").hidden = noResult;
    warningNode.hidden = true;

    if (noResult) {
      setText("probability", "No score was computed.");
      tier.textContent = "NO RESULT";
      tier.className = "chip amber-chip";
      setText("tier-reason", "NO RESULT is never a negative result.");
      guardNode.textContent = `Input not supported: ${report.input_guard.reason}.`;
      factList("model-facts", [["Model", "not run"], ["Input check", report.input_guard.status]]);
      factList("privacy-facts", [["Encrypted scoring", "not run"]]);
    } else {
      const { model, uncertainty, familiarity, ckks, confidence } = report;
      setText("probability", `Calibrated probability ${fixed(model.calibrated_probability, 3)} · operating threshold ${fixed(model.operating_threshold, 2)}`);
      tier.textContent = `CONFIDENCE ${confidence.tier} · EXPLORATORY`;
      tier.className = `chip ${TIER_CLASS[confidence.tier] || "neutral"}`;
      setText("tier-reason", confidence.reason);
      setText("familiarity-band", familiarity.band.replace("_", " "));
      const genus = familiarity.nearest_training_genus ? ` · nearest genus ${familiarity.nearest_training_genus}` : "";
      setText("familiarity-detail", `Nearest training genome shares ${fixed(familiarity.nearest_training_containment * 100, 1)}% of its k-mer sketch${genus}`);
      if (familiarity.band === "UNFAMILIAR") {
        warningNode.textContent = "This genome has almost no close relative among the training genomes. For such genomes the model is close to chance; treat this verdict as unreliable.";
        warningNode.hidden = false;
      } else if (familiarity.band === "DISTANT") {
        warningNode.textContent = "This genome is only distantly related to the training genomes. Accuracy is lower than for familiar genomes.";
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
        ["Decision agreement (all heads)", String(ckks.decision_agreement)],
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

  function setupForm() {
    byId("screen-form").addEventListener("submit", async event => {
      event.preventDefault();
      const progress = byId("progress");
      const submit = byId("submit");
      submit.disabled = true;
      byId("result").hidden = true;
      progress.textContent = "Reading the FASTA file…";
      try {
        const payload = {
          schema_version: "helixguard-analysis-request-v1",
          record_id: byId("record-id").value.trim(),
          domain: "bacteria", molecule_type: "DNA",
          host_context: byId("host-context").value.trim(),
          fasta_text: await readText(byId("fasta"))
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
        byId("result").scrollIntoView({ behavior: "smooth", block: "start" });
        progress.textContent = "Complete · research screening, expert review advised";
      } catch (error) {
        progress.textContent = `Analysis stopped: ${error.message}`;
      } finally {
        submit.disabled = false;
      }
    });
  }

  setupNavigation();
  setupForm();
  checkHealth();
})();
