"""The shared forecasting and evaluation functions of cliodynamics.modeling, on small synthetic data."""
import numpy as np
import pandas as pd
import pytest

from cliodynamics import modeling as M


@pytest.fixture
def panel() -> pd.DataFrame:
    """30 countries x 1990-2019, onsets more likely after a short peace."""
    rng = np.random.default_rng(0)
    rows = []
    for i in range(30):
        for year in range(1990, 2020):
            since = int(rng.integers(0, 40))
            p = 0.25 if since < 3 else 0.03
            rows.append({"iso3": f"C{i:02d}", "country_name": f"Country {i}", "year": year,
                         "years_since_conflict": since, "n_conflict_years_since_1946": int(rng.integers(0, 20)),
                         "n_neighbors_in_conflict": int(rng.integers(0, 3)), "no_conflict_since_1946": since > 35,
                         "y": float(rng.random() < p)})
    df = pd.DataFrame(rows)
    return df.assign(log_years_since_conflict=np.log1p(df["years_since_conflict"].astype(float)))


@pytest.mark.parametrize("gap", [1, 5])
def test_rolling_forecast_never_trains_on_unknown_outcomes(panel, gap):
    seen = []

    def spy(train, test, target):
        seen.append((test["year"].iloc[0], train["year"].max()))
        return np.full(len(test), train[target].mean())

    pred = M.rolling_forecast(spy, panel, "y", range(2005, 2020), gap=gap)
    assert all(max_train <= year - gap for year, max_train in seen)
    assert len(pred) == (panel["year"] >= 2005).sum()
    assert {"iso3", "year", "y", "p"} <= set(pred.columns)


def test_yearly_rank_is_a_permutation_within_each_year(panel):
    pred = panel.assign(p=np.random.default_rng(1).random(len(panel)))
    ranks = M.yearly_rank(pred)
    for _, r in ranks.groupby(pred["year"]):
        assert sorted(r) == list(range(1, len(r) + 1))
    best = pred.loc[ranks == 1]
    assert (best.groupby("year")["p"].first() == pred.groupby("year")["p"].max()).all()


def test_paired_difference_of_a_model_with_itself_is_zero(panel):
    pred = panel.assign(p=np.random.default_rng(2).random(len(panel)))
    assert M.paired_diff_ci(pred, pred, n_boot=50) == (0.0, 0.0)


def test_compare_reports_the_difference_to_the_reference(panel):
    good = M.rolling_forecast(M.FROZEN_MODELS[M.B1], panel, "y", range(2010, 2020))
    flat = M.rolling_forecast(M.FROZEN_MODELS[M.B0], panel, "y", range(2010, 2020))
    table = M.compare({"B1": good, "B0": flat}, reference="B0", baseline="B0")
    assert table.loc["B0", "vs_ref"] == 0
    assert table.loc["B1", "pr_auc"] > table.loc["B0", "pr_auc"]  # time at peace carries the signal
    assert table.loc["B1", "vs_ref_lo"] <= table.loc["B1", "vs_ref"] <= table.loc["B1", "vs_ref_hi"]


def test_calibration_line_of_a_calibrated_forecast():
    rng = np.random.default_rng(3)
    p = rng.uniform(0.01, 0.5, 20000)
    y = (rng.random(len(p)) < p).astype(int)
    intercept, slope = M.calibration_line(y, p)
    assert abs(slope - 1) < 0.1 and abs(intercept) < 0.15


def test_with_features_transforms():
    df = pd.DataFrame({"years_since_conflict": [0, 9], "wdi_gdp_pc_const_usd": [1000.0, np.e],
                       "wdi_population": [1.0, 1e6], "wdi_inflation": [-9.0, 0.0],
                       "wpp_net_migration_thousands": [99.0, 0.0]})
    out = M.with_features(df)
    assert np.allclose(out["log_years_since_conflict"], np.log1p([0, 9]))
    assert np.allclose(out["slog_inflation"], [-np.log(10), 0])
    assert out["log_years_since_conflict"].dtype == np.float64
