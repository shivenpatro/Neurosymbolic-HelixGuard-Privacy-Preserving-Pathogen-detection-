"""Mutation study of the hierarchical verifier (PDA) against three weaker comparators.

For each real evidence bundle (T3SS SPI-1, AMR control, AB5 cholera toxin) the script builds many controlled
corruptions ("mutants") of the genuine event stream, plus harmless rewrites ("benign" variants). Every stream is
verified by four verifiers: FLAT_RULES (role presence only), FSM (event order only), STACK_DISABLED (open/close
counts only) and FULL_PDA (stack, containment, binding, cardinality, strand-aware order).

A mutant is detected when a verifier's status is not FORMALLY_COMPLETE. A benign variant must stay
FORMALLY_COMPLETE; any flag is a false alarm. Nothing here touches model scores or training data.

Run:  python tools/evidence/neurosymbolic_mutation_study.py
Out:  data/reports/neurosymbolic/mutation_study.json and mutation_study.md
"""
from __future__ import annotations

import copy
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.biological.pda import compare_variants  # noqa: E402
from helixguard.biological.schema import BiologicalRulePack  # noqa: E402

PACKS = {
    "T3SS (Salmonella SPI-1)": ("configs/evidence/t3ss_spi1_ncbi_pgap_research_v1.json",
                                "data/evidence/bundles/GCF_002242285.1_spi1_t3ss_events_v1.json"),
    "AMR (E. faecalis lsa(A) control)": ("configs/evidence/amr_GCF_000147475.1_microbigge_research_v1.json",
                                         "data/evidence/bundles/GCF_000147475.1_amr_control_events_v1.json"),
    "AB5 (V. cholerae ctxAB)": ("configs/evidence/ab5_ctxab_vibrio_cholerae_N16961_research_v1.json",
                                "data/evidence/bundles/GCF_000006745.1_ab5_ctxab_events_v1.json"),
}
VARIANTS = ("FLAT_RULES", "FSM", "STACK_DISABLED", "FULL_PDA")
CLASSES = ("completeness", "order_balance", "hierarchy_binding")


def genes(events):
    return [i for i, e in enumerate(events) if e["event_type"] == "GENE_ANNOTATION"]


def first(events, event_type):
    return next((i for i, e in enumerate(events) if e["event_type"] == event_type), None)


def region_end(events):
    index = first(events, "REGION_BEGIN")
    return events[index]["payload"]["genomic_location"]["end"] if index is not None else 10_000


def new_event(template, event_type, tag, payload=None):
    event = copy.deepcopy(template)
    event["event_type"] = event_type
    event["event_id"] = f"{template['record_id']}:MUT:{tag}"
    event["payload"] = payload or {}
    return event


def mutants(events, rule):
    """Yield (name, class, mutated events). All mutants remain schema-valid."""
    out = []
    end_of_region = region_end(events)
    outside = {"start": end_of_region + 10, "end": end_of_region + 100}

    def add(name, klass, mutated):
        out.append((name, klass, mutated))

    # --- completeness: every verifier should notice these ---
    for role in sorted(rule.required_roles):
        m = [e for e in copy.deepcopy(events)
             if not (e["event_type"] == "GENE_ANNOTATION" and e["payload"].get("mechanism_role") == role)]
        add(f"missing_required_role:{role}", "completeness", m)
    anchor = first(events, "MECHANISM_END")
    for kind, label in (("CONTRADICTION", "contradiction_marker"), ("EVIDENCE_UNKNOWN", "evidence_unknown_marker")):
        m = copy.deepcopy(events)
        m.insert(anchor, new_event(events[anchor], kind, label))
        add(label, "completeness", m)

    # --- order and balance: shallow verifiers can catch some of these ---
    for position in genes(events):
        m = copy.deepcopy(events)
        gene = m.pop(position)
        m.insert(first(m, "MECHANISM_BEGIN"), gene)
        add(f"gene_before_mechanism_open@{position}", "order_balance", m)
    for label, source_type in (("drop_mechanism_end", "MECHANISM_END"), ("drop_cluster_end", "CLUSTER_END"),
                               ("drop_record_end", "RECORD_END")):
        index = first(events, source_type)
        if index is not None:
            m = copy.deepcopy(events)
            del m[index]
            add(label, "order_balance", m)
    me, ce = first(events, "MECHANISM_END"), first(events, "CLUSTER_END")
    if me is not None and ce is not None:
        m = copy.deepcopy(events)
        m[me], m[ce] = m[ce], m[me]
        add("swap_mechanism_end_and_cluster_end", "order_balance", m)
        m = copy.deepcopy(events)
        m.insert(me + 1, copy.deepcopy(m[me]))
        m[me + 1]["event_id"] += ":DUP"
        add("duplicate_mechanism_end", "order_balance", m)

    # --- hierarchy and binding: need containment, binding or cardinality, which shallow verifiers lack ---
    for position in genes(events):
        for name, edit in (
            ("gene_outside_region", lambda loc: loc.update(outside)),
            ("gene_wrong_accession", lambda loc: loc.update({"accession": "GCF_999999999.9"})),
            ("gene_wrong_contig", lambda loc: loc.update({"contig_id": "OTHER_CONTIG"})),
        ):
            m = copy.deepcopy(events)
            edit(m[position]["payload"]["genomic_location"])
            add(f"{name}@{position}", "hierarchy_binding", m)
        m = copy.deepcopy(events)
        m[position]["source"]["database"] = "UNLISTED_DATABASE"
        add(f"gene_unlisted_source@{position}", "hierarchy_binding", m)
        m = copy.deepcopy(events)
        m[position]["record_id"] = "OTHER:RECORD"
        add(f"gene_other_record@{position}", "hierarchy_binding", m)
    capped = {entry.role for entry in rule.role_cardinality if entry.maximum is not None}
    for position in genes(events):
        if events[position]["payload"].get("mechanism_role") in capped:
            m = copy.deepcopy(events)
            for extra in range(rule.role_cardinality[0].maximum + 6 if rule.role_cardinality else 6):
                clone = copy.deepcopy(m[position])
                clone["event_id"] += f":COPY{extra}"
                m.insert(position + 1, clone)
            add(f"role_over_cardinality@{position}", "hierarchy_binding", m)
    if len(rule.role_order) >= 2:
        a = next((i for i in genes(events) if events[i]["payload"].get("mechanism_role") == rule.role_order[0]), None)
        b = next((i for i in genes(events) if events[i]["payload"].get("mechanism_role") == rule.role_order[1]), None)
        if a is not None and b is not None:
            m = copy.deepcopy(events)
            la, lb = m[a]["payload"]["genomic_location"], m[b]["payload"]["genomic_location"]
            for key in ("start", "end"):
                la[key], lb[key] = lb[key], la[key]
            add("ordered_roles_swapped", "hierarchy_binding", m)
            m = copy.deepcopy(events)
            current = m[b]["payload"]["genomic_location"]["strand"]
            m[b]["payload"]["genomic_location"]["strand"] = "-" if current == "+" else "+"
            add("ordered_role_strand_flipped", "hierarchy_binding", m)
    cb = first(events, "CLUSTER_BEGIN")
    if cb is not None:
        m = copy.deepcopy(events)
        m[cb]["payload"]["genomic_location"].update(outside)
        add("cluster_outside_region", "hierarchy_binding", m)
    rb = first(events, "REGION_BEGIN")
    if rb is not None:
        m = copy.deepcopy(events)
        m[rb]["payload"]["genomic_location"]["accession"] = "GCF_999999999.9"
        add("region_wrong_accession", "hierarchy_binding", m)
    mb = first(events, "MECHANISM_BEGIN")
    if mb is not None:
        m = copy.deepcopy(events)
        m[mb]["payload"]["rule_id"] = "bacteria.other.rule.v1"
        add("mechanism_wrong_rule", "hierarchy_binding", m)
        m = copy.deepcopy(events)
        m[mb]["payload"]["mechanism_type"] = "other_mechanism"
        add("mechanism_wrong_type", "hierarchy_binding", m)
    gene_positions = genes(events)
    if len(gene_positions) >= 2:
        m = copy.deepcopy(events)
        m[gene_positions[1]]["event_id"] = m[gene_positions[0]]["event_id"]
        add("duplicate_event_id", "hierarchy_binding", m)
    return out


def benign(events):
    """Harmless rewrites that must stay FORMALLY_COMPLETE."""
    out = []
    m = copy.deepcopy(events)
    for e in m:
        e["event_id"] += "-r"
    out.append(("rename_all_event_ids", m))
    m = copy.deepcopy(events)
    for e in m:
        e["source"]["retrieved_at"] = "2026-11-12T00:00:00Z"
        e["source"]["release"] = e["source"]["release"] + "-recheck"
    out.append(("refresh_source_metadata", m))
    m = copy.deepcopy(events)
    for e in m:
        e["payload"]["reviewer_note"] = "no semantic content"
    out.append(("add_extra_payload_note", m))
    m = copy.deepcopy(events)
    for e in m:
        loc = e["payload"].get("genomic_location")
        if loc:
            loc["start"] += 1000
            loc["end"] += 1000
    out.append(("translate_all_coordinates_by_1000", m))
    return out


def evaluate(events, rule):
    results = compare_variants(events, rule, allow_draft=True)
    return {name: results[name].status for name in VARIANTS}, sorted({f["code"] for f in results["FULL_PDA"].findings})


def main():
    report = {"packs": {}, "variants": list(VARIANTS)}
    grand = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    benign_totals = {v: [0, 0] for v in VARIANTS}
    for pack_name, (rule_path, events_path) in PACKS.items():
        rule = BiologicalRulePack.from_dict(json.loads((ROOT / rule_path).read_text(encoding="utf-8")))
        events = json.loads((ROOT / events_path).read_text(encoding="utf-8"))
        baseline, _ = evaluate(events, rule)
        entry = {"rule_id": rule.rule_id, "event_count": len(events), "baseline": baseline,
                 "classes": {c: {v: [0, 0] for v in VARIANTS} for c in CLASSES}, "schema_rejected": 0,
                 "benign": {v: [0, 0] for v in VARIANTS}, "pda_codes": Counter(), "only_full_pda": []}
        for name, klass, mutated in mutants(events, rule):
            try:
                statuses, codes = evaluate(mutated, rule)
            except ValueError:
                entry["schema_rejected"] += 1
                continue
            for variant in VARIANTS:
                hit = statuses[variant] != "FORMALLY_COMPLETE"
                entry["classes"][klass][variant][0] += hit
                entry["classes"][klass][variant][1] += 1
                grand[klass][variant][0] += hit
                grand[klass][variant][1] += 1
            entry["pda_codes"].update(codes)
            if statuses["FULL_PDA"] != "FORMALLY_COMPLETE" and all(
                    statuses[v] == "FORMALLY_COMPLETE" for v in VARIANTS if v != "FULL_PDA"):
                entry["only_full_pda"].append(name)
        for name, variant_events in benign(events):
            statuses, _ = evaluate(variant_events, rule)
            for variant in VARIANTS:
                flagged = statuses[variant] != "FORMALLY_COMPLETE"
                entry["benign"][variant][0] += flagged
                entry["benign"][variant][1] += 1
                benign_totals[variant][0] += flagged
                benign_totals[variant][1] += 1
        entry["pda_codes"] = dict(entry["pda_codes"])
        entry["only_full_pda_count"] = len(entry["only_full_pda"])
        entry["only_full_pda"] = entry["only_full_pda"][:12]
        report["packs"][pack_name] = entry
    report["overall"] = {c: {v: grand[c][v] for v in VARIANTS} for c in CLASSES}
    report["overall_benign_false_alarms"] = benign_totals
    out_dir = ROOT / "data/reports/neurosymbolic"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "mutation_study.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    def rate(pair):
        return f"{pair[0]}/{pair[1]} ({100 * pair[0] / pair[1]:.0f}%)" if pair[1] else "n/a"

    lines = ["# Hierarchical verifier mutation study", "",
             "Real evidence bundles were corrupted in controlled, schema-valid ways. A mutant counts as detected when the "
             "verifier's status is not FORMALLY_COMPLETE. Benign rewrites must stay complete (any flag is a false alarm).", "",
             "## Overall detection by error class", "", "| Error class | " + " | ".join(VARIANTS) + " |",
             "|---|" + "---|" * len(VARIANTS)]
    for klass in CLASSES:
        lines.append(f"| {klass} | " + " | ".join(rate(report["overall"][klass][v]) for v in VARIANTS) + " |")
    lines.append("| benign rewrites flagged (false alarms) | " + " | ".join(rate(benign_totals[v]) for v in VARIANTS) + " |")
    for pack_name, entry in report["packs"].items():
        lines += ["", f"## {pack_name}", "", f"Rule `{entry['rule_id']}`, {entry['event_count']} events, "
                  f"unmodified stream status per verifier: {entry['baseline']}.", "",
                  "| Error class | " + " | ".join(VARIANTS) + " |", "|---|" + "---|" * len(VARIANTS)]
        for klass in CLASSES:
            lines.append(f"| {klass} | " + " | ".join(rate(entry["classes"][klass][v]) for v in VARIANTS) + " |")
        lines.append("| benign flagged | " + " | ".join(rate(entry["benign"][v]) for v in VARIANTS) + " |")
        lines += ["", f"Mutants caught only by the full PDA: {entry['only_full_pda_count']}. "
                  f"Examples: {', '.join(entry['only_full_pda'][:6]) or 'none'}.",
                  f"Verifier finding codes raised by FULL_PDA: {entry['pda_codes']}"]
    (out_dir / "mutation_study.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:14]))
    print("written", out_dir)


if __name__ == "__main__":
    main()
