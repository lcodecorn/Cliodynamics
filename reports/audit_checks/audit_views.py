import pandas as pd
import numpy as np
import sys
import sqlite3
from sklearn.metrics import average_precision_score as AP, roc_auc_score as AUC
pd.set_option("display.width", 220); pd.set_option("display.max_columns", 40)
R = sys.argv[1]
panel = pd.read_parquet(f"{R}/data/processed/panel.parquet")
gw = panel[["iso3","gwcode","year","interstate_conflict_t","years_since_conflict"]].astype({"gwcode":int,"year":int})
c = sqlite3.connect(f"file:{R}/mlflow.db?mode=ro", uri=True)
runs = pd.read_sql("""select r.name, r.artifact_uri from runs r join tags s on s.run_uuid=r.run_uuid and s.key='stage' and s.value='test'
 join tags b on b.run_uuid=r.run_uuid and b.key='batch' and b.value='2026-11-27 11:00:05'""", c)
OURS = {"E2":"Ensemble E2","B2":"B2 ","LogitS":"Logit ","LGBMS":"LightGBM ","B1":"B1 "}
ours=None
for lab,prefix in OURS.items():
    uri = runs[runs.name.str.startswith(prefix) & ~runs.name.str.contains("flagged")].artifact_uri.iloc[0]
    path = uri.replace("file:///","") + "/test_predictions.csv"
    pr = pd.read_csv(path).rename(columns={"p":lab})
    ours = pr if ours is None else ours.merge(pr[["iso3","year",lab]], on=["iso3","year"])
ours["forecast_year"]=ours.year+1
ours = ours.merge(gw, on=["iso3","year"], how="left")
RUNS={2022:"fatalities001_2021_12_t01",2023:"fatalities001_2022_12_t01",2024:"fatalities002_2023_12_t01",2025:"fatalities002_2024_12_t01"}
vs=[]
for y,r in RUNS.items():
    d=pd.read_csv(f"{R}/data/raw/views/{r}_cm_sb.csv"); d=d[d.year==y]
    f = d["main_mean"] if "main_mean" in d else np.expm1(d["sc_cm_sb_main"])
    lg = d["main_mean_ln"] if "main_mean_ln" in d else d["sc_cm_sb_main"]
    pm = (d["main_dich"] if "main_dich" in d else d["sc_cm_sb_dich_main"]).clip(0,1)
    o = d.assign(f=f, lg=lg, lnm=np.log1p(-pm.clip(upper=1-1e-12))).groupby("gwcode").agg(V=("f","sum"), Vlog=("lg","sum"), Vmax=("f","max"), lnm=("lnm","sum"))
    o["Vp"]=1-np.exp(o.lnm); vs.append(o.drop(columns="lnm").reset_index().assign(forecast_year=y))
vs=pd.concat(vs)
m = ours[ours.forecast_year.isin(RUNS)].merge(vs, on=["gwcode","forecast_year"], how="inner")
print("rows", len(m), "onsets", int(m.y.sum()))
# GED
ged = pd.read_csv(f"{R}/data/raw/ucdp_ged/ged261-csv.zip", usecols=["year","type_of_violence","country_id","best"], low_memory=False)
sb = ged[ged.type_of_violence==1].groupby(["country_id","year"])["best"].sum().rename("d").reset_index().rename(columns={"country_id":"gwcode"})
def gd(df, ycol):
    return df[["gwcode",ycol]].rename(columns={ycol:"year"}).merge(sb, on=["gwcode","year"], how="left")["d"].fillna(0).to_numpy()
m["ged_t"]=gd(m.assign(fy=m.forecast_year-1),"fy"); m["ged_t1"]=gd(m,"forecast_year")
m["ged_t_log"]=np.log1p(m.ged_t)
# a naive "GED persistence" score: deaths in t (+ tiny tie-breaker from years since conflict)
m["GEDpersist"]=m.ged_t + 1e-3/(1+m.years_since_conflict)
MODELS=["E2","B2","LogitS","LGBMS","B1","V","Vlog","Vmax","Vp","GEDpersist"]
def pooled(df): return {k: round(AP(df.y, df[k]),3) for k in MODELS}
def yearly(df): return {k: round(np.mean([AP(g.y,g[k]) for _,g in df.groupby("forecast_year") if g.y.sum()>0]),3) for k in MODELS}
def rank_within_year(df,k):
    return df.groupby("forecast_year")[k].rank(ascending=False, method="average")
def pctrank(df,k):  # within-year percentile, removes scale differences across runs
    return df.groupby("forecast_year")[k].rank(pct=True)
tab = pd.DataFrame({"ACD pooled":pooled(m), "ACD yearly":yearly(m)})
mr = m.copy()
for k in MODELS: mr[k]=pctrank(m,k)
tab["ACD pooled on within-year pct-rank"]=pd.Series(pooled(mr))
g = m[m.ged_t<25].assign(acd=lambda d:d.y, y=lambda d:(d.ged_t1>=25).astype(int))
gr = g.copy()
for k in MODELS: gr[k]=pctrank(g,k)
tab["GED pooled"]=pd.Series(pooled(g)); tab["GED yearly"]=pd.Series(yearly(g)); tab["GED pooled pct-rank"]=pd.Series(pooled(gr))
tab["ACD ROC"]=pd.Series({k: round(AUC(m.y,m[k]),3) for k in MODELS}); tab["GED ROC"]=pd.Series({k: round(AUC(g.y,g[k]),3) for k in MODELS})
print(tab.to_string())
print("GED rows", len(g), "onsets", g.y.sum())
# leave-one-onset-out on ACD pooled for E2,B2 vs V
print("\nACD onsets with years_since_conflict, ranks:")
for k in ["E2","B2","V"]: m["r_"+k]=rank_within_year(m,k)
print(m[m.y==1][["forecast_year","iso3","years_since_conflict","r_E2","r_B2","r_V","V","ged_t","ged_t1"]].sort_values("forecast_year").to_string(index=False))
print("\nLeave-one-onset-out (drop the row): delta AP E2-V and B2-V")
res=[]
for i in m.index[m.y==1]:
    d=m.drop(i); res.append((m.loc[i,"iso3"], m.loc[i,"forecast_year"], round(AP(d.y,d.E2)-AP(d.y,d.V),3), round(AP(d.y,d.B2)-AP(d.y,d.V),3)))
print(res)
# precision/recall at K per year (top 10, top 20) and false alarms per year
print("\nrecall@K and false alarms/yr (ACD):")
for K in [5,10,20]:
    row={}
    for k in ["E2","B2","LGBMS","V","Vp","GEDpersist"]:
        r=rank_within_year(m.assign(**{k:m[k]+np.random.default_rng(0).random(len(m))*1e-9}),k)
        hits=((r<=K)&(m.y==1)).sum(); row[k]=f"{hits}/{int(m.y.sum())} hits, {(K*4-hits)/4:.1f} FA/yr"
    print(K,row)
print("\nrecall@K (GED):")
for K in [5,10,20]:
    row={}
    for k in ["E2","B2","V","GEDpersist"]:
        r=rank_within_year(g.assign(**{k:g[k]+np.random.default_rng(0).random(len(g))*1e-9}),k)
        row[k]=int(((r<=K)&(g.y==1)).sum())
    print(K,row, "of", int(g.y.sum()))
# restrict ACD to onsets after >=2 peace years
s = m[m.years_since_conflict>=2]
print("\nACD, rows with >=2 peace years:", len(s), "onsets", int(s.y.sum()), {k: round(AP(s.y,s[k]),3) for k in ["E2","B2","LGBMS","V","GEDpersist"]})
# Brier / logloss for project models on comparison rows (VIEWS not comparable)
from sklearn.metrics import brier_score_loss, log_loss
print("\nProject probabilities on ACD rows: mean p vs rate", {k: (round(m[k].mean(),4), round(brier_score_loss(m.y,m[k]),4), round(log_loss(m.y,m[k]),4)) for k in ["E2","B2","LogitS","LGBMS"]}, "rate", round(m.y.mean(),4))
m.to_csv(sys.argv[2]+"/views_matched.csv", index=False)
