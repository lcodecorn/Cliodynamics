"""The onset review files and the target definitions of cliodynamics.targets."""
import numpy as np
import pandas as pd
import pytest

from cliodynamics.targets import add_targets, load_review
from cliodynamics.targets_1946 import REVIEW_FILES, load_reviews

VERDICTS = {"new", "relapse", "restart", "abroad", "spillover"}


@pytest.mark.parametrize("file", REVIEW_FILES)
def test_review_file_is_well_formed(root, file):
    review = pd.read_csv(root / file)
    assert not review.duplicated(["iso3", "onset_year"]).any()
    assert set(review["verdict"]) <= VERDICTS
    assert set(review["new_armed_conflict"]) <= {"yes", "no"}
    assert set(review["confidence"]) <= {"high", "medium", "low"}
    assert review[["iso3", "onset_year", "verdict", "reason"]].notna().all().all()
    # A new armed conflict is, by definition, a new conflict fought at home
    assert (review.loc[review["verdict"] == "new", "new_armed_conflict"] == "yes").all()


def test_review_periods_do_not_overlap(root):
    before, after = (pd.read_csv(root / f) for f in REVIEW_FILES)
    assert before["onset_year"].max() < after["onset_year"].min()
    both = load_reviews(root)
    assert len(both) == len(before) + len(after)
    assert (both["year"] == both["onset_year"] - 1).all()


def panel_for(conflict: list[int], first_year: int = 2000, iso3: str = "AAA") -> pd.DataFrame:
    """A one-country panel from a list of yearly conflict flags, with the columns add_targets reads."""
    years = np.arange(first_year, first_year + len(conflict))
    c = pd.Series(conflict, dtype=float)
    since, count = [], 99  # long peace before the panel starts
    for flag in conflict:
        count = 0 if flag else count + 1
        since.append(count)
    onset = ((c.shift(-1) == 1) & (c == 0)).astype(float).where(c.shift(-1).notna())
    return pd.DataFrame({"iso3": iso3, "year": years, "conflict_t": c, "years_since_conflict": since,
                         "conflict_onset_t1": onset})


def review_for(onsets: dict[int, str], iso3: str = "AAA") -> pd.DataFrame:
    """Review rows keyed by feature year t (the onset is in t + 1)."""
    return pd.DataFrame({"iso3": iso3, "year": list(onsets), "onset_year": [y + 1 for y in onsets],
                         "verdict": list(onsets.values()),
                         "new_armed_conflict": ["yes" if v == "new" else "no" for v in onsets.values()]})


def test_peace2_target_needs_two_years_of_peace():
    # 2000 2001 2002 2003 2004 2005 2006 2007
    panel = panel_for([0, 0, 0, 1, 0, 1, 0, 0])
    df = add_targets(panel, review_for({2002: "new", 2004: "relapse"})).set_index("year")
    assert df.loc[2002, "onset_peace2_home_t1"] == 1        # long peace, onset in 2003
    assert np.isnan(df.loc[2004, "onset_peace2_home_t1"])   # one year of peace only (2004), onset in 2005
    assert np.isnan(df.loc[2003, "onset_peace2_home_t1"])   # in conflict
    assert df.loc[2001, "onset_peace2_home_t1"] == 0
    assert np.isnan(df.loc[2007, "onset_peace2_home_t1"])   # outcome unknown


def test_onsets_abroad_and_spillovers_are_left_out():
    panel = pd.concat([panel_for([0, 0, 0, 1], iso3=i) for i in ("AAA", "BBB", "CCC")], ignore_index=True)
    review = pd.concat([review_for({2002: v}, iso3=i) for i, v in (("AAA", "abroad"), ("BBB", "spillover"),
                                                                   ("CCC", "new"))], ignore_index=True)
    df = add_targets(panel, review).set_index(["iso3", "year"])
    assert np.isnan(df.loc[("AAA", 2002), "onset_peace2_home_t1"])
    assert np.isnan(df.loc[("BBB", 2002), "onset_peace2_home_t1"])
    assert df.loc[("CCC", 2002), "onset_peace2_home_t1"] == 1
    spill = add_targets(panel, review, keep_spillover=True).set_index(["iso3", "year"])
    assert spill.loc[("BBB", 2002), "onset_peace2_home_t1"] == 1


def test_new_armed_conflict_counts_only_new_conflicts():
    panel = panel_for([0, 0, 0, 1, 0, 0, 1])
    df = add_targets(panel, review_for({2002: "new", 2005: "relapse"})).set_index("year")
    assert df.loc[2002, "new_armed_conflict_t1"] == 1
    assert df.loc[2005, "new_armed_conflict_t1"] == 0       # a relapse is not a new armed conflict
    assert np.isnan(df.loc[2003, "new_armed_conflict_t1"])  # in conflict


def test_every_onset_needs_a_verdict():
    panel = panel_for([0, 0, 0, 1])
    with pytest.raises(AssertionError, match="without a verdict"):
        add_targets(panel, review_for({}))
    with pytest.raises(AssertionError, match="do not match an onset"):
        add_targets(panel, review_for({2002: "new", 2000: "new"}))


def test_load_review_keys_by_feature_year(root):
    review = load_review(root)
    assert (review["year"] == review["onset_year"] - 1).all()


def test_review_covers_every_onset_of_the_published_panel(root, snapshot_dir):
    """The app's panel (1990-2025) and the review agree: every onset has exactly one verdict."""
    panel = pd.read_parquet(snapshot_dir / "panel.parquet")
    df = add_targets(panel, load_review(root))  # asserts the one-to-one match
    assert df["onset_peace2_home_t1"].sum() > 0
