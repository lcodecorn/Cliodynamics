# Execution record: pre-registration "new armed conflicts before 1990"

*Companion to [preregistration_pre1990.md](preregistration_pre1990.md), which is left unchanged. Changes to the protocol, if any, are listed in its section 10.*

## Run

- **Notebook:** [11_pre1990_test.ipynb](../notebooks/11_pre1990_test.ipynb), run once on 2026-12-27.
- **MLflow:** experiment `conflict-onset-pre1990`, batch `2026-12-27 17:51:24`: one protocol run and 42 evaluation runs.
- **Git:** HEAD `8d9929b`. It contains the pre-registration, committed at 2026-12-27 17:48:40 +01:00, before notebook 11 existed. The working tree was dirty only because of the new notebook.
- **Pre-registration fingerprint at run time:** `638439e789e07671…` (full value in the MLflow tag `sha256_preregistration`).

## Checks before any model

- **All six fingerprints** of section 9 were read from the pre-registration's table, recomputed and matched: the panel content, both review files, `targets_1946.py`, `targets.py` and `modeling.py`.
- **The shared module reproduces notebook 09's primary results exactly:** a difference of 0.000000 for B2, E2, the logistic regression and LightGBM.
- **Every event count equals the pre-registration:** primary 88 (44 and 44 by half), S2 89, S3 84, S4 77, S6 110.
- **Every model frame stops at feature year 1989.**

## Deviations from the protocol

None. One cosmetic issue after the run: the summary figure printed event counts as decimals ("88.0"). The figure file [figures/pre1990_results.png](figures/pre1990_results.png) was redrawn from the metrics logged in MLflow, without re-running any model. The notebook keeps its original output.

## Results

| Analysis | Events | Difference from B2 in PR-AUC (90% interval) |
|---|---|---|
| **Primary: E2 against B2, new armed conflicts** | **88** | **+0.012 (−0.002 to +0.037)** |
| S1: LightGBM against B2 | 88 | +0.023 (+0.008 to +0.052) |
| S2: onset after real peace | 89 | +0.008 (−0.004 to +0.026) |
| S3: possibly abroad excluded | 84 | +0.015 (−0.004 to +0.041) |
| S4: medium verdicts excluded | 77 | +0.010 (−0.003 to +0.036) |
| S5: 1960–1974 | 44 | +0.014 (+0.003 to +0.033) |
| S5: 1975–1989 | 44 | +0.018 (−0.016 to +0.063) |
| S6: every onset | 110 | +0.010 (−0.014 to +0.032) |

**Decision under the pre-registered rule: inconclusive.** The interval of the primary comparison crosses zero, at −0.002.

Absolute levels on the primary target: PR-AUC 0.034 for B2, 0.046 for E2, 0.057 for LightGBM, 0.021 at random. Every metric of every model is in the notebook, with the findings.

## Note on line endings (added 2027-01-02)

The fingerprints of the pre-registration and of the review files were computed on a Windows copy, with CRLF line endings. Git stores them with LF line endings, so `sha256sum` on a fresh clone gives different values, although their content is unchanged, character for character. Both values:

| File | SHA-256, CRLF (recorded) | SHA-256, LF (as stored in Git) |
|---|---|---|
| `docs/preregistration_pre1990.md` | `638439e789e07671…` | `e24fe34ca1f3eda4…` |
| `reports/onset_review_pre1990.csv` | `d7f2458212e16641…` | `3531057462f8bcb4…` |
| `reports/onset_review.csv` | `900a1b966518e46b…` | `d3453a4822489e72…` |

The three Python files (`targets_1946.py`, `targets.py`, `modeling.py`) had LF line endings when they were fingerprinted: their values are the same in both forms. The panel fingerprint is computed from the data, not from a file. Since 2027-01-02, `.gitattributes` keeps LF line endings on every machine, and the test `tests/test_protocol.py`, run by CI on every push, checks that each of these files still matches its recorded fingerprint.
