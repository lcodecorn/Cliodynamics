# Execution record: pre-registration "onset after real peace, fought at home"

*Companion to [preregistration_peace2.md](preregistration_peace2.md), which is left unchanged so that its fingerprint stays verifiable. Changes to the protocol, if any, are listed in its section 9.*

## Run

- **Notebook:** [09_peace2_target.ipynb](../notebooks/09_peace2_target.ipynb), executed 2026-12-26.
- **MLflow:** experiment `conflict-onset-peace2`, batch `2026-12-26 20:05:22`, git commit `fcd9dd6-dirty`.
- **Protocol fingerprints**, logged in a first MLflow run ("Protocol · pre-registration fingerprints") before any model was trained on the target:

| File | SHA-256 |
|---|---|
| `docs/preregistration_peace2.md` | `cd2e45e55c89fae1…` |
| `src/cliodynamics/targets.py` | `57b8c919f420d66d…` |
| `reports/onset_review.csv` | `900a1b966518e46b…` |

The pre-registration was not yet committed when the analysis ran. A commit of these exact files lets anyone check that the analysis used the registered protocol: `sha256sum` on each file must give the values above. Full values are in the MLflow tags `sha256_*`.

## Deviations from the protocol

None. One implementation detail: `log_years_since_conflict` is computed in double precision, where notebook 04 used half precision (reports/initial_audit.md, R10). The notebook's implementation check reproduces notebook 04's official validation PR-AUC to within 0.0001 for B2, E2, the logistic regression and LightGBM.

## Results

| Analysis | Events (2011–2024) | E2 − B2 PR-AUC | 90% interval |
|---|---|---|---|
| **Primary: onset after 2+ years of peace, at home** | 30 | **−0.014** | **−0.058 to +0.047** |
| S1 · new armed conflict | 24 | +0.045 | −0.005 to +0.114 |
| S2 · medium-confidence spillovers kept | 31 | −0.004 | −0.049 to +0.049 |
| S3 · interstate-like onsets excluded | 28 | +0.002 | −0.039 to +0.057 |
| S4 · 2011–2016 | 18 | +0.039 | −0.050 to +0.109 |
| S4 · 2017–2024 | 12 | −0.081 | −0.173 to +0.056 |
| Original target, same years (exploratory) | 54 | +0.002 | −0.040 to +0.055 |

**Decision under the pre-registered rule: inconclusive.** Every model's metrics and the interpretation are in the notebook's findings. The figure is [figures/peace2_results.png](figures/peace2_results.png).

## Out-of-sample forecast

- **File:** `reports/forecast_2026_peace2.csv`, 140 countries at risk, created 2026-12-26 19:10 UTC, SHA-256 `cf533252ff836a57…`.
- **Model:** E2 and B2 trained on feature years 1990–2024.
- **Scoring:** when UCDP/PRIO ACD 27.1 is published (expected mid-2027), with the same metrics. The result will be added here.

## Note on line endings (added 2027-01-02)

The fingerprints above were computed on a Windows copy of the files, with CRLF line endings. Git stores them with LF line endings, so `sha256sum` on a fresh clone gives different values for the Markdown and CSV files, although their content is unchanged, character for character. Both values:

| File | SHA-256, CRLF (recorded) | SHA-256, LF (as stored in Git) |
|---|---|---|
| `docs/preregistration_peace2.md` | `cd2e45e55c89fae1…` | `5888a885fb226500…` |
| `reports/onset_review.csv` | `900a1b966518e46b…` | `d3453a4822489e72…` |
| `reports/forecast_2026_peace2.csv` | `cf533252ff836a57…` | `597a73969f331204…` |

`src/cliodynamics/targets.py` had LF line endings when it was fingerprinted: its value is the same in both forms. Since 2027-01-02, `.gitattributes` keeps LF line endings on every machine, and the test `tests/test_protocol.py`, run by CI on every push, checks that each of these files still matches its recorded fingerprint.
