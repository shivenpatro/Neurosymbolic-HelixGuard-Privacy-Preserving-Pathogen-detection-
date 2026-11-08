# Evaluation protocol template

**Template status:** UNPOPULATED  
**Biological results:** NOT AVAILABLE  
**Classifier status at template creation:** NOT TRAINED

This template must be completed and approved before classifier fitting. Blank fields or NOT AVAILABLE are not zero values and must never be interpreted as poor or negative predictions.

## 1. Protocol identity

| Field | Value |
|---|---|
| Protocol identifier | NOT AVAILABLE |
| Protocol version | NOT AVAILABLE |
| Owner | NOT AVAILABLE |
| Qualified reviewer | NOT AVAILABLE |
| Approval date | NOT AVAILABLE |
| Experiment identifier | NOT AVAILABLE |
| Feature Contract version | NOT AVAILABLE |
| Eligibility-ledger version/hash | NOT AVAILABLE |
| Proposed cohort manifest hash | 192dab046d3a609e4bf68361af015392a55fa7d459f7e1f94f6e233109edbb8a |
| Model artifact identifier/hash | NOT AVAILABLE |
| Evaluation code version/hash | NOT AVAILABLE |

## 2. Endpoint and unit of analysis

**Target:** PathogenFinder2 source-defined PATHOGEN_CAPACITY_HUMAN_CONTEXT versus NON_PATHOGEN_CAPACITY_HUMAN_CONTEXT comparison, interpreted only within the documented source context.  
**Prediction unit:** one eligible versioned bacterial assembly record.  
**Clinical-use claim:** none.  
**Species-identification, AMR or direct virulence-gene claim:** none.

## 3. Partition roles

### Training: source partitions 1, 2 and 4

- Proposed count: 600 (462 positive, 138 negative).
- Use only admitted records in the versioned eligibility ledger.
- Permitted role: fit the downstream classifier and k-mer comparator under the frozen configuration.
- No partition-3 or partition-5 record may be silently added.

### Validation: source partition 3

- Proposed count: 200 (154 positive, 46 negative).
- Permitted role: only the predeclared choices listed below.
- Regularization-selection rule: NOT AVAILABLE.
- Threshold-selection rule: NOT AVAILABLE.
- Calibration rule: NOT AVAILABLE.
- Early-stopping rule: NOT APPLICABLE to the frozen encoder; any downstream fitting rule remains NOT AVAILABLE.
- Number of allowed iterations/model comparisons: NOT AVAILABLE.

### Sealed test: source partition 5

- Proposed count: 200 (154 positive, 46 negative).
- Test records and outcomes must not be used for feature selection, eligibility-policy tuning, regularization, thresholding, calibration, model selection, error-driven redesign or iterative adjustments.
- The model artifact, feature specification, admitted-record ledgers, threshold and report plan must be frozen before test access.
- Test access date, custodian and receipt: NOT AVAILABLE.
- Permitted number of final evaluations: NOT AVAILABLE; must be declared before access.
- Any rerun or deviation must be documented and cannot be presented as an untouched first test.

Metadata/grouping/leakage evidence may be reviewed across partitions under a predeclared governance process, but test performance outcomes remain unavailable to development decisions.

## 4. Inclusion, exclusions and missing results

| Item | Predeclared rule |
|---|---|
| Provenance requirement | NOT AVAILABLE |
| N-affected eligibility | NOT AVAILABLE |
| Minimum valid-window requirement | NOT AVAILABLE |
| Short-tail disposition | NOT AVAILABLE |
| Quarantine enforcement | GCF_000176475.1 excluded while provisional quarantine is active; ledger evidence NOT AVAILABLE |
| Failed feature extraction | NOT AVAILABLE; must be reported, never silently replaced |
| Unavailable model/result | Return explicit unavailable status; never convert to the negative class |
| Record replacement | Prohibited without an approved versioned manifest revision |

Report proposed, acquired, provenance-verified, eligible, successfully represented, predicted and evaluated counts separately for each split and class.

## 5. Model and baseline comparison plan

| Field | Frozen DNABERT-S representation + linear/logistic head | k-mer comparator |
|---|---|---|
| Configuration identifier | NOT AVAILABLE | NOT AVAILABLE |
| Training seed(s) | NOT AVAILABLE | NOT AVAILABLE |
| Regularization candidates | NOT AVAILABLE | NOT AVAILABLE |
| Class weighting | NOT AVAILABLE | NOT AVAILABLE |
| Threshold/calibration | NOT AVAILABLE | NOT AVAILABLE |
| Selection rule | NOT AVAILABLE | NOT AVAILABLE |
| Fitted artifact hash | NOT AVAILABLE | NOT AVAILABLE |

Both systems must use the same eligible record population and split roles unless a scientifically justified, predeclared incompatibility is reported. The sealed test must not select the winning system.

## 6. Metric definitions and statistical plan

The qualified reviewer must freeze positive-class definition, averaging, decision threshold, confidence-interval method, resampling/grouping unit, missing-prediction handling and any multiple-comparison treatment before fitting.

| Definition field | Value |
|---|---|
| Positive class | PATHOGEN_CAPACITY_HUMAN_CONTEXT |
| Decision threshold | NOT AVAILABLE |
| Confidence-interval method | NOT AVAILABLE |
| Confidence level | NOT AVAILABLE |
| Resampling unit/grouping | NOT AVAILABLE |
| Missing/abstained result handling | NOT AVAILABLE |
| Comparator test | NOT AVAILABLE |

## 7. Validation results

| Metric | Estimate | Confidence interval | Notes |
|---|---|---|---|
| Accuracy | NOT AVAILABLE | NOT AVAILABLE | No biological validation run exists |
| Precision | NOT AVAILABLE | NOT AVAILABLE | No biological validation run exists |
| Recall / sensitivity | NOT AVAILABLE | NOT AVAILABLE | No biological validation run exists |
| Specificity | NOT AVAILABLE | NOT AVAILABLE | No biological validation run exists |
| Macro-F1 | NOT AVAILABLE | NOT AVAILABLE | No biological validation run exists |
| AUROC | NOT AVAILABLE | NOT AVAILABLE | No biological validation run exists |

### Validation confusion matrix

| Actual / predicted | Positive | Negative | Unavailable/abstained |
|---|---:|---:|---:|
| Positive | NOT AVAILABLE | NOT AVAILABLE | NOT AVAILABLE |
| Negative | NOT AVAILABLE | NOT AVAILABLE | NOT AVAILABLE |

### Validation class-wise performance

NOT AVAILABLE.

## 8. Sealed-test results

**Independent-evaluation status:** NOT AVAILABLE / NOT STARTED.

| Metric | Estimate | Confidence interval | Notes |
|---|---|---|---|
| Accuracy | NOT AVAILABLE | NOT AVAILABLE | Sealed test not evaluated |
| Precision | NOT AVAILABLE | NOT AVAILABLE | Sealed test not evaluated |
| Recall / sensitivity | NOT AVAILABLE | NOT AVAILABLE | Sealed test not evaluated |
| Specificity | NOT AVAILABLE | NOT AVAILABLE | Sealed test not evaluated |
| Macro-F1 | NOT AVAILABLE | NOT AVAILABLE | Sealed test not evaluated |
| AUROC | NOT AVAILABLE | NOT AVAILABLE | Sealed test not evaluated |

### Test confusion matrix

| Actual / predicted | Positive | Negative | Unavailable/abstained |
|---|---:|---:|---:|
| Positive | NOT AVAILABLE | NOT AVAILABLE | NOT AVAILABLE |
| Negative | NOT AVAILABLE | NOT AVAILABLE | NOT AVAILABLE |

### Test class-wise performance

NOT AVAILABLE.

## 9. Error analysis

- Analysis population and exclusions: NOT AVAILABLE.
- Predeclared categories: NOT AVAILABLE.
- Relationship to N content/window coverage: NOT AVAILABLE.
- Relationship to assembly/source metadata: NOT AVAILABLE.
- Taxonomy/BioSample/homology caveats: NOT AVAILABLE.
- Human review procedure: NOT AVAILABLE.

Error analysis must not become a route for iterative changes after sealed-test access. Post-test observations must be labelled exploratory and deferred to a new externally separated study.

## 10. Dataset limitations

- Source labels are context-limited PathogenFinder2 annotations, not clinical ground truth.
- Proposed class prevalence is 770/230 across 1,000 records and is not artificially balanced.
- Taxonomy overlaps are known across training/validation and training/test.
- BioSample and sequence-homology independence are not established.
- Current availability is 20 acquired pilot records, none established eligible; 980 are outstanding.
- Eligibility policies and full-cohort source terms remain incomplete.

Additional run-specific limitations: NOT AVAILABLE.

## 11. Deviations and approvals

| Item | Value |
|---|---|
| Deviations from protocol | NOT AVAILABLE |
| Rationale | NOT AVAILABLE |
| Approval before execution | NOT AVAILABLE |
| Post hoc/exploratory analyses | NOT AVAILABLE |

## 12. Evidence references

- Experiment record: NOT AVAILABLE.
- Prediction receipt: NOT AVAILABLE.
- Metric computation receipt: NOT AVAILABLE.
- Fitted model artifact: NOT AVAILABLE.
- Eligibility ledger: NOT AVAILABLE.
- Leakage assessment: NOT AVAILABLE.
- Final model card: NOT AVAILABLE.
