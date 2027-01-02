"""Real-time-feasible backtest of the one-year onset models (notebook 08).

Notebook 04 evaluates every forecast with today's data: UCDP/PRIO ACD 26.1 for conflict history and
labels, and 2025-2026 downloads of every structural source. At the time each forecast would have been
issued, part of that information did not exist yet. This module rebuilds, for each forecast year Y,
the data a forecaster had in **January of Y**, and keeps everything else identical to notebook 04
(same features, same model settings, same at-risk definition).

Information sets (`InfoSet`):

- conflict="final": ACD 26.1 for all years, history up to Y-1 (notebook 04's setting).
- conflict="candidate": the ACD release published before January Y (it covers up to Y-2), plus the
  monthly UCDP Candidate events for Y-1, published one month after each month (VIEWS's real-time input).
  Conflict status in Y-1 = ACD rule applied to Candidate deaths (25 per conflict). Global from Y = 2021.
- conflict="acd_only": the same ACD release, without Candidate data. Conflict history ends in Y-2.
- lag_structural=True: each structural feature takes the value published by January Y
  (year Y-2 for most sources, Y-3 for the slowest; see STRUCTURAL_LAGS). Revisions are not undone:
  values come from the current vintage, because past vintages of WDI, V-Dem, WEO, WID and WPP are not
  in the project.

Training data follows the same information set: labels come from the same ACD release, so the last
outcome year in training is Y-2 for the real-time sets (Y-1 for "final"), and training rows are built
with the same lags as the forecast rows.

Data: ACD releases and Candidate files from ingestion/download_ucdp_vintages.py, ACD 26.1, COW contiguity,
the dbt seed country_crosswalk.csv, and the panel cache (structural features only).
"""
from __future__ import annotations

import zipfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
VINTAGES = RAW / "ucdp_vintages"
SEED = ROOT / "dbt" / "war_prediction" / "seeds" / "country_crosswalk.csv"
COW_FILE = RAW / "cow" / "contdird.csv"

FINAL_RELEASE = "26.1"
CIVIL_TYPES = (3, 4)
THRESHOLD = 25          # ACD: battle-related deaths per conflict and calendar year
PANEL_START = 1990
LAST_YEAR = 2025        # last year covered by ACD 26.1


# --------------------------------------------------------------------------------------------------
# UCDP: ACD releases and Candidate events
# --------------------------------------------------------------------------------------------------

def release_covering(year: int) -> str:
    """ACD release whose last year is `year` (release YY.1 covers up to 20YY-1)."""
    return f"{year - 2000 + 1}.1"


def _acd_file(release: str) -> Path:
    if release == FINAL_RELEASE:
        return RAW / "ucdp" / "UcdpPrioConflict_v26_1.csv"
    stem = release.replace(".", "")
    for ext in (".zip", ".csv"):
        path = VINTAGES / f"acd_{stem}{ext}"
        if path.exists():
            return path
    raise FileNotFoundError(f"ACD {release} not found in {VINTAGES}: run ingestion/download_ucdp_vintages.py")


@lru_cache
def read_acd(release: str) -> pd.DataFrame:
    path = _acd_file(release)
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as z:
            name = next(n for n in z.namelist() if n.lower().endswith(".csv"))
            with z.open(name) as f:
                df = pd.read_csv(f)
    else:
        df = pd.read_csv(path)
    df.columns = [c.lower() for c in df.columns]
    return df


def _explode_locations(df: pd.DataFrame, col: str) -> pd.DataFrame:
    out = df.assign(gwcode=df[col].astype(str).str.split(",")).explode("gwcode")
    out["gwcode"] = pd.to_numeric(out["gwcode"].str.strip(), errors="coerce")
    return out.dropna(subset=["gwcode"]).astype({"gwcode": int})


@lru_cache
def acd_civil(release: str) -> pd.DataFrame:
    """Civil-conflict country-years (gwcode, year) of an ACD release: types 3-4, by gwno_loc."""
    acd = read_acd(release)
    civil = acd[acd["type_of_conflict"].isin(CIVIL_TYPES)]
    return (_explode_locations(civil, "gwno_loc")[["gwcode", "year"]]
            .drop_duplicates().astype(int).reset_index(drop=True))


@lru_cache
def read_candidate(year: int) -> pd.DataFrame:
    """Candidate events for `year`: union of the 12 monthly releases, latest version of each event."""
    yy = year - 2000
    parts = []
    for month in range(1, 13):
        path = VINTAGES / f"candidate_{yy}_0_{month}.csv"
        if not path.exists():
            raise FileNotFoundError(f"{path.name} missing: run ingestion/download_ucdp_vintages.py")
        parts.append(pd.read_csv(path, low_memory=False).assign(release_month=month))
    events = pd.concat(parts, ignore_index=True)
    events = events.sort_values("release_month").drop_duplicates("id", keep="last")
    return events[events["year"] == year].reset_index(drop=True)


def candidate_civil(year: int, release: str, placeholders: bool = False) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Civil-conflict country-years for `year` from Candidate events, with the ACD rule.

    Candidate codes state-based events whose conflict is not identified yet under placeholder
    conflicts named "XXX<gwcode>". They cannot be matched to a conflict, so the ACD rule cannot be
    applied to them; they are left out unless `placeholders=True` (each placeholder is then treated
    as a civil conflict in that country).

    State-based deaths are summed by conflict. A conflict with 25 or more is active. Its type and
    location (gwno_loc) come from the ACD release available at the time; a conflict that release does
    not know is classified from the events: interstate if side B is a state, otherwise civil, located
    in side A's state (or, if side A has no code, the country with most of its events).
    Returns (country-years, one row per active conflict for inspection).
    """
    ev = read_candidate(year)
    sb = ev[ev["type_of_violence"] == 1].copy()
    def first_code(s):
        return pd.to_numeric(s.astype(str).str.split(",").str[0].str.strip(), errors="coerce")

    sb["gwnoa_num"] = first_code(sb["gwnoa"])
    sb["gwnob_num"] = first_code(sb["gwnob"])
    by_conflict = sb.groupby("conflict_new_id").agg(
        deaths=("best", "sum"), conflict_name=("conflict_name", "first"),
        gwnoa=("gwnoa_num", "max"), gwnob=("gwnob_num", "max"),
        main_country=("country_id", lambda s: s.mode().iloc[0]))
    active = by_conflict[by_conflict["deaths"] >= THRESHOLD].reset_index()
    active["placeholder"] = active["conflict_name"].astype(str).str.startswith("XXX")
    if not placeholders:
        active = active[~active["placeholder"]]
    acd = read_acd(release).sort_values("year")
    known = acd.groupby("conflict_id")[["type_of_conflict", "gwno_loc"]].last()
    active = active.merge(known, left_on="conflict_new_id", right_index=True, how="left")
    active["known_to_acd"] = active["type_of_conflict"].notna()
    unknown = ~active["known_to_acd"]
    active.loc[unknown, "type_of_conflict"] = np.where(active.loc[unknown, "gwnob"].notna(), 2, 3)
    location = active["gwnoa"].fillna(active["main_country"]).astype(int).astype(str)
    active.loc[unknown, "gwno_loc"] = location[unknown]
    civil = active[active["type_of_conflict"].isin(CIVIL_TYPES)]
    cy = _explode_locations(civil, "gwno_loc").assign(year=year)[["gwcode", "year"]].drop_duplicates()
    return cy.reset_index(drop=True), active


@lru_cache
def candidate_located_deaths(year: int) -> pd.Series:
    """State-based deaths located in each country (Candidate `country_id`) in `year`."""
    ev = read_candidate(year)
    return ev[ev["type_of_violence"] == 1].groupby("country_id")["best"].sum().rename("deaths")


# --------------------------------------------------------------------------------------------------
# Country universe, spine and neighbors (Python versions of the dbt models)
# --------------------------------------------------------------------------------------------------

@lru_cache
def countries() -> pd.DataFrame:
    return pd.read_csv(SEED)[["gwcode", "iso3", "country_name", "first_year", "last_year"]]


@lru_cache
def spine(last_year: int = LAST_YEAR) -> pd.DataFrame:
    """Country-years of int_country_year_spine: every GW state existing on 31 December, 1990 onward."""
    rows = [(r.gwcode, r.iso3, y) for r in countries().itertuples()
            for y in range(max(PANEL_START, r.first_year), min(last_year, r.last_year) + 1)]
    return pd.DataFrame(rows, columns=["gwcode", "iso3", "year"]).sort_values(["iso3", "year"], ignore_index=True)


def _cow_to_gw(code: pd.Series, year: pd.Series) -> pd.Series:
    out = code.where(code != 255, 260).where(code != 679, 678)
    return out.where(~((code == 345) & (year >= 2006)), 340)


@lru_cache
def land_neighbors() -> pd.DataFrame:
    """Land-border pairs (gwcode_a, gwcode_b, year): COW type 1, 2016 borders carried forward."""
    cow = pd.read_csv(COW_FILE, usecols=["state1no", "state2no", "year", "conttype"])
    cow = cow[cow["year"] >= 1989]
    pairs = pd.DataFrame({"gwcode_a": _cow_to_gw(cow["state1no"], cow["year"]),
                          "gwcode_b": _cow_to_gw(cow["state2no"], cow["year"]),
                          "year": cow["year"], "conttype": cow["conttype"]})
    pairs = pairs.groupby(["gwcode_a", "gwcode_b", "year"], as_index=False)["conttype"].min()
    observed = pairs[pairs["conttype"] == 1][["gwcode_a", "gwcode_b", "year"]]
    last = observed["year"].max()
    sp = spine()[["gwcode", "year"]]
    later = sp[sp["year"] > last]
    carried = (observed[observed["year"] == last].drop(columns="year")
               .merge(later.rename(columns={"gwcode": "gwcode_a"}), on="gwcode_a")
               .merge(later.rename(columns={"gwcode": "gwcode_b"}), on=["gwcode_b", "year"]))
    return pd.concat([observed, carried], ignore_index=True)


# --------------------------------------------------------------------------------------------------
# Conflict features from a set of civil-conflict country-years
# --------------------------------------------------------------------------------------------------

def conflict_features(conflicts: pd.DataFrame, last_year: int) -> pd.DataFrame:
    """conflict_t and the history and neighbor features of the panel, for spine years <= last_year.

    `conflicts` holds civil-conflict country-years (gwcode, year) since 1946. Same rules as
    int_conflict_history (history by iso3, censored at 1946 or independence) and int_neighbor_conflict.
    """
    conflicts = conflicts[conflicts["year"] <= last_year]
    sp = spine()
    sp = sp[sp["year"] <= last_year].copy()
    keys = set(map(tuple, conflicts[["gwcode", "year"]].to_numpy()))
    sp["conflict_t"] = [float((g, y) in keys) for g, y in zip(sp["gwcode"], sp["year"])]

    by_iso = (conflicts.merge(countries()[["gwcode", "iso3"]], on="gwcode")
              .groupby("iso3")["year"].apply(lambda s: np.unique(s.to_numpy())))
    first_year = countries().set_index("gwcode")["first_year"]
    last_conf, n_years = [], []
    for iso, year in zip(sp["iso3"], sp["year"]):
        years = by_iso.get(iso, np.array([], dtype=int))
        i = np.searchsorted(years, year, side="right")
        n_years.append(i)
        last_conf.append(years[i - 1] if i else np.nan)
    sp["n_conflict_years_since_1946"] = np.asarray(n_years, dtype=float)
    sp["no_conflict_since_1946"] = (sp["n_conflict_years_since_1946"] == 0).astype(float)
    censored = sp["year"] - np.maximum(1946, sp["gwcode"].map(first_year))
    sp["years_since_conflict"] = np.where(np.isnan(last_conf), censored, sp["year"] - np.asarray(last_conf))

    nb = land_neighbors()
    nb = nb[nb["year"] <= last_year]
    in_conflict = [(b, y) in keys for b, y in zip(nb["gwcode_b"], nb["year"])]
    counts = nb[in_conflict].groupby(["gwcode_a", "year"])["gwcode_b"].nunique()
    sp["n_neighbors_in_conflict"] = [float(counts.get((g, y), 0)) for g, y in zip(sp["gwcode"], sp["year"])]
    return sp.reset_index(drop=True)


def onset_labels(conflicts: pd.DataFrame, last_year: int) -> pd.DataFrame:
    """One-year onset labels as in fct_country_year_panel: rows (iso3, year=t) at peace in t, y = conflict in t+1."""
    f = conflict_features(conflicts, last_year)[["iso3", "year", "conflict_t"]]
    nxt = f.assign(year=f["year"] - 1).rename(columns={"conflict_t": "y"})
    lab = f.merge(nxt, on=["iso3", "year"])
    return lab[lab["conflict_t"] == 0][["iso3", "year", "y"]].reset_index(drop=True)


# --------------------------------------------------------------------------------------------------
# Features and frozen model specification of notebook 04
# --------------------------------------------------------------------------------------------------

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
DERIVED = {  # model feature -> panel column it is computed from
    "log_gdp_pc": "wdi_gdp_pc_const_usd", "log_population": "wdi_population",
    "slog_inflation": "wdi_inflation", "slog_net_migration": "wpp_net_migration_thousands",
}
RAW_STRUCTURAL = [DERIVED.get(c, c) for c in STRUCTURAL]

# Publication lag, in years, relative to notebook 04's feature year t (the year before the outcome).
# 1 = in January of the forecast year, the latest published value is for t-1 (most sources: V-Dem in
# March, WDI national accounts and ILO estimates mid-year, WEO in April/October, WID and WPP yearly).
# 2 = series still mostly missing for t-1 two years later (current download: tertiary enrollment 47%
# and tax revenue 52% present for 2024), and the indices that contain tertiary enrollment (EMP, PSI).
STRUCTURAL_LAGS = {c: 1 for c in RAW_STRUCTURAL} | {
    "wdi_tertiary_enrollment": 2, "wdi_tax_revenue_gdp": 2,
    "clio_emp": 2, "clio_psi": 2, "clio_dyn_emp": 2, "clio_dyn_psi": 2,
}

LOGIT_C = 0.1
LGBM_FIXED = dict(learning_rate=0.03, subsample=0.8, subsample_freq=1, colsample_bytree=0.7, reg_lambda=1.0,
                  random_state=0, n_jobs=1, verbose=-1, deterministic=True, force_row_wise=True)
LGBM_BEST = dict(num_leaves=4, min_child_samples=50, n_estimators=400)
PEACE_BINS = [-1, 0, 1, 2, 5, 10, 20, np.inf]
PEACE_LABELS = ["0", "1", "2", "3–5", "6–10", "11–20", "21+"]


def _signed_log(x):
    return np.sign(x) * np.log1p(np.abs(x))


def add_derived(df: pd.DataFrame, notebook04_precision: bool = False) -> pd.DataFrame:
    """Transformed features. `notebook04_precision` reproduces notebook 04 exactly: the panel stores
    years_since_conflict as int8, and np.log1p of int8 returns float16, so notebook 04's
    log_years_since_conflict has half precision (log1p(55) = 4.0234 instead of 4.0254)."""
    ysc = df["years_since_conflict"]
    if notebook04_precision:
        ysc = ysc.astype("float16")  # same float16 result as log1p of int8, and keeps NaN
    return df.assign(
        log_years_since_conflict=np.log1p(ysc).astype(float),
        log_gdp_pc=np.log(df["wdi_gdp_pc_const_usd"]),
        log_population=np.log(df["wdi_population"]),
        slog_inflation=_signed_log(df["wdi_inflation"]),
        slog_net_migration=_signed_log(df["wpp_net_migration_thousands"]),
    )


def _peace_spell(df):
    spell = pd.cut(df["years_since_conflict"], PEACE_BINS, labels=PEACE_LABELS).astype(str)
    return spell.where(df["no_conflict_since_1946"] != 1, "none since 1946")


def constant_rate(train, test):
    return np.full(len(test), train["y"].mean())


def time_at_peace(train, test, prior: int = 10):
    base = train["y"].mean()
    stats = train.groupby(_peace_spell(train))["y"].agg(["sum", "size"])
    rate = (stats["sum"] + prior * base) / (stats["size"] + prior)
    return _peace_spell(test).map(rate).fillna(base).to_numpy()


def _sklearn(estimator, features):
    def fit_predict(train, test):
        return clone(estimator).fit(train[features], train["y"]).predict_proba(test[features])[:, 1]
    return fit_predict


def _logit(C: float, max_iter: int):
    return make_pipeline(SimpleImputer(strategy="median", add_indicator=True), StandardScaler(),
                         LogisticRegression(C=C, max_iter=max_iter))


def frozen_models() -> dict:
    """The frozen models of notebook 04's locked test, with the settings chosen on validation."""
    logit_full = _sklearn(_logit(LOGIT_C, 5000), HISTORY + STRUCTURAL)
    lgbm_history = _sklearn(lgb.LGBMClassifier(**LGBM_FIXED, **LGBM_BEST), HISTORY)

    def e2(train, test):
        return np.mean([logit_full(train, test), lgbm_history(train, test)], axis=0)

    return {
        "B0": constant_rate,
        "B1": time_at_peace,
        "B2": _sklearn(_logit(1.0, 2000), HISTORY),
        "Logit": logit_full,
        "LightGBM": _sklearn(lgb.LGBMClassifier(**LGBM_FIXED, **LGBM_BEST), HISTORY + STRUCTURAL),
        "E2": e2,
    }


# --------------------------------------------------------------------------------------------------
# Training and forecast frames for one forecast year
# --------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class InfoSet:
    conflict: str = "candidate"       # "final", "candidate" or "acd_only"
    lag_structural: bool = True
    candidate_placeholders: bool = False  # count Candidate events with an unidentified conflict

    @property
    def label(self) -> str:
        extra = " (with placeholders)" if self.conflict == "candidate" and self.candidate_placeholders else ""
        return f"{self.conflict}{extra}{' + lagged structural' if self.lag_structural else ''}"


def _structural(panel: pd.DataFrame, keys: pd.DataFrame, lagged: bool) -> pd.DataFrame:
    """Structural columns for rows (iso3, year=t): the value of year t - lag (lag 0 if not lagged)."""
    lookup = panel.set_index(["iso3", "year"])
    lags = STRUCTURAL_LAGS if lagged else {c: 0 for c in RAW_STRUCTURAL}
    blocks = []
    for lag in sorted(set(lags.values())):
        cols = [c for c in RAW_STRUCTURAL if lags[c] == lag]
        idx = pd.MultiIndex.from_arrays([keys["iso3"], keys["year"] - lag])
        values = lookup[cols].reindex(idx).to_numpy(dtype=float)
        blocks.append(pd.DataFrame(values, columns=cols, index=keys.index))
    return pd.concat(blocks, axis=1)[RAW_STRUCTURAL]


def build_frames(forecast_year: int, info: InfoSet, panel: pd.DataFrame,
                 notebook04_precision: bool = False) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Training rows and forecast rows for one forecast (outcome) year Y, issued in January of Y.

    Rows use notebook 04's convention: `year` = t = Y-1 for the forecast rows, `y` = onset in t+1.
    Conflict features come from the information set; structural features from the panel, lagged
    when `info.lag_structural`. Forecast rows cover every country existing in Y-1 and Y; whether each
    is at risk is decided at scoring time, as in notebook 04.
    """
    Y = forecast_year
    meta = {"forecast_year": Y, "info": info.label}
    if info.conflict == "final":
        release, info_year, last_label = FINAL_RELEASE, Y - 1, Y - 1
        known = acd_civil(FINAL_RELEASE)
    elif info.conflict in ("candidate", "acd_only"):
        release, last_label = release_covering(Y - 2), Y - 2
        known = acd_civil(release)
        info_year = Y - 1 if info.conflict == "candidate" else Y - 2
        if info.conflict == "candidate":
            cand, active = candidate_civil(Y - 1, release, info.candidate_placeholders)
            known = pd.concat([known[known["year"] <= Y - 2], cand], ignore_index=True)
            meta["candidate_conflicts"] = active
    else:
        raise ValueError(info.conflict)
    meta.update(acd_release=release, conflict_info_to=info_year, labels_to=last_label)
    gap = Y - info_year  # 1: conflict information up to Y-1; 2: up to Y-2

    labels_set = acd_civil(release) if info.conflict != "final" else known
    labels = onset_labels(labels_set[labels_set["year"] <= last_label], last_label)  # t, y = onset in t+1
    feats = conflict_features(known, info_year)
    feat_cols = ["conflict_t", "years_since_conflict", "no_conflict_since_1946",
                 "n_conflict_years_since_1946", "n_neighbors_in_conflict"]

    def assemble(rows: pd.DataFrame) -> pd.DataFrame:
        # rows: iso3, year (= t). Conflict features as of t+1-gap; structural as of t (minus its lag).
        f = feats[["iso3", "year", *feat_cols]].assign(year=feats["year"] + gap - 1)
        out = rows.merge(f, on=["iso3", "year"], how="left")
        out = pd.concat([out, _structural(panel, out[["iso3", "year"]], info.lag_structural)], axis=1)
        return add_derived(out, notebook04_precision)

    max_lag = max(STRUCTURAL_LAGS.values()) if info.lag_structural else 0
    first_t = max(PANEL_START + gap - 1, PANEL_START + max_lag)
    train = assemble(labels[labels["year"] >= first_t][["iso3", "year", "y"]])
    # With conflict information ending a year earlier (gap 2), a state in its first year has no
    # conflict features yet (for example South Sudan in 2011): those training rows are dropped.
    no_history = train["years_since_conflict"].isna()
    meta["train_rows_dropped_no_history"] = int(no_history.sum())
    train = train[~no_history]
    sp = spine()
    present = sp[sp["year"] == Y - 1].merge(sp[sp["year"] == Y][["iso3"]], on="iso3")
    forecast = assemble(present[["iso3", "year"]])
    if forecast["years_since_conflict"].isna().any():
        raise ValueError(f"{Y}: forecast rows without conflict features")
    forecast = forecast.rename(columns={"conflict_t": "conflict_last_known"})
    meta.update(train_rows=len(train), train_onsets=int(train["y"].sum()),
                train_years=f"{train['year'].min()}-{train['year'].max()}")
    return train.sort_values(["iso3", "year"], ignore_index=True), forecast, meta


def backtest(years, info: InfoSet, panel: pd.DataFrame, models: dict | None = None,
             notebook04_precision: bool = False) -> tuple[pd.DataFrame, list]:
    """Forecasts of every model for every forecast year. Returns (forecasts, per-year metadata)."""
    models = models or frozen_models()
    parts, metas = [], []
    for Y in years:
        train, forecast, meta = build_frames(Y, info, panel, notebook04_precision)
        out = forecast[["iso3", "year", "conflict_last_known", "years_since_conflict"]].copy()
        for name, model in models.items():
            out[name] = model(train, forecast)
        parts.append(out.assign(forecast_year=Y))
        metas.append(meta)
    return pd.concat(parts, ignore_index=True), metas


def first_release_labels(forecast_year: int) -> pd.DataFrame:
    """Onset labels for Y from the first ACD release covering Y: rows (iso3, year=Y-1) at peace in Y-1."""
    Y = forecast_year
    lab = onset_labels(acd_civil(release_covering(Y)), Y)
    return lab[lab["year"] == Y - 1].rename(columns={"y": "y_first_release"}).reset_index(drop=True)
