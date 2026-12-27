"""Onset ledger: what each civil-conflict onset of the panel actually is.

Read-only. Reads the panel, UCDP/PRIO ACD 26.1 and UCDP GED 26.1, and writes two files to OUT:
- onset_ledger.csv: one row per onset (conflict_onset_t1 = 1), with automatic flags and a suggested class;
- onset_groups.csv: one row per onset and armed group, with deaths in the onset year and past activity.
No model output is read, so the ledger can be reviewed blind to the forecasts (see reports/onset_review.md).

    uv run python -I reports/audit_checks/audit_onsets.py . reports           # 1990-2025 panel (notebooks' cache)
    uv run python -I reports/audit_checks/audit_onsets.py . reports duckdb    # 1946-2025 panel (extended DuckDB build)

Before 1989 there is no GED: deaths by armed group and by location are unknown. Every group listed in ACD then
counts; the onset is `new` if any of them never fought the government, and otherwise takes the quiet years of the
group that fought most recently. The share of deaths in the country, and so the class `abroad`, cannot be computed.
"""
import sys
import zipfile
from pathlib import Path

import pandas as pd

ROOT, OUT = Path(sys.argv[1]), Path(sys.argv[2])
SOURCE = sys.argv[3] if len(sys.argv) > 3 else "cache"
PERIODS = [(1946, 1989, "before 1990"), (1990, 2010, "development"), (2011, 2016, "validation"),
           (2017, 2024, "test")]  # feature years
GED_FIRST_YEAR = 1989


def ids(value) -> list[str]:
    """UCDP code lists ("365, 369") as a list of strings."""
    return [v.strip() for v in str(value).split(",") if v.strip() and v.strip() != "nan"]


# Inputs ------------------------------------------------------------------------------------------------------
if SOURCE == "duckdb":  # the extended panel, 1946-2025
    import duckdb
    with duckdb.connect(str(ROOT / "data/warehouse/war_prediction_1946.duckdb"), read_only=True) as con:
        panel = con.execute("select * from MARTS.FCT_COUNTRY_YEAR_PANEL").df()
    panel.columns = panel.columns.str.lower()
else:  # the notebooks' cache of the Snowflake panel, 1990-2025
    panel = pd.read_parquet(ROOT / "data/processed/panel.parquet")
seed = pd.read_csv(ROOT / "dbt/war_prediction/seeds/country_crosswalk.csv")
seed = seed.dropna(subset=["iso3"])


def gw_for(iso3: str, year: int) -> str:
    """GW code of a country in a given year (Serbia is GW 345, Yugoslavia, until 2005, then GW 340)."""
    rows = seed[(seed["iso3"] == iso3) & (seed["first_year"] <= year) & (seed["last_year"] >= year)]
    return str(int(rows["gwcode"].iloc[0]))

acd = pd.read_csv(ROOT / "data/raw/ucdp/UcdpPrioConflict_v26_1.csv")
civil = acd[acd["type_of_conflict"].isin([3, 4])].copy()
interstate = acd[acd["type_of_conflict"] == 2]

with zipfile.ZipFile(ROOT / "data/raw/ucdp_ged/ged261-csv.zip") as z:
    name = next(n for n in z.namelist() if n.endswith(".csv"))
    ged = pd.read_csv(z.open(name), usecols=["year", "type_of_violence", "conflict_new_id", "side_b_new_id", "side_b",
                                             "country_id", "best"])
ged = ged[ged["type_of_violence"] == 1].copy()
ged["group_id"] = ged["side_b_new_id"].astype(str)
ged["country_id"] = ged["country_id"].astype(str)

# Actor names: from GED, else from ACD rows naming a single group
names = dict(zip(ged["group_id"], ged["side_b"]))
for r in civil.itertuples():
    if len(ids(r.side_b_id)) == 1:
        names.setdefault(ids(r.side_b_id)[0], r.side_b)

# Years each armed group fought each government (ACD civil conflicts, by government GW code)
activity = (civil.assign(gov=civil["gwno_a"].map(ids), group=civil["side_b_id"].map(ids))
            .explode("gov").explode("group")[["gov", "group", "year", "conflict_id"]])

# Ledger ------------------------------------------------------------------------------------------------------
onsets = panel[panel["conflict_onset_t1"] == 1][["iso3", "country_name", "year", "years_since_conflict"]]
ledger, groups = [], []
for o in onsets.itertuples():
    year = int(o.year) + 1
    gw = gw_for(o.iso3, year)
    active = civil[(civil["year"] == year) & civil["gwno_loc"].map(lambda v: gw in ids(v))]
    conflict_ids = sorted(active["conflict_id"].unique())

    # Deaths in the onset year, by armed group (GED), and where they happened
    g = ged[(ged["year"] == year) & ged["conflict_new_id"].isin(conflict_ids)]
    total = g["best"].sum()
    in_country = g.loc[g["country_id"] == gw, "best"].sum()
    by_group = g.groupby("group_id")["best"].sum()
    acd_groups = sorted({x for v in active["side_b_id"] for x in ids(v)})
    group_ids = list(by_group.index) if total > 0 else acd_groups

    rows = []
    for gid in sorted(set(group_ids) | set(acd_groups)):
        past = activity[(activity["gov"] == gw) & (activity["group"] == gid) & (activity["year"] < year)]["year"]
        last = int(past.max()) if len(past) else None
        rows.append(dict(
            iso3=o.iso3, onset_year=year, group_id=gid, group=names.get(gid, gid),
            ged_deaths=float(by_group.get(gid, 0)), deaths_share=float(by_group.get(gid, 0) / total) if total else None,
            fought_this_government_before=last is not None,
            first_year_vs_government=int(past.min()) if len(past) else None, last_year_before_onset=last,
            quiet_years=(year - last - 1) if last is not None else None,
        ))
    groups += rows
    gr = pd.DataFrame(rows)

    # Which groups carry the onset year: by GED deaths when available, otherwise every ACD group
    carried = gr[gr["ged_deaths"] > 0] if total > 0 else gr
    new_share = (carried.loc[~carried["fought_this_government_before"], "ged_deaths"].sum() / total) if total > 0 \
        else float((~carried["fought_this_government_before"]).any())
    returning = carried[carried["fought_this_government_before"]]
    if not len(returning):
        lead = None
    elif total > 0:  # the returning group with most deaths that year
        lead = returning.sort_values("ged_deaths", ascending=False).iloc[0]
    else:  # no GED (before 1989): the returning group that fought most recently
        lead = returning.sort_values("quiet_years").iloc[0]

    wars = interstate[(interstate["year"].isin([year - 1, year])) & interstate.apply(
        lambda r: gw in ids(r.gwno_a) + ids(r.gwno_b) + ids(r.gwno_a_2nd) + ids(r.gwno_b_2nd), axis=1)]
    share = in_country / total if total else None

    if share is not None and share < 0.5:
        suggested = "abroad"
    elif new_share >= 0.5:
        suggested = "new"
    elif lead is not None and lead["quiet_years"] == 1:
        suggested = "restart"
    else:
        suggested = "relapse"

    period = next((p for lo, hi, p in PERIODS if lo <= o.year <= hi), "")
    ledger.append(dict(
        iso3=o.iso3, country=o.country_name, feature_year=int(o.year), onset_year=year, period=period,
        conflict_ids="; ".join(map(str, conflict_ids)),
        incompatibility="; ".join(sorted({{1: "territory", 2: "government", 3: "both"}[i] for i in active["incompatibility"]})),
        territory="; ".join(sorted(set(active["territory_name"].dropna()))),
        groups="; ".join(f"{r['group']} ({r['ged_deaths']:.0f})" for _, r in gr.sort_values("ged_deaths", ascending=False).iterrows()),
        new_groups="; ".join(gr.loc[~gr["fought_this_government_before"], "group"]),
        new_groups_deaths_share=round(new_share, 3),
        lead_returning_group=None if lead is None else lead["group"],
        lead_returning_quiet_years=None if lead is None else lead["quiet_years"],
        country_years_since_conflict=int(o.years_since_conflict),
        ged_deaths=total, ged_deaths_in_country=in_country, share_in_country=None if share is None else round(share, 3),
        acd_intensity=int(active["intensity_level"].max()),
        internationalized=bool((active["type_of_conflict"] == 4).any()),
        state_supporters_of_rebels="; ".join(sorted(set(active["side_b_2nd"].dropna()))),
        interstate_war_same_time="; ".join(sorted(set(wars["side_a"] + " vs " + wars["side_b"]))),
        ged_available=year >= GED_FIRST_YEAR,
        near_threshold=bool(total < 50) if year >= GED_FIRST_YEAR else None,
        country_restart=int(o.years_since_conflict) == 1,
        suggested_class=suggested,
    ))

ledger = pd.DataFrame(ledger).sort_values(["onset_year", "country"])
groups = pd.DataFrame(groups).sort_values(["onset_year", "iso3", "ged_deaths"], ascending=[True, True, False])
OUT.mkdir(parents=True, exist_ok=True)
ledger.to_csv(OUT / "onset_ledger.csv", index=False)
groups.to_csv(OUT / "onset_groups.csv", index=False)

print(f"{len(ledger)} onsets -> {OUT / 'onset_ledger.csv'}")
print(ledger.groupby("period")["suggested_class"].value_counts().unstack(fill_value=0).to_string())
print("\nflags:", ledger[["near_threshold", "internationalized", "country_restart"]].sum().to_dict(),
      "| interstate war at the same time:", int((ledger["interstate_war_same_time"] != "").sum()))
