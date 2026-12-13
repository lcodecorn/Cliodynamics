import pandas as pd, numpy as np, zipfile, sys
from sklearn.metrics import average_precision_score as AP, roc_auc_score as AUC
R, SP = sys.argv[1], sys.argv[2]
m = pd.read_csv(f"{SP}/views_matched.csv")
panel = pd.read_parquet(f"{R}/data/processed/panel.parquet")
def civil(path, inzip=True):
    df = pd.read_csv(zipfile.ZipFile(path).open([n for n in zipfile.ZipFile(path).namelist() if n.endswith('.csv')][0])) if inzip else pd.read_csv(path)
    df.columns=[c.lower() for c in df.columns]; df=df[df.type_of_conflict.astype(int).isin([3,4])]
    s=set()
    for _,r in df.iterrows():
        for g in str(r.gwno_loc).split(","):
            if g.strip(): s.add((int(float(g)), int(r.year)))
    return s
first = {2022: civil(f"{SP}/ucdp_old/acd_231.zip"), 2023: civil(f"{SP}/ucdp_old/acd_241.zip"),
         2024: civil(f"{SP}/ucdp_old/acd_251.zip"), 2025: civil(f"{R}/data/raw/ucdp/UcdpPrioConflict_v26_1.csv", False)}
# gwcodes per iso3-year (SRB has one code per year after 1990)
rows=[]
for _,r in m.iterrows():
    S=first[r.forecast_year]
    t=(r.gwcode, r.forecast_year-1) in S; t1=(r.gwcode, r.forecast_year) in S
    rows.append((t,t1))
m["fr_conf_t"]=[a for a,b in rows]; m["fr_conf_t1"]=[b for a,b in rows]
fr = m[~m.fr_conf_t].copy(); fr["y_fr"]=fr.fr_conf_t1.astype(int)
print("first-release labels: rows", len(fr), "onsets", fr.y_fr.sum(), "| v26.1 onsets on same rows", int(fr.y.sum()))
print("label changes:", fr[fr.y_fr!=fr.y][["iso3","forecast_year","y","y_fr"]].to_records(index=False).tolist())
for k in ["E2","B2","LGBMS","LogitS","B1","V","GEDpersist"]:
    print(f"  {k:10s} AP v26.1 {AP(fr.y, fr[k]):.3f} | AP first-release {AP(fr.y_fr, fr[k]):.3f} | ROC first-release {AUC(fr.y_fr, fr[k]):.3f}")
