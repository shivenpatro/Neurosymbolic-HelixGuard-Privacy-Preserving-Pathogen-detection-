"""Stdlib FASTA QA only: preserve ambiguous/invalid bases; never extract model windows."""
from collections import Counter
import hashlib
import math
from pathlib import Path
import re
import statistics

ALPHABET = set("ACGTNRYSWKMBDHV")
LONG_RUN_MINIMUM = 10  # Descriptive reporting threshold, never a quality exclusion.


def analyze(path):
    path = Path(path)
    raw_sha = hashlib.sha256(path.read_bytes()).hexdigest()
    records, errors, header, parts = [], [], None, []
    seen_headers, seen_ids = set(), set()
    counts = Counter()
    framed = hashlib.sha256()

    def finish():
        if header is None:
            return
        sequence = "".join(parts).upper()  # Only line endings removed; no character deletion.
        primary = header.split()[0] if header.split() else ""
        if not primary:
            errors.append("EMPTY_HEADER")
        if header in seen_headers or primary in seen_ids:
            errors.append("DUPLICATE_HEADER_OR_PRIMARY_ID:" + primary)
        seen_headers.add(header); seen_ids.add(primary)
        if not sequence:
            errors.append("EMPTY_SEQUENCE:" + primary)
        chars = Counter(sequence)
        invalid = {c: n for c, n in chars.items() if c not in ALPHABET}
        if invalid:
            errors.append("INVALID_CHARACTERS:" + primary)
        counts.update(chars)
        encoded = sequence.encode("ascii")
        digest = hashlib.sha256(encoded).hexdigest()
        framed.update(len(encoded).to_bytes(8, "big")); framed.update(encoded)
        acgt_runs = [len(m.group()) for m in re.finditer("[ACGT]+", sequence)]
        ambiguous_runs = [{"start_1based": m.start()+1, "end_1based_inclusive": m.end(), "length": len(m.group())}
                          for m in re.finditer("[^ACGT]+", sequence)]
        long_runs = [r for r in ambiguous_runs if r["length"] >= LONG_RUN_MINIMUM]
        records.append({"contig_index": len(records)+1, "header": header, "contig_id": primary,
                        "length": len(sequence), "uppercase_sequence_sha256": digest,
                        "character_counts": dict(sorted(chars.items())), "invalid_characters": invalid,
                        "strict_acgt_bases": sum(chars[c] for c in "ACGT"),
                        "acgt_run_count": len(acgt_runs), "acgt_run_lengths": acgt_runs,
                        "non_acgt_run_count": len(ambiguous_runs), "long_non_acgt_runs": long_runs,
                        "longest_non_acgt_run": max((r["length"] for r in ambiguous_runs), default=0),
                        "N_run_count": len(re.findall("N+", sequence)),
                        "longest_N_run": max((len(x) for x in re.findall("N+", sequence)), default=0)})

    with path.open("r", encoding="ascii", newline="") as stream:
        for line_number, raw in enumerate(stream, 1):
            line = raw.rstrip("\r\n")
            if not line:  # Empty formatting lines are not bases; raw bytes remain untouched.
                continue
            if line.startswith(">"):
                finish(); header = line[1:]; parts = []
            elif header is None:
                errors.append("SEQUENCE_BEFORE_HEADER_AT_LINE:" + str(line_number))
            else:
                parts.append(line)
    finish()
    lengths = [r["length"] for r in records]
    total = sum(lengths)
    if not records or not total:
        errors.append("NO_NONEMPTY_SEQUENCE_RECORDS")
    cumulative, n50 = 0, 0
    for length in sorted(lengths, reverse=True):
        cumulative += length
        if cumulative * 2 >= total:
            n50 = length; break
    strict = sum(counts[c] for c in "ACGT")
    gc = counts["G"] + counts["C"]
    invalid = {c: n for c, n in counts.items() if c not in ALPHABET}
    all_runs = [n for record in records for n in record["acgt_run_lengths"]]
    sorted_hashes = sorted(r["uppercase_sequence_sha256"] for r in records)
    duplicate_sequences = {h: [r["contig_id"] for r in records if r["uppercase_sequence_sha256"] == h]
                           for h,n in Counter(sorted_hashes).items() if n > 1}
    return {"status": "PASS_PARSE" if not errors else "FAIL_PARSE_OR_ALPHABET", "errors": errors,
            "raw_fasta_bytes": path.stat().st_size, "raw_fasta_sha256": raw_sha,
            "contig_count": len(records), "total_bases": total,
            "min_contig_length": min(lengths, default=0), "max_contig_length": max(lengths, default=0),
            "median_contig_length": statistics.median(lengths) if lengths else 0, "N50": n50,
            "GC_percent_ACGT_denominator": 100*gc/strict if strict else None,
            "GC_percent_all_bases_denominator": 100*gc/total if total else None,
            "base_counts": {c: counts[c] for c in sorted(ALPHABET)}, "invalid_character_counts": invalid,
            "strict_acgt_bases": strict, "non_acgt_bases": total-strict,
            "non_acgt_percent": 100*(total-strict)/total if total else None,
            "iupac_nonN_ambiguity_bases": sum(counts[c] for c in ALPHABET-set("ACGTN")),
            "long_non_acgt_run_reporting_threshold": LONG_RUN_MINIMUM,
            "long_non_acgt_run_count": sum(len(r["long_non_acgt_runs"]) for r in records),
            "longest_non_acgt_run": max((r["longest_non_acgt_run"] for r in records), default=0),
            "acgt_run_count": len(all_runs), "longest_acgt_run": max(all_runs, default=0),
            "strict_acgt_bases_in_runs_at_least_2390": sum(n for n in all_runs if n>=2390),
            "ordered_length_framed_uppercase_sequences_sha256": framed.hexdigest(),
            "unordered_contig_sha256_multiset_sha256": hashlib.sha256("\n".join(sorted_hashes).encode("ascii")).hexdigest(),
            "repeated_contig_sequence_groups": duplicate_sequences, "records": records,
            "normalization": "ASCII uppercase, remove FASTA header/line endings only; preserve all sequence characters and contig boundaries",
            "full_coverage_windows_2390base_proxy": sum(math.ceil(n/2390) for n in lengths),
            "acgt_run_windows_2390base_proxy": sum(math.ceil(n/2390) for n in all_runs),
            "eight_window_upper_bound_fraction_2390base_proxy": min(1,8*2390/total) if total else None}
