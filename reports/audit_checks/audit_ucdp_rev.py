import pandas as pd
import numpy as np
import zipfile
import sys
R, D = sys.argv[1], sys.argv[2]
panel = pd.read_parquet(f"{R}/data/processed/panel.parquet")
key = panel[["iso3","gwcode","year","conflict_t","years_since_conflict","conflict_onset_t1"]].astype({"gwcode":int,"year":int})
def civil(df):
    df = df.copy(); df.columns=[c.lower() for c in df.columns]
    df = df[df.type_of_conflict.astype(int).isin([3,4])]
    rows=[]
    for _,r in df.iterrows():
        for g in str(r.gwno_loc).split(","):
            g=g.strip()
            if g: rows.append((int(float(g)), int(r.year), int(r.conflict_id)))
    return pd.DataFrame(rows, columns=["gwcode","year","conflict_id"])
cur = civil(pd.read_csv(f"{R}/data/raw/ucdp/UcdpPrioConflict_v26_1.csv"))
cur_cy = cur[["gwcode","year"]].drop_duplicates().assign(c=1)
for v in ["221","231","241","251"]:
    z = zipfile.ZipFile(f"{D}/acd_{v}.zip"); name=[n for n in z.namelist() if n.endswith(".csv")][0]
    old = civil(pd.read_csv(z.open(name)))
    ymax = old.year.max()
    old_cy = old[["gwcode","year"]].drop_duplicates().assign(c=1)
    k = key[(key.year<=ymax)]
    a = k.merge(old_cy, on=["gwcode","year"], how="left").c.fillna(0)
    b = k.merge(cur_cy, on=["gwcode","year"], how="left").c.fillna(0)
    assert (b.values==k.conflict_t.values).all()
    diff = k[(a.values!=b.values)].assign(old=a.values[a.values!=b.values], new=b.values[a.values!=b.values])
    # onset labels under old version, for feature years < ymax
    kk = k.assign(old=a.values).sort_values(["iso3","year"])
    kk["old_lead"] = kk.groupby("iso3")["old"].shift(-1)
    kk["old_onset"] = np.where(kk.old==1, np.nan, kk.old_lead)
    comp = kk[kk.year<ymax]
    both = comp[comp.old_onset.notna() & comp.conflict_onset_t1.notna()]
    flips = both[both.old_onset!=both.conflict_onset_t1]
    atrisk_change = comp[comp.old_onset.isna() != comp.conflict_onset_t1.isna()]
    print(f"\nACD {v} (data to {ymax}): civil conflict country-years 1990-{ymax}: old {int(a.sum())}, v26.1 {int(b.sum())}; changed country-years: {len(diff)}")
    print("  changed:", diff[["iso3","year","old","new"]].to_records(index=False).tolist())
    print(f"  onset labels (feature years 1990-{ymax-1}): flipped {len(flips)} of {len(both)} comparable; at-risk status changed in {len(atrisk_change)} rows")
    if len(flips): print("  flips:", flips[["iso3","year","old_onset","conflict_onset_t1"]].to_records(index=False).tolist())
    # years_since_conflict in last year (the real-time forecast year) under old vs new
    def ysc(cy, yr):
        out={}
        for iso,g in key[key.year<=yr].groupby("iso3"):
            gws=set(g.gwcode)
            yrs = cy[cy.gwcode.isin(gws)&(cy.year<=yr)].year
            out[iso]= yr-yrs.max() if len(yrs) else None
        return pd.Series(out)
    full_old = old[["gwcode","year"]].drop_duplicates(); full_new = cur[["gwcode","year"]].drop_duplicates()
    o, n = ysc(full_old, ymax), ysc(full_new, ymax)
    dd = pd.DataFrame({"old":o,"new":n}); dd=dd[(dd.old!=dd.new)&~(dd.old.isna()&dd.new.isna())]
    print(f"  years_since_conflict at feature year {ymax} differs for {len(dd)} countries:", dd.to_records().tolist()[:15])
