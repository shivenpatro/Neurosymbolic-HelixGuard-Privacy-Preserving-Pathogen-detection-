from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.analysis import validate_analysis_report  # noqa: E402
from helixguard.analysis.pipeline import build_evidence_only_report  # noqa: E402
from helixguard.biological import (  # noqa: E402
    BiologicalPDA,
    BiologicalRulePack,
    build_pgap_mechanism_bundle,
    build_pgap_t3ss_bundle,
    compare_variants,
)


ACCESSION = "GCF_000006745.1"
EVENTS_PATH = ROOT / f"data/evidence/bundles/{ACCESSION}_ab5_ctxab_events_v1.json"
RECEIPT_PATH = ROOT / f"data/evidence/bundles/{ACCESSION}_ab5_ctxab_receipt_v1.json"
RULE_PATH = ROOT / "configs/evidence/ab5_ctxab_vibrio_cholerae_N16961_research_v1.json"
DRAFT_PATH = ROOT / "configs/evidence/ab5_generic_draft_v1.json"
MAPPING_PATH = ROOT / f"configs/evidence/ab5_ctxab_{ACCESSION}_mapping_v1.json"
PACKAGE = ROOT / f"data/evidence/source_packages/{ACCESSION}_annotation"
ZIP_PATH = ROOT / f"data/evidence/source_packages/{ACCESSION}_annotation.zip"
GFF_PATH = PACKAGE / f"ncbi_dataset/data/{ACCESSION}/genomic.gff"
REPORT_PATH = PACKAGE / "ncbi_dataset/data/assembly_data_report.jsonl"
COMPLETE = "FORMALLY_COMPLETE"
A, B, CTX = "catalytic_a_subunit", "receptor_binding_b_subunit", "ctx_phage_context"


def codes(result) -> set[str]:
    return {item["code"] for item in result.findings}


def genes(events, role):
    return [e for e in events if e["event_type"] == "GENE_ANNOTATION" and e["payload"]["mechanism_role"] == role]


class AB5Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rule = BiologicalRulePack.from_dict(json.loads(RULE_PATH.read_text(encoding="utf-8")))
        cls.events = json.loads(EVENTS_PATH.read_text(encoding="utf-8"))

    def fresh(self):
        return copy.deepcopy(self.events)

    def run_all(self, events):
        return compare_variants(events, self.rule)

    # --- valid real bundle -------------------------------------------------------------------
    def test_valid_real_bundle_is_formally_complete_under_every_variant(self):
        results = self.run_all(self.events)
        for name, result in results.items():
            self.assertEqual(result.status, COMPLETE, name)
        full = results["FULL_PDA"]
        self.assertEqual(full.maximum_stack_depth, 5)  # record, contig, CTXphi region, locus, mechanism
        self.assertEqual(set(full.required_roles_found), {A, B})
        self.assertEqual(full.findings, ())

    def test_real_bundle_binds_exact_pgap_products_and_one_gene_per_required_role(self):
        by_symbol = {e["payload"]["gene_symbol"]: e["payload"] for e in self.events if e["event_type"] == "GENE_ANNOTATION"}
        self.assertEqual(set(by_symbol), {"ctxA", "ctxB", "zot", "ace"})
        self.assertEqual(by_symbol["ctxA"]["product"], "cholera enterotoxin catalytic subunit CtxA")
        self.assertEqual(by_symbol["ctxB"]["product"], "cholera enterotoxin binding subunit CtxB")
        self.assertEqual(len(genes(self.events, A)), 1)
        self.assertEqual(len(genes(self.events, B)), 1)  # pentamer is NOT five gene annotations
        self.assertEqual({e["payload"]["genomic_location"]["accession"] for e in self.events
                          if "genomic_location" in e["payload"]}, {ACCESSION})
        self.assertTrue(all(e["payload"]["genomic_location"]["coordinate_system"] == "1-based-inclusive"
                            for e in self.events if "genomic_location" in e["payload"]))

    def test_bundle_is_reproducible_from_the_pinned_gff(self):
        bundle = build_pgap_mechanism_bundle(
            gff_path=GFF_PATH, assembly_report_path=REPORT_PATH, mapping_path=MAPPING_PATH,
            rule_pack_path=RULE_PATH, source_package_path=ZIP_PATH,
            retrieved_at="2026-11-09T22:33:33+05:30",
        )
        self.assertEqual(list(bundle.events), self.events)
        stored = json.loads(RECEIPT_PATH.read_text(encoding="utf-8"))
        self.assertEqual(bundle.receipt["gff_sha256"], stored["gff_sha256"])
        self.assertEqual(bundle.receipt["source_package_sha256"], stored["source_package_sha256"])

    def test_mapping_is_exact_and_fails_closed(self):
        mapping = json.loads(MAPPING_PATH.read_text(encoding="utf-8"))
        for mutate, message in (
            (lambda m: m["selectors"][0].__setitem__("product", "cholera enterotoxin catalytic subunit"), "exactly one"),
            (lambda m: m["selectors"][0].__setitem__("start", 1567339), "does not match"),
            (lambda m: m["selectors"][0].__setitem__("locus_tag", "VC_RS99999"), "does not match"),
        ):
            changed = copy.deepcopy(mapping)
            mutate(changed)
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "mapping.json"
                path.write_text(json.dumps(changed), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, message):
                    build_pgap_mechanism_bundle(
                        gff_path=GFF_PATH, assembly_report_path=REPORT_PATH, mapping_path=path,
                        rule_pack_path=RULE_PATH, source_package_path=ZIP_PATH, retrieved_at="2026-11-09T22:33:33+05:30",
                    )

    # --- missing roles -----------------------------------------------------------------------
    def test_missing_ctxa_and_ctxb_are_incomplete_everywhere(self):
        for role in (A, B):
            events = [e for e in self.fresh() if not (e["event_type"] == "GENE_ANNOTATION"
                                                      and e["payload"]["mechanism_role"] == role)]
            for name, result in self.run_all(events).items():
                self.assertEqual(result.status, "INCOMPLETE", (role, name))
                self.assertIn(role, result.required_roles_missing)

    def test_supportive_zot_and_ace_are_optional(self):
        events = [e for e in self.fresh() if not (e["event_type"] == "GENE_ANNOTATION"
                                                  and e["payload"]["mechanism_role"] == CTX)]
        self.assertEqual(self.run_all(events)["FULL_PDA"].status, COMPLETE)

    # --- relationship errors the flat comparator cannot see ----------------------------------
    def test_mixed_accession_is_rejected_only_by_full_pda(self):
        events = self.fresh()
        genes(events, B)[0]["payload"]["genomic_location"]["accession"] = "GCF_002242285.1"
        results = self.run_all(events)
        self.assertEqual(results["FULL_PDA"].status, "VIOLATION")
        self.assertIn("BIO-PDA-023", codes(results["FULL_PDA"]))
        for name in ("FLAT_RULES", "FSM", "STACK_DISABLED"):
            self.assertEqual(results[name].status, COMPLETE, name)

    def test_cross_contig_gene_is_rejected_only_by_full_pda(self):
        events = self.fresh()
        location = genes(events, B)[0]["payload"]["genomic_location"]
        length = location["end"] - location["start"]
        location.update(contig_id="NC_002506.1", start=500000, end=500000 + length)
        results = self.run_all(events)
        self.assertIn("BIO-PDA-024", codes(results["FULL_PDA"]))
        self.assertEqual(results["FULL_PDA"].status, "VIOLATION")
        self.assertEqual(results["FLAT_RULES"].status, COMPLETE)

    def test_cross_locus_gene_inside_region_is_rejected_by_locus_scope(self):
        events = self.fresh()
        cluster = next(e for e in events if e["event_type"] == "CLUSTER_BEGIN")["payload"]["genomic_location"]
        location = genes(events, A)[0]["payload"]["genomic_location"]
        length = location["end"] - location["start"]
        location["start"] = cluster["end"] + 100
        location["end"] = location["start"] + length
        results = self.run_all(events)
        self.assertIn("BIO-PDA-025", codes(results["FULL_PDA"]))
        self.assertEqual(results["FULL_PDA"].status, "VIOLATION")
        self.assertEqual(results["FLAT_RULES"].status, COMPLETE)

    def test_supportive_gene_outside_region_is_rejected(self):
        events = self.fresh()
        region_end = max(e["payload"]["genomic_location"]["end"] for e in events if e["event_type"] == "REGION_BEGIN"
                         and e["payload"].get("region_kind") == "source_bounded_interval")
        location = genes(events, CTX)[0]["payload"]["genomic_location"]
        length = location["end"] - location["start"]
        location["start"] = region_end + 1000
        location["end"] = location["start"] + length
        self.assertIn("BIO-PDA-025", codes(self.run_all(events)["FULL_PDA"]))

    def test_duplicate_ctxa_violates_exact_cardinality(self):
        events = self.fresh()
        original = genes(events, A)[0]
        duplicate = copy.deepcopy(original)
        duplicate["event_id"] += "-DUP"
        events.insert(events.index(original) + 1, duplicate)
        results = self.run_all(events)
        self.assertEqual(results["FULL_PDA"].status, "VIOLATION")
        self.assertIn("BIO-PDA-026", codes(results["FULL_PDA"]))
        self.assertEqual(results["FLAT_RULES"].status, COMPLETE)

    def test_five_ctxb_gene_copies_are_not_a_valid_pentamer_encoding(self):
        events = self.fresh()
        original = genes(events, B)[0]
        for number in range(1, 5):
            duplicate = copy.deepcopy(original)
            duplicate["event_id"] += f"-COPY{number}"
            events.insert(events.index(original) + number, duplicate)
        result = self.run_all(events)["FULL_PDA"]
        self.assertEqual(result.status, "VIOLATION")
        self.assertIn("BIO-PDA-026", codes(result))

    def test_unsupported_source_is_rejected(self):
        events = self.fresh()
        gene = genes(events, A)[0]
        gene["source"] = dict(gene["source"], database="UNSUPPORTED_SYNTHETIC_DATABASE")
        results = self.run_all(events)
        self.assertEqual(results["FULL_PDA"].status, "VIOLATION")
        self.assertIn("BIO-PDA-013", codes(results["FULL_PDA"]))
        self.assertNotEqual(results["FLAT_RULES"].status, COMPLETE)  # flat comparator also drops the role

    def test_incomplete_closure_is_a_violation_for_pda_and_stackless_balance_check(self):
        events = [e for e in self.fresh() if e["event_type"] not in {"MECHANISM_END", "CLUSTER_END"}]
        results = self.run_all(events)
        self.assertEqual(results["FULL_PDA"].status, "VIOLATION")
        self.assertIn("BIO-PDA-021", codes(results["FULL_PDA"]))
        self.assertEqual(results["STACK_DISABLED"].status, "VIOLATION")
        self.assertEqual(results["FLAT_RULES"].status, COMPLETE)

    def test_role_order_uses_strand_aware_five_prime_coordinate(self):
        # swapped coordinates on the real minus strand
        events = self.fresh()
        a, b = genes(events, A)[0]["payload"], genes(events, B)[0]["payload"]
        a["genomic_location"], b["genomic_location"] = b["genomic_location"], a["genomic_location"]
        self.assertIn("BIO-PDA-028", codes(self.run_all(events)["FULL_PDA"]))
        # plus strand: ctxA must have the smaller start; ctxA(1567338..) before a ctxB placed after it is valid
        for a_first, expected in ((True, COMPLETE), (False, "VIOLATION")):
            events = self.fresh()
            a, b = genes(events, A)[0]["payload"]["genomic_location"], genes(events, B)[0]["payload"]["genomic_location"]
            a.update(strand="+", start=1567338, end=1567700)
            b.update(strand="+", start=1567500 if a_first else 1567000, end=1567874 if a_first else 1567400)
            self.assertEqual(self.run_all(events)["FULL_PDA"].status, expected, a_first)

    def test_mixed_strand_for_ordered_roles_is_rejected(self):
        events = self.fresh()
        genes(events, A)[0]["payload"]["genomic_location"]["strand"] = "+"
        self.assertIn("BIO-PDA-027", codes(self.run_all(events)["FULL_PDA"]))

    # --- rule contract -----------------------------------------------------------------------
    def test_generic_draft_is_not_executable_without_explicit_opt_in(self):
        draft = BiologicalRulePack.from_dict(json.loads(DRAFT_PATH.read_text(encoding="utf-8")))
        self.assertEqual(draft.status, "DRAFT_REQUIRES_REVIEW")
        self.assertEqual(draft.role_order, ())  # gene order varies across AB5 families
        with self.assertRaises(ValueError):
            BiologicalPDA(draft)
        BiologicalPDA(draft, allow_draft=True)
        self.assertEqual(self.rule.status, "SUPPORTED_FOR_PINNED_RESEARCH_DEMO")

    def test_rule_contract_validation_fails_closed(self):
        base = json.loads(RULE_PATH.read_text(encoding="utf-8"))

        def build(mutate):
            raw = copy.deepcopy(base)
            mutate(raw)
            return BiologicalRulePack.from_dict(raw)

        bad = [
            lambda r: r["role_cardinality"].__setitem__(A, {"exact": 0}),
            lambda r: r["role_cardinality"].__setitem__(CTX, {"min": 1}),
            lambda r: r["role_cardinality"].__setitem__("unknown_role", {"exact": 1}),
            lambda r: r["role_cardinality"].__setitem__(A, {"exact": 1, "max": 2}),
            lambda r: r["role_cardinality"].__setitem__(CTX, {"min": 2, "max": 1}),
            lambda r: r["constraints"].__setitem__("surprise", True),
            lambda r: r["constraints"]["role_order"].__setitem__("basis", "ascending_start"),
            lambda r: r["constraints"].__setitem__("same_locus", "yes"),
            lambda r: r["constraints"]["role_scope"].__setitem__(CTX, "universe"),
            lambda r: r["constraints"].__setitem__("max_region_depth", 3),
        ]
        for mutate in bad:
            with self.assertRaises(ValueError):
                build(mutate)
        parsed = BiologicalRulePack.from_dict(base)
        self.assertTrue(parsed.same_accession and parsed.same_contig and parsed.same_locus)
        self.assertEqual(parsed.scope_for(CTX), "region")
        self.assertEqual(parsed.scope_for(A), "locus")
        self.assertEqual([c["reference"] for c in parsed.citations][:2], [
            "https://pmc.ncbi.nlm.nih.gov/articles/PMC3089046/", "https://pmc.ncbi.nlm.nih.gov/articles/PMC11610972/"])
        self.assertTrue(all(c["doi"] is None for c in parsed.citations))

    def test_existing_rule_packs_keep_default_behaviour(self):
        for name in ("t3ss_spi1_ncbi_pgap_research_v1.json", "t3ss_hierarchical_research_v1.json",
                     "amr_single_gene_control_v1.json"):
            rule = BiologicalRulePack.from_dict(json.loads((ROOT / "configs/evidence" / name).read_text(encoding="utf-8")))
            self.assertEqual(rule.role_cardinality, ())
            self.assertFalse(rule.same_accession or rule.same_contig or rule.same_locus)
            self.assertEqual((rule.role_order, rule.max_region_depth), ((), 1))

    # --- backward compatibility of the T3SS builder -----------------------------------------
    def test_t3ss_builder_wrapper_is_unchanged(self):
        base = ROOT / "data/evidence/source_packages/GCF_002242285.1_annotation"
        bundle = build_pgap_t3ss_bundle(
            gff_path=base / "ncbi_dataset/data/GCF_002242285.1/genomic.gff",
            assembly_report_path=base / "ncbi_dataset/data/assembly_data_report.jsonl",
            mapping_path=ROOT / "configs/evidence/t3ss_spi1_GCF_002242285.1_mapping_v1.json",
            rule_pack_path=ROOT / "configs/evidence/t3ss_spi1_ncbi_pgap_research_v1.json",
            source_package_path=ROOT / "data/evidence/source_packages/GCF_002242285.1_annotation.zip",
            retrieved_at="2026-11-08T17:58:20+05:30",
        )
        stored_events = json.loads((ROOT / "data/evidence/bundles/GCF_002242285.1_spi1_t3ss_events_v1.json").read_text())
        stored_receipt = json.loads((ROOT / "data/evidence/bundles/GCF_002242285.1_spi1_t3ss_receipt_v1.json").read_text())
        self.assertEqual(list(bundle.events), stored_events)
        # Absolute paths are machine-specific.  rule_pack_sha256 is excluded because the stored T3SS receipt
        # (ad94d072...) predates the current, git-unmodified rule file (bf724ca6...): a pre-existing receipt
        # staleness that is independent of the builder, so it is neither fixed nor hidden here.
        path_keys = {"source_package", "gff_path", "mapping_path", "rule_pack_path", "rule_pack_sha256"}
        self.assertEqual({k: v for k, v in bundle.receipt.items() if k not in path_keys},
                         {k: v for k, v in stored_receipt.items() if k not in path_keys})
        rule = BiologicalRulePack.from_dict(json.loads(
            (ROOT / "configs/evidence/t3ss_spi1_ncbi_pgap_research_v1.json").read_text()))
        self.assertEqual(compare_variants(stored_events, rule)["FULL_PDA"].status, COMPLETE)

    # --- evidence-only report ----------------------------------------------------------------
    def test_evidence_only_report_keeps_channels_separate_and_validates(self):
        record = {"record_id": "ab5-test", "input_sha256": "a" * 64, "contigs": 2, "bases": 10,
                  "accession": ACCESSION, "taxon_name": "Vibrio cholerae O1 biovar El Tor str. N16961"}
        report = build_evidence_only_report(
            record=record, events=self.events, rule_pack=self.rule, source_manifest_id="b" * 64,
            scenario_note="unit test", analysis_id="ab5-unit-test",
        )
        validate_analysis_report(report)
        self.assertEqual(report["model"]["status"], "NOT_RUN")
        self.assertIsNone(report["model"]["raw_probability"])
        self.assertEqual(report["ckks"]["status"], "NOT_RUN")
        self.assertEqual(report["pda"]["status"], COMPLETE)
        self.assertEqual(report["evidence"]["status"], "SOURCE_BOUND_COMPLETE")
        self.assertEqual(report["disposition"], "INCOMPLETE_EVIDENCE_REVIEW")
        text = " ".join(report["limitations"])
        self.assertIn("source-supported cholera-toxin annotation evidence", text)
        self.assertIn("NO_RESULT", text)
        self.assertIn("not a pathogen label", text)
        for forbidden in ("diagnosis confirmed", "pathogen detected", "is pathogenic"):
            self.assertNotIn(forbidden, text.lower())

    def test_evidence_only_report_with_violation_requires_conflict_review(self):
        events = self.fresh()
        genes(events, B)[0]["payload"]["genomic_location"]["accession"] = "GCF_002242285.1"
        record = {"record_id": "ab5-test", "input_sha256": "a" * 64, "contigs": 2, "bases": 10, "accession": ACCESSION}
        report = build_evidence_only_report(
            record=record, events=events, rule_pack=self.rule, source_manifest_id="b" * 64,
            scenario_note="unit test", analysis_id="ab5-unit-test-violation",
        )
        self.assertEqual(report["pda"]["status"], "VIOLATION")
        self.assertEqual(report["disposition"], "CONFLICT_REVIEW")
        self.assertEqual(report["evidence"]["status"], "NOT_COMPLETE")

    @unittest.skipUnless((ROOT / "outputs/review3_demos/ab5/report.json").is_file(), "ab5 demo not generated")
    def test_generated_demo_report_passes_strict_validator(self):
        report = json.loads((ROOT / "outputs/review3_demos/ab5/report.json").read_text(encoding="utf-8"))
        validate_analysis_report(report)
        self.assertEqual(report["record"]["accession"], ACCESSION)
        self.assertEqual(report["model"]["status"], "NOT_RUN")


if __name__ == "__main__":
    unittest.main()
