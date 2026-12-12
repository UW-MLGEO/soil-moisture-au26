# Background review: gaps and trends behind correcting gridded drydowns toward probes

Status: searches and reading done on 2026-12-10. Updated the same day after reading four user-supplied PDFs (Sinha et al. 2024, 2026; Araki et al. 2025; He et al. 2026). Written for the introduction and related-work sections of the MLGEO final report and for the presentation.

## Rules this review follows

- **Full text only.** Every paper cited as evidence below was read in full, or in the sections stated, from a full text: the published version, an accepted or submitted manuscript, or a preprint of the same paper. [papers.md](papers.md) gives the source of each. Papers known only from abstracts, snippets or citations in other papers are not used as evidence. They are listed in [pdf_needed.md](pdf_needed.md).
- **"None found" is a search result, not proof.** For each gap claim, the search section lists the databases and queries used.
- **Access bias.** Wiley/AGU, AMS and ESSOAr refused automated download (HTTP 403), and we did not try to work around that. AGU and AMS papers without a repository copy are therefore under-represented. The remaining ones are listed in `pdf_needed.md`. The user later supplied the four highest-priority papers as local PDFs (Sinha et al. 2024; Sinha et al. 2026; Araki et al. 2025; He et al. 2026). All four were read in full from extracted text. Figures could not be rendered, so their values come from the text and tables only. **Sinha et al. 2024 changes verdict 1 for SMAP L4 and the L4 part of verdict 2.**
- **Units.** Soil moisture is volumetric (m³ m⁻³). Timescales are in days. "Bias" is product minus reference.
- **Reference terms.**
  - "vs probes" means compared with in situ sensors. "vs SMAP" means compared with SMAP retrievals (L2/L3), not with L4.
  - τ is an exponential e-folding drydown timescale. "Memory" means an autocorrelation e-folding time unless stated otherwise.
  - q is the exponent of a power-law loss function, −dθ/dt ∝ ((θ − θ_w)/(θ* − θ_w))^q.

## Verdicts at a glance

| # | Claim | Verdict (as of 2026-12-10) |
|---|---|---|
| 1 | No study compares SMAP L4 or NLDAS-2 Noah drydowns with colocated probes | **Gap confirmed for NLDAS-2 Noah. Refuted for SMAP L4 surface**: Sinha et al. (2024, 2026) compare L4 v6 surface drydowns with ISMN probes event by event and correct them. **Still open for the L4 root zone (0–100 cm).** Model-vs-probe drydown comparisons also exist for other land models. |
| 2 | SMAP dries faster than probes and Noah right after rain | **Supported for SMAP retrievals vs probes** (three studies, consistent sign). **Supported for SMAP L4 v6 surface vs probes** (Sinha et al. 2024, 2026). SMAP faster than Noah: one study, vs SMAP only. **Models vs probes: no consistent sign.** |
| 3 | Products damp variability; bias depends on wetness; worst at SNOTEL, best at USCRN; fast variability worst | **Partly supported, with conflicts** on each part. "Best at USCRN" is weak. |
| 4 | Spatial averaging lengthens memory; point vs footprint representativeness | **Representativeness error: supported. "Averaging lengthens memory": contested.** The effect of averaging on drydown τ or q is untested. |
| 5 | Drydown lineage and values; products more convex than probes | **Lineage and τ values supported.** In situ q: Morgan et al. 2025, medians ≈ 0.85–1.08. SMAP L3 q: Araki et al. 2025, global median 1.76. **No paired product-vs-probe q comparison found.** The direction is supported only indirectly, across studies, and is partly contested. |
| 6 | ML predicts the state and scores whole series; no ML on a drydown target | **Gap confirmed for ML trained on a drydown target.** But a non-ML statistical correction of drydown parameters toward probes exists (Sinha et al. 2024, 2026). **Must be narrowed for evaluation**: one preprint (Nov 2026) scores a learned model's drydowns against probes. |
| 7 | Hybrids learn parameters, not the drying law; structure helps under spatial holdout | **Partly supported.** A few hybrids learn flux laws. The holdout advantage is shown for streamflow, not for soil moisture, and there is counterevidence. |
| 8 | CDF matching fixes distributions, not dynamics; SWI for root zone | **Supported**, but no paper tests drydown τ or q before and after rescaling of the series. Sinha et al. instead quantile-map the drydown parameters themselves. **SWI practice: supported.** |
| 9 | Spatial/block CV and area of applicability | **Supported, with a documented controversy** (blocked CV is pessimistic for interpolation). |
| 10 | CHIRPS point errors; ISMN probe quality and depth | **Supported as limitations.** Their effect on drydown windows or q is unquantified. |

---

## 1. Gap: product drydowns vs colocated probes

**Verdict.**
- **NLDAS-2 Noah:** gap confirmed as of 2026-12-10. He et al. (2026) cover GLDAS-2.1 Noah and NCEP-FNL Noah, not NLDAS-2 (see below).
- **SMAP L4 surface (0–5 cm):** gap **refuted**. Sinha et al. (2024) and Sinha et al. (2026) meet the counterexample criterion (details below). They compare L4 v6 surface drydowns with collocated ISMN probes event by event, and they correct the L4 drying rate.
- **SMAP L4 root zone (0–100 cm):** gap confirmed as of 2026-12-10. Both Sinha papers use the surface layer only. Sinha et al. (2024, Sect. 4, p. 10) name deeper layers as possible future work.
- **Other land models:** "no model-vs-probe drydown comparison exists" is false. Such comparisons exist for ORCHIDEE, JULES, ERA5-Land and Noah-MP. He et al. (2026) add median drydown curves of six reanalysis land models against USCRN.

**Counterexample criterion.** A study counts only if it computes an event-level drydown metric (τ, drying rate, loss function, post-rain decrement) from SPL4SMGP or NLDAS-2 Noah soil moisture and compares it with colocated probes.

**Studies that meet the criterion (SMAP L4 surface only):**

- **Sinha, Sharma, Marshall & Kim (2024, WRR, 10.1029/2022WR034019).**
  - **Data** (Sect. 2.2–2.3, pp. 3–4):
    - Product: SPL4SMGP **version 6**, **surface** layer, 3-hourly, 9 km.
    - Period: 31 March 2015 to 31 March 2020.
    - Probes: ISMN, shallowest sensor within 0–10 cm, ISMN flag "good". 525 stations in 20 networks worldwide.
    - One station per grid cell: where a cell holds several, the one with the highest mean correlation with L4 and ERA5-Land is kept. This choice uses the product being evaluated.
  - **Events** (Sect. 2.4, pp. 4–5):
    - Start after > 5 mm of rain in 24 h; end when 24 h rain exceeds 2 mm. The rain comes from **L4's own precipitation**.
    - At least 4 days long, with at least 20 observations.
    - L4 and probe events are kept only as pairs that overlap by at least 80% on average.
    - An exponential θ_f + (θ_0 − θ_f)e^(−kt) is fitted. Fits are kept if R² > 0.7 and k > 1/90 d⁻¹.
    - Result: 6,037 event pairs.
  - **Comparison** (Sect. 3.1, p. 7; Fig. 1b; Key Points, p. 1):
    - The median L4 drying rates on days 0–4 are "1.40, 1.31, 1.23, 1.17 and 1.11 times higher than the in‐situ drying rates".
    - "There is no noticeable difference in drying rates after 5 days."
    - The authors attribute this to measurement depth and point-vs-grid scale (Sect. 2.1, p. 2). L4 surface moisture is a model layer, not a retrieval, so the depth explanation is theirs and was not tested.
  - **Correction method: bivariate recursive filter** (Sect. 2.5, pp. 5–7).
    - It transforms each L4 event's (k, θ_0) jointly toward the probe distribution. Each pass does univariate quantile mapping, then a Cholesky-based covariance transform, following Cannon (2016). The passes repeat until a standardized distance converges.
    - θ_f is shifted by the same change as θ_0.
    - The corrected k is limited to 0–1.2 d⁻¹, and θ_0 may change by no more than 0.1.
    - **Target:** two exponential parameters per event, not the trajectory. The shape is fixed at exponential (q = 1).
    - **Training pairs** for each application cell: the n = 125 gauged cells nearest in (mean L4 soil moisture, mean daily precipitation) space. These are joined with all cells whose mean bias has the sign predicted by a distance-weighted kernel (variant T2).
  - **Evaluation design:** "LOOCV" over grid cells (Sect. 2.5, p. 5). Training cells are chosen by attribute distance, "not spatial closeness" (p. 6), so neighbouring cells can be in the training set. **This is not a spatially blocked holdout.**
  - **Metrics and results** (Sect. 3.1, pp. 7–8; Fig. 2b, Fig. 3a):
    - Metrics: mean MSE of k and θ_0 against the paired probe event, and median drying-rate ratios.
    - After the correction, the median L4/probe drying-rate ratios on days 0–4 are "1, 1, 0.99, 0.99, 0.98".
    - The 25th–75th percentile band of the corrected rates is narrower than the in situ band.
    - Correlation between fitted curves "slightly improved" (Fig. S2, not read).
  - **Covariates** (Sect. 3.2, p. 10): "no systematic relationships are found between differences in the parameters (Δk, Δθ0 …) and the covariates" (sand, clay, dryness index, NDVI; Fig. S4, not read). The method is therefore "lumped", with no covariates.
- **Sinha, Sharma & Marshall (2026, J. Hydrol., 10.1016/j.jhydrol.2026.135538).**
  - **Data:** the same L4 v6 surface product, period and event rules (Sect. 2.1–2.3, p. 3). 438 stations in 6 networks.
  - **Comparison** (Sect. 3.1, pp. 5–6, Fig. 4): the L4 median k exceeds the in situ median k at "85.1%, 83.3%, 100%, 71.4% and 68.4%" of grid cells for SCAN, SNOTEL, CTP_SMTMN, FMI & HOBE, and SMOSMANIA.
  - **Method** (Sect. 2.5, pp. 4–5): the same filter, then **reconstruction of the full series**.
    - Inside drydowns, each event is rebuilt from its corrected exponential, with L4's residuals rescaled.
    - Between drydowns, the series is shifted by the mean change at the adjoining event ends.
    - A variant predicts the sign of the mean bias by inverse-distance weighting of nearby stations: at least 10 stations within 300 km (Sect. 3.2, p. 8).
  - **Evaluation design** (Sect. 3.2, pp. 6–8):
    - Trained on SCAN and SNOTEL (CONUS). Applied to the CTP_SMTMN, FMI & HOBE and SMOSMANIA networks. This is a **network-level geographic transfer**.
    - Also scored on three CONUS/Alaska samples drawn from SCAN and SNOTEL. The paper does not say whether those stations were excluded from training.
  - **Metrics:** MSE of k and θ_0 (Table 1, p. 7); R, ubRMSE, RMSE and bias during drydowns (Table 2, p. 9) and over the full series (Table 3, p. 9).
  - **Results:**
    - k MSE falls in every validation set, e.g. CTP_SMTMN 0.132 → 0.090.
    - θ_0 MSE rises with the kernel variant for SMOSMANIA (0.006 → 0.010) and Alaska (0.023 → 0.027).
    - Drydown-period R rises slightly and ubRMSE falls, but RMSE and bias worsen for SMOSMANIA (RMSE 0.059 → 0.079).
    - **Full series:** the text says R and ubRMSE are maintained (p. 9). Table 3 shows R lower and ubRMSE higher in 5 of 6 sets, e.g. SMOSMANIA ubRMSE 0.051 → 0.068.

**What remains new for the project after Sinha et al.** (precise version):
1. **Target.** The project predicts the whole normalized Δs(t) trajectory of each drydown window, including its curvature. Sinha et al. map two parameters of an exponential (k, θ_0) and keep the exponential shape. Any difference in curvature between L4 and the probes is outside their model.
2. **Products and layers.**
   - NLDAS-2 Noah 0–10 cm: no event-scale probe comparison or correction was found.
   - The L4 0–100 cm root zone against 0–1 m probe profiles (see N4): Sinha et al. use the surface layer only.
   - L4 v008 rather than v6. L4 v8 ≈ v7 against probes (N6), but no drydown comparison exists for v7 or v8.
3. **Conditioning.** The project conditions on covariates (boosting, LSTM, and a parametric loss with learned parameters). Sinha's filter has no covariates: it picks training pairs only by mean L4 moisture and mean precipitation. Sinha et al. (2024) also report no systematic relation between the L4–probe Δk and sand, clay, dryness or NDVI. The project's covariate models are a direct test of that finding.
4. **Evaluation.**
   - The project uses 300 km spatial blocks and frozen held-out CONUS regions scored once, with trajectory metrics.
   - Sinha et al. use leave-one-cell-out with analogues in attribute space (2024) and a cross-network transfer (2026). **An out-of-region test of an L4 drydown correction is therefore not new in itself.** What is new is a spatially blocked design inside CONUS.
5. **Not new.** Pairing product and probe events (Sinha: ≥ 80% overlap), and the finding that L4 surface moisture dries faster than probes early in an event, are both prior work. The report should cite them and not claim them.

**Closest full-text studies that do not meet the criterion:**

- **He, Huang, Lu, Yang & Oki (2026, JGR-Atmospheres, 10.1029/2025JD046087).**
  - **Data** (Table 1, p. 8; Sect. 3, pp. 5–8):
    - Six reanalysis land models, aggregated to 36 km daily: GLDAS-2.2 CLSM (0–2 cm), **GLDAS-2.1 Noah (0–10 cm)**, MERRA-2 (0–5 cm), NCEP-FNL Noah (0–10 cm), ERA5 (0–10 cm) and JRA-55 (0–2 cm).
    - Reference: NNsm satellite soil moisture, plus 115 USCRN and 9 CERN stations.
    - Season and period: JJA, 2004–2018.
  - **NLDAS-2 is not evaluated.** "NLDAS" appears only as the framework behind the Princeton forcing used to estimate evaporative fraction (Sect. 3.2, p. 7).
  - **Method:** median drydown curves, with events detected by McColl-2017 increment rules and at least 3 observations (Sect. 2.3, p. 5). No τ or q is reported in the main text.
- **Shellito et al. (2018, HESS).** NLDAS-2 Noah 0–10 cm vs SMAP L3 enhanced 9 km over CONUS, 2015–2017, with 4.7 million paired drying rates (Sect. 2.2.3). There are no probes; the reference is SMAP.
- **Farmani et al. (2025, HESS).** An experimental Noah-MP forced by NLDAS-2 (not the NLDAS-2 Noah product).
  - Root-zone drydown τ_L vs ISMN at CONUS sites (Sect. 3.2, Fig. 8). The surface comparison is vs SMAP L3.
  - This is the strongest CONUS near-miss.
- **Dirmeyer et al. (2016, JHM).** Noah 2.7 (GLDAS-1, CFSR) and Catchment (MERRA-Land, MERRA) vs 19 US networks.
  - The metric is lagged-autocorrelation memory, not event drydowns.
  - Neither NLDAS-2 nor L4 is included.
- **Reichle et al. (2017a JHM; 2019 JAMES)** and **Koster et al. (2018 JHM)**: L4 or its Catchment model vs probes, but **qualitative only**.
  - Reichle et al. 2017a, Sect. 5a1, Little Washita: assimilation gives "generally faster dry-downs … a better match of the dry-downs indicated by the in situ measurements".
  - Reichle et al. 2019, Sect. 4.1.1, South Fork: v4 "better reflects the wetting and dry-down characteristics of the in situ measurements".
  - Koster et al. 2018, Sect. 3a1, one SCAN site: default Catchment "takes about a month to dry … whereas significant drydown for the in-situ measurements occurs within a week".
  - No τ, rate or loss function is computed in these, and they cover L4 only up to v4. Sinha et al. (above) cover v6, and nothing covers v7 or v8.
- **McColl et al. (2019, JHM)** and **He et al. (2023, Earth's Future).** Catchment Nature Run (McColl) and six reanalysis land models including GLDAS-Noah and NCEP Noah (He) vs **SMAP retrievals**. No probe comparison of τ_L.
- **Model-vs-probe event-τ comparisons for other models:**
  - Raoult et al. (2021, JHM): ORCHIDEE at 18 ISMN–FLUXNET sites.
  - Tso et al. (2023, JHM): JULES/CHESS vs COSMOS-UK.
  - Beninato et al. (2026, ISPRS Annals): ERA5-Land vs three Argentine sites.
- **Large official and independent L4 evaluations still use only point metrics** (R, RMSE, bias). Sinha et al. are the exception. Examples: Wang et al. (2026, ESSD), Ayres et al. (2024), Colliander et al. (2022), and the v7 assessment memo.

**Report-safe statement** (revised after reading Sinha et al. 2024, 2026 and He et al. 2026).
> SMAP L4 (version 6) surface soil moisture dries faster than collocated ISMN probes after rain. Median drying rates are 1.4 times the in situ rates at the start of a drydown and converge after about five days (6,037 event pairs at 525 stations, 2015–2020; Sinha et al., 2024). The L4 median recession coefficient exceeds the in situ one at 68–100% of grid cells in each of five networks (Sinha et al., 2026). Sinha et al. corrected the exponential recession coefficient and initial wetness of L4 surface drydowns by bivariate quantile mapping, evaluated by leave-one-cell-out and cross-network transfer. Event-scale comparisons of land-model drydowns with in situ sensors also exist for ORCHIDEE, JULES, ERA5-Land, Noah-MP and several reanalysis land models (Raoult et al., 2021; Tso et al., 2023; Beninato et al., 2026; Farmani et al., 2025; He et al., 2026). We found none for NLDAS-2 Noah, which has been compared only with SMAP retrievals (Shellito et al., 2018), and none for the L4 root zone. We extend this work to NLDAS-2 Noah and the L4 0–1 m root zone. We predict the whole normalized drydown trajectory rather than two exponential parameters, condition the correction on covariates, and test it with 300 km spatial blocks and held-out CONUS regions.

Do **not** write "no study has compared SMAP L4 drydowns with probes" or "the first correction of L4 drying rates".

**Search record** (all 2026-12-10):
- **Forward citations** (Semantic Scholar Graph API) of Shellito 2016, Shellito 2018, McColl 2017, McColl 2019, Raoult 2021, He 2023, Dirmeyer 2016, Tso 2023 and Farmani 2025. 463 unique citing titles were screened by title.
- **WebSearch:**
  - `SMAP Level 4 SPL4SMGP drydown timescale in situ comparison`
  - `NLDAS-2 Noah soil moisture drydown e-folding timescale compared with in situ SCAN USCRN`
  - `ERA5-Land soil moisture drydown timescale in situ ISMN comparison faster slower`
  - Title-specific searches for the near-misses.
- **OpenAlex:** open-access locations for about 30 candidate DOIs.

Candidates since read from the user-supplied PDFs:
- Sinha et al. 2024 and 2026 overturn the verdict for the L4 surface layer.
- He et al. 2026 does not include NLDAS-2, so the NLDAS-2 Noah verdict stands. The source of the earlier search snippet that mentioned NLDAS-2 Noah drydowns remains unidentified.

Candidate that could still overturn the verdict but could not be read: Rahmati et al. 2024 (Rev. Geophys. memory review).

Limits of the search:
- Titles were screened, not full texts.
- Google Scholar and Chinese-language literature were not searched.

## 2. Trend: SMAP dries faster than probes and Noah after rain; models vs probes

**Verdict.**
- **SMAP retrievals vs probes:** supported and consistent. Every full-text paired study found shorter satellite τ.
- **SMAP L4 v6 surface vs probes:** supported. L4 dries faster in the first ~5 days (Sinha et al. 2024, 2026; table below). This **reverses** the slower drying seen in earlier Catchment and L4 site examples (Koster et al. 2018; Reichle et al. 2017a; model table below).
- **SMAP vs Noah:** supported by one CONUS study, against SMAP, for the first days only.
- **Models vs probes:** no consistent sign. The sign depends on the model, the metric, the depth and the event length.

**SMAP L4 vs probes (event-paired):**

| Study | Data | Result |
|---|---|---|
| Sinha et al. 2024 | L4 v6 surface, 525 ISMN stations (0–10 cm), 2015–2020, 6,037 event pairs | Median L4 drying rate 1.40, 1.31, 1.23, 1.17 and 1.11 × in situ on days 0–4; no noticeable difference after 5 days (Sect. 3.1, p. 7). |
| Sinha et al. 2026 | L4 v6 surface, 438 stations in 6 networks | L4 median k > in situ median k at 85.1% (SCAN), 83.3% (SNOTEL), 100% (CTP_SMTMN), 71.4% (FMI & HOBE) and 68.4% (SMOSMANIA) of cells (Sect. 3.1, pp. 5–6). |

How the early and late L4 results fit together is our inference: L4 v4 changed the recharge parameter and widened the surface dynamic range (Reichle et al. 2019, Sect. 2.2.2). No study has tested this link. No drydown comparison exists for v7 or v8.

**Satellite vs probes (all faster):**

| Study | Data | Result |
|---|---|---|
| Shellito et al. 2016 | SMAP L2 v3, 17 core sites, network-averaged 5 cm probes, 63 events | Median τ 4.08 vs 7.33 d ("44% smaller"; Table 1, p. 8072). Drydown amplitude 35% greater. Day 1–6 drying rates "1.6, 2.7, 2.4, 2.1, 1.7, and 1.6 times greater", "no apparent difference … after day 6" (Sect. 3.2, Fig. 3). Restricting probes to SMAP overpass times did not change τ (7.30 d). The authors attribute the difference to sensing depth. |
| Dong S. et al. 2026 | SMAP L3, Tibetan Plateau, 83 events | Median τ 4.41 vs 10.17 d, "a 56.6% reduction" (Sect. 3.2, Table 2). SMAP rates on days 1 and 2 "~150% and ~60% higher". |
| Jiang et al. 2025 | NEON 6 cm probes vs SMAP L-band and AMSR2 C-band brightness temperatures | τ bias −5.1 to −7.3 d; 71–79% of events below the 1:1 line; event-level R only 0.01–0.19 (Sect. 4.1). |

Jiang et al. 2025 also find SMAP soil-moisture τ (3.98 d) **shorter than the τ of its own L-band brightness temperature** (4.65 d) (Sect. 4.3). Their conclusion is that sensing depth is "not the sole reason". The authors label the retrieval wet-bias mechanism they propose "a bold conjecture".

**SMAP vs Noah (Shellito et al. 2018):** "Directly following precipitation, drying rates are higher based on SMAP data than simulated by Noah, by a factor of 2 (Fig. 6b). However, SMAP drying rates decrease more quickly through time. After about 10 days, Noah drying rates are equal to or slightly faster" (Sect. 3, p. 1655). Noah's drying is "more linear" (Sect. 3.1). Two caveats:
- The conclusions give the crossover as 8 days, the results as about 10 days.
- Because SMAP itself dries about 2× faster than probes (Shellito 2016), this study does not establish the sign of Noah vs probes.

**Models vs probes (mixed):**

| Model (layer) | Reference | Metric | Direction relative to probes | Source |
|---|---|---|---|---|
| Catchment, default (pre-L4 v4), 0–5 cm | 1 SCAN probe, TX | Visual drydown | Slower ("about a month" vs "within a week") | Koster et al. 2018, Sect. 3a1 |
| Catchment (MERRA era) | 4 USDA-ARS watershed averages | Visual | Slower (in situ shows "more rapid dry down after each event") | Draper & Reichle 2015, Sect. 3.1 |
| L4 open loop vs L4 v2 | Little Washita core site | Visual | Open loop slower; assimilation speeds dry-downs toward in situ | Reichle et al. 2017a, Sect. 5a1 |
| NLDAS-2 Noah 0–10 cm | ARM sites, Southern Great Plains | Time series | Slower ("a slow drying rate") | Jiang et al. 2020 |
| Catchment configurations, JJA surface | 19 US networks | Autocorrelation memory | Longer (positive memory bias) | Dirmeyer et al. 2016, Sect. 6, Fig. 6 |
| Noah 2.7 and CLM4, JJA surface | 19 US networks | Autocorrelation memory | Shorter | Dirmeyer et al. 2016 |
| ORCHIDEE, 0–0.2 m | 18 ISMN sites, 293 events | Event τ | Mixed: median 5.95 vs 6.56 d; model faster in 60% of spells < 20 d, slower in 78% of spells > 20 d; 54% of points above the 1:1 line | Raoult et al. 2021, Sect. 4b, Table 3 |
| JULES/CHESS, 1 km | COSMOS-UK (cosmic-ray, not point probes) | Event τ | Faster (COSMOS τ greater; slope 0.71, 330 pairs) | Tso et al. 2023, Sect. 3, Table 4 |
| Noah-MP (Clapp–Hornberger), root zone | ISMN, top 1 m averaged | τ_L | Faster: dry regions 19 vs 23 d; wet regions 9.8 vs 18 d | Farmani et al. 2025, Sect. 3.2, Fig. 8 |
| ERA5-Land, 0–7 / 7–28 / 28–100 cm | 3 Pampas sites | Event τ (events ≥ 9 d) | Equal at the top (4 vs 4 d; 6.5 vs 6 d); slower at depth (~17 vs ~10 d) | Beninato et al. 2026, Sect. 5.2 |
| Six reanalysis land models (GLDAS-2.2 CLSM, GLDAS-2.1 Noah, MERRA-2, NCEP-FNL Noah, ERA5, JRA-55), multi-model median, surface layers 0–2 to 0–10 cm, JJA 2004–2018 | 115 USCRN stations (and the NNsm satellite product) | Median drydown curve | Slower ("wetter SM PDFs and slower drydown rates compared to both in situ and satellite observations", in all three sand classes). ERA5 and JRA-55 dry faster. Per-model text for GLDAS-Noah is not given. | He et al. 2026, Sect. 4.3, pp. 16–17, Figs. 9–10 |

Notes on the table:
- Tso et al. 2023: the abstract states the opposite direction ("a bias of lower τ for COSMOS"). We follow the body text and Table 4.
- Against **SMAP**, by contrast, models are consistently too slow in the water-limited stage. He et al. (2023, Sect. 4.2) find τ_L overestimated by all six reanalysis land models, and GLDAS-Noah, NCEP-FNL Noah and ERA5 more than double. McColl et al. (2019, Sect. 3a) find the same for Catchment.
- He et al. 2026 has an internal sign conflict about energy partitioning, though not about drying. The abstract and conclusions say all data sets "overestimate the degree of water limitation". At the station locations, Sect. 4.1–4.2 (pp. 8–11) says the models simulate "stronger energy limitation". The authors attribute the contrast to scale (p. 9). Their drydown finding (multi-model median slower than USCRN) is stated consistently.

**Report-safe statement** (revised).
> Every full-text study we found that pairs satellite retrievals with in situ probes reports faster satellite drying after rain, with τ shorter by roughly 40–60% (Shellito et al., 2016; Jiang et al., 2025; Dong et al., 2026). SMAP L4 version 6 surface soil moisture also dries faster than probes, by a factor of about 1.4 at the start of a drydown, converging after about five days (Sinha et al., 2024, 2026). Earlier Catchment configurations had dried more slowly than probes at individual sites (Koster et al., 2018; Reichle et al., 2017). Land models dry more slowly than SMAP retrievals (Shellito et al., 2018; He et al., 2023). Against probes, their drydowns are faster for some models and slower for others (Dirmeyer et al., 2016; Raoult et al., 2021; Farmani et al., 2025). A multi-model median of six reanalysis land models dries more slowly than USCRN probes (He et al., 2026).

Conflicting or open:
- SMOS vs probes (Rondinelli et al. 2015) could not be read.
- L4 v7/v8 vs probes, and the L4 root zone vs probes, have no published drydown comparison as far as we found.
- NLDAS-2 Noah vs probes: only time-series evidence ("a slow drying rate" at ARM sites; Jiang et al. 2020).

## 3. Trend: damping, wetness-dependent bias, network ranking, fast variability

**Verdict: partly supported. Each sub-claim has a conflict.**

**3a. Products damp probe variability: supported, with qualifications.**
- Ford & Quiring (2019) report a mean daily-anomaly SD difference vs probes of about −0.007 for Noah 0–10 cm and −0.012 for L4 0–5 cm (figure-read, Fig. 4). Their text says products "tend to underestimate daily θa variability".
- Dirmeyer et al. (2016) report a JJA daily SD bias of −0.005 for Noah 2.7 (GLDAS) and −0.014 for Catchment (MERRA-Land), against a probe SD of about 0.017 (figure-read, Fig. 5). CLM4 is too variable.
- Reichle et al. (2017a) find that at South Fork, L4 does "not capture the larger dynamic range".
- Núñez-Ibarra et al. (2026, Chile, L4 v7) find root-zone storm amplitudes underestimated by all products: 0.007–0.015 vs 0.020–0.045.
- **Conflicts:**
  - Xia et al. (2014) find the NLDAS-2 models "higher than observed" in temporal variability at the Oklahoma Mesonet. Dirmeyer et al. (2016) show that heat-dissipation networks such as the Oklahoma Mesonet have low day-to-day variability.
  - Reichle et al. (2019, p. 3117) find L4 v4 surface SD across core sites of 0.055 vs 0.053 in situ (v3 was 0.048).
  - No full text gives a variability ratio for L4 v7/v8 or NLDAS-2 against single CONUS probes.

**3b. Bias depends on wetness: partly supported, only across sites or regions.**
- Xia et al. (2014) find NLDAS-2 too wet in the drier Great Plains, Northwest and Southwest, and too dry in the Midwest and Oklahoma.
- Jiang et al. (2020, Southern Great Plains, NLDAS-2 Noah) find the model too wet in dry spells and too dry after rain.
- Zhang et al. (2017, NW China, not CONUS) find L4 at +0.057 at the driest sites and −0.113 at the wettest.
- For L4, **the sign of the surface bias depends on the validation set**:
  - Core sites: +0.046 (v2), +0.029 (v4), about +0.025 (v7).
  - NEON: −0.036 (v7; Ayres et al. 2024, Table IV).
  - Chile: −25% (Núñez-Ibarra et al. 2026).
- No paper shows within-series wetness-dependent bias against probes.

**3c. Worst at SNOTEL, best at USCRN: contested or weak.**
- In favour:
  - Tavakol et al. (2019) rank correlation USCRN > SCAN > SNOTEL. Their worst network, though, is the West Texas Mesonet, and USCRN has the largest share of stations with no significant correlation (14%).
  - Ford & Quiring (2019) find SNOTEL daily-anomaly R² of about 0.04 (figure-read), but have no USCRN.
- Against:
  - Dirmeyer et al. (2016) find similar Noah biases at SNOTEL and USCRN.
  - Reichle et al. (2017a) find L4 ubRMSE lowest in "dry and mountainous areas in the western United States".
  - Official L4 validation uses no SNOTEL sites.

**3d. Fast (sub-monthly) variability is captured worst: supported for correlation, contested elsewhere.**
- Beck et al. (2021) find high-frequency R below low-frequency R for every product: L4 v4 0.52 vs 0.79; GLDAS-Noah 0.44 vs 0.63 (figure-read, Fig. 4).
- Xia et al. (2014) find daily anomaly correlation below monthly in Oklahoma (0.77 vs 0.86).
- Against:
  - Jiang et al. (2020) find NLDAS-2 sub-35-day anomaly R (0.75) about equal to raw R (0.74), with errors mainly in the seasonal part.
  - At L4 core sites, anomaly R is at or above raw R (Reichle et al. 2019, 2021).
- Probe noise and representativeness errors are concentrated at ≤ 2–4 days (Molero et al. 2018). Part of the low fast-band skill reflects the reference, not the product.

**Report-safe statement.**
> Against most dielectric probe networks, gridded land-model products and SMAP L4 show less day-to-day variability than probes, by about 0.01 m³ m⁻³ in daily-anomaly SD (Ford and Quiring, 2019; Dirmeyer et al., 2016). Correlation with probes is lower at sub-monthly than at seasonal timescales (Beck et al., 2021). These patterns are not universal: they depend on sensor type, product version and network. For L4, even the sign of the surface bias depends on the validation set (Reichle et al., 2019; Ayres et al., 2024).

## 4. Trend: spatial averaging and point-vs-footprint representativeness

**Verdict.**
- That a single probe has a large representativeness error against a 9–12 km cell is supported.
- That averaging lengthens memory is **contested**.
- Whether averaging changes drydown τ, q or amplitude is a **gap confirmed** as of 2026-12-10.

**Representativeness error:**
- Crow et al. (2012, Rev. Geophys.): within-extent spatial SD grows from 0.029 to 0.071 m³ m⁻³ as the extent grows from 2.5 m to 50 km.
- Miralles et al. (2010): triple collocation with NLDAS-forced Noah estimates the point sampling error.
- Brocca et al. (2012): a random site explains about 79–81% of the variance of the areal mean.
- Teuling et al. (2006): point-vs-mean slopes differ from 1 in the root zone.
- Gruber et al. (2020): representativeness errors "can easily exceed" sensor calibration error.
- Molero et al. (2018): probes represent the footprint worst at about 2–4 days or less.

**Averaging and memory (Dirmeyer et al. 2016, the only direct test found):**
- Memory computed from mean autocorrelation rises by +14% to about +200% when stations are averaged.
- But the conclusions say aggregation "has little effect on the standard deviation, but does change estimates of memory in nonsystematic ways".
- Network-averaged probes still dry about 2× slower than SMAP (Shellito 2016; Dong 2026), so averaging probes does not close the satellite–probe gap.
- Theory (Crow & Wood 2002): sub-grid heterogeneity changes the cell-average flux–moisture relation. The direction of any effect on q has not been established.

**Report-safe statement.**
> A single probe is an imperfect proxy for a 9–12 km cell, with substantial random representativeness error at daily to few-day timescales (Crow et al., 2012; Molero et al., 2018). The one direct test found that averaging co-located probes changed memory non-systematically and SD little (Dirmeyer et al., 2016). Whether cell averaging changes drydown timescale or shape is, as far as we found, untested.

**Search record (4b):** OpenAlex query `soil moisture memory spatial aggregation`, 15 of 9,050 hits screened. Further WebSearch and OpenAlex queries on "upscaling drydown", "spatial aggregation drydown timescale" and "scale dependence soil moisture memory" found only off-target or inaccessible items: Rahmati 2024, Famiglietti 2008 and Entin 2000 are in `pdf_needed.md`.

## 5. Drydown characterization lineage and values; product vs probe q

**Verdict.**
- The lineage and τ values are supported.
- In situ q values are supported by one study (Morgan et al. 2025). Satellite q values are supported by one study (Araki et al. 2025, SMAP L3).
- **A direct, paired product-vs-probe q comparison is a gap confirmed** as of 2026-12-10. None of the four newly read papers fits q or any curvature parameter to both a product and probes. Sinha et al. fix q = 1 (exponential). He et al. 2026 report median curves only. Araki et al. use no probes.
- The project's direction (product q > probe q) is supported only indirectly. The evidence is cross-study (SMAP L3 median 1.76 vs in situ medians 0.85–1.08) and from rate ratios against SMAP retrievals and L4. It is partly contested for Noah.
- The project's absolute probe q is well below the one published in situ dataset.

**Lineage, from full texts:**
- **Exponential τ.** McColl et al. (2017, GRL) use SMAP L3, 2015–16, thinned to one observation per 3 days, with no rain data.
  - Global τ is "highly (positively) skewed, with a mode of τ = 3 days".
  - Western US: "a few days". Central and eastern US: about 10 days.
  - τ decreases with sand fraction and aridity (Sect. 3, Figs. 2–3).
- **Non-parametric and piecewise loss functions.**
  - Koster et al. (2017) fit a monotone piecewise-linear L(W) per cell, evaluated against later SMAP data only.
  - Akbar et al. (2018a) use the conditional mean of negative increments with six piecewise-linear forms. The CONUS Stage-II timescale is "approximately 3 days in hyperarid regions of the Southwest to 7 days in the more humid areas of the eastern United States" (Sect. 4b).
  - Akbar et al. (2018b) use a LOWESS loss function. The median storage depth Δz is 135 mm.
  - Dong J. et al. (2023) detect events without precipitation and use piecewise forms. Stage III is omitted because its rates fall below SMAP retrieval error.
  - None of these estimates a curvature exponent.
- **Power-law exponent q.** Morgan et al. (2025, Nat. Ecol. Evol.) fit −Δz dθ/dt = ET_max((θ − θ_w)/(θ* − θ_w))^q to ISMN probes.
  - Scope: 26,747 events at 1,268 stations, depths to 50 cm, daily data, θ_w fixed at the record minimum.
  - Medians: **q = 0.85 in grasslands** (95% CI 0.83–0.87, n = 11,252), **1.01 in savannahs**, **1.08 in woodlands and forests** (Results, Fig. 3).
  - q is lower in the driest precipitation bin (0.75) than in the wettest (1.27).
  - Binned medians span about 0.3 to more than 5 across aridity and LAI bins (Fig. 4).
  - The authors note that "in prior estimations q has been implicitly assumed to be 1".
- **Araki et al. (2025, GRL), the SMAP-based q paper** (read in full).
  - **Data** (Sect. 3, p. 5; Data Availability, p. 10):
    - SMAP **L3** radiometer retrievals (SPL3SMP v8), 36 km, top 5 cm, 1 April 2015 to 31 March 2022. Not L4.
    - Rain comes from SPL4SMGP v7 and is used only to end events. No probes.
  - **Model** (Sect. 2, pp. 2–5): the same loss form as Morgan et al., −Δz dθ/dt = ET_max((θ − θ_wp)/(θ* − θ_wp))^q.
    - It is fitted piecewise with a Stage-I segment, by nonlinear least squares.
    - The fitted parameters are ET_max, θ*, θ_0 and q. θ_wp is fitted only in the τ-based linear model. The main text does not say how θ_wp is set for the nonlinear model; that is in Text S3, which was not read.
  - **Events** (Sect. 2.3, p. 5):
    - Start when the preceding increase exceeds 0.04 m³ m⁻³.
    - End at an increase above 5% of the historical range, or at rain > 2 mm.
    - Fits are kept if R² > 0.8. Events covering < 20% of the historical range are dropped.
  - **Values** (Sect. 4.1, p. 7, Fig. 3a): "The median and average global q̂ values are 1.76 and 1.97, respectively, and the distribution is positively skewed." q > 1 (a convex loss function, decelerating drydowns) dominates globally.
  - **Caveats in the paper:**
    - "the q̂ value significantly (p < 0.05) deviates from 1 only less than 10% of the events" (p. 8). The authors suggest extending the method to "high‐frequency in‐situ soil moisture observations" (p. 8).
    - The nonlinear model beats the τ-based linear model on R² in 59.8% of events and 71.8% of grids. Against the linear loss model it wins on AIC in only 43.3% of events and 35.3% of grids (Sect. 4.1, p. 6).
    - Fit performance declines over the U.S. Great Plains (p. 6).
    - p. 7 once labels q̂ < 1 "convex" and q̂ > 1 "concave". This is the reverse of the paper's usage everywhere else (q > 1 convex), and we follow the majority usage.
  - **Controls** (Sect. 4.2, p. 8): q̂ correlates very weakly with aridity (ρ = 0.04) and sand fraction (ρ = 0.01). It differs by vegetation class (grassland < cropland < open shrubland < woody savanna and savanna).
  - Araki et al. and Morgan et al. come from the same group (Araki, Morgan and Caylor are authors of both), but they use different data and event rules.

**τ by data type (days):**
- SMAP retrievals: about 3–7 (see above). He et al. (2023) give SMAP τ_L medians of about 6 (humid) and 6.5 (dry).
- Probes at about 5 cm:
  - 7.33 (Shellito 2016, core-site networks)
  - 10.17 (Dong 2026, Tibetan Plateau)
  - 6.56 (Raoult 2021, 0–0.2 m)
- Probe τ increases with depth (Dong 2026, Fig. 8; Raoult 2021, not significant).
- Reanalysis land models: τ_L more than double SMAP's for GLDAS-Noah, NCEP Noah and ERA5 (He 2023).

**Product vs probe curvature (q):**
- *Cross-study, not paired:* the SMAP L3 global median q is 1.76 (Araki 2025), above the in situ medians of 0.85–1.08 (Morgan 2025). The sites and event rules differ, and Araki's q differs significantly from 1 in fewer than 10% of events. This is consistent in direction with the project's development data (product q 1.6–2.7 vs probe q 0.3–0.6), but it is not a test.
- *Indirect support for products being more front-loaded, i.e. more decelerating, than probes:*
  - SMAP drying rates are 1.6–2.7× the probe rates on days 1–6 and equal afterwards (Shellito 2016).
  - Day-1 and day-2 rates are about 150% and 60% higher than probes (Dong 2026).
  - **SMAP L4 v6 surface:** the median rate ratio falls from 1.40 on day 0 to 1.11 on day 4 and is about 1 after day 5 (Sinha 2024, Sect. 3.1). A rate excess that decays over time is what a more convex L4 curve would produce. Sinha et al. fit only exponentials, though, and the same pattern could also come from a larger k with the same shape. They do not report curvature.
- *Partial support for land models (our inference, not stated by the authors):* models have shorter τ_S and longer τ_L than SMAP (He 2023; McColl 2019), and ORCHIDEE is faster than probes in short spells and slower in long ones (Raoult 2021). A single power-law fit would read both patterns as higher q.
- *Against, for Noah:* Shellito et al. (2018) find NLDAS-2 Noah drying "more linear" than SMAP's, and slower early with persistent nonzero rates. Relative to SMAP, then, Noah is *less* front-loaded. Its curvature relative to probes is not established.
- *Magnitude conflict:*
  - The project's development data give probe q ≈ 0.3–0.6. Morgan et al. report in situ medians of about 0.85–1.08.
  - The definitions differ. The project uses per-series 1st–99th percentile normalization with s_w = 0 at the 1st percentile; Morgan uses θ with fitted θ* and θ_w at the record minimum. Morgan also pools depths to 50 cm and selects events differently.
- *Sensitivity:* no full-text paper tests how q depends on the θ_w (s_w) choice. Two relevant results:
  - τ is invariant to linear rescaling if the floor parameter can absorb the offset (Raoult 2021, Sect. 3c, Eqs. 4–7).
  - Autocorrelated errors inflate τ_L (McColl 2019, Sect. 3b).
- *Our own analytic note, not from the literature:* if a series' event floor lies above the assumed s_w, a linear loss appears as q > 1. A constant-rate early segment inside the window pushes the fitted q below 1. Both could differ systematically between products and probes. This should be tested with event-specific floors before the report calls probe drydowns concave.

**Event-detection conventions differ widely** and affect τ and q:
- No rain data, increment thresholds only: McColl 2017, McColl 2019, He 2023.
- Rain threshold of 1 mm per interval: Akbar 2018a.
- Start after ≥ 5 mm / 24 h, end at > 2 mm: Shellito 2016.
- Rate rule: Morgan 2025 starts an event when the decline is "less than −0.5 mm d⁻¹ for at least 6 consecutive days" and ends it when dθ/dt > −0.5 mm d⁻¹ (Methods).
- Increment start, increment or rain end (> 2 mm): Araki 2025.
- Paired product–probe events (≥ 80% overlap), product rain > 5 mm start and > 2 mm end, ≥ 4 days: Sinha 2024, 2026.

**Report-safe statement.**
> Drydown analyses have moved from a single exponential timescale (McColl et al., 2017) through piecewise and non-parametric loss functions (Koster et al., 2017; Akbar et al., 2018) to a power-law loss with shape exponent q. Its in situ medians lie near 1, from 0.85 in grasslands to 1.08 in woodlands (Morgan et al., 2025). For SMAP Level-3 retrievals the global median is 1.76, although q differs significantly from 1 in fewer than 10% of events (Araki et al., 2025). We found no published study that fits q to gridded products and colocated probes. SMAP retrievals and SMAP L4 surface soil moisture both dry faster than probes in the first days after rain and at similar rates later (Shellito et al., 2016; Dong et al., 2026; Sinha et al., 2024). This is consistent in direction with more convex product drydowns, but curvature has not been compared for SMAP L4 or NLDAS-2 Noah.

**Search record (5b, product-vs-probe q):**
- **WebSearch** (extended mode):
  - `nonlinear soil moisture drydown exponent q SMAP versus in situ comparison loss function`
  - `soil moisture loss function land surface model versus in situ observations drydown curvature … Noah OR Catchment OR NLDAS`
  - `soil moisture drydown "convex" "concave" loss function in situ probes nonlinear exponent sensitivity wilting point sampling frequency noise`
  - `nonlinear drydown parameter q reanalysis land surface model ERA5-Land OR "SMAP L4" OR GLDAS … in situ 2025 2026`
  - `ISMN in situ soil moisture drydown nonlinear loss function exponent depth sensitivity 2026`
- **Forward citations:** OpenAlex forward citations of Araki 2025 (10 works) and Morgan 2025 (33 works); Semantic Scholar forward citations of Araki 2025 (6).
- **Result:** no study found that compares product and probe q. Araki 2025, Sinha 2024, Sinha 2026 and He 2026 have since been read in full. None of them compares q or curvature between a product and probes.

## 6. Gap: ML for soil moisture targets the state, not the drydown

**Verdict.**
- **Gap confirmed** (as of 2026-12-10) for *training* ML on a drydown target (τ, q, dθ/dt, L(θ), Δθ after rain).
- **Narrowed for non-ML correction.** A statistical correction trained on drydown parameters already exists. Sinha et al. (2024, 2026) quantile-map each L4 event's exponential (k, θ_0) toward paired probe events (Section 1). It is not machine learning and uses no covariates. So the gap is "no *learned, covariate-conditioned* model of drydown correction", not "no correction trained on drydowns".
- **Narrowed for evaluation.** One peer-reviewed paper scores an ML model on drydown periods, but with a state metric. One preprint scores a learned model's drydown timescales against probes.
- Do not write that "no ML model has been evaluated on drydowns".

**State-targeted ML read in full, all scored with whole-series metrics:**
- **Fang et al. 2017** (arXiv version)
  - Setup: LSTM with SMAP L3 as target and Noah output as input.
  - Metrics: bias, RMSE and R against SMAP.
  - The only drydown content is the remark that "rain events … and their recessions are well captured" (Sect. 3.2).
  - Under regional holdout, the LSTM "is no longer able to correct the bias" when training regions do not span the target regime (combination C4).
- **O & Orth 2021**
  - Setup: in situ-trained LSTM.
  - Metrics: NRMSE, bias, R and 35-day anomaly R.
  - The output "exhibits smaller variability with larger minimum and smaller maximum values" (Technical Validation, Fig. 5b). That is, the LSTM compresses the extremes.
- **Liu et al. 2022**
  - Setup: an LSTM correcting toward in situ data.
  - Results: median R 0.901 and RMSE 0.034 vs USCRN, with random site-group CV.
- **Wang et al. 2024:** per-site models with a temporal split, scored by R² and RMSE.
- **Xie et al. 2025:** LSTM correction of ASCAT, ESA-CCI and SMAP toward in situ data, scored by R, RMSE, ubRMSE, bias and SD.

**Near-exceptions:**
- **Fu et al. (2024, Nat. Commun.).** A random forest attributes a *map* of θ_crit, a threshold derived from drydowns, to 11 static predictors (out-of-bag R² 0.74).
  - This is attribution of a threshold, not prediction of drying rates.
  - Its out-of-bag validation is not spatially blocked.
- **Zhao et al. (2026, HESS).** An evaporative-fraction LSTM is scored separately on drydown periods: median NSE 0.55 with the time split, 0.53 leave-one-site-out (Sect. 4.1). The target is EF, and the metric is NSE on the state.
- **Li S. et al. (2026, arXiv:2611.28963, not peer reviewed).** A learned land-water "world model" is evaluated against 28 USCRN and SCAN probes in the Southern Great Plains (Suppl. S12).
  - "On 274 drydowns, the model dries at the probes' rate on average (median ratio of e-folding times 0.96 ± 0.14 over seeds), but it does not rank events or stations (rank correlation 0.00–0.01 over events and −0.33 to −0.40 over stations): it dries fastest in the semi-arid west, where the probes dry slowest."
  - Its state skill, median R 0.82, is above SMAP L4's 0.79.
  - This is direct, preprint-level support for the project's premise that state skill does not imply correct drydowns.

**Report-safe statement.**
> Machine-learning soil-moisture models, including those that correct satellite or model products toward probes, are trained on the soil-moisture state and scored with whole-series metrics (Fang et al., 2017; O and Orth, 2021; Liu et al., 2022; Wang et al., 2024). The one drydown-targeted correction we found is statistical rather than learned. It quantile-maps the exponential recession coefficient and initial wetness of SMAP L4 drydowns toward probe drydowns, without covariates (Sinha et al., 2024, 2026). We found no study that trains a machine-learning model on a drydown target. The nearest are a random-forest attribution of a drydown-derived stress threshold (Fu et al., 2024), an evaporative-fraction LSTM scored separately on drydown periods (Zhao et al., 2026), and a preprint showing that a learned land-water model with state skill above SMAP L4 matches the mean probe drying rate but has no skill in ranking drydowns across stations (Li et al., 2026, preprint).

**Search record** (all 2026-12-10):
- **WebSearch** (11 queries), including:
  - `machine learning soil moisture drydown prediction`
  - `"LSTM" "drydown" soil moisture`
  - `"deep learning" "soil moisture" "dry-down" evaluation recession`
  - `"random forest" "soil moisture loss" rate in situ`
  - `"neural network" "drying rate" soil moisture loss function learned data-driven`
  - `"soil moisture" "recession" "machine learning" timescale prediction drydown tau`
  - `machine learning bias correction SMAP soil moisture toward in situ random forest CONUS`
  - `"drydown" "XGBoost" OR "gradient boosting" soil moisture timescale drivers`
- **OpenAlex search, 2015–2026** (9 queries, top 25 hits each), including:
  - `machine learning soil moisture drydown`
  - `neural network soil moisture drydown`
  - `deep learning soil moisture dry-down`
  - `LSTM drydown`
  - `soil moisture recession machine learning`
  - `event-based evaluation soil moisture deep learning`
  - `machine learning soil moisture loss function`
- **Forward citations** (Semantic Scholar): Fang 2017 (296 of about 397 citers returned), O & Orth 2021 (208), Fu 2024 (261) and Araki 2025 (6). 740 unique titles were screened by keyword.
- **Failed searches:** the Semantic Scholar search API returned HTTP 429 (rate limited), so this is a failed search, not a null result.
- **Candidates not read** (`pdf_needed.md`):
  - Wei et al. 2024 (PhyFill, RSE), reported to put dry-down monotonicity penalties in a deep-learning loss.
  - Fang & Shen 2020.
  - Li L. et al. 2022.
  - A USDA ARS project plan proposing random forests on loss rates was found. It is a plan, not a publication.

## 7. Trend: hybrid and differentiable models

**Verdict.** Partly supported, with two qualifications.

**What hybrids learn.** Most differentiable hybrids learn parameters of a fixed model:
- Tsai et al. 2021: VIC parameters.
- Feng et al. 2022, 2023: HBV parameters, some time-varying.
- Ahmad et al. 2025: Noah-MP parameters.

A minority learn flux or stress laws:
- Kraft et al. 2022: the H2M evaporative fraction declines with cumulative water deficit, "rather gradual as opposed to an idealized piecewise function".
- Höge et al. 2022: neural-ODE storage–discharge and ET laws.
- Koppa et al. 2022: a transpiration-stress function inside GLEAM.
- Xi et al. 2025, 2026: a learned residual drainage term.

None learns a soil-moisture loss law from soil-moisture data and validates it on drydowns. The HBV evaporation law in Feng et al. (2023, App. A), E_a = min{[S/(θ_FC·θ_LP)]^γ, 1}·E_p with a learnable γ, is the closest structural analogue to the project's q.

**Does structure help out of region?**

- **Streamflow: yes** (Feng et al. 2023, regional holdout, Maurer forcing).

  | Metric | LSTM | δ(β_t, γ_t) |
  |---|---|---|
  | NSE | 0.55 | 0.59 |
  | KGE | 0.52 | 0.61 |
  | Mean-flow trend R² | 0.64 | ≈ 0.88 |

  There is no advantage in the Southern Great Plains and karst regions.
- **Soil moisture: weak evidence.**
  - Tsai et al. (2021) test only neighbouring cells, against SMAP and against SCE-UA calibration, not pure ML.
  - Xi & Zhuang (2026) use leave-one-site-out within climate clusters, vs probes: RMSE 0.078 (hybrid) vs 0.087 (LSTM). The process model was calibrated on the same observations, and the representative model was chosen on test-site scores.
  - A pure LSTM loses much of its skill under continental holdout, CONUS R 0.79 → 0.61 (Liu et al. 2023, Table 1). The authors' speculation that HBV structure might help was not tested.

**Counterevidence** (Ahmad et al. 2025, NTRS accepted manuscript):
- Differentiable parameter learning for Noah-MP against SMAP gives RMSE 0.092 vs 0.10 uncalibrated, and fails in the dry West.
- The authors write that "external parameters are preferentially learned" over the physics, and that enthusiasm for the framework "might be overstated".

**Report-safe statement.**
> Hybrid and differentiable hydrologic models mostly learn parameters within a fixed process structure; a few learn flux laws such as evaporation versus storage deficit (Kraft et al., 2022; Höge et al., 2022). Physical structure has improved regional extrapolation for streamflow (Feng et al., 2023), but for soil moisture the out-of-region evidence is limited and mixed (Xi and Zhuang, 2026; Ahmad et al., 2025), and no study we found learns a drydown loss law and tests it on held-out regions.

**Search record (soil-moisture regional holdout of hybrid vs ML):** WebSearch and OpenAlex queries on differentiable or physics-guided soil-moisture models with spatial or regional holdout, plus forward citations of Tsai 2021 and Feng 2023. No such comparison was found. Not read: Li P. et al. 2026 (WRR), Bandai et al. 2024, Zhao W. et al. 2019 (`pdf_needed.md`).

## 8. Practice: rescaling and the exponential filter

**8a. CDF matching corrects distributions, not dynamics. Verdict: supported, with a wording caveat.**

- **Reichle & Koster (2004)** define CDF matching and judge it only by the mean, SD and skewness. They cite model soil moisture as model-specific "indices of wetness".
- **Su & Ryu (2015, HESS)** run a wavelet analysis against a probe.
  - After bulk and anomaly/seasonal CDF matching, "the scale-level biases are retained. The signal components of Y* are negatively biased at j = 3–7 and positively biased at j = 8" (Sect. 6, p. 25).
  - Their 2–16 d scales "describe transient moisture loss" (Sect. 3).
  - They call the improvements in RMSD and R after bulk rescaling "somewhat superficial".
- **Draper & Reichle (2015, HESS)**: "the CDF matching had little impact on the variance distributions across each timescale" (Sect. 3.4). They recommend rescaling each timescale separately.
- **Scipal et al. (2008)**: products see "different soil layers and hence different dynamics", so "a higher order calibration might be necessary".
- **Gruber et al. (2020)**: moment matching assumes equal signal-to-noise ratios, and product quality "can vary considerably across timescales".
- **Afshar & Yilmaz (2017)** compare 31 linear, nonlinear and ML rescaling methods (watershed averages, temporal split).
  - All target the instantaneous state and are scored on ρ, error SD and bias.
  - "The CDF method has no added skill" on independent data.
- **Sinha et al. (2024, 2026) apply quantile mapping to drydown parameters instead of the series.**
  - They contrast their filter with "conventional static bias correction methods such as the linear scaling and CDF matching" (Sinha 2026, Sect. 2.4, p. 4).
  - Mapping (k, θ_0) brings the median L4 drying rates to the probe rates (Section 1).
  - Rebuilding the full series from the corrected events lowers full-series bias in 5 of 6 validation sets and RMSE in 3 of 6 (kernel variant). But it **lowers R and raises ubRMSE in 5 of 6** (Sinha 2026, Table 3, p. 9). The text describes R and ubRMSE as maintained.
  - So correcting drydown dynamics did not improve whole-series anomaly skill. That is the mirror image of 8a: whole-series metrics and drydown metrics measure different things.
- **No full-text paper measures drydown τ, q or autocorrelation before and after rescaling the series.**
  - Our note: a monotone static map preserves timing but can change curvature in the mapped units.
  - So the report should say rescaling "does not correct timescale-dependent differences", not that it "leaves drydown shape unchanged".
- **How L4 handles bias** (Reichle et al. 2019, Sect. 2.1, p. 3109):
  - L4 removes seasonally varying brightness-temperature scaling parameters, so that "only Tb anomaly information is retained". It is "designed to correct only for errors in short-term and interannual variations and not for errors in the climatological seasonal cycles".
  - The v4 recharge parameter change (α = 1 → 0.04, Sect. 2.2.2) widened the surface dynamic range.
  - L4's drying behaviour is therefore version-dependent.

**8b. Exponential filter (SWI). Verdict: supported.**

- Albergel et al. (2008) write the filter as an exponentially weighted average of surface moisture with one time constant T.
  - It ignores transpiration and assumes constant conductivity (Sect. 2.5).
  - It overestimates 30 cm moisture after short surface-wetting rains (Sect. 4.1.2).
- Optimal T values:

  | Setting | Optimal T (d) | Source |
  |---|---|---|
  | 5 cm → 30 cm | 1–23, mean 6 | Albergel 2008, Table 2 |
  | Integrated 0–90 cm | 11 | Albergel 2008 |
  | Model, France | median 15 | Albergel 2008 |
  | Oklahoma, 5 → 25 cm | 2–22, mean 8 | Ford et al. 2014, Sect. 3.3.1 |
  | Nebraska, 10 → 25 cm | 3–20, mean 9 | Ford et al. 2014, Sect. 3.3.1 |

- "Topt increases with soil depth or soil thickness" (Albergel 2008, Sect. 4.2).
- Performance is insensitive to T except at very dry or very wet states (Albergel 2008; Ford 2014).
- Beck et al. (2021) used T = 5 d as surface smoothing. That is not a root-zone value.

**Report-safe statement.**
> Standard rescaling (mean–variance or CDF matching; Reichle and Koster, 2004) matches a product's distribution to a reference, but full-text multi-timescale analyses show that it leaves timescale-dependent differences, including the few-day scales of moisture loss, largely uncorrected (Su and Ryu, 2015; Draper and Reichle, 2015). We found no study that evaluates drydown timescales or curvature after rescaling. The exponential filter models root-zone moisture as a low-pass filter of surface moisture with an optimal time constant that grows with depth (about 6–9 d for 25–30 cm and 11 d for 0–90 cm; Albergel et al., 2008; Ford et al., 2014).

The project's own dropped CDF baselines ("no better than the uncorrected product", 2026-12-09) are a direct test of 8a and are worth reporting as a result.

## 9. Methods: spatial cross-validation and area of applicability

**Verdict: supported, with a documented controversy.**

**Random CV is optimistic under clustered or structured sampling:**
- Ploton et al. (2020) find R² 0.53 with random 10-fold CV vs 0.14 with spatial CV. With buffered leave-one-out, R² is about 0.15 at 50 km and "virtually null beyond 100 km".
- Roberts et al. (2017, Box 1) say blocks must be "substantially larger than the range of the spatial autocorrelation in the model residuals".
- Soil-moisture examples (random station holdout, not spatial blocks):

  | Study | Random CV | Site holdout |
  |---|---|---|
  | Senyurek et al. 2020 (106 CONUS ISMN sites) | R 0.89 | R 0.64 (leave one site out) |
  | Zhang Y. et al. 2023 | R 0.941 | R 0.715 (site-independent) |

**Counterpoint:**
- Wadoux et al. (2021) find random CV "nearly unbiased" for random or systematic sampling. Spatial CV was "too pessimistic" there, and buffered leave-one-out "severely" so.
- Milà et al. (2022) find buffered leave-one-out "realistic … in new prediction areas, but generally overestimated geographical interpolation errors".
- Linnenbrink et al. (2024) find spatial CV over-pessimistic when block size does not match the prediction task.

**Area of applicability:** Meyer & Pebesma (2021, read as the arXiv preprint; 2022, published) recommend reporting where predictors fall outside the training space.

**Practice in the closest prior work (Sinha et al.):**
- Sinha et al. 2024: leave-one-cell-out, with training analogues chosen in attribute space, "not spatial closeness" (Sect. 2.5, p. 6). Adjacent cells can therefore inform each other.
- Sinha et al. 2026: train on SCAN and SNOTEL, test on networks in China, Denmark–Finland and France (Sect. 3.2).
  - Out-of-region testing of an L4 drydown correction therefore has a precedent.
  - The project's distinct choice is blocked CV at 300 km inside CONUS, with frozen held-out regions.
- Sinha's neighbour variant deliberately *uses* stations within 300 km of the target. That is the opposite of a spatial buffer, and it is a reason to keep that variant out of any fair comparison under the project's protocol.

**Report-safe statement.**
> Because the goal is transfer to regions without probes, we use spatially blocked cross-validation and held-out regions. Blocked or buffered validation gives realistic errors for prediction into new areas, whereas random cross-validation is optimistic under clustered sampling (Roberts et al., 2017; Ploton et al., 2020; Milà et al., 2022). Blocked validation is pessimistic for within-region interpolation (Wadoux et al., 2021), so our scores measure transfer skill, not map accuracy.

Suggested additions for the methods section (not literature claims):
- Justify the 300 km block size with a variogram of the target or of the residuals.
- Report area-of-applicability flags for the test regions.

## 10. Limitations: CHIRPS at points; probe quality and depth

**Verdict: both are supported as limitations. Neither has a published, quantified effect on drydown windows or q.**

**CHIRPS:**
- CHIRPS daily occurrence comes from infrared cold-cloud duration. Gauges only adjust pentad and monthly totals. Funk et al. (2015) list "warm rain events missed by daily CCD estimates".
- Over CONUS, CHIRPS2-Daily has 76.5% zero-rain days vs 17.25% for IMERG (Sarmiento et al. 2021). This is product vs product, not product vs truth.
- Event timing is the weakest component of daily skill across 26 datasets against Stage-IV (Beck et al. 2019).
- The median daily R² of CHIRPS against USGS gauges is 0.225 (Bhattarai & Talchabhadel 2024).
- No CONUS evaluation of CHIRPS rain detection at a 1–2 mm threshold was found.

**Probes:**
- Factory-calibrated Hydra Probes have RMSE 0.040 and bias 0.020, and co-located 5 cm probes differ by RMSD 0.028–0.054 (Cosh et al. 2016).
- SCAN has unexplained relative error variance above 20% (Ford & Quiring 2019).
- ISMN does not harmonize depths (Dorigo et al. 2021).
- L-band senses about the top 1–2 cm (Escorihuela et al. 2010).
- Station selection can use the product under test. Sinha et al. (2024, 2026) keep, in each grid cell, the probe with the highest correlation with L4 and ERA5-Land (Sinha 2024, Sect. 2.3). That favours probes that already agree with the product. Avoid any such product-based selection, or report it.
- A TU Wien thesis (Heer 2017, not peer reviewed) found that the older ISMN automatic flags caught 9.1% of manually identified errors. It also notes that "saturated plateaus are very easily mistaken for natural slow drying". Such plateaus would bias probe q low and τ long.

**Report-safe statement.**
> CHIRPS estimates daily rain occurrence from infrared cold-cloud duration and can miss light or warm rain (Funk et al., 2015), so some "rain-free" days may not be; detecting windows from the probe series reduces but does not remove this risk. Probes differ in calibration and sensing volume and are not depth-harmonized across ISMN networks (Cosh et al., 2016; Dorigo et al., 2021), which adds noise to probe drydown shape that per-series normalization does not remove.

---

## New items found during the search

**N1. Direct prior work on L4 drydown correction (confirmed from full text).** Sinha et al. (2024, WRR) and Sinha et al. (2026, J. Hydrol.) compare SMAP L4 v6 surface drydowns with 525 and 438 ISMN stations, event by event, and correct the L4 exponential (k, θ_0) by bivariate quantile mapping (Section 1). The project's novelty statement for L4 must be the narrower one in Section 1: root zone, NLDAS-2, trajectory target, covariate-conditioned models, and spatially blocked CONUS evaluation.

**N11. A finding the project can test directly.** Sinha et al. (2024, Sect. 3.2, p. 10) found "no systematic relationships" between the L4–probe drydown differences (Δk, Δθ_0) and sand, clay, dryness index or NDVI. They concluded that a lumped correction suffices. If the project's covariate-conditioned models beat a lumped baseline under spatial blocks, that contradicts this. If they do not, it confirms it. Either result is reportable. The closest existing comparison in the repository is `config/models/boosting_no_covariates.json` against the covariate boosting run, together with the global rescaling and CDF baselines in `src/sm_drydown/models/baselines.py`. None of these re-implements the bivariate filter. Whether to add one is a decision for the user.

**N12. The Sinha full-series trade-off.** Correcting L4 drydown parameters improved drydown-period metrics but lowered full-series R and raised ubRMSE at most validation sets (Sinha 2026, Table 3). Report drydown-window metrics and whole-series metrics separately. Do not expect one to imply the other.

**N13. Araki's own caution on q.** SMAP L3 q differs significantly from 1 in fewer than 10% of events (Araki 2025, p. 8). Before calling product drydowns "convex", the project should report its per-event q uncertainty, or the fraction of events with q significantly different from 1, alongside the medians. This applies to both product and probe q.

**N2. The direction of model drydown bias depends on the reference.**
- Against SMAP, land models are too slow in the water-limited stage (He 2023; McColl 2019; Shellito 2018).
- Against probes, the sign is mixed (Section 2).
- The report must name its reference. It should not carry "models dry too slowly" over from SMAP-based studies.

**N3. Learned models can match mean drying while getting the spatial pattern wrong.** The LandWM preprint shows this (Section 6). This supports scoring drydown trajectories rather than state skill.

**N4. L4's 0–100 cm root zone is almost never validated against full 0–1 m probe profiles.**
- At the core validation sites the deepest sensors are at 40–50 cm, except Little River (30 cm) and Yanco (75 cm) (v7 assessment memo, NASA TM-2023-104606 Vol. 64).
- SCAN and USCRN 100 cm data are "not of the quality and quantity required for L4_SM validation and are therefore not used" (v7 memo; same wording in Reichle et al. 2017a).
- Reichle et al. (2019) note that this mismatch alone makes a perfect model look wet in the root zone.
- Full-profile comparisons: Ayres et al. 2024 (NEON, with sensors required in 0–20, 20–50 and 50–100 cm) and Núñez-Ibarra et al. 2026 (Chile).
- The project's 0–1 m trapezoid-profile comparison over CONUS is therefore close to new for L4.

**N5. SCAN and USCRN are not fully independent of L4.** The v4 recharge parameter (α = 0.04) was chosen as a compromise in correlation and ubRMSE "against in situ measurements from" SCAN and USCRN (Reichle 2019, Sect. 2.2.2). Whether v008 keeps it was not checked. Skill at those networks may be slightly optimistic.

**N6. L4 v8 ≈ v7 against probes.** The IGARSS 2026 author version (NTRS 20260006721) reports unchanged bias, R and anomaly R. The v7 assessment (NASA TM-2023-104606 Vol. 64) is therefore the relevant official validation for v008.

**N7. Event-rule discrepancy in the project protocol.**
- The project summary (P1) describes its window start rule (≥ 4 consecutive days declining faster than 0.5 mm d⁻¹) as "Morgan et al. 2025 settings".
- The Morgan et al. paper's Methods say "at least 6 consecutive days".
- `external/drydown-q/config/default.yml` sets `min_decline_days: 4`.
- Either the protocol text should say it departs from the paper, or the authors' code differs from their Methods. That was not checked.

**N8. Level bias dominates errors at unseen stations.** In ML soil-moisture estimation at held-out sites, site-mean |bias| rose from 0.011 to 0.056 while ubRMSE rose only from 0.047 to 0.054 (Senyurek et al. 2020, Table 3). This supports predicting a normalized change rather than absolute θ.

**N9. Per-series normalization is established practice, but it depends on the record period.** SWI-style min–max scaling (Albergel 2008; Ford 2014) changed results when the scaling period changed. With 7-year minima and maxima, the SWI did not saturate in some years (Albergel 2008, Sect. 4.1.2). The project's 1st–99th percentile normalization has the same sensitivity.

**N10. A dry-spell monotonicity diagnostic exists.** Xi et al. (2025, 2026) count days when predicted moisture rises with zero infiltration. It could be reused as a shape check on corrected trajectories.

## Corrections to the earlier repository notes

These notes are in `docs/literature/drydown_learning/` and `docs/literature/product_error_trends/`. They were not edited.

- **`product_error_trends/review.md`, "Scale" bullet.** "A cell average of a patchy landscape has a smaller drydown amplitude than a single point, and spatial averaging lengthens memory (Dirmeyer 2016)." No source supports the amplitude part. Dirmeyer et al. call the memory change "nonsystematic".
- **`product_error_trends/review.md`, row T3 and summary.** "Agreement is weakest at mountain SNOTEL sites and best at USCRN." This rests on one correlation ranking (Tavakol 2019) and is contradicted by other metrics (Section 3c).
- **`drydown_learning/review.md`, Sinha et al.** It treats loss-function studies as having "no predictive model" and lists no L4-vs-probe drydown work. Sinha et al. 2024 and 2026 contradict this: they compare and correct L4 surface drydowns against probes.
- **Any project text saying L4 (or its Catchment model) dries more slowly than probes.** That holds only for pre-v4 or open-loop site examples. L4 v6 surface moisture dries faster than probes early in an event (Sinha et al. 2024).
- **"Koster et al. (2017)" as a citation for Catchment over-persistence.** He et al. (2023, p. 2) cite it this way, but Koster 2017 contains no such comparison. Cite Koster et al. (2018) instead.
- **Tso et al. (2023).** The abstract and the body give opposite directions for the COSMOS-vs-model τ bias. Cite the body (Sect. 3, Table 4).
