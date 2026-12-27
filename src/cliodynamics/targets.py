"""Prediction targets built on top of the panel and the onset review (see docs/preregistration_peace2.md).

The panel's `conflict_onset_t1` counts every UCDP civil-conflict onset. The review (reports/onset_review.csv)
classifies each onset as new, relapse, restart, abroad or spillover. This module derives:

- `onset_peace2_home_t1` (primary target, pre-registered 2026-12-26): a civil conflict starts in t+1 in a country
  with at least two consecutive years without civil conflict (t-1 and t), and the onset is fought at home.
    * at risk: conflict_t = 0, years_since_conflict >= 2, outcome known;
    * 1: onset in t+1, unless the review classes it `abroad` or `spillover`, in which case the row is excluded;
    * 0: no civil conflict in t+1;
    * null otherwise (in conflict in t, only one year of peace, excluded onsets, unknown outcome).
- `new_armed_conflict_t1` (pre-registered secondary target): among countries at peace in t, a government and an armed
  group reach 25 battle-related deaths against each other for the first time in t+1, at home (review column
  `new_armed_conflict`). Relapses, restarts and onsets abroad are 0: no new armed conflict happened.

Variants used by the pre-registered sensitivity analyses are selected with the `keep_spillover` and
`drop_interstate_like` arguments.
"""
from pathlib import Path

import numpy as np
import pandas as pd

EXCLUDED_VERDICTS = ("abroad", "spillover")
# Onsets UCDP codes as civil conflicts that are closer to wars between states (reports/onset_review.md, section 2)
INTERSTATE_LIKE = {("COD", 1996), ("GEO", 2008), ("UKR", 2014), ("AZE", 2020)}


def load_review(root: Path) -> pd.DataFrame:
    """The onset review, keyed by the feature year t (the onset is in t+1)."""
    review = pd.read_csv(root / "reports" / "onset_review.csv")
    expected = {"iso3", "onset_year", "verdict", "new_armed_conflict"}
    assert expected <= set(review.columns), f"onset_review.csv lacks {expected - set(review.columns)}"
    assert not review.duplicated(["iso3", "onset_year"]).any(), "duplicate onsets in onset_review.csv"
    return review.assign(year=review["onset_year"] - 1)[["iso3", "year", "onset_year", "verdict", "new_armed_conflict"]]


def add_targets(panel: pd.DataFrame, review: pd.DataFrame, keep_spillover: bool = False,
                drop_interstate_like: bool = False) -> pd.DataFrame:
    """Return the panel with `onset_peace2_home_t1` and `new_armed_conflict_t1` added."""
    df = panel.merge(review, on=["iso3", "year"], how="left", validate="one_to_one")
    onset = df["conflict_onset_t1"]

    # Every onset of the panel must have a verdict, and every verdict must match an onset
    assert df.loc[onset == 1, "verdict"].notna().all(), "onsets without a verdict in onset_review.csv"
    assert (onset[df["verdict"].notna()] == 1).all(), "verdicts that do not match an onset of the panel"

    at_risk = (df["conflict_t"] == 0) & (df["years_since_conflict"] >= 2) & onset.notna()
    excluded = df["verdict"].isin(EXCLUDED_VERDICTS if not keep_spillover else ("abroad",))
    if drop_interstate_like:
        excluded |= pd.Series([(i, y) in INTERSTATE_LIKE for i, y in zip(df["iso3"], df["onset_year"])], index=df.index)
    df["onset_peace2_home_t1"] = np.where(at_risk & ~excluded, onset, np.nan)

    at_peace = (df["conflict_t"] == 0) & onset.notna()
    df["new_armed_conflict_t1"] = np.where(at_peace, (df["new_armed_conflict"] == "yes").astype(float), np.nan)
    return df.drop(columns=["onset_year", "verdict", "new_armed_conflict"])


if __name__ == "__main__":  # summary of the targets: uv run python -m cliodynamics.targets
    root = Path(__file__).resolve().parents[2]
    panel = pd.read_parquet(root / "data" / "processed" / "panel.parquet")
    df = add_targets(panel, load_review(root))
    period = pd.cut(df["year"], [1989, 2010, 2016, 2024], labels=["1990-2010", "2011-2016", "2017-2024"])
    for target in ("conflict_onset_t1", "onset_peace2_home_t1", "new_armed_conflict_t1"):
        rows = df[df[target].notna()]
        events = rows[rows[target] == 1].groupby(period[rows.index], observed=True).size().to_dict()
        print(f"{target}: {len(rows):,} rows at risk, {int(rows[target].sum())} events {events}, "
              f"rate {rows[target].mean():.3f}")
