"""Models, features and evaluation shared by the notebooks from 09 on.

The code is notebook 04's, with the target column passed as an argument instead of a global constant, and an
optional training gap for multi-year horizons. Notebook 09 runs the same code inline; notebook 10 checks that
this module reproduces notebook 09's results.
"""
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

# Features ------------------------------------------------------------------------------------------------------
HISTORY = ["log_years_since_conflict", "n_conflict_years_since_1946", "n_neighbors_in_conflict"]
GROUPS = {
    "Governance (V-Dem)": [
        "vdem_electoral_democracy", "vdem_liberal_democracy", "vdem_regime_type", "vdem_civil_liberties",
        "vdem_physical_integrity", "vdem_cso_repression", "vdem_political_corruption", "vdem_rule_of_law",
    ],
    "Economy (WDI)": [
        "log_gdp_pc", "wdi_gdp_growth", "slog_inflation", "wdi_unemployment", "wdi_youth_unemployment",
        "log_population", "wdi_urban_share", "wdi_urban_growth", "wdi_infant_mortality",
        "wdi_tertiary_enrollment", "wdi_tax_revenue_gdp", "wdi_military_exp_gdp",
    ],
    "Demography (WPP)": [
        "wpp_youth_bulge_15_24", "wpp_youth_bulge_15_29", "wpp_median_age", "wpp_pop_growth",
        "wpp_fertility_rate", "wpp_life_expectancy", "slog_net_migration",
    ],
    "Ethnic exclusion (EPR)": [
        "epr_n_relevant_groups", "epr_n_excluded_groups", "epr_excluded_pop_share",
        "epr_discriminated_pop_share", "epr_largest_excluded_group", "epr_monopoly_or_dominant",
        "epr_state_collapse",
    ],
    "Inequality (WID)": [
        "wid_top10_income_share", "wid_top1_income_share", "wid_bottom50_income_share", "wid_top10_wealth_share",
    ],
    "Fiscal (WEO)": ["weo_gov_debt_gdp", "weo_fiscal_balance_gdp", "weo_gov_revenue_gdp", "weo_gov_expenditure_gdp"],
    "Cliodynamic indices": [
        "clio_mmp", "clio_emp", "clio_sfd", "clio_psi", "clio_dyn_mmp", "clio_dyn_emp", "clio_dyn_sfd", "clio_dyn_psi",
    ],
}
STRUCTURAL = [c for cols in GROUPS.values() for c in cols]

# Settings frozen in notebook 04's official test runs (MLflow batch 2026-11-27 11:00:05)
LOGIT_C = 0.1
LGBM_PARAMS = dict(
    learning_rate=0.03, subsample=0.8, subsample_freq=1, colsample_bytree=0.7, reg_lambda=1.0,
    random_state=0, n_jobs=1, verbose=-1, deterministic=True, force_row_wise=True,
    num_leaves=4, min_child_samples=50, n_estimators=400,
)


def signed_log(x):
    return np.sign(x) * np.log1p(np.abs(x))


def with_features(df: pd.DataFrame) -> pd.DataFrame:
    """Notebook 04's transformations (log of years since conflict in double precision)."""
    return df.assign(
        log_years_since_conflict=np.log1p(df["years_since_conflict"].astype(float)),
        log_gdp_pc=np.log(df["wdi_gdp_pc_const_usd"]),
        log_population=np.log(df["wdi_population"]),
        slog_inflation=signed_log(df["wdi_inflation"]),
        slog_net_migration=signed_log(df["wpp_net_migration_thousands"]),
    )


# Forecasting and evaluation -------------------------------------------------------------------------------------
def rolling_forecast(fit_predict, data: pd.DataFrame, target: str, years, gap: int = 1) -> pd.DataFrame:
    """Expanding-window forecast: for each feature year Y, fit on rows with year <= Y - gap, predict year Y.

    gap=1 is notebook 04's rule (train on t < Y). For a k-year horizon, gap=k: a row's outcome is known k years
    after its feature year, so only rows up to Y - k are usable when forecasting from year Y (notebook 06).
    """
    parts = []
    for Y in years:
        train, test = data[data["year"] <= Y - gap], data[data["year"] == Y]
        assert train["year"].max() <= Y - gap  # no outcome unknown at forecast time
        p = np.asarray(fit_predict(train, test, target), dtype=float)
        parts.append(test[["iso3", "country_name", "year"]].assign(y=test[target].to_numpy(), p=p))
    return pd.concat(parts, ignore_index=True)


def yearly_rank(pred: pd.DataFrame, seed: int = 0) -> pd.Series:
    """Rank of each country within its year (1 = highest risk). Ties are broken at random."""
    noise = np.random.default_rng(seed).random(len(pred))
    order = pred.assign(_noise=noise).sort_values(["year", "p", "_noise"], ascending=[True, False, True])
    return order.groupby("year").cumcount().add(1).reindex(pred.index)


def bootstrap_ci(pred: pd.DataFrame, metric, n_boot: int = 1000, level: float = 0.9, seed: int = 0):
    """Confidence interval of a metric, resampling countries with replacement."""
    rng = np.random.default_rng(seed)
    groups = list(pred.groupby("iso3").indices.values())
    stats = []
    for _ in range(n_boot):
        idx = np.concatenate([groups[i] for i in rng.integers(len(groups), size=len(groups))])
        y, p = pred["y"].to_numpy()[idx], pred["p"].to_numpy()[idx]
        if 0 < y.sum() < len(y):
            stats.append(metric(y, p))
    return tuple(np.quantile(stats, [(1 - level) / 2, (1 + level) / 2]))


def paired_diff_ci(pred_a: pd.DataFrame, pred_b: pd.DataFrame, metric=average_precision_score,
                   n_boot: int = 1000, level: float = 0.9, seed: int = 0):
    """Interval for metric(a) − metric(b), both scored on the same country bootstrap samples."""
    assert (pred_a[["iso3", "year"]].to_numpy() == pred_b[["iso3", "year"]].to_numpy()).all()
    rng = np.random.default_rng(seed)
    groups = list(pred_a.groupby("iso3").indices.values())
    y, pa, pb = pred_a["y"].to_numpy(), pred_a["p"].to_numpy(), pred_b["p"].to_numpy()
    diffs = []
    for _ in range(n_boot):
        idx = np.concatenate([groups[i] for i in rng.integers(len(groups), size=len(groups))])
        if 0 < y[idx].sum() < len(idx):
            diffs.append(metric(y[idx], pa[idx]) - metric(y[idx], pb[idx]))
    return tuple(np.quantile(diffs, [(1 - level) / 2, (1 + level) / 2]))


def log_odds(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def calibration_line(y, p) -> tuple[float, float]:
    """Intercept and slope of the outcome regressed on the forecast's log-odds (0 and 1 if well calibrated)."""
    fit = LogisticRegression(C=1e6, max_iter=1000).fit(log_odds(p)[:, None], y)
    return fit.intercept_[0], fit.coef_[0][0]


def evaluate(pred: pd.DataFrame, k: int = 20) -> dict:
    y, p = pred["y"], pred["p"]
    lo, hi = bootstrap_ci(pred, average_precision_score)
    intercept, slope = calibration_line(y, p)
    return {
        "rows": len(pred), "onsets": int(y.sum()),
        "pr_auc": average_precision_score(y, p), "pr_auc_lo": lo, "pr_auc_hi": hi,
        "roc_auc": roc_auc_score(y, p), "brier": brier_score_loss(y, p),
        f"recall_top{k}": (yearly_rank(pred) <= k)[y == 1].mean(),
        "calib_slope": slope, "calib_intercept": intercept, "mean_p": p.mean(), "onset_rate": y.mean(),
    }


def compare(preds: dict[str, pd.DataFrame], reference: str, baseline: str) -> pd.DataFrame:
    """Every model's metrics, with Brier skill against `baseline` and the paired PR-AUC difference to `reference`."""
    brier_ref = brier_score_loss(preds[baseline]["y"], preds[baseline]["p"])
    ref = preds[reference]
    rows = {}
    for name, pred in preds.items():
        m = evaluate(pred)
        m["brier_skill"] = 1 - m["brier"] / brier_ref
        m["vs_ref"] = m["pr_auc"] - average_precision_score(ref["y"], ref["p"])
        m["vs_ref_lo"], m["vs_ref_hi"] = paired_diff_ci(pred, ref) if name != reference else (0.0, 0.0)
        rows[name] = m
    return pd.DataFrame(rows).T


# Models -------------------------------------------------------------------------------------------------------
def sklearn_model(estimator, features: list[str]):
    """Wrap a scikit-learn estimator as a fit_predict function on the given features."""
    def fit_predict(train, test, target):
        model = clone(estimator).fit(train[features], train[target])
        return model.predict_proba(test[features])[:, 1]
    return fit_predict


PEACE_BINS = [0, 1, 2, 5, 10, 20, np.inf]
PEACE_LABELS = ["1", "2", "3–5", "6–10", "11–20", "21+"]


def peace_spell(df: pd.DataFrame) -> pd.Series:
    spell = pd.cut(df["years_since_conflict"], PEACE_BINS, labels=PEACE_LABELS).astype(str)
    return spell.where(df["no_conflict_since_1946"] != 1, "none since 1946")


def constant_rate(train, test, target):
    """B0: the training onset rate for every country."""
    return np.full(len(test), train[target].mean())


def time_at_peace(train, test, target, prior: int = 10):
    """B1: smoothed onset rate of the training rows with the same time at peace."""
    base = train[target].mean()
    stats = train.groupby(peace_spell(train))[target].agg(["sum", "size"])
    rate = (stats["sum"] + prior * base) / (stats["size"] + prior)
    return peace_spell(test).map(rate).fillna(base).to_numpy()


def logit_pipeline(C: float, max_iter: int):
    return make_pipeline(SimpleImputer(strategy="median", add_indicator=True), StandardScaler(),
                         LogisticRegression(C=C, max_iter=max_iter))


def logit_model(features: list[str], C: float = 1.0, max_iter: int = 5000):
    return sklearn_model(logit_pipeline(C=C, max_iter=max_iter), features)


def lgbm_model(features: list[str]):
    return sklearn_model(lgb.LGBMClassifier(**LGBM_PARAMS), features)


def ensemble(*models):
    """Equal-weight average of several fit_predict functions (E2 is logit, all features + LightGBM, history)."""
    def fit_predict(train, test, target):
        return np.mean([model(train, test, target) for model in models], axis=0)
    return fit_predict


B0, B1, B2 = "B0 · Constant rate", "B1 · Time at peace", "B2 · Conflict history logit"
LOGIT, LGBM_FULL = "Logit · history + all structural", "LightGBM · history + all structural"
E2 = "Ensemble E2 · logit (all structural) + LightGBM (history only)"
FROZEN_MODELS = {
    B0: constant_rate,
    B1: time_at_peace,
    B2: logit_model(HISTORY, C=1.0, max_iter=2000),
    LOGIT: logit_model(HISTORY + STRUCTURAL, C=LOGIT_C),
    LGBM_FULL: lgbm_model(HISTORY + STRUCTURAL),
    E2: ensemble(logit_model(HISTORY + STRUCTURAL, C=LOGIT_C), lgbm_model(HISTORY)),
}
