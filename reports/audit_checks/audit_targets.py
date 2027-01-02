import pandas as pd
import numpy as np
import sys
pd.set_option("display.width", 220); pd.set_option("display.max_columns", 40)
R = sys.argv[1]
panel = pd.read_parquet(f"{R}/data/processed/panel.parquet")
print("panel", panel.shape, panel.year.min(), panel.year.max(), panel.iso3.nunique())
# 1. year contiguity per iso3 (lead() assumes no gaps)
g = panel.sort_values(["iso3","year"]).groupby("iso3")["year"].apply(lambda s: (s.diff().dropna()!=1).sum())
print("iso3 with year gaps:", g[g>0].to_dict())
# duplicates iso3-year
print("dup iso3-year:", panel.duplicated(["iso3","year"]).sum())
# 2. recompute onset target
p = panel.sort_values(["iso3","year"]).copy()
p["lead"] = p.groupby("iso3")["conflict_t"].shift(-1)
p["lead_year"] = p.groupby("iso3")["year"].shift(-1)
recon = np.where(p.conflict_t==1, np.nan, p["lead"])
same = ((pd.isna(recon)) & p.conflict_onset_t1.isna()) | (recon == p.conflict_onset_t1)
print("onset target reproduces:", same.all(), "mismatches", (~same).sum())
ar = p[(p.conflict_t==0) & p.conflict_onset_t1.notna()]
print("at-risk rows", len(ar), "onsets", int(ar.conflict_onset_t1.sum()), "rate", round(ar.conflict_onset_t1.mean(),4))
# 3. composition of onsets by years since conflict
on = ar[ar.conflict_onset_t1==1].copy()
on["onset_year"] = on.year+1
bins = pd.cut(on.years_since_conflict, [0,1,2,5,10,20,1000], labels=["1","2","3-5","6-10","11-20","21+"])
print("\nonsets by years_since_conflict (all years):"); print(bins.value_counts().sort_index().to_string())
print("share of onsets with ysc==1 (one-year pause):", round((on.years_since_conflict==1).mean(),3))
print("share ysc<=2:", round((on.years_since_conflict<=2).mean(),3))
for lo,hi,lab in [(1990,2010,"dev"),(2011,2016,"val"),(2017,2024,"test"),(2021,2024,"views window")]:
    s = on[(on.year>=lo)&(on.year<=hi)]
    print(f"{lab}: onsets {len(s)}, ysc==1: {(s.years_since_conflict==1).sum()}, ysc<=2: {(s.years_since_conflict<=2).sum()}, ysc>=10: {(s.years_since_conflict>=10).sum()}")
# alternative onset definitions: require 2+ / 5+ years of peace
for gap in [2,3,5]:
    alt = ar[ar.years_since_conflict>=gap]
    print(f"onset with >= {gap} peace years: rows {len(alt)}, onsets {int(alt.conflict_onset_t1.sum())}")
# 4. five-year target check
p["f5"] = [np.nan]*len(p)
out=[]
for iso, d in p.groupby("iso3"):
    d=d.set_index("year")
    for y,row in d.iterrows():
        if row.conflict_t==1: out.append(np.nan); continue
        win=[y+k for k in range(1,6)]
        if not all(w in d.index for w in win): out.append(np.nan); continue
        out.append(float(d.loc[win,"conflict_t"].max()))
p["f5"]=out
m = (p.f5.isna() & p.conflict_onset_5y.isna()) | (p.f5==p.conflict_onset_5y)
print("\n5y target reproduces:", m.all(), (~m).sum())
a5 = p[p.conflict_onset_5y.notna()]
print("5y rows", len(a5), "rate", round(a5.conflict_onset_5y.mean(),3), "max feature year", a5.year.max())
# 5. feature completeness by year for selected cols (publication lag)
cols=["wdi_infant_mortality","wdi_tertiary_enrollment","wdi_tax_revenue_gdp","wid_top10_wealth_share","wdi_gdp_growth","vdem_physical_integrity","weo_gov_debt_gdp","clio_emp","clio_psi","clio_dyn_psi"]
print("\nshare present by year (all rows):")
print(p[p.year>=2019].groupby("year")[cols].apply(lambda x: x.notna().mean()).round(2).T.to_string())
# 6. clio_emp: number of countries entering tertiary_excess rank by year
print("\ncountries with tertiary enrollment & gdp by year:", p[p.year>=2018].groupby("year").apply(lambda d: (d.wdi_tertiary_enrollment.notna()&d.wdi_gdp_pc_const_usd.notna()).sum()).to_dict())
on.to_csv(sys.argv[2]+"/onsets.csv", index=False)
