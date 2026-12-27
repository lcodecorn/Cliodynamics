# Onset review

*Started 2026-12-26. Follows the target audit ([target_audit.md](target_audit.md), findings T1–T3) and the question of how UCDP codes Russia and Ukraine.*

The prediction target, `conflict_onset_t1`, marks a country that goes from no civil conflict in year *t* to at least one UCDP/PRIO civil conflict (types 3 and 4, 25 or more battle-related deaths) in *t+1*. The conflict is assigned to the country in UCDP's location field: the government or territory contested, not necessarily where the fighting takes place. This single definition mixes events that do not mean "a new civil war broke out here": an intermittent conflict resuming after one quiet year, the same armed group returning, fighting located mostly abroad, or a by-product of a war between states.

This review classifies every onset. It **does not change the target**: it documents what each onset is, so that alternative targets and sensitivity tests can be built on a recorded basis.

| File | Content |
|---|---|
| [audit_checks/audit_onsets.py](audit_checks/audit_onsets.py) | Builds the ledger from the panel, UCDP/PRIO ACD 26.1 and UCDP GED 26.1. Read-only, no model output. |
| [onset_ledger.csv](onset_ledger.csv) | One row per onset (290, 1947–2025), with automatic flags and a suggested class |
| [onset_groups.csv](onset_groups.csv) | One row per onset and armed group: deaths in the onset year (from 1989), past activity against the same government |
| [onset_review.csv](onset_review.csv) | Manual verdicts, with reason, evidence and confidence: the 152 onsets of 1991–2025. Fingerprinted by notebook 09: never edited. |
| [onset_review_pre1990.csv](onset_review_pre1990.csv) | The same for the 138 onsets of 1947–1990 (section 6) |

Reproduce: `uv run python -I reports/audit_checks/audit_onsets.py . reports duckdb` (the extended DuckDB build, 1946–2025). On the notebooks' 1990–2025 cache, without `duckdb`, it gives the 152 later rows, identical.

## 1. Review rules

Written before any verdict was recorded. The verdict describes the onset year's fighting, using the armed groups that account for most of that year's state-based deaths in the conflict (UCDP GED). When GED has no deaths for the conflict-year, every group listed in ACD counts.

**Verdicts, in order of precedence** (the first that applies is the verdict):

1. **`spillover`**: the fighting is part of, or produced by, a war between states that this state is fighting in the onset year or the year before. The opposing group operates from the enemy state's territory, fights alongside or under the enemy state's forces, or the clashes are incidental to that war. Co-occurrence alone is not enough: an unrelated insurgency in a state that happens to be at war elsewhere is not a spillover.
2. **`abroad`**: less than half of the conflict's state-based deaths in the onset year are located in the country (GED).
3. **`restart`**: the groups carrying most deaths fought this government at 25 or more deaths before, and their last such year is the year before the quiet year (exactly one quiet year).
4. **`relapse`**: same groups as above, with two or more quiet years.
5. **`new`**: groups that never fought this government at 25 or more deaths carry most of the onset year's deaths.

**Same group.** Two actors are the same group when UCDP uses the same actor ID, or when the newer actor is a renamed organisation, a splinter or the direct successor of an older one that fought the same government (for example, the OLA and the OLF in Ethiopia). A successor judgment must cite its basis and lowers the confidence to *medium* unless UCDP documents it. Joining a wider network (pledging allegiance to IS, merging into JNIM) does not by itself make a group the same as a previous one.

**Secondary flags** (recorded, not verdicts): `near_threshold` (fewer than 50 state-based deaths in GED for the conflict-year), `internationalized` (UCDP type 4: another state's troops support a side), `country_restart` (the country had a civil conflict two years before, possibly with a different group).

**Confidence.** *High*: the verdict follows from UCDP data alone. *Medium*: it depends on a judgment (successor group, spillover link) with a stated basis. *Low*: the evidence is ambiguous; the case should be reviewed again with UCDP's conflict encyclopedia.

**Blindness.** Model forecasts and ranks are not in the ledger or the review file, and are joined only afterwards (section 3). The reviewer (an AI assistant working with the project owner) had already seen the test-period ranks during the audit; the rules above were fixed to limit the influence of that knowledge, and every verdict cites the data it rests on.

**What a verdict implies for the targets under discussion.** Only `new` onsets count as onsets of a *new armed conflict*. `restart` and `relapse` are onsets of a *resumed* conflict. `abroad` and `spillover` are not civil conflicts breaking out on the country's territory. The current target counts all five.

### Rules for onsets before 1990 (added 2026-12-27, before any pre-1990 verdict)

The panel was extended to 1946. Its 138 onsets of 1947–1990 are reviewed with the same verdicts and precedence, adapted to two gaps in the data. The verdicts are in a separate file, [onset_review_pre1990.csv](onset_review_pre1990.csv), so that `onset_review.csv`, whose fingerprint notebook 09 logged, stays unchanged.

- **No event data before 1989** (UCDP GED starts in 1989), so deaths by armed group and by location are unknown.
  - Every group listed in ACD for the onset year counts. The onset is `new` if one of them leads the fighting by UCDP's conflict description, or if all of them are new to this government. Otherwise the onset takes the quiet years of the returning group that fought most recently.
  - `abroad` can only be assigned for onsets from 1989, where GED exists. Before that, an onset fought mostly outside the country is flagged `possibly_abroad` in the reason when the conflict's own description says so, and keeps its verdict otherwise.
- **No history before 1946.** A group that fought the same government before 1946 looks new in UCDP's data; where this is known (for example a pre-war insurgency resuming), the verdict says so and is *medium* confidence.
- **Spillover in the Cold War.** Many onsets coincide with a war between states. The rule is unchanged: a spillover requires the fighting to be part of, or produced by, a war between states the country fights that year or the year before. Support from a rival state (proxy war) is not enough unless that state's war with this country produced the conflict.
- **Blindness.** No model has been evaluated on these years, and none will be until the next pre-registration. This review is blind to forecasts by construction.

## 2. Verdicts

All 152 onsets were reviewed ([onset_review.csv](onset_review.csv)): the test period (25 onsets of 2018–2025) first, then the validation period (29 onsets of 2012–2017), then the development period (98 onsets of 1991–2011).

| Verdict | Development | Validation | Test | All | Share |
|---|---|---|---|---|---|
| `new` | 59 | 15 | 7 | 81 | 53% |
| `relapse` | 21 | 6 | 8 | 35 | 23% |
| `restart` | 14 | 6 | 5 | 25 | 16% |
| `abroad` | 3 | 2 | 4 | 9 | 6% |
| `spillover` | 1 | 0 | 1 | 2 | 1% |
| **Share `new`** | **60%** | **52%** | **28%** | | |

**Genuinely new conflicts are a shrinking share of onsets:** 60% in 1991–2011, 52% in 2012–2017, 28% in 2018–2025. Onsets are increasingly the same conflicts resuming, or conflicts coded to a country but fought abroad. The 1990s include a wave of new states (the former Soviet Union and Yugoslavia), which inflates the early share, but the decline continues after it.

Validation and test cases:

| Verdict | Test | Validation | Validation cases |
|---|---|---|---|
| `new` | 7 | 15 | Mali 2012, Libya 2013, Malaysia 2013, Tunisia 2013, Burundi 2014, Egypt 2014, Lebanon 2014, Ukraine 2014, Cameroon 2015, Chad 2015, Kenya 2015, Niger 2015, Bangladesh 2016, DR Congo 2016, Jordan 2016 |
| `relapse` | 8 | 6 | Azerbaijan 2012, Mozambique 2013, Angola 2016, Republic of the Congo 2016, Iran 2016, Central African Republic 2017 |
| `restart` | 5 | 6 | Azerbaijan 2014, Israel 2014, Turkey 2015, Mozambique 2016, Chad 2017, Lebanon 2017 |
| `abroad` | 4 | 2 | Uganda 2013, Rwanda 2016 |
| `spillover` | 1 | 0 | |

Test-period cases: `new`: Burkina Faso 2018, Mozambique 2018, Tajikistan 2018, Tanzania 2020, Benin 2022, Togo 2022, Haiti 2024. `relapse`: Indonesia 2018, Israel 2018, Ethiopia 2019, Azerbaijan 2020, Israel 2021, Uganda 2022, Iran 2023, South Sudan 2025. `restart`: Angola 2019, 2022 and 2024 (the same Cabinda conflict), Algeria 2020, Sudan 2020. `abroad`: Burundi 2019, Rwanda 2019 and 2022, United States 2019. `spillover`: Russia 2023.

**Changes from the ledger's automatic class** (143 of 152 matched; 50 of 54 in validation and test). All are judgments with *medium* confidence. Validation and test:
- **Ethiopia 2019 → relapse:** the OLA is the OLF's former armed wing, and UCDP keeps it in the OLF's Oromiya conflict. A genuinely new conflict (the Amhara military faction, 27 deaths) crossed the threshold the same year.
- **Uganda 2022 → relapse:** UCDP's "IS" in this region is the former ADF (in UCDP's event data for DR Congo, ADF deaths stop and IS deaths start in 2017–2018). The ADF fought Uganda until 2017.
- **Russia 2023 → spillover:** the LSR and RDK raids from Ukraine, and the Wagner mutiny, grew out of the war with Ukraine.
- **Angola 2016 → relapse:** FLEC-FAC-TN is a faction of FLEC-FAC, in the same Cabinda conflict; FLEC-FAC last fought in 2009.
- **Mali 2012** stays `new`, with *medium* confidence. The CMA continues the Tuareg claim on Azawad in the same UCDP conflict as earlier groups, but the MNLA behind it was formed by a merger, which the rules do not count as the same group.

Development period (1991–2011):
- **Successor groups → relapse or restart:** the Real IRA from the Provisional IRA (United Kingdom 1998), FRUD-C from FRUD (Djibouti 1999), the Islamic Jihad Group from the IMU (Uzbekistan 2004), and Mullo Abdullo's forces, a UTO commander who rejected the 1997 peace (Tajikistan 2000, restart).
- **Iraq 2004 → spillover:** the insurgency grew out of the 2003 invasion, a war between states that Iraq fought the year before.
- **Kept `new` with medium confidence:** new organisations that continue an older claim in the same UCDP conflict. The Tuareg movements in Mali (1994, 2007) and Niger (1994, 2007), the BLA in Pakistan (2004), coalitions (the SRRC in Somalia 2001), and Cote d'Ivoire's 2011 post-election war.
- **Two `low` verdicts to check first:** Niger 1997 (is the UFRA a splinter of the FLAA?) and Nigeria 2009 (is Boko Haram the "Nigerian Taliban" of 2004?). Either would turn a `new` into a `relapse`.

Secondary flags: 60 of the 152 onsets are near the threshold (under 50 deaths in GED): 36 in development, 11 in validation, 13 in test.

Points worth recording:
- **A one-year pause at country level does not always mean the same conflict.** Mozambique 2018 (ASWJ after RENAMO), Libya 2013 (Ansar al-Sharia after the 2011 war) and DR Congo 2016 (Kamuina Nsapu) are new groups after a quiet year.
- **Four onsets are closer to wars between states than to civil wars breaking out, yet count as civil by UCDP's coding:** DR Congo 1996 (Rwanda's army behind the AFDL), Georgia 2008 (the Russia–Georgia war, coded as South Ossetia with Russia as a supporter), Ukraine 2014 (Russia coded as a supporter of the rebels) and Azerbaijan 2020 (Armenia coded as a supporter of Artsakh). The rules follow UCDP's coding, so they are `new` and `relapse`; any target meant to capture civil wars should treat them separately.
- **Many new conflicts are an insurgency spreading across a border between armed groups.** Boko Haram and IS around Lake Chad (Cameroon, Chad, Niger 2015); IS from Syria (Lebanon 2014, Jordan 2016); the Sahel insurgency moving south (Benin, Togo 2022); IS from Mozambique (Tanzania 2020); al-Shabaab after Kenya's intervention in Somalia (Kenya 2015). These are `new` by the rules: the state is not fighting a war with another state. A neighbour's insurgency, though, is a signal the annual structural data does not capture well.
- **Turkey 2015** is a PKK restart, but a new conflict (IS, 26 deaths) crossed the threshold the same year.

## 3. How the models did on each kind of onset

Joined after the verdicts were recorded ([audit_checks/audit_onset_review.py](audit_checks/audit_onset_review.py)), from the validation and test forecasts of notebook 04's official runs. Ranks are each onset's rank among the countries at peace the year before. The validation ranks had not been looked at before this review; the test ranks had (see section 1).

| Verdict | Onsets (val + test) | Top 20, full model (E2) | Top 20, history alone (B2) | Median rank, E2 | Median rank, B2 |
|---|---|---|---|---|---|
| `new` | 15 + 7 = 22 | 9 + 3 = **12** | 7 + 2 = **9** | **16.5** | **25** |
| `relapse` | 6 + 8 = 14 | 13 | 13 | 4 | 3.5 |
| `restart` | 6 + 5 = 11 | 11 | 11 | 4 | 3 |
| `abroad` | 2 + 4 = 6 | 6 | 6 | 6 | 8.5 |
| `spillover` | 0 + 1 = 1 | 1 | 1 | 3 | 5 |
| **Total** | **54** | **43** | **40** | | |

- **Onsets that are not new conflicts are almost always anticipated:** 31 of 32 were in both models' top 20. The exception is a relapse after a very long peace: Mozambique 2013 (Renamo after twenty quiet years), 63rd for the full model and 45th for history alone. To the models, a relapse after decades looks like a new conflict.
- **New conflicts are where the models differ, and where the structural features help.** Over the 22 new conflicts, the full model puts 12 in the top 20 against 9 for conflict history alone, with a median rank of 16.5 against 25. The largest gains: Tunisia 2013 (29th against 68th), Malaysia 2013 (27th against 55th), Cameroon 2015 (16th against 36th), Burkina Faso 2018 (14th against 32nd). The full model does worse on Haiti 2024 (74th against 45th), Tanzania 2020 and Egypt 2014 (33rd against 25th), and Libya 2013 (8th against 5th).
- **This explains why validation and test disagreed.** New conflicts were 15 of 29 onsets in the validation period (52%), but 7 of 25 in the test period (28%). The structural features looked useful on validation (PR-AUC +25% over history alone) and not on the test. That is what one would expect if they help mainly on new conflicts, which the test period happened to contain few of.
- **New armed conflicts** (a government–group pair reaching 25 deaths for the first time, at home, not a spillover) number 24 across both periods: 14 in the full model's top 20, 11 for history alone.

**What this means for the project's conclusion.** "Structural features do not reliably improve on conflict history" was measured on a mix dominated by relapses and restarts, which conflict history predicts by construction. On new conflicts, the question that tests Turchin's theory, the full model does better in both periods. The evidence is thin: 22 events, a difference of 3 onsets in the top 20, no interval computed. It is a hypothesis worth a pre-registered test, not a finding.

## 4. What the review implies for the target

Events available under each candidate target, from the panel and the review (onsets; development / validation / test):

| Candidate target | Development | Validation | Test | All |
|---|---|---|---|---|
| Current target: every UCDP onset | 98 | 29 | 25 | 152 |
| Fought at home, no spillover (drops `abroad` and `spillover`) | 94 | 27 | 20 | 141 |
| Onset after at least 2 years of peace in the country | 70 | 19 | 15 | 104 |
| New armed conflict (a government–group pair reaching 25 deaths for the first time, at home) | 59 | 16 | 8 | 83 |
| Onset after at least 5 years of peace in the country | 45 | 14 | 7 | 66 |

- **"New armed conflict" is the target closest to Turchin's question.** It keeps 83 events, but only 8 in the test period, so a test on it alone has very little power.
- **"At least 2 years of peace" is the closest practical alternative.** It needs no group-level judgment, drops the one-year restarts that history predicts trivially, and keeps 104 events. It still includes relapses after longer pauses; Mozambique 2013 shows that relapses after decades behave like new conflicts to the models.
- **Dropping `abroad` and `spillover`** is a cleaning step worth applying to any target: 11 events coded to a country where the fighting did not happen, or produced by a war between states.
- **Whatever the choice, the test period is too small to settle it.** Pooling validation and test with rolling-origin evaluation, starting earlier than 1990, or using the five-year horizon are the ways to more events.

## 5. Limits of this review and next steps

- **One reviewer**, who had seen the test ranks (not the validation ranks, and there are no development forecasts) before the review. The rules were fixed beforehand and every verdict cites UCDP data. The 18 *medium* and 2 *low* judgments should be checked by the project owner against UCDP's conflict encyclopedia, starting with the two *low* ones.
- **GED and ACD do not always agree** on death counts; GED is used here only for shares and for which group carries the year.
- **The development period has no out-of-sample forecasts** (notebook 04 used it for training only), so the model comparison of section 3 covers validation and test only.
- **Next:**
  - check the *medium* and *low* judgments;
  - choose and pre-register one primary target (section 4) and its at-risk set, with the cleaning step;
  - compute proper metrics (PR-AUC with intervals) on that target, pooling validation and test, then wait for UCDP 27.1 as the first truly unseen test.

## 6. Onsets before 1990 (reviewed 2026-12-27)

The extended build of the panel starts in 1946 ([docs/data_quality.md](../docs/data_quality.md), [docs/warehouse_migration.md](../docs/warehouse_migration.md)). Its 138 onsets with feature years 1946–1989 (onsets of 1947–1990) were reviewed under the rules of section 1 and their pre-1990 adaptation, with no model result: none exists for these years. Verdicts are in [onset_review_pre1990.csv](onset_review_pre1990.csv).

| Verdict | Onsets | Cases (selection) |
|---|---|---|
| `new` | 110 | The first conflicts of newly independent states, coups, Cold War insurgencies (FARC 1964, Khmer Rouge 1967, PKK 1984, SPLM/A 1983) |
| `relapse` | 14 | Bolivia 1952 (MNR), Tibet 1956 and 1959, Iran 1966 (KDPI after 1946), Iraq 1961 and 1973 (KDP), Philippines 1969 (CPP after the Huks), Malaysia 1974 and 1981 (CPM), Chad 1976 (FAN after Frolinat), Iran 1979, Lebanon 1982, Spain 1985 (ETA) |
| `restart` | 7 | India 1961 (NNC), Laos 1963, Guatemala 1965, Indonesia 1967 (OPM), Chad 1986 (GUNT), Somalia 1986 (SNM), Iran 1990 (KDPI) |
| `spillover` | 6 | Israel 1949 (after the 1948 war), Malaysia 1963 (the Confrontation with Indonesia), Cambodia 1978 (the Vietnam-created front, with Vietnam's invasion), Uganda 1979 (exiles with Tanzania's army), North Yemen 1979 (the NDF in the war with South Yemen), Laos 1989 (from Thailand, after the 1987–1988 border war) |
| `abroad` | 1 | Chad 1989 (Deby's forces, from Darfur; the one case with event data) |

The automatic class matched for 128 of 138; the 10 changes are 6 spillovers and 4 successor judgments (Iraq 1961, Philippines 1969, Chad 1976, Iran 1979). 24 verdicts are *medium* confidence, none *low*.

**Four onsets are possibly abroad,** which cannot be measured without event data: France 1961 (the OAS, largely in Algeria, then French territory), South Africa 1966 (SWAPO in Namibia), and Mauritania and Morocco 1975 (POLISARIO in Western Sahara). They keep their verdict `new`, with the flag in the reason.

**Post-independence continuations.** Malaya 1958, Laos 1959 and Sudan 1963 continue wars fought before independence, which are outside the panel. They are `new` for the state's government, with a note.

**New conflicts were the large majority of onsets before 1990.** The share of `new` falls steadily:

| Decade of the onset | 1940s | 1950s | 1960s | 1970s | 1980s | 1990s | 2000s | 2010s | 2020s |
|---|---|---|---|---|---|---|---|---|---|
| Share `new` | 0.86 | 0.79 | 0.77 | 0.81 | 0.78 | 0.68 | 0.55 | 0.49 | 0.27 |

Two things inflate the early share: UCDP's history starts in 1946, so a group active before then looks new (Iraq 1961 is a known case), and decolonisation created many states whose first conflict is necessarily new. The fall after 1990 is still clear: civil conflict has become a matter of the same conflicts coming back.

**What this gives the next test.** In feature years 1946–1989, with 4,636 at-risk country-years:
- 111 new armed conflicts (against 24 in the 2011–2024 evaluation years of notebook 09);
- 110 onsets after at least two years of peace, fought at home.

**Limits specific to these years.**
- There is no event data, so who carried the fighting and where it took place are judged from UCDP's conflict list and the history of each war.
- History before 1946 is missing: a group that fought before then looks new.
- Many conflicts are proxy wars of the Cold War. The spillover rule is applied strictly: support from a rival state is not enough, so most proxy conflicts stay `new`.
- One reviewer: the 24 *medium* verdicts should be checked against UCDP's conflict encyclopedia.

**Not done yet.** `cliodynamics.targets` reads only `onset_review.csv` and stays unchanged, because its fingerprint is logged. The next pre-registration will add a loader for both review files and define the target on the 1946–2025 panel.

