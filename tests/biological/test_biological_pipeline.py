from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from helixguard.biological import (  # noqa: E402
    BiologicalEvent,
    BiologicalPDA,
    BiologicalRulePack,
    compare_variants,
    parse_fasta,
    route_domain,
    select_windows,
)


SOURCE = {
    "database": "NCBI_PGAP",
    "release": "synthetic-test-release",
    "reference": "synthetic://annotation-fixture",
    "retrieved_at": "2026-11-08T00:00:00Z",
}


def location(start: int, end: int) -> dict:
    return {
        "accession": "GCF_TEST.1",
        "contig_id": "contig-1",
        "coordinate_system": "0-based-half-open",
        "start": start,
        "end": end,
        "strand": "+",
    }


def event(index: int, event_type: str, payload: dict | None = None, source: dict | None = None) -> dict:
    return {
        "schema_version": "helixguard-biological-event-v1",
        "event_id": f"SYNTHETIC-E{index:02d}",
        "record_id": "SYNTHETIC-RECORD-1",
        "event_type": event_type,
        "payload": payload or {},
        "source": source or SOURCE,
    }


def valid_stream(rule: BiologicalRulePack) -> list[dict]:
    roles = sorted(rule.required_roles)
    values = [
        event(1, "RECORD_BEGIN", {"accession": "GCF_TEST.1", "domain": "bacteria"}),
        event(2, "REGION_BEGIN", {"region_id": "R1", "genomic_location": location(100, 5000)}),
        event(3, "CLUSTER_BEGIN", {"cluster_id": "C1", "genomic_location": location(500, 4500)}),
        event(4, "MECHANISM_BEGIN", {"rule_id": rule.rule_id, "mechanism_type": rule.mechanism_type}),
    ]
    for offset, role in enumerate(roles, start=5):
        values.append(event(offset, "GENE_ANNOTATION", {
            "gene_id": f"gene-{role}",
            "mechanism_role": role,
            "genomic_location": location(600 + offset * 100, 680 + offset * 100),
        }))
    end = 5 + len(roles)
    values.extend([
        event(end, "MECHANISM_END"),
        event(end + 1, "CLUSTER_END"),
        event(end + 2, "REGION_END"),
        event(end + 3, "RECORD_END"),
    ])
    return values


class RoutingAndFastaTests(unittest.TestCase):
    def test_only_bacterial_dna_is_active(self) -> None:
        self.assertEqual(route_domain(domain="bacteria", molecule_type="DNA").status, "ACTIVE_RESEARCH_ROUTE")
        self.assertEqual(route_domain(domain="virus", molecule_type="RNA").status, "DISABLED_BY_SCOPE")
        self.assertEqual(route_domain(domain="fungi", molecule_type="DNA").status, "DISABLED_BY_SCOPE")
        self.assertEqual(route_domain(domain="bacteria", molecule_type="RNA").status, "UNSUPPORTED_MOLECULE_FOR_BACTERIAL_ROUTE")

    def test_fasta_validation_and_coordinate_windows(self) -> None:
        records = parse_fasta(">contig-1 example\n" + "ACGT" * 300 + "NN" + "TGCA" * 300)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].ambiguous_bases, 2)
        windows = select_windows(records, count=3, target_bases=400)
        self.assertEqual(len(windows), 3)
        self.assertTrue(all(window.coordinate_system == "0-based-half-open" for window in windows))
        self.assertTrue(all(window.end - window.start == len(window.sequence) for window in windows))
        self.assertTrue(all(set(window.sequence) <= set("ACGT") for window in windows))

    def test_invalid_and_duplicate_fasta_fail(self) -> None:
        with self.assertRaisesRegex(ValueError, "before the first"):
            parse_fasta("ACGT")
        with self.assertRaisesRegex(ValueError, "unsupported symbols"):
            parse_fasta(">x\nACGTZ")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            parse_fasta(">x\nACGT\n>x\nTGCA")


class BiologicalSchemaAndPDATests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        raw = json.loads((ROOT / "configs/evidence/t3ss_hierarchical_research_v1.json").read_text(encoding="utf-8"))
        cls.rule = BiologicalRulePack.from_dict(raw)

    def test_event_requires_versioned_source_and_coordinates(self) -> None:
        raw = event(1, "REGION_BEGIN", {"region_id": "R1", "genomic_location": location(0, 100)})
        parsed = BiologicalEvent.from_dict(raw)
        self.assertEqual(parsed.payload["genomic_location"]["coordinate_system"], "0-based-half-open")
        raw["source"] = {}
        with self.assertRaisesRegex(ValueError, "source.database"):
            BiologicalEvent.from_dict(raw)

    def test_draft_rule_cannot_be_used_as_validated_biology(self) -> None:
        with self.assertRaisesRegex(ValueError, "RESEARCH_VALIDATED"):
            BiologicalPDA(self.rule)

    def test_complete_nested_fixture_has_full_trace(self) -> None:
        result = BiologicalPDA(self.rule, allow_draft=True).verify(valid_stream(self.rule))
        self.assertEqual(result.status, "FORMALLY_COMPLETE")
        self.assertEqual(result.maximum_stack_depth, 4)
        self.assertFalse(result.required_roles_missing)
        self.assertEqual(len(result.required_roles_found), len(self.rule.required_roles))

    def test_missing_role_is_incomplete(self) -> None:
        values = valid_stream(self.rule)
        del values[4]
        result = BiologicalPDA(self.rule, allow_draft=True).verify(values)
        self.assertEqual(result.status, "INCOMPLETE")
        self.assertEqual(len(result.required_roles_missing), 1)

    def test_cross_cluster_gene_is_caught_only_by_full_pda(self) -> None:
        values = valid_stream(self.rule)
        values[4]["payload"]["genomic_location"] = location(6000, 6100)
        results = compare_variants(values, self.rule, allow_draft=True)
        self.assertEqual(results["FULL_PDA"].status, "VIOLATION")
        self.assertEqual(results["FLAT_RULES"].status, "FORMALLY_COMPLETE")
        self.assertEqual(results["STACK_DISABLED"].status, "FORMALLY_COMPLETE")

    def test_mismatched_close_and_contradiction_are_visible(self) -> None:
        values = valid_stream(self.rule)
        mechanism_end = 4 + len(self.rule.required_roles)
        values[mechanism_end]["event_type"] = "REGION_END"
        result = BiologicalPDA(self.rule, allow_draft=True).verify(values)
        self.assertEqual(result.status, "VIOLATION")
        self.assertTrue(any(item["code"] == "BIO-PDA-019" for item in result.findings))

        values = valid_stream(self.rule)
        values.insert(-4, event(90, "CONTRADICTION", {"description": "synthetic conflict"}))
        result = BiologicalPDA(self.rule, allow_draft=True).verify(values)
        self.assertEqual(result.status, "CONFLICT")


if __name__ == "__main__":
    unittest.main(verbosity=2)
