# Added papers: gridded soil moisture vs in situ probes, with emphasis on drydowns and memory

Seven PDFs in `output/reference/papers/`. Text came from macOS PDFKit (`page.string`). Figure and table pages were rendered to PNG and checked by eye. Every paper was read in full: results, discussion, tables and figure captions. Reference lists were skimmed.

Tags:
- **full text**: the number or statement is printed in the text or a table.
- **figure-read**: the value was read from a rendered figure or inset label. Box-plot medians are approximate.
- **inferred**: my synthesis, not stated by the authors.

## The key question

Does any of these seven papers compare SMAP L4 or NLDAS(-2) Noah drydowns against in situ probes? **None of them does.**

- **SMAP L4 is not analysed in any of the seven.** Feldman et al. (2023) only names it as a recommended root-zone product. McColl et al. (2019) uses the GEOS-5 Catchment "Nature Run v4", which is the L4 model without assimilation, and compares it with SMAP L3-type retrievals, not with probes.
- **No paper analyses NLDAS-2.** Noah appears in three forms, none of them NLDAS:
  - Noah 2.7 in GLDAS-1, CFSR, CFSv2 and 20CR (Dirmeyer 2016). This is compared with probes, but only through **autocorrelation memory and variance**, not drydown τ.
  - GLDAS-2.1 Noah and NCEP-FNL Noah (He 2023). These are compared with **SMAP retrievals only**.
  - GLDAS Noah 2.7.1 and 2.1 (McColl 2017; Akbar 2018). These supply only an aridity index or PET/P.
- **Only one paper compares model drydown τ directly with probes: Raoult et al. (2021).** The model is ORCHIDEE, run at 18 ISMN sites driven by local FLUXNET meteorology. This is a point-scale run, not a gridded product.
- **Only one paper compares gridded LSM and reanalysis memory directly with probes: Dirmeyer et al. (2016).** It uses the e-folding lagged-autocorrelation time of daily SM in JJA, with 19 U.S. networks.
- The other probe uses are side analyses, not product-vs-probe comparisons:
  - He (2023): 115 USCRN stations, used only to test how sensitive τS is to sampling frequency.
  - Akbar (2018): two illustrative USCRN loss functions.
  - Feldman (2023): USCRN vertical anomaly correlations.
- McColl (2017), McColl (2019), He (2023) and Akbar (2018) take **SMAP retrievals** as the reference for models. Their conclusion that models have too much long memory is relative to SMAP, not to probes.
- Several papers cite Shellito et al. (2016) for "SMAP dries faster than in situ" and Shellito et al. (2018) for "Noah τ is too long vs SMAP". Neither result is re-derived in this set.

---

## 1. Raoult et al. (2021), JHM

### Metadata
- **Citation:** Raoult, N., C. Ottlé, P. Peylin, V. Bastrikov, P. Maugis (2021). Evaluating and optimizing surface soil moisture drydowns in the ORCHIDEE land surface model at in situ locations. *J. Hydrometeor.*, 22, 1025–1043.
- **DOI:** 10.1175/JHM-D-20-0115.1
- **Products and versions:**
  - ORCHIDEE, CMIP6 version plus the R-SOIL soil-evaporation resistance. It has 11 soil layers over 2 m, so it can be matched to the sensor depth.
  - Runs are offline at site points and forced by FLUXNET2015 gap-filled half-hourly meteorology. Output is aggregated to daily.
  - ESA CCI SM v4.4 was tried briefly; only "a handful" of drydowns were found.
- **In situ networks and depths:**
  - 18 ISMN sites within 250 m of FLUXNET towers.
  - Networks: COSMOS (cosmic-ray), TERENO, FMI, CARBOAFRICA, DAHRA, AMERIFLUX.
  - Sensor depth is the maximum of the ISMN depth interval, 0.02–0.69 m (Table 2).
- **Region and extent:** global point sites. These include Australia (4), Germany, Finland, Sudan, Senegal and the U.S. (10).
- **Period:** the ISMN–FLUXNET overlap, mostly 2011–2014. US-Ton covers 2001–2012 and SD-Dem 2008–2009. Each site has at least one year of near-continuous data.
- **Temporal aggregation:** daily. Frozen soil (soil temperature below 0 °C) is masked.
- **Metrics:**
  - Drydown τ, with RMSE(τm, τo).
  - SSM ubRMSE.
  - GPP, respiration and LE RMSE ratios after calibration.
- **Drydown definition:**
  - Event: at least 5 consecutive days with rainfall < 1e-2 mm at the FLUXNET tower, and at least 70% of in situ SSM days present. No antecedent-rain threshold is used.
  - Fit: θ(t) = θA exp(−t/τ) + θeq, by nonlinear least squares.
  - Bounds for observations: θeq lies between the series minimum and the drydown minimum.
  - Bounds for the model: θeq > θr.
  - Kept only if R² ≥ 0.7 and τ < 50 d.
  - The same rain-defined windows are used for model and observations.
  - The authors show τ is invariant under linear (mean and variance) rescaling.
- **Direct gridded-vs-probe drydown comparison?** Yes, it compares model τ with probe τ directly. But the model is a site-scale offline LSM forced by local meteorology, **not a gridded product**.

### Trend rows

| product/version | metric | regime dimension | regime value | direction & magnitude | region/extent | period | networks/depths | source | quote (≤25 words) | tag |
|---|---|---|---|---|---|---|---|---|---|---|
| ORCHIDEE (CMIP6 + R-SOIL), offline site run | drydown detectability | product type | model vs probe | τ could be fitted in 89.76% of dry periods for the model vs 42.95% for observations; 39% (293/755) for both | 18 global sites | 2001–2014 (site-specific) | ISMN 0.02–0.69 m | p. 1032, §4a, Table 2 | "for 89.76% of the dry periods considered, we were able to fit an exponential curve to the modeled time series" | full text |
| ORCHIDEE | τ spread | product type | all sites | Observed τ is more variable: across-site std dev of τ is 6.79 d (obs) vs 5.81 d (model). Per site, e.g. SD-Dem 6.1 vs 1.7 d, SN-Dhr 8.9 vs 4.3 d, US-Ton 10.3 vs 7.3 d | 18 sites | as above | as above | Table 2; p. 1033 | "We observe a greater spread in t values from the observations than from the modeled time series" | full text |
| ORCHIDEE | τ (drying rate) | time since rain / dry-spell length | dry periods < 20 d | Model dries faster than observations for 60% of drydowns | representative year per site | as above | as above | p. 1033, Fig. 2 | "The model also tends to dry out faster than the observations for shorter dry periods (60% of t values fit over dry periods less than 20 days)" | full text |
| ORCHIDEE | τ | dry-spell length | dry periods > 20 d | Model dries slower for 78% of drydowns. For the longest spells (~half a year) the model dries faster | as above | as above | as above | p. 1033 | "The model generally dries out slower than the observations for longer dry periods (78% of t fit over dry periods exceeding 20 days)" | full text |
| ORCHIDEE | τ, overall | all | 18 sites | The authors' overall verdict is that the model dries faster. 54% of τ points lie above the 1:1 line in Fig. 2, i.e. a mix. Calibration increased soil resistance rs*, consistent with the model drying too fast | all | as above | as above | p. 1033; §6 p. 1039; Fig. 5 | "overall the model was found to dry out faster than the observations" | full text |
| ORCHIDEE | median τ, model vs obs | land cover | DBF (n=28) | Median τm 7.64 vs τo 4.24 d; mean 8.28 vs 6.56 d; RMSE 7.99 d. Here the model is slower | DBF sites | as above | as above | Table 3 | — (table values) | full text |
| ORCHIDEE | median τ | land cover | ENF (n=22) | τm 5.17 vs τo 5.69 d; RMSE 7.09 d | ENF sites | as above | as above | Table 3 | — | full text |
| ORCHIDEE | median τ | land cover | savanna SAV (n=14) | τm 5.56 vs τo 8.23 d; mean 7.0 vs 14.67 d; RMSE 15.52 d. Model faster, and the largest error | AU-DaS, SD-Dem, SN-Dhr | as above | as above | Table 3 | "this is not observed in the modeled t values resulting in higher RMSE over the grass/savannah sites than over the forested ones" | full text |
| ORCHIDEE | median τ | land cover | WSA/OSH (n=21), CRO (n=12) | WSA/OSH: τm 9.66 vs τo 8.32 d (RMSE 12.93). CRO: 8.89 vs 8.24 d (RMSE 9.31) | — | as above | as above | Table 3 | — | full text |
| in situ only | τ | land cover | forest vs grass/savanna | Observed forest τ is a few days lower than grass/savanna. The model does not reproduce this | 18 sites | as above | as above | p. 1033 | "the forest sites (DBF and ENF) have slightly lower values than the grass/savannah sites, by a few days" | full text |
| ORCHIDEE | median τ | climate / aridity (Rn/λP) | 3–4 (n=8) | τm 5.74 vs τo 22.62 d; RMSE 20.87 d. Model far faster in semi-arid conditions | — | as above | as above | Table 3 | — | full text |
| ORCHIDEE | median τ | aridity | 0–1 (n=17), 1–2 (n=38), 4–5 (n=12) | 0–1: 4.78 vs 4.29 d. 1–2: 7.93 vs 5.15 d. 4–5: 10.31 vs 5.19 d (model slower). Modeled τ rises with aridity, opposite to SMAP (McColl 2017b) | — | as above | as above | Table 3; p. 1034 | "the present modeled values show an opposite trend, namely, a positive correlation" | full text |
| ORCHIDEE | median τ | soil texture (sand fraction) | 0.4–0.6 (n=13) | τm 10.96 vs τo 3.51 d. No overall τ–texture correlation | — | as above | as above | Table 3; p. 1033 | "The decay parameter t does not appear correlated to soil type" | full text |
| ORCHIDEE and in situ | τ | depth / layer | sensor depth 0.0–0.2 → 0.6–0.8 m | Observed median τ grows from 6.56 d (0–0.2 m) to 13.92 d (0.6–0.8 m). Model: 5.95 → 30.44 d. Small n, not significant | — | as above | as above | Table 3; p. 1033 | "Sites where the measurements are taken at larger depths have larger t values, meaning the soil takes longer to dry out." | full text |
| ORCHIDEE | τ, observed and modeled | season / climate | savanna wet vs dry season | Observed τ std dev is largest at savanna sites (large dry-season τ, small rainy-season τ). The model does not show this | savanna sites | as above | as above | p. 1033 | "This trend is not observed for the modeled t." | full text |
| ORCHIDEE (calibrated on τ) | τ RMSE | — | calibration vs evaluation | τ RMSE falls 48% (calibration) and 27% (evaluation). Calibrating on the full SSM series gives +3% τ RMSE | 18 sites | as above | as above | p. 1036 | "we observe a total reduction of 48% in RMSE during the calibration and a total reduction of 27% during the evaluation" | full text |
| ORCHIDEE | SSM ubRMSE | — | Opt_fullSSM vs Opt_τ | ubRMSE falls 7.8%/8.3% (full-SSM calibration, cal/eval) vs 3.1% (τ calibration). τ calibration degrades 4 sites | — | as above | as above | p. 1036 | — | full text |

### Null results
- No τ–soil texture relation in the observations or the model (Table 3; p. 1033).
- The depth effect on τ is "not statistically significant" because the sample is small.
- No consistent vegetation-type signal in modeled τ.
- Calibrating on τ barely changes flux fit. GPP/LE RMSE ratios are about 1.0 at most sites (Table 4).

---

## 2. He, Lu & Yang (2023), Earth's Future

### Metadata
- **Citation:** He, Q., H. Lu, K. Yang (2023). Soil moisture memory of land surface models utilized in major reanalyses differ significantly from SMAP observation. *Earth's Future*, 11, e2022EF003215.
- **DOI:** 10.1029/2022EF003215
- **Products and versions (Table 1):**

| Product | LSM | Coupling | Top layer | Grid | Output step |
|---|---|---|---|---|---|
| GLDAS-CLSM v2.2 | Catchment | offline | 0–2 cm | 0.25° | 1 d |
| GLDAS-Noah v2.1 | Noah | offline | 0–10 cm | 0.25° | 3 h |
| MERRA-2 | Catchment | coupled | 0–5 cm | 0.625°×0.5° | 1 h |
| NCEP-FNL | Noah | coupled | 0–10 cm | 1° | 6 h |
| ERA5 | HTESSEL | coupled | 0–10 cm | 0.25° | 1 h |
| JRA-55 | SiB | coupled | 0–2 cm | 0.5° | 3 h |

- **Reference product:** SMAP MT-DCA retrievals (Konings et al. 2016), 36 km EASE grid. Pixels are masked for VWC ≥ 5 kg m⁻², RFI, water and frozen conditions.
- **Precipitation:** GPM IMERG Late (0.1°) for SMAP τS. Each reanalysis's own forcing precipitation is used for its τS.
- **In situ networks and depths:** USCRN, 115 stations, daily SM (5 cm implied). Used only for the τS sampling-frequency sensitivity test (Fig. 10).
- **Region and extent:** global (land, filtered). Sub-regions:
  - central U.S. hotspot, 24.91–53.01°N, 93.55–104.75°W;
  - dry (AI < 0.65) vs humid (AI ≥ 0.65).
- **Period:** 1 Apr 2015 – 31 Mar 2020 (5 annual cycles).
- **Temporal aggregation:** all products regridded to 36 km and resampled to one sample per 3 days.
- **Metrics:**
  - τS: energy-limited, short-term memory.
  - τL: water-limited, long-term memory.
  - Fp: stored precipitation fraction.
  - Stage-II ET.
  - θw and θc thresholds.
- **Drydown and memory definitions (McColl et al. 2019 hybrid model):**
  - Drydowns are consistently decreasing SM, detected without precipitation data.
  - Fit: θ(t) = Δθ exp(−t/τL) + θm. At least 3 samples, R² ≥ 0.7, θw below the series minimum.
  - τS comes from positive increments, with τS = −Δt/[2 ln(Fp)]-type closure using mean event precipitation.
  - θw and θc are multi-year medians of fitted θm and of drydown-start SM. These need about 50 drydowns in 5 years.
- **Direct gridded-vs-probe comparison?** **No.** The six reanalysis LSMs are compared with SMAP retrievals only. The authors argue against point comparisons and cite Shellito et al. (2016).

### Trend rows

| product/version | metric | regime dimension | regime value | direction & magnitude | region/extent | period | networks/depths | source | quote (≤25 words) | tag |
|---|---|---|---|---|---|---|---|---|---|---|
| SMAP MT-DCA (reference) | τS, τL global | — | global | τS median 1.4 d (mean 1.68). τL median 6.41 d (mean 7.01) | global | 2015–2020 | none | Fig. 2 insets; p. 9 | "with a median of 0.41 and 0.47 days compared to 1.4 days of SMAP estimates" | figure-read + full text |
| SMAP | τS vs τL | climate / aridity | spatial | Spatially anti-correlated (Spearman ρ −0.4x; digits garbled in the extracted text). τS is longer in arid areas (U.S. Midwest, central Australia); τL is longer in wet areas | global | as above | — | p. 7, Fig. 2 | "the energy-limited soil memory time τS is longer over arid regions ... whereas the water-limited soil memory time τL is longer over wet areas" | full text |
| SMAP | τL | aridity | humid (AI ≥ 0.65) vs dry (< 0.65) | Median τL about 6 d (humid) vs 6.5 d (dry); stable across years. τS shows a slight decreasing trend in dry areas | sub-regions | as above | — | p. 8; Figs. S3–S4 | "with their medians around 6 days for the humid area while 6.5 days for the dry areas" | full text |
| Multi-model mean of 6 reanalyses | τS | product type | LSM vs SMAP | Underestimated. Fig. 4a R² = 0.14 | global | as above | — | p. 9–10, Fig. 4a | "the energy-limited soil memory is underestimated while the memory time at the water-limited regime is overestimated" | full text + figure-read |
| Multi-model mean | τL | product type | LSM vs SMAP | Overestimated. Fig. 4b R² = 0.11; model τL mostly 10–20 d vs SMAP 3–10 d | global | as above | — | Fig. 4b | same as above | figure-read |
| GLDAS-Noah v2.1 (offline Noah) | τL | product type | vs SMAP | Median 12.77 d vs SMAP 6.41 d, about 2× too long | global | as above | — | Fig. 6b inset; p. 10 | "Moderate τL biases are presented in GLDAS-Noah, NCEP-FNL, and ERA5, with their medians more than twice as compared to SMAP" | figure-read + full text |
| NCEP-FNL (coupled Noah) | τL | product type | vs SMAP | Median 13.87 d, about 2.2× | global | as above | — | Fig. 6d inset | — | figure-read |
| ERA5 (HTESSEL) | τL | product type | vs SMAP | Median 9.68 d, about 1.5×. (The text says ">2×", but the inset is 9.68 vs 6.41.) | global | as above | — | Fig. 6e inset | — | figure-read |
| MERRA-2 (Catchment, coupled) | τL | product type | vs SMAP | Median 11.34 d. Largest spread (box upper quartile about 30–35 d). Called the largest τL bias | global | as above | — | Fig. 6c, 6g; p. 10 | "The largest τL median overestimation is presented by MERRA2 instead of GLDAS-CLSM." | figure-read + full text |
| GLDAS-CLSM v2.2 | τL | product type | vs SMAP | Median 9.32 d | global | as above | — | Fig. 6a | — | figure-read |
| JRA-55 (SiB) | τL | product type | vs SMAP | Median 7.39 d; closest to SMAP | global | as above | — | Fig. 6f; p. 10 | "τL estimation from JRA55 shows to be the closest to SMAP estimate" | figure-read + full text |
| GLDAS-CLSM v2.2 / JRA-55 | τS | depth / layer | 2 cm top layer | Medians 0.41 and 0.47 d vs SMAP 1.4 d (about 3× too short). Attributed to the thin top layer | global | as above | — | p. 9; Fig. 5 | "a model with a thinner soil layer would exhibit more rapid drainage or ET-I drying rates" | full text |
| GLDAS-Noah, MERRA-2, NCEP-FNL, ERA5 | τS | depth / layer | 5–10 cm layer | Fig. 5 insets: Noah 0.86, MERRA-2 0.55, NCEP 0.79, ERA5 0.99 d, all below SMAP's 1.4 d. (The text says "median around 0.3 days", which conflicts with the insets.) | global | as above | — | Fig. 5 insets; p. 9 | "τS estimates are still underestimated with the median around 0.3 days" | figure-read + full text |
| GLDAS-Noah vs NCEP-FNL | τS, τL | product type (offline vs coupled) | same LSM | Similar statistics, so coupling has a minor effect | global | as above | — | p. 10 | "neither τS nor τL estimate is highly sensitive to the models' coupling schemes" | full text |
| ERA5, GLDAS-Noah | τS | climate / sub-region | central U.S., humid, dry | Closest to SMAP in every sub-region. MERRA-2 τL has the largest bias in every sub-region | sub-regions | as above | — | p. 10; Figs. S5–S6 | — | full text |
| Multi-model mean (10 cm models) | Fp (stored precip. fraction) | — | global | Underestimated: mean 19% vs 27% (SMAP), median 17% vs 23%. SMAP 5-yr median is 23%, against 14.4% in McColl 2017a | global | as above | — | p. 11–12 | "current LSMs present an underestimation of Fp evaluated by both mean (19% of models vs. 27% of satellite)" | full text |
| GLDAS-Noah, NCEP-FNL / ERA5 | Stage-II ET | product type | vs SMAP | SMAP median 47.91 mm/yr. Multi-model 51.3 mm/yr. ERA5 is higher than SMAP; Noah products are "substantially" lower | global | as above | — | p. 12 | "Focusing on GLDAS-Noah and NCEP-FNL only, the models show a substantial underestimation of Stage-II ET." | full text |
| Multi-model mean | θw (wilting point from drydown floor) | wetness / soil | global | Too wet: 0.13 vs 0.05 m³ m⁻³. SMAP θw is mostly 0.04–0.06 m³ m⁻³ | global | as above | — | p. 14, Fig. 8 | "the multi-model mean shows a global median of 0.13 versus 0.05 m3 m−3 of SMAP" | full text |
| Multi-model mean | θc (critical point) | wetness / soil | global; hotspots | 0.27 vs 0.24 m³ m⁻³. Largest overestimate in coupling hotspots. Texture-based (GSDE + Saxton–Rawls) thresholds show the same offset | global | as above | — | p. 14–15, Fig. 8 | "The global median θc of satellite-estimated and multi-model mean are 0.24 m3 m−3 and 0.27 m3 m−3" | full text |
| In situ USCRN (sensitivity only) | τS vs sampling frequency | temporal sampling | 1, 1/2, 1/3 d⁻¹ | τS decreases as sampling frequency increases (first-order relation). The 3-day τS is not the "true" energy-limited time | CONUS, 115 stations | not stated | USCRN (surface) | §5.1, Fig. 10 | "τS tends to be lower with SM temporal frequency increased" | full text |
| SMAP (caveat) | τL | time since rain / detection | no precip. data | Rain falling between samples can make τL artificially long | — | — | — | p. 5 | "using this approach could lead to an artificially longer indicated τL time scale" | full text |

### Null results
- τS and τL are not sensitive to offline vs coupled running (GLDAS-Noah ≈ NCEP-FNL).
- Inter-model differences in τL are not explained by top-layer thickness.
- θw and θc show minor sensitivity to layer depth or model scheme.
- SMAP τL and τS are stable year to year, except the dry-region τS trend.
- Prescribing SMAP-based θc and θw in Noah-MP changes SMM, but improvement is "uncertain" (Figs. S13–S14).

---

## 3. Feldman et al. (2023), WRR (commentary)

### Metadata
- **Citation:** Feldman, A. F., D. J. Short Gianotti, J. Dong, R. Akbar, W. T. Crow, K. A. McColl, A. G. Konings, et al. (2023). Remotely sensed soil moisture can capture dynamics relevant to plant water uptake. *Water Resour. Res.*, 59, e2022WR033814.
- **DOI:** 10.1029/2022WR033814
- **Products and versions:**
  - L-band SMAP/SMOS in general.
  - The L_Correlation maps from Short Gianotti et al. (2019) use SMAP and GPM.
  - SMAP mean annual SM at the nearest 36 km pixel colours the isotope sites.
  - SMAP L4 root-zone SM is mentioned as recommended for memory, drainage and forest studies. **It is not analysed.**
- **In situ networks and depths:**
  - USCRN daily SM at 5, 10, 20, 50 and 100 cm.
  - 45 isotopic tracer studies of plant water uptake (Table S1).
- **Region and extent:** CONUS (USCRN); global (isotope sites).
- **Period:** not stated (full USCRN record).
- **Temporal aggregation:** daily anomalies. Lagged correlations change little.
- **Metrics:**
  - Daily anomaly correlation between 5 cm and deeper levels.
  - Emission e-folding depth, from Njoku and Entekhabi.
  - Correlation length scale.
  - Functional rooting depth.
- **Drydown or memory definitions:** none. Drydowns are discussed only qualitatively.
- **Direct gridded-vs-probe comparison?** **No.** This is a commentary with no product-vs-probe drydown or memory comparison.

### Trend rows

| product/version | metric | regime dimension | regime value | direction & magnitude | region/extent | period | networks/depths | source | quote (≤25 words) | tag |
|---|---|---|---|---|---|---|---|---|---|---|
| In situ USCRN | anomaly R (5 cm vs deeper) | depth / layer | 10, 20 cm | Generally > 0.8 in wetter environments. Medians in Fig. 2e: 10 cm about 0.7–0.93; 20 cm about 0.6–0.9 | CONUS | full record | USCRN 5–100 cm | §2.2, Fig. 2 | "in situ soil moisture sensors show high soil moisture anomaly correlations (>0.8) between 5 cm and depths of 10 and 20 cm" | full text + figure-read |
| In situ USCRN | anomaly R (5 vs 50, 100 cm) | depth; wetness | site mean SM 0–0.05 vs 0.3–0.4 m³ m⁻³ | Decays with depth. Can be negative at 100 cm. Correlation increases with site mean SM: medians at 0–0.05 are about 0.3 (100 cm) to 0.73 (10 cm); wetter bins about 0.4–0.95 | CONUS | as above | USCRN | Fig. 2e | "For deeper layers, these correlations can greatly decrease and even show anticorrelations" | figure-read + full text |
| L-band retrievals (SMAP/SMOS) | effective depth of representation | wetness | dry vs wet | Dry: emission depth > 5 cm (model up to < 30 cm; experiments 5–10 cm). Wet: emission ≈ 5 cm, but the correlation length is > 5 cm and rarely > 30 cm | global | — | literature | §2.1–2.2 | "effective depths of representation ... tend to be deeper than 5 cm across wetter conditions, but only rarely more than 30 cm" | full text |
| Reanalysis RZSM vs L-band | dynamic range relevance | land cover / vegetation | grass and crop | 0–100 cm products integrate "subdued" deeper dynamics. L-band may be more relevant for herbaceous vegetation. 70% of grass species use the upper 30 cm | global | — | isotopes | §5, §3 | "soil moisture products representing the 0–100 cm layer will integrate subdued moisture dynamics in deeper layers" | full text |
| SMAP L4 RZSM (recommended, not tested) | memory | land cover | forests, savanna | Recommended for memory, drainage and deep-rooted vegetation studies | — | — | — | p. 10 | "SMAP L4 rootzone soil moisture ... likely more optimal for the study of soil moisture memory" | full text |

### Null results
- Considering lagged correlations "does not change the correlations appreciably" (§2.2).
- Vegetation biomass does not change the physical emission depth; it only raises retrieval error variance (§4).

---

## 4. Dirmeyer et al. (2016), JHM

### Metadata
- **Citation:** Dirmeyer, P. A., J. Wu, H. E. Norton, W. A. Dorigo, S. M. Quiring, T. W. Ford, J. A. Santanello Jr., M. G. Bosilovich, M. B. Ek, R. D. Koster, G. Balsamo, D. M. Lawrence (2016). Confronting weather and climate models with observational data from soil moisture networks over the United States. *J. Hydrometeor.*, 17, 1049–1067.
- **DOI:** 10.1175/JHM-D-15-0196.1
- **Products and versions (Table 4):** 12 configurations of 4 LSMs.

| LSM | Layers | Offline | Reanalysis | Free-running |
|---|---|---|---|---|
| Noah 2.7 | 4 layers, 2 m: 0–10, 10–40, 40–100, 100–200 cm | GLDAS-1 (1°) | CFSR (0.31°); 20CR v2 (1.88°) | CFSv2 (0.94°) |
| Catchment | 3 layers, 2.01 m | MERRA-Land (0.67°×0.5°) | MERRA | GEOS-5 |
| HTESSEL | 4 layers, 2.89 m | ERA-Interim/Land (0.75°) | ERA-Interim | IFS Athena (0.14°) |
| CLM4 | 12 layers, 3.43 m | Qian-forced (1.25°×0.9°) | — | CCSM4 |

  The model grid box containing each station is used.
- **In situ networks and depths:**
  - 19 CONUS networks from ISMN and NASMD (Tables 1–3): AmeriFlux, ARM, AWDN, CHILI, COSMOS, DEOS, ECONet, MAWN, MAW-MO, NOAA HMT, OK-Mesonet, PBO-H2O, SCAN, SDAWN, SNOTEL, SoilSCAPE, USCRN, USDA-ARS, WTX-Mesonet.
  - Sensor types: dielectric, heat-dissipation (ARM, OK-Mesonet), cosmic-ray (COSMOS), GPS reflectometry (PBO-H2O).
  - Observations are interpolated vertically to each LSM's layers.
- **Region and extent:** conterminous U.S.
- **Period:** network-specific "fixed period" chosen subjectively. Records span up to 22 years (ARM).
- **Temporal aggregation:** daily means. The monthly mean is removed. Seasons: DJF, MAM, JJA, SON; JJA is shown.
- **Metrics:**
  - Intraseasonal std dev of daily SM.
  - Memory: e-folding lag of autocorrelation, from lag-1 and lag-2 extrapolation of ln r, harmonic-mean averaged.
  - Spatial decorrelation distance.
  - Random error from the Vinnikov method.
- **Memory definition:** τ where the extrapolated ln r = −1, under a first-order Markov (red-noise) assumption. Observed memory can be error-corrected by shifting the intercept to r = 1. **No drydown fitting.**
- **Direct gridded-vs-probe comparison?** **Yes, for autocorrelation memory and variance**, across 12 gridded LSM, reanalysis and GCM configurations and 19 networks. **Not for drydown τ.** NLDAS is not included.

### Trend rows

| product/version | metric | regime dimension | regime value | direction & magnitude | region/extent | period | networks/depths | source | quote (≤25 words) | tag |
|---|---|---|---|---|---|---|---|---|---|---|
| In situ (all networks) | JJA surface memory | — | network means | Ranges from < 4 d to > 17 d. All-network average 7.9 d. Examples: AWDN 3.7, WTX 3.7, DEOS 15.9, USCRN 14.3, SNOTEL 14.0, SCAN 17.6 d | CONUS | network periods | 19 networks, top model layer | Fig. 6; p. 1061 | "The mean memory for different networks varies from less than 4 to more than 17 days" | full text + figure-read |
| Noah 2.7 GLDAS-1 (offline) | JJA surface (0–10 cm) memory bias | product type | offline | Average −1.9 d. USCRN −8.2, SCAN −7.3, SNOTEL −9.3 d | CONUS | as above | as above | Fig. 6 | "Noah2.7 largely underestimates memory as well, except in the Twentieth Century Reanalysis (20CR)" | figure-read + full text |
| Noah 2.7 CFSR / CFSv2 / 20CR | JJA surface memory bias | product type; spatial scale | reanalysis / free / coarse | CFSR +0.6, CFS −1.7, 20CR +6.9 d. 20CR is coarse (1.88°) | CONUS | as above | as above | Fig. 6; p. 1061 | same | figure-read |
| Catchment (MERRA-Land / MERRA / GEOS-5) | JJA surface memory bias | product type | all configs | Strongly positive: +10.4 / +9.6 / +9.6 d. SNOTEL +23 to +31 d; USDA-ARS +19 to +31 d | CONUS | as above | as above | Fig. 6; p. 1061 | "Model configurations using the Catchment land surface scheme predominantly exhibit strong positive biases ... overly persistent in soil moisture anomalies" | full text + figure-read |
| HTESSEL ERA-I/Land vs ERA-Interim vs IFS | JJA surface memory bias | product type | offline / reanalysis / coupled | ERA-I/Land +9.4 d; ERA-Interim −2.7 d; IFS −2.9 d. (The §6 text says the opposite; Fig. 6 and §8 agree with these values) | CONUS | as above | as above | Fig. 6; §8 p. 1064 | "ERA-Interim Land has positive biases in both while ERA-Interim has negative in both" | figure-read + full text |
| CLM4 / CCSM4 | JJA surface memory bias | product type | offline / free | −1.4 / −5.8 d. Short memory and excess variability | CONUS | as above | as above | Fig. 6; §8 | "CLM4 tends toward excessive variability and short memory" | full text + figure-read |
| All models | memory bias | terrain / soil | SNOTEL (mountain) | Catchment has its largest positive bias here; other models are most negative. Thin rocky soils are not represented | western U.S. | as above | SNOTEL | p. 1061 | "Catchment has some of its largest positive biases over this network where other models generally have some of their strongest negative biases" | full text |
| All models | memory bias | sensor type | heat-dissipation (ARM, OK-Mesonet) | Heat-dissipation sensors imply longer memory and lower variability than dielectric probes, even after error correction. Average model memory bias −1.8 (ARM) and −1.6 (OK) d | OK, KS | as above | ARM, OK-Mesonet | §8; Fig. 6 | "Heat-dissipation sensors have generally low random error, but also lower day-to-day variability and connote longer soil moisture memory" | full text |
| Multi-model | spatial-pattern R of memory | spatial scale | local vs regional networks | Surface layer: local 0.08–0.16 vs regional 0.12–0.19. Shallow layer: regional 0.13–0.25. Lower than for variance | CONUS | as above | as above | Table 6 | "models represent large-scale patterns of memory better than intrastate variations" | full text |
| Noah 2.7 GLDAS | spatial-pattern R of memory | depth / layer | surface / shallow / deep, regional | 0.30 / 0.41 / 0.15. Best pattern correlations among the LSMs | CONUS | as above | as above | Table 6; p. 1061 | "Various configurations with the Noah2.7 LSM show the best pattern correlations." | full text |
| Models (free-running) | spatial-pattern R of memory | product type | free-running, regional | Worst (multi-model surface 0.12; shallow 0.13), possibly from GCM precipitation spectra | CONUS | as above | as above | Table 6; p. 1060 | "Free-running land–atmosphere models perform worst at simulating large-scale patterns of soil moisture memory" | full text |
| Noah 2.7 GLDAS / CFSR / CFS / 20CR | JJA surface std dev bias (dynamic range) | product type | — | −0.005 / −0.006 / −0.007 / −0.011 (network mean 0.017 m³ m⁻³). Too little variability | CONUS | as above | as above | Fig. 5 | — | figure-read |
| Catchment configs | JJA std dev bias | product type | — | −0.014 / −0.015 / −0.011. Strongest negative variability bias | CONUS | as above | as above | Fig. 5; §8 | "The model configurations with the Catchment LSM all show too little variability and long memory" | full text + figure-read |
| ERA-I/Land, CLM4 | JJA std dev bias | product type | offline | +0.011, +0.017. Excess variance | CONUS | as above | as above | Fig. 5; p. 1060 | "Offline versions of both HTESSEL (ERA-Interim Land) and CLM4 exhibit excessive variance of soil moisture." | full text |
| Multi-model | spatial-pattern R of std dev | spatial scale | local vs regional | Local about 0 (−0.01 to 0.12) vs regional 0.22–0.36 | CONUS | as above | as above | Table 5 | "the models verify poorly with the local (mostly state level) networks" | full text |
| In situ, aggregated | memory | spatial scale | N stations averaged (SoilSCAPE, SCAN AL) | Memory from mean autocorrelation rises with aggregation: +14% (SCAN AL, 6–118 km) to about +200% (SoilSCAPE 700s, < 503 m). Std dev changes about −10% | OK, CA, AL | 2002–2014 | SoilSCAPE, SCAN | p. 1058; Figs. 3–4 | "the memory calculated from the mean lagged autocorrelations increases as more stations are averaged together, by 14% ... to nearly 200%" | full text |
| In situ | random error fraction | depth; sensor type | surface → > 1 m | Dielectric 0.18 → 0.12. Heat-dissipation 0.15 → about 0.07. PBO-H2O 0.35; COSMOS 0.32 | CONUS | as above | all | §4, Fig. 2 | "observational errors are generally largest in the surface layer and decrease with depth" | full text |
| Models | spatial decorrelation distance | spatial scale | JJA surface | Models tend to overestimate. Free-running CFS has R = 0.67 across networks, but slope about 1:4 | CONUS | as above | 9 networks | §7, Fig. 8 | "there is a tendency for overestimation of the decorrelation distance" | full text |
| Observations | memory | climate | California vs OK/AL | California memory is longer (prolonged dry season) | site clusters | as above | SoilSCAPE, SCAN | p. 1057–1058 | "The California sites have the longer memories" | full text |

### Null results
- Offline LSMs do no better than coupled runs, and reanalyses do no better than free-running models (abstract; Tables 5–6).
- Variance is not sensitive to aggregating stations within a grid box, but memory is ("not scale resilient").
- No reliable rule exists to scale station memory to grid-box memory ("not advisable").
- SoilSCAPE (20–500 m spacing) shows no correlation–distance relation, because random error swamps the catchment scale.
- Station-data completeness does not predict the aggregation effect.

---

## 5. McColl et al. (2017), GRL

### Metadata
- **Citation:** McColl, K. A., W. Wang, B. Peng, R. Akbar, D. J. Short Gianotti, H. Lu, M. Pan, D. Entekhabi (2017). Global characterization of surface soil moisture drydowns. *Geophys. Res. Lett.*, 44, 3682–3690.
- **DOI:** 10.1002/2017GL072819
- **Products and versions:**
  - SMAP L3 radiometer 36 km SM (O'Neill et al. 2016, v2). Masked for RFI, water > 5%, VWC > 5 kg m⁻², and T < 0 °C.
  - GLDAS Noah 2.7.1, used only for the aridity index Rn/λP.
  - SMAP ancillary soil texture.
  - MODIS MCD12Q1 IGBP collection 5 land cover.
- **In situ networks and depths:** none.
- **Region and extent:** global.
- **Period:** 1 Apr 2015 – 31 Mar 2016.
- **Temporal aggregation:** thinned to about one sample per 3 days.
- **Metrics:** median τ̂ and θ̂w per pixel.
- **Drydown definition:**
  - Consecutive negative increments, without precipitation data.
  - Positive increments < 5% of the site range are ignored.
  - The preceding positive increment must be ≥ 2 × 0.04 (0.08).
  - At least 4 observations (≥ 9 days).
  - Fit: θ = Δθ exp(−t/τ) + θw.
  - θw lies between the full-series minimum and the drydown minimum.
  - R² ≥ 0.7. At least 3 drydowns per pixel.
- **Direct gridded-vs-probe comparison?** **No.** SMAP only. It cites Rondinelli (2015) and Shellito (2016): satellites dry faster than probes.

### Trend rows

| product/version | metric | regime dimension | regime value | direction & magnitude | region/extent | period | networks/depths | source | quote (≤25 words) | tag |
|---|---|---|---|---|---|---|---|---|---|---|
| SMAP L3 (36 km) | τ̂ distribution | — | global | Mode 3 d, heavy right tail. Consistent with in situ 2.8 d (grassland) and 2.5 d (shrubland) from Kurc and Small (2004) | global | 2015–2016 | — | p. 3686, Fig. 2 | "the distribution of τ̂ is highly (positively) skewed, with a mode of τ̂ = 3 days, but a heavy tail" | full text |
| SMAP | τ̂ | climate (U.S. west vs east) | semi-arid west vs central/east | A few days (west) vs about 10 d (central/east) | CONUS | as above | — | p. 3686 | "In the central and eastern U.S., however, the drydown time scale is considerably higher, on the order of 10 days." | full text |
| SMAP | τ̂ | aridity Rn/λP | 0–0.5 → 4.5–5.0 | Decreases: median about 12 d to about 5 d | global | as above | — | Fig. 3 top right | "τ̂ decreases with increasing aridity" | figure-read + full text |
| SMAP | τ̂ | soil texture | sand 0–10% → 90–100% | Decreases: median about 8 d to about 5 d, with large scatter | global | as above | — | Fig. 3 top left | "τ̂ systematically decreases with increasing sand fraction" | figure-read + full text |
| SMAP | τ̂ | land cover (IGBP) | bare, open shrub vs DNF, forests | No clear relation. Medians about 4 d (bare, open shrub) to about 13 d (deciduous needleleaf) | global | as above | — | Fig. 3 bottom | "there is no clear relation between IGBP land cover classes and τ̂" | full text + figure-read |
| SMAP | θ̂w | soil | global | Mode 0.02, which may be a retrieval lower-bound artifact | global | as above | — | p. 3686 | "it is unclear if the peak in θ̂w is physical or a measurement artifact" | full text |
| SMAP vs in situ (literature) | drying rate | product type / spatial scale | satellite vs probe | Satellite drydowns are faster than probes (cited). Attributed to differences in vertical and lateral support, not retrieval error | — | — | — | §3.1 | "differences between satellite and in situ estimates of soil moisture drying rates are likely due to differences between the vertical and lateral support" | full text |
| SMAP | τ̂ bias | temporal sampling | 3-day revisit | Unresolved fast drydowns may bias τ̂ high (sandy, arid). Wet, clay, low-PET drydowns may bias it low (τ̂ < τ). Shellito (2016) found thinning hourly in situ data to 1/3 d⁻¹ had small effect | — | — | — | §3.2 | "Drydowns that occur on time scales smaller than the SMAP repeat time ... potentially positively biasing estimates" | full text |
| SMAP vs McColl 2017a memory | memory | aridity | arid regions | τ̂ (evaporative only) is shortest in arid regions; loss memory including drainage is longest there | global | — | — | §3.1 | "τ̂ is an evaporative time scale that ignores drainage" | full text |

### Null results
- No clear relation of τ̂ with IGBP land cover.
- The authors state LSMs without an explicit 0–5 cm layer cannot be compared directly.

---

## 6. McColl, He, Lu & Entekhabi (2019), JHM

### Metadata
- **Citation:** McColl, K. A., Q. He, H. Lu, D. Entekhabi (2019). Short-term and long-term surface soil moisture memory time scales are spatially anticorrelated at global scales. *J. Hydrometeor.*, 20, 1165–1182.
- **DOI:** 10.1175/JHM-D-18-0141.1
- **Products and versions:**
  - SMAP L2/L3 passive v4 (O'Neill et al. 2018), 36 km, AM overpass.
  - GPM IMERG Final and Late (0.1°), used for mean event precipitation.
  - GEOS-5 Catchment "Nature Run v4" (Reichle et al. 2017a): offline, 9 km native, with an explicit 0–5 cm SSM layer and 0–100 cm RZSM. This is the model underlying SMAP L4, but **without assimilation**.
- **In situ networks and depths:** none. Synthetic stochastic water-balance experiments are in Appendix B.
- **Region and extent:** global, 60°S–60°N (GPM coverage).
- **Period:** 1 Apr 2015 – 31 Mar 2017.
- **Temporal aggregation:** thinned to about one sample per 3 days. The model is filtered like SMAP.
- **Metrics:** τS (short-term memory), τL (long-term memory, median), Spearman ρ(τS, τL), and R² vs SMAP.
- **Memory definitions (hybrid model, Eq. 3):**
  - When P = 0: deterministic decay to θw with τL.
  - When P > 0: red noise with τS.
  - τL comes from drydown fits: θ = Δθ exp(−(t−ΔtP)/τL) + θw. At least 3 observations, increments ≥ 10% of range, R² ≥ 0.7, at least 3 drydowns.
  - τS = −Δt / [2 ln(Fp)], from positive increments and mean event precipitation.
  - Positive SM increments stand in for rain occurrence.
- **Direct gridded-vs-probe comparison?** **No.** The model is compared with SMAP retrievals.

### Trend rows

| product/version | metric | regime dimension | regime value | direction & magnitude | region/extent | period | networks/depths | source | quote (≤25 words) | tag |
|---|---|---|---|---|---|---|---|---|---|---|
| GEOS-5 Catchment Nature Run v4, SSM 0–5 cm | τS | product type | vs SMAP | Systematically underestimated (model mostly about 0.3–0.8 d vs SMAP about 0.5–1.5 d). Spatial pattern is good after linear rescaling: R² = 0.51 | global | 2015–2017 | — | p. 1172, Figs. 3, 4c | "The land surface model systematically underestimates SSM τS in most parts of the world relative to satellite observations" | full text + figure-read |
| Catchment Nature Run SSM | median τL | product type | vs SMAP | Substantially overestimated (model up to about 40–60 d). Spatial R² = 0.063 | global | as above | — | p. 1173, Figs. 4a, 5 | "The land surface model substantially overestimates SSM τL in many locations, relative to satellite observations" | full text |
| Catchment Nature Run RZSM 0–100 cm | τL, τS | depth / layer | RZSM vs SMAP | Worse than SSM: R² 0.033 (τL) and 0.001 (τS). So the mismatch is not explained by SMAP sensing deeper | global | as above | — | p. 1174–1175, Fig. 4b,d | "differences between the model and satellite do not appear to be dominated by ambiguities in the vertical support" | full text |
| Catchment (cause, hypothesis) | τL | spatial scale | point vs grid | The authors suggest LSM parameters may be over-tuned to point probes, which dry slower than SMAP. Runoff and lateral fluxes matter at the point but not at 10–100 km | — | — | — | p. 1173–1174 | "land surface model parameters have been overly tuned to point-scale in situ measurements, which dry at a slower rate compared with SMAP" | full text (hypothesis) |
| SMAP and Catchment SSM | ρ(τS, τL) | climate / wetness | global | SMAP −0.48; model SSM −0.46; model RZSM +0.051. All p < 0.01 | global | as above | — | p. 1175, Fig. 8 | "Using modeled RZSM, the anticorrelation disappears" | full text |
| SMAP | τS, τL | climate (U.S. west vs east) | — | τS is higher in the west; τL is higher in the east (bimodal over North America) | North America | as above | — | p. 1172–1174 | "with τL highest in the east and lowest in the west" | full text |
| SMAP | τS, τL | wetness / PET | median SM | Median SM explains more variance than texture or land cover. Hypothesis: low PET → longer τL and shorter τS | global | as above | — | p. 1176 | "median soil moisture explained more variance compared to the other variables tested" | full text |
| Noah (Shellito 2018, cited) | τL | product type | vs SMAP, CONUS | Noah overestimates τL vs SMAP (cited, not re-derived) | CONUS | — | — | p. 1173 | "the Noah land surface model also overestimated τL in comparisons with SMAP observations over the continental United States" | full text (citation) |
| Red-noise autocorrelation T | memory metric | temporal aggregation | 3 d vs 30 d | At 3-day resolution, T mixes τS and τL and smooths spatial gradients | synthetic / global | — | — | §1, App. C | "an autocorrelation-based memory time scale is often a mixture of relatively high τL and relatively low τS" | full text |
| Estimator caveats | τS, τL | observation error | multiplicative bias; autocorrelated error | A multiplicative bias inflates τS. Autocorrelated errors (e.g., vegetation correction) inflate τL | — | — | — | p. 1176 | "if errors in the soil moisture time series are autocorrelated, they will lead to overestimation of τL" | full text |

### Null results
- The τS–τL anticorrelation is absent in model RZSM (ρ = 0.051).
- Sensitivity tests with soil texture, noise, sampling and climate found no opposite-sign estimation biases (App. B).
- Soil texture and land cover explained less variance than median SM (results not shown).

---

## 7. Akbar et al. (2018), JHM

### Metadata
- **Citation:** Akbar, R., D. J. Short Gianotti, K. A. McColl, E. Haghighi, G. D. Salvucci, D. Entekhabi (2018). Estimation of landscape soil water losses from satellite observations of soil moisture. *J. Hydrometeor.*, 19, 871–889.
- **DOI:** 10.1175/JHM-D-17-0200.1
- **Products and versions:**
  - SMAP L3SMP_E, 9 km enhanced radiometer-only, 06:00 descending. Losses are aggregated to 36 km. Masked for RFI, frozen or snow, water fraction > 1%, and VWC > 7 kg m⁻².
  - CPC Unified gauge precipitation (0.5°), used only for rain occurrence.
  - GLDAS Noah 2.1 P and PET, used only for the UNEP aridity index P/PET.
  - SMAP ancillary sand fraction.
- **In situ networks and depths:** USCRN, a few stations at 06:00 daily (5 cm implied), used for illustration. Fig. 3 shows Stillwater, OK and Tucson, AZ.
- **Region and extent:** CONUS.
- **Period:** May–September of 2015, 2016 and 2017.
- **Temporal aggregation:** native SMAP revisit (1–3 d).
- **Metrics:**
  - Loss function L(θ) = E[−Δz Δθ⁻/Δt | θ], with Δz = 50 mm.
  - Canonical class (A: Stage II; B; AB; ABC; BC; D), chosen by 10-fold cross-validation with 30 replicates.
  - Breakpoints θw′, θ*′, θfc′ and the Stage-II slope s1.
  - Drydown time scale Δz/s1.
  - Fraction of time in each regime.
- **Drydown definition:**
  - Negative increments with < 1 mm/day precipitation (CPC) between observations.
  - Increments < 1% of range are excluded.
- **Direct gridded-vs-probe comparison?** **No systematic comparison.** Two SMAP pixels are shown next to nearby USCRN stations only to illustrate the loss function. NLDAS and L4 are not used.

### Trend rows

| product/version | metric | regime dimension | regime value | direction & magnitude | region/extent | period | networks/depths | source | quote (≤25 words) | tag |
|---|---|---|---|---|---|---|---|---|---|---|
| SMAP L3 enhanced vs USCRN Stillwater, OK | loss function shape | temporal sampling / product type | 2–3 d satellite vs daily probe | The probe resolves drainage (class ABC); SMAP does not (class AB). Both show Stage I and Stage II | NE Oklahoma | May–Sep 2015–17 | USCRN | p. 879, Fig. 3a,b | "the drainage, or percolation process, is reconstructed given the daily USCRN measurements, while in Fig. 3a this was not possible" | full text |
| SMAP vs USCRN, OK | dynamic range / θw′ | spatial scale / wetness | point vs 36 km | Probe θ about 0.12–0.5 m³ m⁻³ with θw′ about 0.15. SMAP θ about 0.05–0.37 with θw′ about 0.08. Probe is wetter with a larger range. The authors say breakpoints are not comparable | Oklahoma | 2015 | USCRN | Fig. 3a,b | "the transition points and plateau (Stage I) are not comparable because of the obvious scale disparity" | figure-read + full text |
| SMAP vs USCRN Tucson, AZ | loss function class | climate (arid) | central AZ | Both class A (Stage II only). Similar slopes (L about 1.5 mm/d at θ about 0.15–0.2) | Arizona | as above | USCRN | Fig. 3c,d | "examples in Figs. 3c and 3d (both in Arizona) only reconstruct the Stage II water-limited regimes" | figure-read + full text |
| SMAP | Stage-II slope s1 | aridity (UNEP P/PET) | hyperarid → humid | 20 → < 5 mm d⁻¹ (m³ m⁻³)⁻¹ | CONUS | as above | — | p. 880; Fig. S3h | "the median slope of Stage II evapotranspiration ranges from 20 mm day−1 (m3 m−3)−1 in hyperarid areas to less than 5" | full text |
| SMAP | drydown time scale Δz/s1 | aridity / wetness | hyperarid SW → humid E | Increases from about 3 d to about 7 d. McColl 2017b gives about 3 to 11 d | CONUS | as above | — | p. 881, Fig. 7 | "gradually increases with increasing wetness, from approximately 3 days in hyperarid regions of the Southwest to 7 days" | full text |
| SMAP | evaporative regime | climate (W–E) | west / Great Plains / Midwest / east | West is Stage II dominated. Great Plains are transitional (AB). Midwest is AB, sometimes with drainage. East/SE is mixed | CONUS | as above | — | p. 880; Figs. 5, 8 | "An east–west divide in hydrologic regimes over CONUS is observed" | full text |
| SMAP | regime shifts | season / interannual (drought) | 2016 → 2017 | Southern Plains and E Montana shift to Stage II in the 2017 drought. Rapid Stage I ↔ II switching during the flash drought | TX/OK; MT/Dakotas/WY | 2015–2017 | — | p. 883, Figs. 9–10 | "large parts of the southern plains (Texas and Oklahoma) revert to a water-limited state" | full text |
| SMAP | θ* | soil texture | sand fraction | θw and θ* decrease with sand. Median θ* is 0.18 m³ m⁻³ (Shellito 2018: 0.15). Reanalysis θ* (Schwingshackl 2017) runs from about 0.15 (W) to 0.4 (E) | CONUS | as above | — | p. 885–886; Fig. S3 | "Median values of uw and u*, in general, decrease with increasing sand fraction" | full text |
| SMAP | loss-fit MSE | land cover (cropland) | Midwest | Largest fit errors, from crop growth, irregular rain and irrigation. Highest R² in the dry S/SW | CONUS | as above | — | p. 881, Fig. 6 | "The largest errors are collocated with croplands in the Midwest." | full text |
| SMAP vs in situ (cited) | drying rate | spatial scale / depth | — | SMAP drydowns are faster than probes (Shellito 2016, cited). Shellito 2018: SMAP dries faster than model ET-based rates at high SM, high PET and sparse vegetation | — | — | — | p. 881, 884 | "Shellito et al. (2016) have reported faster SMAP dry-downs with respect to in situ soil sensors." | full text (citation) |
| SMAP (method) | classification accuracy | noise | σ = 0.04 m³ m⁻³ | < 20% misclassification expected | synthetic | — | — | §3c, Fig. 4 | "we would expect somewhat less than a 20% error in our reported classification efforts for Class AB" | full text |

### Null results
- The relation of θfc with sand fraction is "inconclusive" (limited domain).
- The authors advise against using the derived breakpoints as LSM inputs.
- The 9 km classification matches the 36 km pattern, with more pixelation.
- Shellito 2018 (cited) found minimal dependence of SMAP drying rate on soil texture.

---

## Cross-paper synthesis (inferred unless marked)

1. **Long-memory and stage-II τ in LSMs and reanalyses are too long relative to SMAP.**
   - He (2023): GLDAS-Noah median τL 12.8 d and NCEP-Noah 13.9 d, vs SMAP 6.4 d.
   - McColl (2019): Catchment Nature Run.
   - Shellito (2018), cited: Noah.
   - All of these use **SMAP as the reference, not probes**.
2. **Short-memory (drainage / stage-I) τS is too short in models relative to SMAP** (He 2023; McColl 2019). The effect is strongest with 2 cm top layers.
3. **Against probes, the direction depends on the model** (Dirmeyer 2016):
   - Noah 2.7 configurations have slightly too short JJA autocorrelation memory (GLDAS −1.9 d), except coarse 20CR.
   - Catchment configurations have about +10 d too much memory.
   - These are autocorrelation memories, not drydown τ.
4. **Probes dry more slowly than SMAP** (cited Shellito 2016, Rondinelli 2015). McColl (2019) hypothesises that LSMs tuned to probes therefore inherit long τL. Comparing probe τ with SMAP τ thus mixes support-scale effects with retrieval effects.
5. **Point-scale model vs probe τ (Raoult 2021):**
   - Probes show more τ spread.
   - The model dries faster in short spells and in semi-arid/savanna conditions.
   - The model dries slower in spells longer than 20 days.
   - τ rises with sensor depth.
6. **Dynamic range:**
   - Reanalyses have wilting floors that are too wet (0.13 vs 0.05 m³ m⁻³; He 2023).
   - Noah and Catchment have too little JJA daily variability vs probes; ERA-I/Land and CLM4 have too much (Dirmeyer 2016).
   - USCRN shows a wetter, wider range than SMAP in Oklahoma (Akbar 2018, figure-read).
7. **Methodological cautions:**
   - Memory metrics depend on sampling frequency: 3-day sampling inflates τS (He 2023 USCRN test; McColl 2017, 2019).
   - Station aggregation changes memory by +14% to about +200% (Dirmeyer 2016).
   - Sensor type matters: heat-dissipation probes give longer memory.

**Gap confirmed:** none of these seven papers fits drydown τ, or estimates the loss function, for SMAP L4 or NLDAS-2 Noah and compares it with probe drydowns.
