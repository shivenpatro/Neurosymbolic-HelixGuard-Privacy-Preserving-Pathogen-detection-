"""Strict in-memory FASTA validation with coordinate-preserving windows."""

from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass


IUPAC_DNA = frozenset("ACGTRYSWKMBDHVN")
_ACGT_RUN = re.compile(r"[ACGT]+")


@dataclass(frozen=True)
class FastaRecord:
    record_id: str
    description: str
    sequence: str
    sha256: str
    ambiguous_bases: int

    def to_dict(self) -> dict[str, object]:
        value = asdict(self)
        value.pop("sequence")
        value["length"] = len(self.sequence)
        return value


@dataclass(frozen=True)
class Window:
    contig_id: str
    coordinate_system: str
    start: int
    end: int
    sequence: str
    sha256: str

    def to_dict(self, *, include_sequence: bool = False) -> dict[str, object]:
        value = asdict(self)
        if not include_sequence:
            value.pop("sequence")
        value["length"] = self.end - self.start
        return value


def _sequence_digest(sequence: str) -> str:
    return hashlib.sha256(sequence.encode("ascii")).hexdigest()


def parse_fasta(text: str, *, maximum_records: int = 100_000) -> tuple[FastaRecord, ...]:
    """Parse DNA FASTA and reject malformed, duplicate or unsupported input."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("FASTA input is empty")
    records: list[FastaRecord] = []
    seen: set[str] = set()
    header: str | None = None
    parts: list[str] = []

    def finish() -> None:
        nonlocal header, parts
        if header is None:
            return
        sequence = "".join(parts).upper()
        if not sequence:
            raise ValueError(f"FASTA record has no sequence: {header.split()[0]}")
        invalid = sorted(set(sequence) - IUPAC_DNA)
        if invalid:
            raise ValueError(f"FASTA record contains unsupported symbols: {''.join(invalid)}")
        identifier, _, description = header.partition(" ")
        if identifier in seen:
            raise ValueError(f"duplicate FASTA record identifier: {identifier}")
        seen.add(identifier)
        records.append(FastaRecord(
            record_id=identifier,
            description=description,
            sequence=sequence,
            sha256=_sequence_digest(sequence),
            ambiguous_bases=sum(base not in "ACGT" for base in sequence),
        ))
        if len(records) > maximum_records:
            raise ValueError("FASTA record count exceeds safety limit")

    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith(";"):
            continue
        if line.startswith(">"):
            finish()
            header = line[1:].strip()
            parts = []
            if not header or not header.split()[0]:
                raise ValueError(f"FASTA header is empty at line {number}")
        else:
            if header is None:
                raise ValueError(f"sequence appears before the first FASTA header at line {number}")
            if any(character.isspace() for character in line):
                raise ValueError(f"whitespace inside FASTA sequence at line {number}")
            parts.append(line)
    finish()
    if not records:
        raise ValueError("FASTA input contains no records")
    return tuple(records)


def select_windows(
    records: tuple[FastaRecord, ...],
    *,
    count: int,
    target_bases: int,
    minimum_bases: int = 256,
) -> tuple[Window, ...]:
    """Select evenly spaced A/C/G/T windows while preserving 0-based coordinates."""
    if count <= 0 or target_bases < minimum_bases or minimum_bases <= 0:
        raise ValueError("invalid window configuration")
    candidates: list[Window] = []
    for record in records:
        for match in _ACGT_RUN.finditer(record.sequence):
            run_start, run_end = match.span()
            if run_end - run_start < minimum_bases:
                continue
            starts = [run_start]
            if run_end - run_start > target_bases:
                starts = list(range(run_start, run_end - target_bases + 1, target_bases))
                final_start = run_end - target_bases
                if starts[-1] != final_start:
                    starts.append(final_start)
            for start in starts:
                end = min(start + target_bases, run_end)
                sequence = record.sequence[start:end]
                candidates.append(Window(
                    contig_id=record.record_id,
                    coordinate_system="0-based-half-open",
                    start=start,
                    end=end,
                    sequence=sequence,
                    sha256=_sequence_digest(sequence),
                ))
    if not candidates:
        raise ValueError("FASTA contains no sufficiently long unambiguous DNA run")
    if len(candidates) <= count:
        return tuple(candidates)
    if count == 1:
        return (candidates[0],)
    indices = [round(index * (len(candidates) - 1) / (count - 1)) for index in range(count)]
    return tuple(candidates[index] for index in indices)
