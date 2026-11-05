"""Offline, stdlib-only Phase 1 metadata selection. No sequence or model operations."""

import argparse
import csv
import hashlib
import io
import json
import re
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REVISION = "3837caf6710da5da3038f5d1246dd82ab26e003a"
SEED = "20261106"
ALGORITHM = "helixguard-phase1-v1"
HASHES = {
    "METADATA_PF2DB.tsv": "a82e392804f706b21196115c0c6c7134b60ebb0ff387ab0210dac4a36be8b645",
    "METADATA_2024strain.tsv": "7b5364022c5325ea0e466cc41a6b3bfc8fae63b49a2b29c45892a4e7052c19bc",
}
LABELS = {
    "Pathogenic": "PATHOGEN_CAPACITY_HUMAN_CONTEXT",
    "No Pathogenic": "NON_PATHOGEN_CAPACITY_HUMAN_CONTEXT",
}
BASE_FIELDS = [
    "Species_DBs", "Strain_DBs", "Origin DB", "Taxonomy ID", "Species abb.",
    "Assembly Accession Genbank", "FTP path genbank", "Assembly Accession RefSeq",
    "FTP path refseq", "TaxID refseq", "Organism Name Refseq",
    "Infraspecific Name Refseq", "version_status_refseq", "assembly_level_refseq",
    "seq_rel_date_refseq", "Partition", "Protein Count", "PathoPhenotype",
]
EXPECTED_PARTITIONS = {
    "1": {"Pathogenic": 3256, "No Pathogenic": 977},
    "2": {"Pathogenic": 3261, "No Pathogenic": 977},
    "3": {"Pathogenic": 3261, "No Pathogenic": 976},
    "4": {"Pathogenic": 3260, "No Pathogenic": 976},
    "5": {"Pathogenic": 3259, "No Pathogenic": 976},
}
KNOWN_OVERLAPS = {
    "GCF_015499735.1", "GCF_014931295.1", "GCF_015499835.1", "GCF_015537245.1",
    "GCF_009684735.1", "GCF_015499625.1", "GCF_009721145.1", "GCF_016530605.1",
    "GCF_015499665.1", "GCF_009650055.1", "GCF_014361285.1", "GCF_015499615.1",
    "GCF_015499745.1", "GCF_015535675.1",
}
FIELDS = [
    "record_id", "genbank_accession_version", "refseq_accession_version", "organism",
    "strain", "taxonomy_id", "source_phenotype", "mapped_project_label",
    "original_partition", "proposed_split", "sampling_seed", "later_cohort_overlap",
    "source_repository_revision", "source_metadata_sha256", "exclusion_uncertainty_reason",
    "source_metadata_file", "source_row_number", "strain_source_dbs", "strain_refseq",
    "organism_source_dbs", "phenotypic_taxonomy_id", "origin_db", "assembly_level_refseq",
    "metadata_component_id", "metadata_group_partitions", "metadata_group_label_conflict",
    "selection_status", "sampling_rank", "live_genome_resolution_status", "sequence_leakage_status",
]
SPLITS = {"1": "train", "2": "train", "4": "train", "3": "validation", "5": "test"}


def require(condition, message):
    if not condition:
        raise RuntimeError("STOP: " + message)


def sha(payload):
    return hashlib.sha256(payload).hexdigest()


def read_inputs():
    outputs = []
    for name, expected in HASHES.items():
        payload = (ROOT / "data/source_metadata" / name).read_bytes()
        require(sha(payload) == expected, "source checksum mismatch: " + name)
        reader = csv.DictReader(io.StringIO(payload.decode("utf-8-sig")), delimiter="\t")
        fields = BASE_FIELDS if name == "METADATA_PF2DB.tsv" else [
            {"Assembly Accession Genbank": "assembly_accession_genbank",
             "Assembly Accession RefSeq": "assembly_accession_refseq"}.get(f, f)
            for f in BASE_FIELDS if f not in {"Partition", "Protein Count"}
        ]
        require(reader.fieldnames == fields, "unexpected schema: " + name)
        rows = list(reader)
        require(all(None not in r and all(v is not None for v in r.values()) for r in rows),
                "malformed TSV record: " + name)
        for index, row in enumerate(rows, 2):
            row["_source_row_number"] = index
        outputs.append(rows)
    main, later = outputs
    require(len(main) == 21179 and len(later) == 3877, "row counts differ from Phase 0")
    require(Counter(r["PathoPhenotype"] for r in later) == {"Pathogenic": 3703, "No Pathogenic": 174},
            "later class counts differ from Phase 0")
    require({p: dict(Counter(r["PathoPhenotype"] for r in main if r["Partition"] == p))
             for p in EXPECTED_PARTITIONS} == EXPECTED_PARTITIONS, "official partition counts changed")
    for rows, columns in [(main, ("Assembly Accession Genbank", "Assembly Accession RefSeq")),
                          (later, ("assembly_accession_genbank", "assembly_accession_refseq"))]:
        for column, prefix in zip(columns, ("GCA", "GCF")):
            require(all(re.fullmatch(prefix + r"_\d+\.\d+", r[column]) for r in rows),
                    "invalid versioned accession")
            require(len({r[column] for r in rows}) == len(rows), "duplicate accession within source")
    return main, later


def normalized(value):
    return " ".join(value.strip().casefold().split())


def rank(row):
    payload = "|".join([ALGORITHM, SEED, row["Partition"], row["PathoPhenotype"],
                        row["Assembly Accession RefSeq"]])
    return sha(payload.encode("utf-8"))


def group_keys(row):
    keys = [("assembly", row[f].split(".")[0])
            for f in ("Assembly Accession Genbank", "Assembly Accession RefSeq")]
    placeholders = {"", "na", "n/a", "nan", "none", "unknown", "unspecified", "not available",
                    "not applicable", "not provided", "unavailable", "-"}
    for field in ("Strain_DBs", "Infraspecific Name Refseq"):
        strain = normalized(row[field])
        if strain.startswith("strain="):
            strain = strain[len("strain="):].strip()
        if strain not in placeholders:
            keys.extend([("taxid_strain", row["TaxID refseq"], strain),
                         ("organism_strain", normalized(row["Organism Name Refseq"]), strain)])
    return keys


def csv_bytes(rows, fields):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def make_outputs(main, later):
    by_id = {r["Assembly Accession RefSeq"]: r for r in main}
    parents = {identifier: identifier for identifier in by_id}

    def find(identifier):
        while parents[identifier] != identifier:
            parents[identifier] = parents[parents[identifier]]
            identifier = parents[identifier]
        return identifier

    seen = {}
    for row in main:
        identifier = row["Assembly Accession RefSeq"]
        for key in group_keys(row):
            if key in seen:
                left, right = sorted((find(identifier), find(seen[key])))
                parents[right] = left
            else:
                seen[key] = identifier
    groups = defaultdict(list)
    for identifier in by_id:
        groups[find(identifier)].append(by_id[identifier])
    metadata = {}
    representatives = []
    for rows in groups.values():
        identifiers = sorted(r["Assembly Accession RefSeq"] for r in rows)
        group_id = "meta_" + sha("|".join(identifiers).encode("utf-8"))[:24]
        partitions = sorted({r["Partition"] for r in rows})
        phenotypes = {r["PathoPhenotype"] for r in rows}
        reasons = []
        if len(partitions) > 1:
            reasons.append("metadata_component_crosses_official_partitions")
        if len(phenotypes) > 1:
            reasons.append("metadata_component_has_conflicting_source_labels")
        if not phenotypes.issubset(LABELS):
            reasons.append("missing_or_unrecognized_source_label")
        representative = min(rows, key=lambda r: (rank(r), r["Assembly Accession RefSeq"]))
        if not reasons:
            representatives.append(representative)
        for row in rows:
            metadata[row["Assembly Accession RefSeq"]] = {
                "group_id": group_id, "partitions": ";".join(partitions),
                "label_conflict": len(phenotypes) > 1,
                "reason": ";".join(reasons) or (
                    "" if row is representative else "metadata_component_nonrepresentative"),
            }

    later_lookup = {r["assembly_accession_refseq"]: r for r in later}
    overlaps = set(by_id) & set(later_lookup)
    require(overlaps == KNOWN_OVERLAPS, "known RefSeq overlap set changed")
    genbank_main = {r["Assembly Accession Genbank"]: r["Assembly Accession RefSeq"] for r in main}
    genbank_overlap = {genbank_main[r["assembly_accession_genbank"]] for r in later
                       if r["assembly_accession_genbank"] in genbank_main}
    require(genbank_overlap == overlaps, "GenBank/RefSeq overlap correspondence differs")
    selected = set()
    quotas = {}
    for partition, counts in EXPECTED_PARTITIONS.items():
        total = sum(counts.values())
        exact = {label: Fraction(200 * count, total) for label, count in counts.items()}
        allocated = {label: value.numerator // value.denominator for label, value in exact.items()}
        for label in sorted(exact, key=lambda label: (-(exact[label] - allocated[label]), label))[
                :200 - sum(allocated.values())]:
            allocated[label] += 1
        quotas[partition] = allocated
        for label, quota in allocated.items():
            pool = sorted((r for r in representatives
                           if r["Partition"] == partition and r["PathoPhenotype"] == label),
                          key=lambda r: (rank(r), r["Assembly Accession RefSeq"]))
            require(len(pool) >= quota, "insufficient metadata groups for quota")
            selected.update(r["Assembly Accession RefSeq"] for r in pool[:quota])

    audit = []
    for row in sorted(main, key=lambda r: r["_source_row_number"]):
        identifier = row["Assembly Accession RefSeq"]
        group = metadata[identifier]
        chosen = identifier in selected
        reason = "" if chosen else group["reason"] or "not_selected_by_seeded_rank"
        audit.append(dict(zip(FIELDS, [
            "pf2_" + identifier, row["Assembly Accession Genbank"], identifier,
            row["Organism Name Refseq"], row["Infraspecific Name Refseq"] or row["Strain_DBs"],
            row["TaxID refseq"], row["PathoPhenotype"],
            LABELS.get(row["PathoPhenotype"], "UNCERTAIN_OR_CONFLICTING"),
            row["Partition"], SPLITS[row["Partition"]] if chosen else "not_selected", SEED,
            str(identifier in overlaps).lower(), REVISION, HASHES["METADATA_PF2DB.tsv"], reason,
            "METADATA_PF2DB.tsv", row["_source_row_number"], row["Strain_DBs"],
            row["Infraspecific Name Refseq"], row["Species_DBs"], row["Taxonomy ID"], row["Origin DB"],
            row["assembly_level_refseq"], group["group_id"], group["partitions"],
            str(group["label_conflict"]).lower(), "proposed" if chosen else "excluded_from_proposal",
            rank(row), "NOT_CHECKED", "NOT_CHECKED_NO_SEQUENCE",
        ])))
    cohort = sorted((r for r in audit if r["selection_status"] == "proposed"),
                    key=lambda r: ({"train": 0, "validation": 1, "test": 2}[r["proposed_split"]],
                                   r["original_partition"], r["source_phenotype"], r["sampling_rank"]))
    overlap_rows = []
    for identifier in sorted(overlaps):
        left, right = by_id[identifier], later_lookup[identifier]
        overlap_rows.append({
            "refseq_accession_version": identifier,
            "genbank_accession_version": left["Assembly Accession Genbank"],
            "main_source_row_number": left["_source_row_number"],
            "later_source_row_number": right["_source_row_number"],
            "original_partition": left["Partition"], "main_source_phenotype": left["PathoPhenotype"],
            "later_source_phenotype": right["PathoPhenotype"],
            "labels_agree": str(left["PathoPhenotype"] == right["PathoPhenotype"]).lower(),
            "selected_in_proposal": str(identifier in selected).lower(),
            "later_cohort_independent": "false", "source_repository_revision": REVISION,
            "main_source_metadata_sha256": HASHES["METADATA_PF2DB.tsv"],
            "later_source_metadata_sha256": HASHES["METADATA_2024strain.tsv"],
        })

    def relations(field, rows):
        values = {split: {r[field] for r in rows if r["proposed_split"] == split}
                  for split in ("train", "validation", "test")}
        return {a + "__" + b: len(values[a] & values[b]) for a, b in
                (("train", "validation"), ("train", "test"), ("validation", "test"))}

    require(len(cohort) == 1000 and len({r["record_id"] for r in cohort}) == 1000,
            "proposal size/uniqueness failure")
    require(len({r["metadata_component_id"] for r in cohort}) == 1000, "metadata group repeated")
    require(Counter(r["proposed_split"] for r in cohort) == {"train": 600, "validation": 200, "test": 200},
            "split sizes differ")
    require(all(r["proposed_split"] == SPLITS[r["original_partition"]] and
                r["mapped_project_label"] == LABELS[r["source_phenotype"]] and
                not r["exclusion_uncertainty_reason"] for r in cohort), "invalid selected record")
    summary = {
        "algorithm": ALGORITHM, "seed": SEED, "source_revision": REVISION,
        "source_hashes": HASHES, "source_main_rows": len(main), "source_later_rows": len(later),
        "source_main_labels": dict(Counter(r["PathoPhenotype"] for r in main)),
        "source_later_labels": dict(Counter(r["PathoPhenotype"] for r in later)),
        "source_partition_labels": EXPECTED_PARTITIONS, "quotas": quotas,
        "selected_rows": len(cohort), "selected_split_counts": dict(Counter(r["proposed_split"] for r in cohort)),
        "selected_split_labels": {split: dict(Counter(r["source_phenotype"] for r in cohort
                                                     if r["proposed_split"] == split))
                                  for split in ("train", "validation", "test")},
        "metadata_components": len(groups), "eligible_component_representatives": len(representatives),
        "exclusion_reasons": dict(Counter(r["exclusion_uncertainty_reason"] for r in audit
                                           if r["selection_status"] != "proposed")),
        "main_later_overlap_records": len(overlaps),
        "main_later_overlap_partition_counts": dict(Counter(by_id[k]["Partition"] for k in sorted(overlaps))),
        "selected_later_overlap_records": sum(r["later_cohort_overlap"] == "true" for r in cohort),
        "cohort_taxonomy_id_intersections": relations("taxonomy_id", cohort),
        "cohort_organism_name_intersections": relations("organism", cohort),
        "selected_unique_taxonomy_ids": len({r["taxonomy_id"] for r in cohort}),
        "selected_unique_organism_name_strings": len({r["organism"] for r in cohort}),
        "selected_origin_db_strings": dict(Counter(r["origin_db"] for r in cohort)),
        "selected_assembly_levels": dict(Counter(r["assembly_level_refseq"] for r in cohort)),
        "selected_missing_both_strain_fields": sum(not r["strain_source_dbs"].strip() and
                                                   not r["strain_refseq"].strip() for r in cohort),
        "unknown_source_label_rows": sum(r["PathoPhenotype"] not in LABELS for r in main),
        "biosample_available_in_source": False, "live_genome_resolution": "NOT_CHECKED",
        "sequence_duplicate_and_homology_checks": "NOT_CHECKED_NO_SEQUENCE",
        "test_status": "SEALED_FOR_MODEL_TUNING_NOT_ACCESS_CONTROLLED",
        "window_count_decision": "UNRESOLVED_8_VERSUS_64_NOT_IMPLEMENTED",
    }
    outputs = {
        "data/manifests/bacterial_cohort_proposed.csv": csv_bytes(cohort, FIELDS),
        "data/manifests/bacterial_selection_audit.csv": csv_bytes(audit, FIELDS),
        "data/manifests/bacterial_metadata_group_review.csv": csv_bytes(
            [r for r in audit if "crosses_official_partitions" in r["exclusion_uncertainty_reason"]
             or "conflicting_source_labels" in r["exclusion_uncertainty_reason"]], FIELDS),
        "data/manifests/bacterial_main_later_overlaps.csv": csv_bytes(overlap_rows, list(overlap_rows[0])),
        "docs/data/phase1_selection_summary.json": (json.dumps(summary, indent=2, sort_keys=True) + "\n").encode(),
    }
    return outputs, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("audit", "build", "check"))
    parser.add_argument("--replace-draft", action="store_true",
                        help="Explicitly replace only this tool's derived draft outputs, never source metadata")
    args = parser.parse_args()
    rows, later = read_inputs()
    outputs, summary = make_outputs(rows, later)
    repeated, _ = make_outputs(list(reversed(rows)), list(reversed(later)))
    require(outputs == repeated, "selection depends on input row order")
    for path, payload in outputs.items():
        if path.endswith(".csv"):
            parsed = list(csv.DictReader(io.StringIO(payload.decode("utf-8"))))
            require(all(None not in r and all(v is not None for v in r.values()) for r in parsed),
                    "generated CSV fails shape check: " + path)
    if args.mode == "build":
        require(args.replace_draft or all(not (ROOT / path).exists() for path in outputs),
                "refusing to overwrite data artifacts without --replace-draft")
        for path, payload in outputs.items():
            with (ROOT / path).open("wb" if args.replace_draft else "xb") as stream:
                stream.write(payload)
    elif args.mode == "check":
        for path, payload in outputs.items():
            require((ROOT / path).read_bytes() == payload, "artifact differs from deterministic recomputation: " + path)
    summary["validation_mode"] = args.mode
    summary["deterministic_reversed_input_check"] = "PASS"
    summary["artifact_sha256"] = {path: sha(payload) for path, payload in outputs.items()}
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
