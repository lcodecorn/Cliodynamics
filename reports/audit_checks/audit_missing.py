import pandas as pd, numpy as np, sys
from scipy.stats import fisher_exact
R=sys.argv[1]
p = pd.read_parquet(f"{R}/data/processed/panel.parquet").sort_values(["iso3","year"])
F = ["vdem_physical_integrity","wdi_gdp_pc_const_usd","wdi_gdp_growth","wdi_inflation","wdi_unemployment","wdi_youth_unemployment",
     "wdi_infant_mortality","wdi_tertiary_enrollment","wdi_tax_revenue_gdp","wdi_military_exp_gdp","wid_top1_income_share",
     "weo_gov_debt_gdp","weo_fiscal_balance_gdp","weo_gov_revenue_gdp","clio_sfd","clio_psi"]
for f in F:
    p[f+"_prev_present"] = p.groupby("iso3")[f].shift(1).notna()
ar = p[(p.conflict_t==0)&p.conflict_onset_t1.notna()&(p.year<=2023)]  # exclude 2024 (publication lag edge)
rows=[]
for f in F:
    miss = ar[f].isna()
    newly = miss & ar[f+"_prev_present"]
    on = ar.conflict_onset_t1==1
    a,b = (newly&on).sum(), (newly&~on).sum()
    rows.append(dict(feature=f, miss_rate_onset=round(miss[on].mean(),3), miss_rate_no=round(miss[~on].mean(),3),
                     newly_missing_onset=f"{a}/{on.sum()}", newly_missing_no=f"{b}/{(~on).sum()}",
                     fisher_p=round(fisher_exact([[a,on.sum()-a],[b,(~on).sum()-b]])[1],3)))
print(pd.DataFrame(rows).to_string(index=False))
# which onsets have newly-missing features
on = ar[ar.conflict_onset_t1==1]
nm = {r.iso3+str(int(r.year)+1): [f for f in F if pd.isna(r[f]) and r[f+"_prev_present"]] for _,r in on.iterrows()}
print({k:v for k,v in nm.items() if v})
