# Feature Contract closure decision records

**Record version:** helixguard-feature-contract-closure-v1-open  
**Status:** Preparation for qualified review; no listed item is closed  
**Specialist review:** NOT RECORDED

These records structure the unresolved questions without selecting a biological policy. A written recommendation or conceptual alternative is not an approved decision.

## FC-01 — Ambiguous bases

1. **Owner-approved principle:** Preserve original ambiguous bases. Do not replace, mask as a different nucleotide, delete silently or invent sequence. Report affected eligibility and sampled coverage transparently.
2. **Exact unresolved question:** Which windows and records containing N or other supported ambiguity symbols are eligible for encoder input, and what deterministic evidence/coverage rule governs exclusion?
3. **Impact:** The rule changes record inclusion, class composition, sampled coverage and compatibility with the tested wrapper, which rejects N in its current synthetic-input contract.
4. **Evidence needed:** Qualified bioinformatics/ML review of encoder/tokenizer constraints; a predeclared eligibility rule; synthetic boundary fixtures; class/split impact analysis using metadata/receipts before biological execution; required receipt fields.
5. **Conceptual alternatives:** Exclude affected windows; exclude an affected record under a predeclared criterion; or use a future explicitly supported ambiguity representation. No alternative is approved, and base substitution is not under consideration.
6. **Required reviewers:** Qualified bioinformatics and ML reviewer, then project owner.
7. **Approval status:** OPEN. Principle approved; detailed rule and specialist review absent.
8. **Execution gate:** Blocks biological feature extraction.

## FC-04 — Contig distribution

1. **Owner-approved principle:** Window allocation must be deterministic and label-independent. Unrelated contigs must not be concatenated.
2. **Exact unresolved question:** How are up to 64 window opportunities allocated across contigs, ordered and tie-broken, including contigs with no valid window capacity?
3. **Impact:** Allocation defines which sequence regions reach the encoder and must be reproducible across record order and environments.
4. **Evidence needed:** Exact algorithmic specification, synthetic multi-contig fixtures, deterministic tie/boundary tests, coordinate receipt schema and specialist review.
5. **Conceptual alternatives:** Length-proportional allocation; deterministic round-robin allocation among eligible contigs; or another label-independent capacity-aware allocation. No alternative is approved.
6. **Required reviewers:** Qualified bioinformatics/ML reviewer, then project owner.
7. **Approval status:** OPEN. The 64-window cap does not settle the allocation algorithm.
8. **Execution gate:** Blocks biological feature extraction.

## FC-05 — Sampled coverage formula

1. **Owner-approved principle:** Report sampled coverage separately from whole-record coverage. The 64-window cap is not full-genome coverage.
2. **Exact unresolved question:** What numerator and denominator define sampled coverage, and how are overlaps, invalid windows, contig boundaries and ambiguity-related exclusions counted?
3. **Impact:** Different formulas produce incomparable coverage claims and can conceal sparse or duplicated sampling.
4. **Evidence needed:** Mathematical definition, worked synthetic examples, overlap/deduplication rule, receipt fields and specialist review.
5. **Conceptual alternatives:** Sum accepted window spans with overlap deduplication over eligible bases; report raw sampled span and unique sampled span separately; or a different predeclared formula. No formula is approved.
6. **Required reviewers:** Qualified bioinformatics/ML reviewer, then project owner.
7. **Approval status:** OPEN. Reporting principle approved; exact formula absent.
8. **Execution gate:** Blocks defensible biological coverage and result claims.

## FC-06 — Short tails

1. **Owner-approved principle:** Never fabricate or pad with invented biological sequence.
2. **Exact unresolved question:** Are short terminal segments retained as shorter inputs, excluded, or handled by another non-fabricating deterministic disposition, and what minimum evidence is recorded?
3. **Impact:** The choice affects observation count, token distribution, sampled coverage and record aggregation.
4. **Evidence needed:** Tokenizer/model compatibility review, synthetic length-boundary fixtures, minimum-input justification, receipt schema and specialist review.
5. **Conceptual alternatives:** Retain shorter valid inputs; exclude below a reviewed minimum; or allocate no tail window when the segment cannot satisfy the contract. No alternative is approved.
6. **Required reviewers:** Qualified bioinformatics/ML reviewer, then project owner.
7. **Approval status:** OPEN. Non-fabrication principle approved; disposition absent.
8. **Execution gate:** Blocks biological feature extraction.

## FC-07 — Fewer than 64 windows

1. **Owner-approved principle:** Sixty-four is a provisional cap, not a mandatory fabricated count. Missing observations must not be invented.
2. **Exact unresolved question:** Are records with fewer valid windows eligible, what minimum applies, and how does variable count affect coverage and aggregation?
3. **Impact:** Hidden fixed-count assumptions can exclude records, change class balance or bias record representations.
4. **Evidence needed:** Synthetic zero/one/boundary-count fixtures, interaction analysis with FC-01/04/06/09, explicit eligibility and reporting rules, specialist review.
5. **Conceptual alternatives:** Accept any positive valid count with variable-count aggregation; require a reviewed minimum; or mark the record ineligible under a predeclared criterion. No alternative is approved.
6. **Required reviewers:** Qualified bioinformatics/ML reviewer, then project owner.
7. **Approval status:** OPEN. Cap principle approved; minimum/eligibility rule absent.
8. **Execution gate:** Blocks biological feature extraction.

## FC-09 — Record-level aggregation

1. **Owner-approved principle:** Aggregation must be deterministic, reproducible and documented before model claims.
2. **Exact unresolved question:** How are variable accepted window vectors combined into one 768-dimensional record vector, including weights and failed/invalid window handling?
3. **Impact:** Aggregation directly defines the downstream classifier input and changes the learned decision boundary.
4. **Evidence needed:** One predeclared mathematical formula; synthetic vector fixtures; invariance/order tests; interaction with window eligibility/coverage; qualified ML review.
5. **Conceptual alternatives:** Unweighted mean across accepted windows; length/coverage-weighted mean; or another simple predeclared deterministic aggregation. No alternative is approved.
6. **Required reviewers:** Qualified ML reviewer with bioinformatics input, then project owner.
7. **Approval status:** OPEN. No exact aggregation rule is owner-approved.
8. **Execution gate:** Blocks classifier fitting and biological model claims.

## Cross-item closure sequence

FC-01, FC-04 and FC-06 should be specified before FC-07 because they determine valid-window availability. FC-05 must use the same accepted-window and coordinate definitions. FC-09 must consume the resulting variable window set without inventing observations. The final specification must remain reference-orientation only and must not claim reverse-complement invariance.

For closure, each row must progress from OPEN to specialist review, then owner approval. No status may become CLOSED from software tests alone.
