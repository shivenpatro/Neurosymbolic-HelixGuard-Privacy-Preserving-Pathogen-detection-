"use strict";

// Fixed same-origin endpoints only. Historical pages are GET-only; one bounded analysis POST is allowed.
(() => {
  const API = Object.freeze({
    health: "/api/health",
    project: "/api/project-status",
    capstone: "/api/capstone-results",
    biological: "/api/biological-vertical-slice",
    governance: "/api/governance-summary",
    featureContract: "/api/feature-contract",
    evidenceSummary: "/api/evidence-summary",
    evidenceDemo: "/api/evidence-demo",
    privacy: "/api/privacy-status",
    limitations: "/api/project-limitations",
    documents: "/api/documents"
  });
  const state = { data: null, acquiredRows: [] };
  const byId = id => document.getElementById(id);
  const setText = (id, value) => { byId(id).textContent = String(value); };

  function element(tag, options = {}, children = []) {
    const node = document.createElement(tag);
    if (options.className) node.className = options.className;
    if (options.text !== undefined) node.textContent = String(options.text);
    if (options.type) node.type = options.type;
    if (options.href) node.href = options.href;
    if (options.target) node.target = options.target;
    if (options.rel) node.rel = options.rel;
    for (const [name, value] of Object.entries(options.dataset || {})) node.dataset[name] = value;
    for (const child of children) node.append(child);
    return node;
  }

  function chip(value) {
    const warning = /BLOCKED|OPEN|REVIEW|QUARANTINED|PENDING|UNAVAILABLE|NOT_|NO_RESULT/.test(String(value));
    return element("span", { className: `chip ${warning ? "amber-chip" : "teal-chip"}`, text: value });
  }

  function listItems(containerId, values) {
    const container = byId(containerId);
    container.replaceChildren(...values.map(value => element("li", { text: value })));
  }

  function factList(containerId, entries) {
    const container = byId(containerId);
    container.replaceChildren(...entries.map(([term, value]) => {
      return element("div", {}, [element("dt", { text: term }), element("dd", { text: value })]);
    }));
  }

  async function apiGet(path) {
    const response = await fetch(path, { method: "GET", headers: { Accept: "application/json" }, cache: "no-store" });
    const payload = await response.json().catch(() => ({ message: "Response was not valid JSON" }));
    if (!response.ok) throw new Error(`${path}: ${payload.message || response.statusText}`);
    return payload;
  }

  function setupNavigation() {
    const pages = Array.from(document.querySelectorAll(".page"));
    const links = Array.from(document.querySelectorAll("[data-route]"));
    const labels = {
      analyze: "Analyze FASTA",
      overview: "Overview",
      governance: "Dataset Governance",
      review: "Evidence & Review",
      integrated: "Integrated Demo",
      privacy: "Privacy Architecture",
      documentation: "Research Documentation"
    };
    const sidebar = byId("sidebar");
    const menuButton = byId("menu-button");
    const mobileLayout = window.matchMedia("(max-width: 800px)");
    let currentRoute = "";

    function setNavigation(open, restoreFocus = false) {
      const expanded = mobileLayout.matches && open;
      document.body.classList.toggle("nav-open", expanded);
      menuButton.setAttribute("aria-expanded", String(expanded));
      menuButton.setAttribute("aria-label", expanded ? "Close navigation" : "Open navigation");
      sidebar.inert = mobileLayout.matches && !expanded;
      if (restoreFocus && mobileLayout.matches) menuButton.focus();
    }

    function renderRoute(focusHeading = false) {
      const requested = window.location.hash.slice(1);
      const route = Object.hasOwn(labels, requested) ? requested : "overview";
      pages.forEach(page => { page.hidden = page.id !== route; });
      links.forEach(link => {
        if (link.dataset.route === route) link.setAttribute("aria-current", "page");
        else link.removeAttribute("aria-current");
      });
      setText("current-page", labels[route]);
      document.title = `${labels[route]} · HelixGuard Research Console`;
      setNavigation(false);
      if (currentRoute !== route) {
        window.scrollTo({ top: 0, behavior: "auto" });
        if (focusHeading) byId(`${route}-title`).focus({ preventScroll: true });
      }
      currentRoute = route;
    }

    menuButton.addEventListener("click", () => setNavigation(menuButton.getAttribute("aria-expanded") !== "true"));
    mobileLayout.addEventListener("change", () => setNavigation(false, sidebar.contains(document.activeElement)));
    document.addEventListener("click", event => {
      if (document.body.classList.contains("nav-open") && !sidebar.contains(event.target) && !menuButton.contains(event.target)) {
        setNavigation(false, sidebar.contains(document.activeElement));
      }
    });
    document.addEventListener("keydown", event => {
      if (event.key === "Escape" && document.body.classList.contains("nav-open")) {
        event.preventDefault();
        setNavigation(false, true);
      }
    });
    window.addEventListener("hashchange", () => renderRoute(true));
    renderRoute();
  }

  function setupDialogs() {
    const scope = byId("scope-dialog");
    const evidence = byId("evidence-dialog");
    const triggerByDialog = new WeakMap();
    function open(dialog, trigger) {
      triggerByDialog.set(dialog, trigger);
      dialog.showModal();
      document.body.classList.add("dialog-open");
    }
    document.querySelectorAll("[data-open-scope]").forEach(button => button.addEventListener("click", () => open(scope, button)));
    document.querySelectorAll("[data-close-dialog]").forEach(button => button.addEventListener("click", () => button.closest("dialog").close()));
    [scope, evidence].forEach(dialog => dialog.addEventListener("close", () => {
      document.body.classList.remove("dialog-open");
      const trigger = triggerByDialog.get(dialog);
      if (trigger && !trigger.closest("[hidden]")) trigger.focus();
    }));
    return { evidence, open };
  }

  function renderOverview(data) {
    const { project, governance, limitations, privacy, capstone, biological } = data;
    const counts = governance.summary.counts;
    setText("project-title", project.project_title);
    setText("proposed-count", counts.proposed.toLocaleString());
    setText("acquired-count", counts.acquired.toLocaleString());
    setText("outstanding-count", `${counts.outstanding.toLocaleString()} outstanding`);
    setText("provenance-count", counts.provenance_not_verified.toLocaleString());
    setText("review-required-count", "No exact duplicate leakage");
    setText("eligible-count", counts.eligible.toLocaleString());
    setText("partition-allocation", `${governance.splits.train.proposed} train / ${governance.splits.validation.proposed} validation / ${governance.splits.test.proposed} held-out test`);
    setText("overview-readiness", project.governance_readiness);
    setText("sidebar-readiness", `Capstone ${project.governance_readiness}`);
    setText("evaluation-status", project.biological_evaluation);
    setText("overview-quarantine", governance.quarantine.accession);
    setText("review-count", 0);
    const statuses = [
      ["DNABERT-S environment", project.encoder.synthetic_validation_status, "Pinned encoder revision validated on CUDA"],
      ["Fitted model interface", project.model_interface_status, "Frozen 768-dimensional head and versioned artifacts"],
      ["Capstone classifier", project.classifier_status, "Training, validation selection and held-out evaluation complete"],
      ["Evidence engine", project.evidence_engine_status, "Typed evidence and uncertainty-aware reconciliation"],
      ["CKKS privacy", privacy.biological_model_integration_status, "Actual fitted-head research integration passed"]
    ];
    const statusList = byId("system-status-list");
    statusList.replaceChildren(...statuses.map(([name, status, note], index) => element("li", {}, [
      element("span", { className: "component-number", text: String(index + 1).padStart(2, "0") }),
      element("div", {}, [element("strong", { text: name }), element("p", { text: note })]),
      chip(status)
    ])));
    listItems("overview-blockers", limitations.blockers);
    setText("capstone-status", capstone.status);
    setText("capstone-population", capstone.population.included);
    setText("capstone-splits", `${capstone.population.train} train · ${capstone.population.validation} validation · ${capstone.population.test} test`);
    setText("capstone-dnabert-f1", Number(capstone.test.dnabert.macro_f1).toFixed(3));
    setText("capstone-dnabert-detail", `Accuracy ${Number(capstone.test.dnabert.accuracy).toFixed(3)} · AUROC ${Number(capstone.test.dnabert.auroc).toFixed(3)}`);
    setText("capstone-kmer-f1", Number(capstone.test.kmer.macro_f1).toFixed(3));
    setText("capstone-kmer-detail", `Accuracy ${Number(capstone.test.kmer.accuracy).toFixed(3)} · AUROC ${Number(capstone.test.kmer.auroc).toFixed(3)}`);
    setText("capstone-ckks", "PASSED");
    setText("capstone-ckks-detail", `Actual fitted ${capstone.fitted_head_ckks.dimension}D head · error ${Number(capstone.fitted_head_ckks.absolute_error).toExponential(2)}`);
    setText("bacterial-slice-status", biological.status);
    setText("bacterial-slice-accession", biological.record.accession);
    setText("bacterial-slice-organism", biological.record.organism);
    setText("bacterial-slice-score", Number(biological.neural_channel.score).toFixed(6));
    setText("bacterial-slice-decision", biological.neural_channel.decision);
    setText("bacterial-slice-pda", biological.formal_verifier_channel.status);
    setText("bacterial-slice-pda-detail", `${biological.formal_verifier_channel.events_processed} real PGAP events · stack depth ${biological.formal_verifier_channel.maximum_stack_depth}`);
    setText("bacterial-slice-privacy", biological.privacy_channel.status);
    setText("bacterial-slice-privacy-detail", `CKKS agreement ${biological.privacy_channel.prediction_agreement} · error ${Number(biological.privacy_channel.absolute_logit_error).toExponential(2)}`);
    setText("bacterial-slice-disposition", biological.disposition);
    setText("bacterial-slice-reason", biological.reason);
  }

  function renderGovernance(data) {
    const { governance, featureContract, capstone } = data;
    const counts = governance.summary.counts;
    const metadata = governance.pretraining.metadata_reconciliation;
    const metadataCounts = metadata.counts;
    setText("governance-readiness-chip", governance.summary.overall_readiness);
    setText("governance-total", `${counts.proposed.toLocaleString()} proposed`);
    const splitLabels = { train: "Training", validation: "Validation", test: "Held-out test" };
    byId("split-cards").replaceChildren(...["train", "validation", "test"].map(key => {
      const split = governance.splits[key];
      return element("div", {}, [
        element("span", { className: "eyebrow", text: splitLabels[key].toUpperCase() }),
        element("strong", { text: `${split.proposed} proposed` }),
        element("p", { text: `${split.acquired} included · ${split.outstanding} unavailable` }),
        key === "test" ? chip("EVALUATED ONCE · FROZEN") : document.createTextNode("")
      ]);
    }));
    const quarantine = governance.quarantine;
    setText("quarantine-accession", quarantine.accession);
    setText("quarantine-status", `${quarantine.provenance_status} · ${quarantine.eligibility_status}`);
    factList("quarantine-details", [
      ["Split / partition", `${quarantine.split} / ${quarantine.partition}`],
      ["Acquisition", quarantine.acquisition_status],
      ["Reason", quarantine.reason],
      ["Disposition", quarantine.required_approval]
    ]);
    factList("metadata-readiness-status", [
      ["Exact accession/version matches", `${metadataCounts.matched_exact_accession_version} / ${metadataCounts.requested}`],
      ["Included exact assemblies", `${capstone.population.included} / 1,000`],
      ["Unavailable exact versions", String(1000 - capstone.population.included)],
      ["Train / validation / test", `${capstone.population.train} / ${capstone.population.validation} / ${capstone.population.test}`],
      ["Exact sequence duplicates", "0 included duplicates"],
      ["Model selection", "Validation only"],
      ["Held-out evaluation", "Completed once · post-test tuning prohibited"],
      ["Assembly status", `${metadata.assembly_status.current} current · ${metadata.assembly_status.suppressed} suppressed · ${metadata.assembly_status.previous} previous`],
      ["Current-version differences", metadataCounts.current_accession_version_differences],
      ["Cross-split BioSample IDs", `${metadataCounts.cross_split_biosample_groups} shared groups`],
      ["Cross-split BioProject groups", `${metadataCounts.cross_split_bioproject_groups} observed groups`],
      ["Taxonomy intersections", metadata.known_taxonomy_intersections.join(", ")],
      ["Homology independence", "Not established · report limitation"]
    ]);
    byId("leakage-rows").replaceChildren(...governance.known_overlaps.map(row => {
      const taxonomy = row.taxonomy_id || "None found";
      return element("tr", {}, [
        element("td", { text: row.split_pair }), element("td", { className: "mono", text: taxonomy }),
        element("td", {}, [chip(row.status)]), element("td", {}, [chip(row.homology_status)])
      ]);
    }));
    state.acquiredRows = governance.acquired_records;
    renderAcquiredRows();
    setText("feature-open-count", `${featureContract.open_count} open`);
    byId("feature-contract-list").replaceChildren(...featureContract.items.map(item => element("div", {}, [
      element("span", { className: "gate-index", text: item.requirement_id }),
      element("div", {}, [element("h3", { text: item.topic }), element("p", { text: item.required_next_evidence })]),
      chip(item.closure_status)
    ])));
  }

  function renderAcquiredRows() {
    const query = byId("record-search").value.trim().toUpperCase();
    const status = byId("record-filter").value;
    const visible = state.acquiredRows.filter(row => {
      const searchText = `${row.accession} ${row.provenance_status} ${row.eligibility_status}`.toUpperCase();
      return searchText.includes(query) && (status === "all" || row.eligibility_status === status);
    });
    byId("governance-records").replaceChildren(...visible.map(row => element("tr", {}, [
      element("td", {}, [element("strong", { className: "mono", text: row.accession }), element("small", { text: `PARTITION ${row.partition}` })]),
      element("td", { text: row.split }), element("td", {}, [chip(row.acquisition_status)]),
      element("td", {}, [chip(row.provenance_status)]), element("td", {}, [chip(row.eligibility_status)])
    ])));
    byId("no-records").hidden = visible.length !== 0;
    setText("record-count", `Showing ${visible.length} of ${state.acquiredRows.length} acquired metadata records`);
  }

  function renderEvidence(data, dialogs) {
    const actual = data.evidenceSummary.actual_governance;
    factList("actual-evidence-status", [
      ["Governance readiness", actual.overall_readiness],
      ["Classifier", actual.classifier_status],
      ["Eligible records", actual.eligible],
      ["Quarantined records", actual.quarantined],
      ["Model output", actual.model_output_status],
      ["Result", actual.result]
    ]);
    setText("actual-model-result", actual.result);
    const cards = data.evidenceDemo.fixtures.map(fixture => {
      const button = element("button", { type: "button", className: "evidence-card", dataset: { fixtureId: fixture.fixture_id } }, [
        element("span", { className: "demo-badge", text: fixture.data_classification }),
        element("strong", { className: "mono", text: fixture.fixture_id }),
        element("p", { text: fixture.scenario }),
        element("span", { className: "evidence-state", text: `${fixture.current_state} · ${fixture.validation.categories.join(", ")}` })
      ]);
      button.addEventListener("click", () => openEvidenceFixture(fixture, dialogs, button));
      return button;
    });
    byId("evidence-scenarios").replaceChildren(...cards);
    byId("review-history").replaceChildren(...data.evidenceDemo.history.map(record => element("div", { className: "history-event" }, [
      element("span", { className: "history-sequence", text: record.sequence_number }),
      element("div", {}, [
        element("strong", { text: `${record.previous_state} → ${record.new_state}` }),
        element("p", { text: record.reason }),
        element("small", { text: `${record.rule_id} · ${record.evidence_reference} · ${record.timestamp}` })
      ])
    ])));
  }

  function openEvidenceFixture(fixture, dialogs, trigger) {
    setText("evidence-dialog-reference", fixture.fixture_id);
    setText("evidence-dialog-scenario", `${fixture.scenario} · Current state: ${fixture.current_state}`);
    const content = byId("evidence-dialog-content");
    const evidenceSection = element("section", { className: "dialog-section" }, [element("h3", { text: "Typed evidence" })]);
    fixture.evidence_records.forEach(record => evidenceSection.append(element("div", { className: "dialog-record" }, [
      element("strong", { className: "mono", text: record.evidence_id }),
      element("span", { text: `${record.evidence_type} · ${record.evidence_status}` }),
      element("small", { text: record.limitation_notes })
    ])));
    const findingSection = element("section", { className: "dialog-section" }, [element("h3", { text: "Rule findings" })]);
    fixture.validation.findings.forEach(finding => findingSection.append(element("div", { className: "dialog-record" }, [
      element("strong", { text: `${finding.rule_id} · ${finding.category}` }),
      element("span", { text: finding.condition }),
      element("small", { text: `Required action: ${finding.outstanding_action}` })
    ])));
    content.replaceChildren(evidenceSection, findingSection);
    dialogs.open(dialogs.evidence, trigger);
  }

  function renderPrivacy(privacy) {
    setText("privacy-top-status", privacy.biological_model_integration_status);
    factList("privacy-status-list", [
      ["Architecture documentation", privacy.documentation_status],
      ["CKKS library", privacy.ckks_library],
      ["CKKS execution profiles", privacy.genuine_ckks_operation],
      ["Encrypted transfer", privacy.encrypted_transfer],
      ["Secret-key ownership", privacy.secret_key_owner],
      ["Fresh-key repetitions", String(privacy.demo_repetitions)],
      ["Maximum absolute error", Number(privacy.demo_fidelity.maximum_absolute_error).toExponential(3)],
      ["Biological integration", privacy.biological_model_integration_status],
      ["Fitted-head CKKS error", Number(privacy.fitted_head_integration.absolute_error).toExponential(3)],
      ["Fitted-head prediction agreement", String(privacy.fitted_head_integration.prediction_agreement)],
      ["Fitted-head test access", privacy.fitted_head_integration.sealed_test_accessed ? "INVALID — ACCESSED" : "NO — VALIDATION ONLY"],
      ["Current result", privacy.result_status]
    ]);
    listItems("privacy-limitations", privacy.limitations);
    listItems("client-responsibilities", privacy.client_responsibilities);
    listItems("server-responsibilities", privacy.server_responsibilities);
  }

  function renderIntegratedDemo(demo) {
    setText("integrated-run-status", "SYNTHETIC VERTICAL SLICE PASSED");
    setText("integrated-ckks-status", demo.ckks.status);
    setText("integrated-pda-status", demo.generic_provenance_pda.status);
    setText("integrated-biological-status", demo.actual_biological_project_state.classifier_status);

    byId("integrated-pipeline").replaceChildren(...demo.pipeline.map(stage => element("div", {
      className: "integrated-stage"
    }, [
      element("span", { className: "integrated-stage-index", text: String(stage.stage).padStart(2, "0") }),
      element("div", {}, [
        element("strong", { text: stage.component }),
        element("p", { text: stage.detail })
      ]),
      chip(stage.status)
    ])));

    const ckks = demo.ckks;
    factList("integrated-ckks-facts", [
      ["Library / scheme", `${ckks.library} · ${ckks.scheme}`],
      ["Plaintext reference", Number(ckks.plaintext_reference).toFixed(8)],
      ["Client-decrypted score", Number(ckks.decrypted_score).toFixed(8)],
      ["Absolute numerical error", Number(ckks.absolute_error).toExponential(3)],
      ["Encrypted evaluation", `${Number(ckks.encrypted_evaluation_ms).toFixed(2)} ms`],
      ["End-to-end loopback", `${Number(ckks.end_to_end_loopback_ms).toFixed(2)} ms`],
      ["Ciphertext vector", `${Number(ckks.ciphertext_vector_bytes).toLocaleString()} bytes`],
      ["Encrypted response", `${Number(ckks.encrypted_response_bytes).toLocaleString()} bytes`],
      ["Server secret key", ckks.server_context_has_secret_key ? "PRESENT — INVALID" : "ABSENT"],
      ["Server decryption", ckks.server_decryption_attempt]
    ]);

    const pda = demo.generic_provenance_pda;
    factList("integrated-pda-facts", [
      ["Grammar", pda.grammar_id],
      ["Events processed", String(pda.events_processed)],
      ["Evidence bindings", String(pda.evidence_bindings)],
      ["Maximum stack depth", String(pda.maximum_stack_depth)],
      ["Negative control", demo.invalid_pda_negative_control.status]
    ]);
    byId("integrated-pda-trace").replaceChildren(...pda.trace.map(step => element("div", {
      className: "history-event"
    }, [
      element("span", { className: "history-sequence", text: String(step.event_index + 1).padStart(2, "0") }),
      element("div", {}, [
        element("strong", { text: `${step.operation} · ${step.event_type} · ${step.outcome}` }),
        element("p", { text: step.message }),
        element("small", { text: `Stack: [${step.stack_after.join(" → ")}]` })
      ])
    ])));

    byId("integrated-cases").replaceChildren(...demo.reconciliation_cases.map(item => element("article", {
      className: "integrated-case"
    }, [
      element("span", { className: "eyebrow", text: item.case_id }),
      chip(item.disposition),
      element("p", { text: item.reason }),
      element("small", { text: `Score: ${item.model.score === null ? "UNAVAILABLE" : Number(item.model.score).toFixed(4)} · Evidence: ${item.evidence.status} · PDA: ${item.pda.status} · Uncertainty: ${item.model.uncertainty}` })
    ])));

    listItems("integrated-limitations", demo.limitations);
    factList("integrated-biological-facts", [
      ["Classifier", demo.actual_biological_project_state.classifier_status],
      ["Biological model integration", demo.actual_biological_project_state.biological_model_integration],
      ["Biological evaluation", demo.actual_biological_project_state.biological_evaluation],
      ["Biological result", demo.actual_biological_project_state.biological_result],
      ["Reason", demo.actual_biological_project_state.reason]
    ]);
  }

  function renderDocuments(data) {
    byId("document-links").replaceChildren(...data.documents.items.map(item => element("a", {
      className: "document-link-card", href: item.local_url, target: "_blank", rel: "noopener"
    }, [element("span", { className: "eyebrow", text: "ALLOWLISTED LOCAL MARKDOWN" }), element("strong", { text: item.title }), element("small", { className: "mono", text: item.path })])));
    listItems("documentation-limitations", data.limitations.claim_boundaries);
  }

  function setupInteractions() {
    byId("record-search").addEventListener("input", renderAcquiredRows);
    byId("record-filter").addEventListener("change", renderAcquiredRows);
    byId("clear-filters").addEventListener("click", () => {
      byId("record-search").value = "";
      byId("record-filter").value = "all";
      renderAcquiredRows();
      byId("record-search").focus();
    });
    byId("download-demo-report").addEventListener("click", () => {
      if (!state.data) return;
      const report = {
        classification: "DEMONSTRATION DATA",
        title: "HelixGuard Phase 3F evidence-engine software demonstration",
        disclaimer: "Fictional non-biological administrative fixtures only. No project record, biological result, prediction, or metric is included.",
        evidence: state.data.evidenceDemo
      };
      const url = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], { type: "application/json" }));
      const anchor = element("a", { href: url });
      anchor.download = "helixguard-DEMONSTRATION-DATA-evidence.json";
      document.body.append(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    });

    byId("download-integrated-report").addEventListener("click", () => {
      if (!state.data) return;
      const report = state.data.evidenceDemo.integrated_vertical_slice;
      const url = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], { type: "application/json" }));
      const anchor = element("a", { href: url });
      anchor.download = "helixguard-SYNTHETIC-vertical-slice-receipt.json";
      document.body.append(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    });

    const readText = async input => input.files.length ? input.files[0].text() : null;
    const readJson = async input => {
      const text = await readText(input);
      if (text === null) return null;
      const value = JSON.parse(text);
      if (!value || Array.isArray(value) || typeof value !== "object") throw new Error("JSON input must contain an object");
      return value;
    };
    const renderAnalysisReport = (report, baseUrl) => {
      setText("analysis-disposition", report.disposition);
      setText("analysis-score", report.model.raw_probability === null ? "NOT RUN" : Number(report.model.raw_probability).toFixed(6));
      setText("analysis-decision", `${report.model.threshold_decision || "NO RESULT"} · ${report.model.calibration_status}`);
      setText("analysis-ckks", report.ckks.status);
      setText("analysis-ckks-detail", `Agreement: ${report.ckks.prediction_agreement}`);
      setText("analysis-evidence", report.evidence.status);
      setText("analysis-evidence-detail", `${report.evidence.events.length} typed events`);
      setText("analysis-pda", report.pda.status);
      setText("analysis-pda-detail", `${report.pda.trace.length} trace steps`);
      byId("analysis-json").href = `${baseUrl}/report.json`;
      byId("analysis-markdown").href = `${baseUrl}/report.md`;
      byId("analysis-result").hidden = false;
    };
    byId("analysis-form").addEventListener("submit", async event => {
      event.preventDefault();
      const fastaInput = byId("analysis-fasta");
      const gffInput = byId("analysis-gff");
      const amrInput = byId("analysis-amr");
      const progress = byId("analysis-progress");
      const submit = byId("analysis-submit");
      if (gffInput.files.length && amrInput.files.length) {
        progress.textContent = "Choose either PGAP GFF3 or AMRFinderPlus TSV, not both.";
        return;
      }
      submit.disabled = true;
      progress.textContent = "Reading local inputs…";
      try {
        const accession = byId("analysis-accession").value.trim();
        const taxonName = byId("analysis-taxon-name").value.trim();
        const payload = {
          schema_version: "helixguard-analysis-request-v1",
          record_id: byId("analysis-record-id").value.trim(),
          domain: "bacteria", molecule_type: "DNA",
          host_context: byId("analysis-host-context").value.trim(),
          fasta_text: await readText(fastaInput)
        };
        if (accession) payload.accession = accession;
        if (taxonName) payload.taxon_name = taxonName;
        const gff = await readText(gffInput);
        const amr = await readText(amrInput);
        const metadata = await readJson(byId("analysis-evidence-metadata"));
        const mapping = await readJson(byId("analysis-role-mapping"));
        if (gff !== null) payload.pgap_gff3 = gff;
        if (amr !== null) payload.amrfinder_tsv = amr;
        if (metadata !== null) payload.annotation_metadata = metadata;
        if (mapping !== null) payload.evidence_role_mapping = mapping;
        progress.textContent = "Encoding locally → CKKS scoring → evidence verification…";
        const response = await fetch("/api/v1/analyses", {
          method: "POST", headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify(payload)
        });
        const report = await response.json();
        if (!response.ok) throw new Error(report.message || "Analysis failed");
        renderAnalysisReport(report, `/api/v1/analyses/${report.analysis_id}`);
        progress.textContent = "Complete · review required";
      } catch (error) {
        progress.textContent = `Analysis stopped: ${error.message}`;
      } finally {
        submit.disabled = false;
      }
    });

    document.querySelectorAll("[data-demo-case]").forEach(button => button.addEventListener("click", async () => {
      const caseName = button.dataset.demoCase;
      const progress = byId("demo-progress");
      progress.textContent = `Loading ${caseName} demonstration…`;
      try {
        const baseUrl = `/api/v1/demos/${caseName}`;
        const report = await apiGet(`${baseUrl}/report.json`);
        renderAnalysisReport(report, baseUrl);
        byId("analysis-result").scrollIntoView({ behavior: "smooth", block: "start" });
        progress.textContent = `${caseName} demonstration loaded · review required`;
      } catch (error) {
        progress.textContent = `Demonstration stopped: ${error.message}`;
      }
    }));

    const V2_VERDICT_LABEL = {
      PATHOGEN_CAPACITY_LIKELY: "LIKELY", PATHOGEN_CAPACITY_UNLIKELY: "UNLIKELY",
      PATHOGEN_CAPACITY_UNCERTAIN: "UNCERTAIN", NO_RESULT_INPUT_NOT_SUPPORTED: "NO RESULT"
    };
    const V2_TIER_CLASS = { HIGH: "teal-chip", MEDIUM: "neutral", LOW: "amber-chip" };
    const fixed = (value, digits) => Number(value).toFixed(digits);
    const renderV2Report = report => {
      const noResult = report.verdict === "NO_RESULT_INPUT_NOT_SUPPORTED";
      const verdictNode = byId("v2-verdict");
      verdictNode.dataset.verdict = report.verdict;
      setText("v2-verdict", `Pathogen capacity: ${V2_VERDICT_LABEL[report.verdict] || "NO RESULT"}`);
      const guardNode = byId("v2-guard-message");
      const familiarityCard = byId("v2-familiarity-card");
      const warningNode = byId("v2-familiarity-warning");
      guardNode.hidden = !noResult;
      familiarityCard.hidden = noResult;
      warningNode.hidden = true;
      const tier = byId("v2-tier");
      if (noResult) {
        // Unsupported input: show the guard message and never a score.
        setText("v2-probability", "No score was computed.");
        tier.textContent = "NO RESULT";
        tier.className = "chip amber-chip";
        setText("v2-tier-reason", "NO_RESULT is never a negative result.");
        guardNode.textContent = `Input not supported: ${report.input_guard.reason}.`;
        factList("v2-model-facts", [["Model channel", "NO_RESULT (not run)"], ["Input guard", report.input_guard.status]]);
        factList("v2-privacy-facts", [["CKKS", "NOT RUN"]]);
      } else {
        const model = report.model, uncertainty = report.uncertainty, familiarity = report.familiarity;
        const ckks = report.ckks, confidence = report.confidence;
        setText("v2-probability", `Calibrated probability ${fixed(model.calibrated_probability, 3)} · operating threshold ${fixed(model.operating_threshold, 2)}`);
        tier.textContent = `CONFIDENCE ${confidence.tier} · EXPLORATORY`;
        tier.className = `chip ${V2_TIER_CLASS[confidence.tier] || "neutral"}`;
        setText("v2-tier-reason", confidence.reason);
        setText("v2-familiarity-band", familiarity.band.replace("_", " "));
        const genus = familiarity.nearest_training_genus ? ` · nearest genus ${familiarity.nearest_training_genus}` : "";
        setText("v2-familiarity-detail", `Nearest training genome shares ${fixed(familiarity.nearest_training_containment * 100, 1)}% of its k-mer sketch${genus}`);
        if (familiarity.band === "UNFAMILIAR") {
          warningNode.textContent = "This genome has almost no close relative among the training genomes. For such genomes the model is close to chance; treat this verdict as unreliable.";
          warningNode.hidden = false;
        } else if (familiarity.band === "DISTANT") {
          warningNode.textContent = "This genome is only distantly related to the training genomes. Accuracy is lower than for familiar genomes.";
          warningNode.hidden = false;
        }
        factList("v2-model-facts", [
          ["Raw logit / probability", `${fixed(model.raw_logit, 3)} / ${fixed(model.raw_probability, 3)}`],
          ["Calibrated probability", `${fixed(model.calibrated_probability, 3)} (${model.calibrator_method})`],
          ["Head disagreement (std, 20 heads)", fixed(uncertainty.std, 4)],
          ["5-95% interval", `${fixed(uncertainty.interval_5_95[0], 3)} to ${fixed(uncertainty.interval_5_95[1], 3)}`],
          ["Head vote agreement", fixed(uncertainty.vote_agreement, 2)],
          ["Windows / precision", `${report.features.windows_used} · ${report.features.precision} · ${report.features.device}`]
        ]);
        factList("v2-privacy-facts", [
          ["Heads evaluated over ciphertext", String(ckks.head_count)],
          ["Max logit error vs benchmark plaintext", Number(ckks.max_abs_logit_error).toExponential(2)],
          ["Decision agreement (all heads)", String(ckks.decision_agreement)],
          ["Server secret key", ckks.server_secret_key_present ? "PRESENT — INVALID" : "NEVER PRESENT"],
          ["Server evaluation", `${fixed(ckks.timings_ms.server_encrypted_evaluation, 0)} ms`],
          ["Total scoring time", `${fixed(ckks.timings_ms.scoring_total, 0)} ms`]
        ]);
      }
      factList("v2-evidence-facts", [
        ["Evidence status", report.evidence.status],
        ["Typed events", String(report.evidence.events.length)],
        ["PDA status", report.pda.status],
        ["Trace steps", String(report.pda.trace.length)],
        ["Disposition", report.disposition]
      ]);
      listItems("v2-limitations", report.limitations);
      byId("v2-json").href = `/api/v2/analyses/${report.analysis_id}/report.json`;
      byId("v2-markdown").href = `/api/v2/analyses/${report.analysis_id}/report.md`;
      byId("v2-result").hidden = false;
    };
    byId("v2-form").addEventListener("submit", async event => {
      event.preventDefault();
      const progress = byId("v2-progress");
      const submit = byId("v2-submit");
      submit.disabled = true;
      progress.textContent = "Reading local FASTA…";
      try {
        const payload = {
          schema_version: "helixguard-analysis-request-v1",
          record_id: byId("v2-record-id").value.trim(),
          domain: "bacteria", molecule_type: "DNA",
          host_context: byId("v2-host-context").value.trim(),
          fasta_text: await readText(byId("v2-fasta"))
        };
        progress.textContent = "Encoding locally → 21-head CKKS scoring → familiarity check (this can take a minute)…";
        const response = await fetch("/api/v2/analyses", {
          method: "POST", headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify(payload)
        });
        const report = await response.json();
        if (!response.ok) throw new Error(report.message || "Analysis failed");
        renderV2Report(report);
        progress.textContent = "Complete · research screening, expert review advised";
      } catch (error) {
        progress.textContent = `Analysis stopped: ${error.message}`;
      } finally {
        submit.disabled = false;
      }
    });
  }

  async function initialize(dialogs) {
    try {
      const keys = Object.keys(API);
      const values = await Promise.all(keys.map(key => apiGet(API[key])));
      state.data = Object.fromEntries(keys.map((key, index) => [key, values[index]]));
      renderOverview(state.data);
      renderGovernance(state.data);
      renderEvidence(state.data, dialogs);
      renderIntegratedDemo(state.data.evidenceDemo.integrated_vertical_slice);
      renderPrivacy(state.data.privacy);
      renderDocuments(state.data);
      setText("service-status", "Local research service connected · 127.0.0.1");
      byId("service-dot").classList.add("teal");
      byId("app-loading").hidden = true;
    } catch (error) {
      byId("app-loading").hidden = true;
      byId("app-error").hidden = false;
      byId("service-dot").classList.remove("teal");
      setText("service-status", "Local evidence service unavailable");
      setText("app-error-detail", `${error.message}. No project data were changed.`);
    }
  }

  setupNavigation();
  const dialogs = setupDialogs();
  setupInteractions();
  initialize(dialogs);
})();
