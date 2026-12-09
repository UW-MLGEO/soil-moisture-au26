# Gridded soil moisture vs in situ: drydown trends from the literature

Compiled 2026-12-08. Goal: how gridded products (SMAP L2/L3/L4, NLDAS-2 Noah, GLDAS, ERA5-Land, other LSMs) differ from in situ probes, especially in **drydown behaviour**: post-rain drying rate, timescale (τ), loss function, recession shape, dynamic range.

## Sources and how each was read

All DOIs checked against Crossref (`https://api.crossref.org/works/<doi>`) on 2026-12-08.

| # | Citation | DOI | Access / how read |
|---|---|---|---|
| P1 | Shellito, P. J., et al. (2016). SMAP soil moisture drying more rapid than observed in situ following rainfall events. *GRL* 43, 8068–8075. | 10.1002/2016GL069946 | Full text from the local PDF (`output/reference/papers/...Shellito...pdf`); text extracted with pypdf. |
| P2 | Shellito, P. J., Small, E. E., & Livneh, B. (2018). Controls on surface soil drying rates observed by SMAP and simulated by the Noah land surface model. *HESS* 22, 1649–1663. | 10.5194/hess-22-1649-2018 | Full text, HTML (CC-BY). |
| P3 | Beck, H. E., et al. (2021). Evaluation of 18 satellite- and model-based soil moisture products using in situ measurements from 826 sensors. *HESS* 25, 17–40. | 10.5194/hess-25-17-2021 | Full text, HTML (CC-BY), plus Table 1 (xlsx) and Figs. 3–4 (PNG). Values marked "fig-read" were read by eye off Fig. 3b–d and are about ±0.01–0.02. |
| P4 | Rondinelli, W. J., et al. (2015). Different rates of soil drying after rainfall are observed by the SMOS satellite and the South Fork in situ soil moisture network. *JHM* 16, 889–903. | 10.1175/JHM-D-14-0137.1 | Full text, HTML from journals.ametsoc.org (it was served free). The values in Table 1 and Table 2 were not in the HTML text ("View Table"). |
| P5 | Tso, C.-H. M., et al. (2023). Multiproduct characterization of surface soil moisture drydowns in the United Kingdom. *JHM* 24, 2299–2319. | 10.1175/JHM-D-23-0018.1 | Full text, HTML (CC-BY 4.0). The values in Tables 1–4 were not in the HTML text. |
| P6 | Farmani, M. A., et al. (2025). Do land models miss key soil hydrological processes controlling soil moisture memory? *HESS* 29, 547–566. | 10.5194/hess-29-547-2025 | Full text, HTML (CC-BY). |

Caveat: **P2 has no in situ data.** It compares SMAP retrievals with NLDAS-2 Noah. It is included because it is the main SMAP-vs-NLDAS drydown paper, and it can be combined with P1 (SMAP vs in situ) to infer how Noah compares with in situ.

Column key: **FT** = stated in the full text (text, table, or figure caption); **FIG** = read off a figure; **INF** = my inference from the paper, not stated by the authors.

---

## Trend rows

Columns: product/version | metric | regime dimension | regime value | direction and magnitude | region/extent | period | in situ networks/depths | source location | verbatim quote (≤25 words) | FT/FIG/INF

### P1 — Shellito et al. 2016 (GRL): SMAP L2 vs upscaled in situ at core validation sites

Common context for all P1 rows:
- **Product:** SMAP L2SMP v3, SCA-V baseline algorithm, descending (~6 AM), on a 36 km grid centred on each CVS.
- **In situ:** 17 CVS (US, Canada, Spain, Australia, Netherlands). Upscaled networks of probes at 5 cm (horizontal), except Yanco and Kyeamba, where probes are vertical (0–5.8 cm). Sampled every ≤60 min.
- **Drydowns:** 193 events. 63 events had acceptable exponential fits for all three series.
- **Period:** 31 Mar 2015 to 1 Mar 2016.
- **Rain screening:** NLDAS-2 or GLDAS-1 precipitation (≥5 mm per 24 h starts an event; >2 mm ends it). Start and end times were then adjusted by hand.

| # | Product | Metric | Regime dim. | Regime value | Direction & magnitude | Region | Period | In situ | Source | Quote | Type |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | SMAP L2SMP v3 | Exponential τ (median) | Time since rain (whole drydown) | 63 drydowns | SMAP τ 4.08 d vs in situ 7.33 d, **44% shorter**. 53 of 63 events fall below the 1:1 line. | 17 CVS, global | 2015-03 to 2016-03 | Upscaled 5 cm probes | §3.1, Table 1, Fig. 2a | "the median SMAP drying timescale is 44% shorter and the magnitude of drying is 35% greater than in situ measurements" | FT |
| 2 | SMAP L2SMP v3 | Drydown magnitude A (dynamic range of the recession) | Whole drydown | 63 drydowns | A = 0.152 (SMAP) vs 0.113 m³/m³ (in situ), **+35%** | as above | as above | as above | §3.1, Table 1, Fig. S19 | "The magnitude of soil drying, based on A (equation (1)), is 35% greater when estimated from SMAP data" | FT |
| 3 | SMAP L2SMP v3 | Final/asymptotic θf (lower bound of the recession) | Dry end | 63 drydowns | 0.092 vs 0.090 m³/m³. **Null**: essentially the same floor. The extra range is at the wet end. | as above | as above | as above | Table 1 | (table values only) | FT (values); INF (wet-end interpretation) |
| 4 | SMAP L2SMP v3 | Finite-difference drying rate dθ/dt (median per day bin) | Time since rain | Days 1–6 | SMAP faster by **1.6, 2.7, 2.4, 2.1, 1.7, 1.6×** on days 1–6 (mean 2.0×) | as above | as above | Daily in situ (inSitu_daily), 193 drydowns | §3.2, Fig. 3 | "In days 1 through 6, median drying rates are 1.6, 2.7, 2.4, 2.1, 1.7, and 1.6 times greater, respectively, for SMAP" | FT |
| 5 | SMAP L2SMP v3 | dθ/dt | Time since rain | >6 days | **Null**: no difference after day 6 | as above | as above | as above | §3.2 | "There is no apparent difference between SMAP and inSitudaily drying rates after day 6." | FT |
| 6 | In situ subsampled to SMAP times (control) | τ, A, dθ/dt | Sampling frequency | 1–3 d revisit vs ≤1 h | **Null**: τ 7.30 vs 7.33 d; A 0.111 vs 0.113. Sampling does not cause the difference. | as above | as above | as above | §3.1–3.2, Table 1, Fig. 2b | "Restricting in situ observations to times of SMAP observations does not change the drying timescale, magnitude, or rate." | FT |
| 7 | SMAP L2SMP v3 | ubRMSE | Drydown periods only | 2005 drydown days | ubRMSE 0.033 m³/m³ (meets the 0.04 target) even though the dynamics differ | as above | as above | as above | §3 | "Meeting the SMAP validation goal (ubRMSE ≤ 0.04 cm3 cm−3) at CVS does not guarantee that the dynamics of drying events ... are accurate" | FT |
| 8 | SMAP L2SMP v3 | Exponential-fit acceptability (τ CI excludes 0) | Sampling frequency | — | Acceptable fits: SMAP 74 of 193 vs in situ 188 of 193. τ uncertainty 1.29 d (SMAP) vs 0.19 d (in situ). | as above | as above | as above | §2.3.1, Table 1 | "the lower SMAP observation frequency increases parameter uncertainty" | FT |
| 9 | SMAP L2SMP v3 | τ | Depth (probe orientation) | Vertical 0–5.8 cm probes (Yanco, Kyeamba) vs horizontal 5 cm | **Null**: Australian vertical-probe sites gave results similar to the other sites | AU sites | as above | Vertical probes | §4 | "The two Australia sites yield similar results to those from other sites, despite having vertically inserted probes" | FT |
| 10 | SMAP (L-band) | Mechanism | Depth / wetness | Wet, just after rain | Attributed to shallow and wetness-dependent L-band sensing depth (~1 cm when very wet) vs 3.5–6.5 cm probe support | — | — | — | §4 | "SMAP measures shallower soil moisture than in situ probes, especially after rainfall." | FT |

### P2 — Shellito et al. 2018 (HESS): SMAP L3 enhanced vs NLDAS-2 Noah (no in situ)

Common context for all P2 rows:
- **Products:** SMAP L3SMP_E v1 (9 km, AM only, quality-flagged) vs NLDAS-2 Noah layer 1 (0–10 cm). Noah values were sampled at SMAP overpass times.
- **Domain:** NLDAS domain, 25.1–52.9° N, 124.9–67.1° W. 79,987 active SMAP pixels.
- **Period:** 31 Mar 2015 to 27 Jan 2017.
- **Data:** about 4.74 million paired drying rates. Drydowns start after >5 mm per 24 h of NLDAS precipitation, end before ≥2 mm more, and last at least 3 days.
- **Ancillary data:** PE from NLDAS-2 (modified Penman), vegetation from MODIS NDVI, texture from STATSGO.

| # | Product | Metric | Regime dim. | Regime value | Direction & magnitude | Region | Period | In situ | Source | Quote | Type |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 11 | NLDAS-2 Noah (vs SMAP) | dθ/dt | Time since rain | First days | Noah drying is **~2× slower** than SMAP right after rain | NLDAS domain | 2015-03 to 2017-01 | None | §3, Fig. 6b | "Directly following precipitation, drying rates are higher based on SMAP data than simulated by Noah, by a factor of 2" | FT |
| 12 | NLDAS-2 Noah (vs SMAP) | dθ/dt | Time since rain | ≥ ~8–10 d | Crossover: after about 10 d, Noah dries as fast as or slightly faster than SMAP. The conclusions give the crossover at 8 d. | as above | as above | None | §3, §5, Fig. 6b | "After about 10 days, Noah drying rates are equal to or slightly faster than SMAP rates." | FT |
| 13 | NLDAS-2 Noah | Recession shape | Time since rain | Whole drydown | Noah recession is **more linear** (slower early, stays nonzero longer). SMAP rates approach 0 after ~10 d. | as above | as above | None | §4 | "drying rates are slower directly after rainfall and persist at nonzero values for longer than SMAP rates do, indicating a more linear drying process" | FT |
| 14 | NLDAS-2 Noah | Equivalent evaporation (dθ/dt × layer depth) | Time since rain | Day ~1 / >5 d | Both about 0.8 mm/d right after rain. Noah is higher than SMAP after about 5 d (its 10 cm layer vs SMAP's 5 cm). | as above | as above | None | §3, Fig. 6c | "The SMAP and Noah equivalent evaporation rates are similar (∼0.8 mm day−1) directly following rainfall" | FT |
| 15 | NLDAS-2 Noah | dθ/dt | Wetness × PE | 10 VSM bins × PE terciles | Both increase with VSM and PE. SMAP is more sensitive to PE. The difference is **about 4-fold** (Fig. 7a vs 7d). Noah has no plateau at low PE and high VSM. | as above | as above | None | §3.1, §3.4.2, Fig. 7 | "SMAP shows a larger sensitivity to PE than Noah does and much faster drying rates overall." | FT |
| 16 | SMAP and Noah | Evaporative efficiency (dθ/dt·Δz / PE), i.e. a loss-function slope | Wetness, PE | All | Nearly linear in VSM and independent of PE in both (**null across PE**). Indicates a water-limited (stage-II) regime. | as above | as above | None | §3.1, §4 | "evaporative efficiency depends almost linearly on soil moisture and is not affected by the PE rate, for both SMAP and Noah" | FT |
| 17 | NLDAS-2 Noah | Evaporative efficiency | Vegetation (NDVI) | Lowest to highest of 8 NDVI quantiles | SMAP EE **falls 2–3×** from sparse to dense vegetation. Noah shows little or no effect (a weak decrease in the wettest tercile only). | as above | as above | None | §3.2, Fig. 9 | "Evaporative efficiency decreases by a factor of 2 to 3 between the lowest and the highest vegetation quantiles." | FT |
| 18 | NLDAS-2 Noah | Evaporative efficiency / dθ/dt | Soil texture | Sand, sandy loam, loam, silt loam | SMAP: only minor texture differences. Noah: sand EE is **about 5×** the other classes in wet soil. Noah is over-sensitive to texture. | as above | as above | None | §3.3, Fig. 10 | "In wet soil conditions, the median evaporative efficiency for sand is approximately 5 times higher than that of other texture classes." | FT |
| 19 | Noah 3.4.1 at 6 US CVS | dθ/dt | Depth (model layer) | Layer 1 of 0–5 cm vs 0–10 cm | Thinner layer raises drying rate by only **6%** (slope 1.06, R = 0.93). Model structure, not layer depth, explains the gap with SMAP. | Fort Cobb, Little River, Little Washita, Marena, St. Joseph's, Walnut Gulch | as above | None | §3.4.2, Fig. 12 | "Drying rates increase by only 6 % when the shallower layer is used." | FT |
| 20 | NLDAS-2 Noah | Median dθ/dt (map) | Climate / aridity (geography) | Arid SW vs wetter regions | Medians are similar in the arid Southwest, where events are small and infrequent. SMAP is much faster than Noah in wetter regions. | as above | as above | None | §3, Fig. 1c–d | "Median drying rates from SMAP and Noah are similar in the southwest region of the continent where precipitation events are small and infrequent." | FT |
| 21 | NLDAS-2 Noah | Vegetation forcing | Vegetation climatology vs observed | FG (climatology) vs NDVI | **Null**: no clear departures of NDVI from climatology at 6 sites, and using FG gives the same Fig. 9. Noah's weak vegetation sensitivity is structural. | 6 sites | as above | None | §3.4.1, Fig. 11 | "This suggests the Noah model structure is the source of the limited sensitivity of drying to vegetation amount" | FT |
| 22 | SMAP + Noah, combined with P1 | dθ/dt | Time since rain | Days 1–6 | INF: SMAP dries ~2× faster than in situ (P1) and ~2× faster than Noah (P2). This **suggests** Noah 0–10 cm early drying rates may be roughly comparable to 5 cm probes. Not tested: different sites, years, and SMAP versions. | — | — | — | P1 §3.2 + P2 Fig. 6b | — | INF |

### P3 — Beck et al. 2021 (HESS): 18 products vs 826 in situ sensors (correlation, not drydown-specific)

Common context for all P3 rows:
- **Period:** 31 Mar 2015 to 16 Sep 2019.
- **In situ:** ISMN sensors at 5 ± 2 cm (USA 692, Europe 117, Australia 17), each with >1 yr of 3-hourly data.
- **Metric:** Pearson R at 3-hourly resolution, insensitive to bias and variance.
  - **R_hi:** variability from 3-hourly to monthly. This is the band that contains drydowns.
  - **R_lo:** the 30-day moving mean.
- **Screening:** frozen or snow periods excluded using ERA5.
- **Product layers:**
  - SMAP L4 v4: 0–5 cm.
  - GLDAS-Noah 2.1: 0–10 cm, GPCP-forced.
  - ERA5-Land: 0–7 cm.
  - ERA5: 0–7 cm, with ASCAT data assimilation.
  - SMAP L3E v3.

| # | Product | Metric | Regime dim. | Regime value | Direction & magnitude | Region | Period | In situ | Source | Quote | Type |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 23 | Several (overall ranking) | Median R (3-hourly) | All | All sites | HBV-MSWEP 0.78 > ERA5-Land 0.72 = SMAPL3E_SWI 0.72 > GLEAM 0.71 > **SMAPL4 0.70** > ERA5 0.68 > SMAPL3E 0.65 > **GLDAS-Noah 0.60** (lowest model) | Mostly US/Europe | 2015-03 to 2019-09 | ISMN 5 ± 2 cm, 826 sensors | §3.5–3.6, Fig. 3a | "The best-to-worst performance ranking of the six open-loop models was HBV-MSWEP, HBV-ERA5, ERA5-Land, HBV-IMERG, VIC-PGF, and GLDAS-Noah." | FIG (numbers), FT (ranking) |
| 24 | Several | Median R_hi (fast, drydown band) | Timescale | 3-hourly to monthly | GLDAS-Noah 0.44, SMAPL4 0.52, SMAPL3E 0.52, SMAPL3E_SWI 0.53, ERA5 0.56, ERA5-Land 0.57, HBV-MSWEP+SMAPL3E 0.70 | as above | as above | as above | Fig. 4b | (figure values) | FIG |
| 25 | Several | Median R_lo (slow) vs R_hi | Timescale | Monthly+ vs sub-monthly | R_lo is much higher than R_hi for every product: SMAPL4 0.79 vs 0.52; ERA5-Land 0.76 vs 0.57; GLDAS-Noah 0.63 vs 0.44; SMAPL3E 0.76 vs 0.52. Fast (event and drydown) dynamics are the weakest component. | as above | as above | as above | Fig. 4a–b | (figure values) | FIG (values); INF (drydown reading) |
| 26 | SMAP L3E, SMOS, AMSR2, ASCAT, ESA-CCI | ΔR from SWI exponential filter (T = 5 d) | Depth / time smoothing | With vs without SWI | R rises for every satellite product: SMAPL3E +0.07, SMOS +0.17, AMSR2 +0.12, ASCAT +0.10, ESA-CCI +0.11. Partly attributed to the shallow (1–2 cm) penetration vs 5 cm probes. | as above | as above | as above | §3.2, Fig. 3a | "it improves the consistency between the in situ measurements at 5 cm depth and the microwave signals, which often have a penetration depth of just 1–2 cm" | FT |
| 27 | SMAP L3E | Median R by climate | Climate (Köppen) | Arid B / Temperate C / Cold D | SMAPL3E ≈ C 0.75, B 0.62, D 0.61. Every satellite product is lower in cold climates. | as above | as above | as above | §3.3, Fig. 3b | "All single-sensor satellite products achieved lower R values in cold climates" | FT (direction), FIG (values) |
| 28 | SMAP L4, GLDAS-Noah, ERA5-Land | Median R by climate | Climate (Köppen) | B / C / D | Models are also lower in cold climates. SMAPL4 ≈ C 0.73, B 0.68, D 0.68. GLDAS-Noah ≈ C 0.70, B 0.65, D 0.61. ERA5-Land ≈ C 0.74, B 0.72, D 0.69. | as above | as above | as above | §3.3, Fig. 3b | "since the models also tend to exhibit lower R values in cold regions ... it could also be that the in situ measurements are of lower quality" | FT (direction), FIG (values) |
| 29 | AMSR2, SMOS vs SMAP L4/ERA5-Land/GLDAS-Noah | Median R by vegetation | Vegetation (mean LAI) | LAI <2 vs >2 m²/m² | AMSR2 and SMOS are markedly lower at LAI >2. **Null** for SMAPL4, ERA5-Land and GLDAS-Noah (sparse ≈ dense, within ~0.01–0.02). | as above | as above | as above | §3.3, Fig. 3c | "AMSR2 and SMOS ... showed markedly lower R values for sites with mean leaf area index >2 m2 m−2" | FT (AMSR2/SMOS), FIG (null for models) |
| 30 | Satellites vs SMAP L4 | Median R by terrain | Terrain (mean slope) | <2° vs >2° | Most satellite products are worse in steep terrain: SMAPL3E ≈ flat 0.67 vs steep 0.57. **Null** for SMAPL4 (≈ 0.70 both) and roughly for ERA5-Land. GLDAS-Noah ≈ 0.62 vs 0.57. | as above | as above | as above | §3.3, Fig. 3d | "Most satellite products performed worse in terms of R in areas of steep terrain" | FT (satellites), FIG (models) |
| 31 | Open-loop LSMs (GLDAS-Noah, ERA5-Land, VIC) | Median R | Precipitation forcing quality | Forcing dataset | Model ranking tracks the quality of the precipitation forcing, so forcing dominates the error | as above | as above | as above | §3.5 | "these results confirm that precipitation is by far the most important determinant of soil moisture simulation performance" | FT |
| 32 | SMAP L4 (Catchment), ERA5/ERA5-Land (H-TESSEL), GLEAM | Median R | Model complexity | Complex LSM vs calibrated bucket (HBV) | Complex LSMs are **not better** than calibrated HBV. Calibration adds +0.12 to +0.16 to median R; SMAP L3E data assimilation adds +0.00 to +0.06. | as above | as above | as above | §3.5, §3.7 | "soil moisture estimates from complex data-intensive models ... are not necessarily more accurate than those from relatively simple, calibrated models (HBV)" | FT |
| 33 | ERA5 (ASCAT DA) vs ERA5-Land | Median R | Data assimilation | DA vs open loop | ERA5 0.68 < ERA5-Land 0.72 < HBV-ERA5 0.74. DA did not help ERA5. | as above | as above | as above | §3.6 | "assimilating satellite soil moisture estimates (ERA5) was less beneficial than either increasing the model resolution (ERA5-Land) or improving the soil moisture simulation efficiency" | FT |
| 34 | Product layer depths | Vertical support | Depth | Mean layer depth | SMAPL4 2.5 cm; ERA5/ERA5-Land 3.5 cm; GLEAM 5 cm; GLDAS-Noah 0–10 cm (5 cm); VIC 15 cm. In situ is 5 cm. INF: a thicker layer (GLDAS-Noah) should damp drydowns, consistent with its lowest R_hi. | — | — | — | §2.1, Table 1 | "The average depth of the soil layer ... is 2.5 cm for SMAPL4, 3.5 cm for ERA5 and ERA5-Land" | FT (depths); INF (link to R_hi) |

### P4 — Rondinelli et al. 2015 (JHM): SMOS L2 vs South Fork (Iowa) network

Common context for all P4 rows:
- **Product:** SMOS L2 SM v5.51 at the 3 DGG pixels nearest the watershed (~40 km footprint).
- **In situ:** South Fork network of 20 nodes (15 USDA + 5 Univ. Iowa). Hydra Probes at 5 cm, sensing about 3.5–6.5 cm.
- **Period and events:** DOY 115–330 of 2013, 9 drydowns.
- **Land cover:** 82% row crops (maize and soybean).
- **Supporting evidence:** an Agro-IBIS model and a 1 × 1 km maize field with 16 probes at 1.5 cm and 16 at 4.5 cm.

| # | Product | Metric | Regime dim. | Regime value | Direction & magnitude | Region | Period | In situ | Source | Quote | Type |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 35 | SMOS L2 v5.51 | Initial drying rate D_i from an exponential fit | Time since rain (t = 0) | 9 drydowns | SMOS D_i > network D_i in 7 of 9 cases. Network max 0.03 m³/m³/d; SMOS ≥0.10 m³/m³/d in 4 cases. **Null** in cases 5 and 7 (0.01–0.02 vs 0.01). | South Fork Iowa River watershed, US | 2013 growing season | South Fork, Hydra Probe 5 cm | §4, Table 1 | "The rate of soil drying after significant rainfall observed by SMOS is found to be higher than the rate observed by a ... soil moisture network" | FT |
| 36 | (Model and field probes) | Drying rate by layer | Depth | 0–3 (and 0–5) cm vs 4–6 cm | Surface layers dry faster initially. D_i for 0–3 cm ≈ D_i for 0–5 cm. 0–3 cm starts 0.06 m³/m³ wetter, then is ≤0.01 drier after ~1.5 d. | Ames, IA maize field | 2011 | CS-616 probes at 1.5 and 4.5 cm | §5a–b, Figs. 5–7, Table 2 | "soil layers closer to the soil surface initially dry at a higher rate following significant rainfall than layers of soil farther from the soil surface" | FT |
| 37 | SMOS L2 v5.51 | Bias, R, RMSE | All conditions | Growing season | SMOS **drier by ≥0.05 m³/m³**. R 0.64–0.68; RMSE 0.079–0.082 m³/m³. | as above | 2013 | as above | §5c, Fig. 8 | "SMOS near-surface soil moisture is drier than the South Fork (by at least 0.05 m 3 m −3 )" | FT |
| 38 | (Model and field probes) | Bias / RMSE between layers | Depth; sampling time | 0–3 vs 4–6 cm | **Null for bias**: no dry bias between layers, so the depth mismatch cannot explain SMOS's dry bias. Depth mismatch adds RMSE: model 0.015 → 0.043 m³/m³ at SMOS overpass times; field network 0.019. | as above | 2011 | as above | §5c, Figs. 9–10 | "The conclusion that SMOS and the network observe different layers of the soil ... cannot explain the dry bias." | FT |
| 39 | SMOS L2 v5.51 | Noise (residual RMSE of the drydown fit) | — | All 9 cases | SMOS is noisier than the network in every case | as above | 2013 | as above | §4, Table 1 | "SMOS observations are noisier (have a higher RMSE) than the network observation in each case." | FT |
| 40 | L-band retrieval | Wet/dry timing of differences | Time since rain; wetness | During and after rain vs end of long dry spells | Surface layer is wetter than the probe layer during and just after rain, and slightly drier near the end of long dry spells (amplified dynamic range at both ends) | as above | as above | as above | §6 | "The surface layer water content also tends to be less than the network water content near the end of longer periods of dry weather." | FT |

### P5 — Tso et al. 2023 (JHM): UK multiproduct τ, including LSM and satellite-merged products vs COSMOS-UK

Common context for all P5 rows:
- **Period:** 2016–2018, daily data.
- **Products:**
  - CHESS-land (JULES LSM), layer 0–10 cm, and CHESS_adj, which depth-weights the layers to the COSMOS D86.
  - TCM: a triple-collocation merge of ASCAT + SMAP L3E + CHESS, at 1 km.
  - G2G: hydrological model, whole soil column.
  - SMUK: statistical model.
- **In situ:**
  - COSMOS-UK, 51 cosmic-ray neutron sites (effective depth ~15–83 cm).
  - TDT probes at 10 cm.
- **Fitting:** θ = a·exp(−t/τ) + θ_wp. Keep fits with R² ≥ 0.7 and τ ≤ 100 d.
- **Event definition:** ≥5 consecutive days of decreasing θ, or rainless days (<1 mm/d, at least 5 days).

| # | Product | Metric | Regime dim. | Regime value | Direction & magnitude | Region | Period | In situ | Source | Quote | Type |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 41 | TCM (2/3 satellite), CHESS (JULES 0–10 cm), SMUK, G2G | Pixel-median τ (mean across pixels) | Season | Summer (JJA) | SMUK ≈ CHESS ≈ 11 d; TCM mean 7.86 d. 75th percentiles: SMUK 13.4, G2G 33.2, CHESS 12.6, TCM 9.0 d. | Great Britain, 1–2 km | 2016–18 | — (gridded) | §3b, Figs. 5–6 | "TCM gives the lowest estimates among the products with a mean τ of 7.86 days" | FT |
| 42 | as above | Pixel-median τ | Season | Winter (DJF) | τ about **2× longer** in winter. Means: SMUK 30.9, G2G 56.2, CHESS 30.2, TCM 16.5 d. Spread rises 2–3×. | as above | as above | — | §3b, Fig. 6b | "On average, the range of winter τ ¯ values are roughly twice of that in summer." | FT |
| 43 | TCM vs CHESS | Pixel-median τ | Depth (satellite vs LSM) | All year | TCM τ ≈ **half** of CHESS. All-year means: SMUK 17.9, G2G 47.7, CHESS 17.8, TCM 10.0 d. | as above | as above | — | §3b, Fig. 6c | "the TCM estimate of τ ¯ is typically half that of CHESS as it includes the satellite products that use a much shallower soil depth" | FT |
| 44 | CHESS_adj (JULES) vs COSMOS-UK | Event τ (rainless-day events, R² ≥ 0.7 in both) | In situ vs LSM | Paired events | τ well correlated. Body text: **COSMOS τ > CHESS τ**, often by >10 d, partly from non-decreasing COSMOS θ on rainless days. ⚠ The abstract says the opposite ("bias of lower τ for COSMOS"). Table 4 slopes not extracted. | COSMOS-UK sites | 2016–18 | COSMOS-UK CRNP | §3c, Fig. 10, Fig. S5 | "we observe a bias for in situ observations (i.e., COSMOS-UK) to have a greater τ than LSM (i.e., CHESS)" | FT (internally inconsistent) |
| 45 | TDT probes vs other products | Event τ | Depth / support | 10 cm point probes | TDT probes give **smaller τ** than the other products. COSMOS vs TCM has slope and R closest to 1. | COSMOS-UK sites | as above | TDT at 10 cm, COSMOS | §3c, Table 4 | "COSMOS versus TCM has the slope and Pearson's correlation closest to 1.0, while TDT probes tend to return smaller τ values than other products." | FT |
| 46 | All products | τ | Season / PE (excess soil moisture) | Summer vs winter | Seasonality is the dominant control: low τ in summer, >40 d in winter. Shift from drainage-only (winter) to drainage + ET (summer). | as above | as above | COSMOS-UK | §3c, Figs. 8–9, §5 | "In all datasets, τ is strongly influenced by seasonality—low in summer while being very high (>40 days) in winter." | FT |
| 47 | CHESS, G2G, TCM (not SMUK) | τ vs topsoil carbon | Soil (organic carbon) | High-carbon (peaty) soils | **Negative** Spearman correlation: shorter τ on high-carbon soils, contrary to the authors' expectation | GB | as above | — | §3b, Table 3 | "their τ ¯ values tend to be considerably lower than the rest of the United Kingdom (with the exception of SMUK)" | FT (direction; coefficients in Table 3 not extracted) |
| 48 | SMUK, CHESS vs G2G, TCM | τ | Land cover | Arable vs others; woodland vs grass | Arable has lower τ in SMUK and CHESS but higher τ in G2G and TCM. CHESS: broadleaf > grass > conifer. SMUK: grass > woodland. Products disagree on the sign. | GB | as above | — | §3b, Fig. 7 | "For arable land use, τ ¯ tend to be lower than others for SMUK and CHESS, while higher for G2G and TCM." | FT |
| 49 | CHESS (JULES) | τ | Land cover (urban) | London, Birmingham, winter | Urban cells dry faster (lower τ) because they are represented as near-impermeable | GB | as above | — | §3b | "there also appears to be an influence of the urban areas in these two products which gives a faster drydown" | FT |
| 50 | CHESS vs COSMOS | τ | Latitude | Site latitude | **Null**: no noticeable latitude effect on paired τ | COSMOS-UK | as above | COSMOS-UK | §3c, Fig. 10 | "There is no noticeable latitude effect on τ" | FT |
| 51 | All products | τ | Soil type, land cover | — | **Null / inconclusive**: no strong conclusion on soil or land-cover controls (short record, weak UK dry spells) | GB | as above | — | §4 | "This may explain why we do not have a strong conclusion about the role of soil type and land cover type on the drying times." | FT |
| 52 | All products | R vs Lin's concordance (LCC) | — | Pairwise at COSMOS sites | Median pairwise R >0.65, but LCC is very low: products track timing but not values or dynamic range | COSMOS-UK | as above | COSMOS, TDT | §3a, Fig. 4 | "while many of the soil moisture are well correlated with each other, they reproduce each other poorly" | FT |

### P6 — Farmani et al. 2025 (HESS): Noah-MP (NLDAS-2 forced) memory vs SMAP L3 (surface) and ISMN (root zone)

Common context for all P6 rows:
- **Model:** Noah-MP with advanced hydrology, NLDAS-2 forcing, 0.125°, CONUS. Surface layer 0–5 cm.
- **Configurations:**
  - MF_CH: Brooks–Corey / Clapp–Hornberger hydraulics, typical of LSMs.
  - VG variants: MF_VGM, MF_VGM0, MF_VGM200, and DPM_VGM (adds preferential flow).
- **References:**
  - Surface: SMAP L3, 9 km, AM, not quality-filtered.
  - Root zone: ISMN, 654 sites, top 1 m averaged, resampled to SMAP times.
- **Period:** 2015–2019.
- **Memory metrics** (McColl et al. 2019 hybrid):
  - τ_L: water-limited, the exponential drydown timescale.
  - τ_S: energy-limited / drainage.
- **Regions:** dry = NDVI < 0.45, wet = NDVI > 0.45.

| # | Product | Metric | Regime dim. | Regime value | Direction & magnitude | Region | Period | In situ | Source | Quote | Type |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 53 | Noah-MP MF_CH (BC/CH hydraulics) | Surface τ_L (median) | Vegetation / aridity | Dry (NDVI < 0.45) | **Overestimate**: 10.53 d vs SMAP 8.47 d (+24%). VG runs ≈ 8.6 d. | CONUS | 2015–19 | SMAP L3 as reference | §3.1, Fig. 4a | "the PDF of the surface SMM from MF_CH ... exhibits a higher median of 10.53 d compared to SMAP's 8.47 d (overestimation)" | FT |
| 54 | Noah-MP MF_CH | Surface τ_L | Vegetation / humidity | Wet (NDVI > 0.45) | **Underestimate**: 8.03 d vs SMAP 10.71 d. VG runs 10.72–12.05 d. SMAP is less reliable here (vegetation water). | CONUS | as above | SMAP L3 | §3.1, Fig. 4b | "the SMM PDF of MF_CH (median of 8.03 d) significantly deviates from the SMAP PDF (median of 10.71 d), showing an underestimation" | FT |
| 55 | Noah-MP MF_CH vs VG | Surface τ_L spatial pattern | Climate / aridity | Humid East vs arid West | SMAP: longer τ_L in the humid East, shorter in the arid West. CH inverts this (longer in the West). Pixel correlation with SMAP is −0.10 (CH) and 0.15 (VG). | CONUS | as above | SMAP L3 | §3.1, Fig. 3, Fig. S2 | "The MF_CH experiment displays a spatial pattern that contrasts with the SMAP data, with a longer memory in the arid western regions" | FT |
| 56 | Noah-MP | Surface τ_S (drainage memory) | Vegetation / aridity | Dry; wet | Dry: CH 1.9 d vs SMAP 2.02; VG ≈ 2.09. Wet: CH 1.26 vs SMAP 1.56; DPM 1.43; MF_VGM 1.48. CH **underestimates** short-term memory (drains too fast). | CONUS | as above | SMAP L3 | §3.1, Figs. 5–6 | "MF_CH with a median of 1.9 d underestimates SMAP with a median of 2.02 d" | FT |
| 57 | Noah-MP | Root-zone τ_L (0–1 m) | Vegetation / aridity | Dry | CH 19 d vs **ISMN 23 d** (underestimate). DPM_VGM 25 d (closest per authors). | CONUS, ISMN sites | as above | ISMN, 654 sites, ≤1 m | §3.2, Fig. 8a | "MF_CH has a different probability distribution function and a lower median of 19 d compared to that of the ISMN (median of 23 d)" | FT |
| 58 | Noah-MP | Root-zone τ_L | Vegetation / humidity | Wet | CH 9.8 d vs **ISMN 18 d** (~half). DPM_VGM 19 d. | as above | as above | as above | §3.2, Fig. 8b | "MF_CH shows a smaller τ L value (median of 9.8 d) than that of the ISMN (median of 18 d)" | FT |
| 59 | Noah-MP (all configs) | Root-zone τ_S | Vegetation / aridity | Wet; dry | Wet: model ≈ 2 d vs ISMN 2.5 d (underestimate). Dry: model ≈ 2.7 d vs ISMN 2.1 d (overestimate). | as above | as above | as above | §3.2, Fig. 10 | "the wet regions tend to underestimate τ S , with the ISMN reporting a median of 2.5 d and Noah-MP experiments a median of around 2 d" | FT |
| 60 | Noah-MP (all configs) | Root-zone τ_L spread | — | All ISMN sites | ISMN has a much wider τ_L range than any model run (models are too homogeneous). Site-level correlation is only 0.05 → 0.12 (CH → VG) and 0.15 (DPM). | as above | as above | as above | §3.2, Fig. 8, Fig. S5 | "The ISMN, however, shows a large range of long-term SMMs compared with all the Noah-MP experiments" | FT |
| 61 | LSMs in general (secondary, citing He et al. 2023 and McColl et al. 2019) | τ_L, τ_S vs SMAP | ET regime | Water- vs energy-limited | LSMs (GLDAS-CLSM, GLDAS-Noah, MERRA-2, NCEP, ERA5, JRA55; GEOS-5) **overestimate** water-limited memory and **underestimate** energy-limited memory relative to SMAP | Global | 2015–20 | SMAP (not in situ) | §1 (citing He 2023; McColl 2019) | "The authors observed that LSMs generally overestimate memory in water-limited regimes and significantly underestimate it in energy-limited regimes." | FT (secondary citation; primary not read) |

**Row count: 61** (P1: 10, P2: 12, P3: 12, P4: 6, P5: 12, P6: 9).

---

## Cross-paper synthesis (drydown-specific)

1. **L-band retrievals vs 5 cm probes.** SMAP and SMOS dry faster than probes after rain.
   - SMAP: τ 44% shorter; dθ/dt about 2× faster on days 1–6; equal after day 6; recession amplitude 35% larger (P1).
   - SMOS: initial drying rate up to 3× or more faster (P4).
   - Cause: sensing depth (about 0–2 cm when wet vs a 3.5–6.5 cm probe support), not satellite sampling (P1 row 6, P4 row 36).
   - The dry-end floor (θf) is similar (P1), so the extra dynamic range sits at the wet end. SMOS also has a separate dry bias that depth does not explain (P4).
2. **NLDAS-2 Noah vs SMAP.**
   - Noah dries about 2× slower early and has a more linear, longer tail (P2).
   - Noah under-responds to vegetation and PE and over-responds to soil texture (about 5× for sand).
   - A 0–5 cm Noah layer barely changes this (+6%), so the cause is structural.
   - No direct Noah-vs-in-situ drydown comparison was found in the full texts read. The inference in row 22 is untested.
3. **Noah-MP vs ISMN and SMAP, memory form** (P6). With the default-style Clapp–Hornberger hydraulics:
   - Surface τ_L is too long in dry regions and too short in wet regions.
   - Root-zone τ_L is too short vs ISMN (about half in wet regions).
   - Drainage memory τ_S is too short in wet regions.
   - Van Genuchten hydraulics and preferential flow move results toward the observations. Model τ is far more spatially homogeneous than ISMN.
4. **LSM (JULES) vs in situ CRNP, UK** (P5).
   - τ is well correlated between CHESS and COSMOS; the direction of the bias is inconsistent within the paper.
   - Season (PE) is the dominant regime control: winter τ is about 2× summer.
   - Satellite-weighted products have τ about half the LSM's.
   - Point probes at 10 cm give a shorter τ than CRNP.
5. **SMAP L4, ERA5-Land, GLDAS-Noah vs ISMN 5 cm, correlation only** (P3).
   - All products capture the slow component (R_lo 0.63–0.79) far better than the fast, drydown-scale component (R_hi 0.44–0.57).
   - GLDAS-Noah (0–10 cm, GPCP-forced) is worst.
   - Model skill is mostly set by precipitation forcing.
   - SMAP L4 is insensitive to LAI and slope; satellites degrade in steep terrain.
   - P3 has no drydown-specific metric.

---

## Paywalled papers to request

These were verified on Crossref but not read in full: either paywalled, or (for He 2023 and Feldman 2023) CC-BY but the publisher site blocked automated retrieval. Supplying PDFs would allow trend rows to be extracted.

| Citation | DOI | Why worth adding |
|---|---|---|
| Raoult, N., Ottlé, C., Peylin, P., Bastrikov, V., et al. (2021). Evaluating and optimizing surface soil moisture drydowns in the ORCHIDEE land surface model at in situ locations. *J. Hydrometeorol.* 22, 1025–1043. | 10.1175/JHM-D-20-0115.1 | The most direct LSM-vs-in-situ (ISMN) drydown τ comparison, with parameter optimisation. Tso et al. 2023 cite it for a bias where in situ τ exceeds the model. |
| He, Q., Lu, H., & Yang, K. (2023). Soil moisture memory of land surface models utilized in major reanalyses differ significantly from SMAP observation. *Earth's Future* 11, e2022EF003215. | 10.1029/2022EF003215 | CC-BY, but the Wiley site blocked automated fetch. Compares GLDAS-Noah, GLDAS-CLSM, MERRA-2, ERA5, JRA55 and NCEP memory (τ_L, τ_S) with SMAP; reported (via Farmani 2025) as LSMs overestimating τ_L and underestimating τ_S. Check whether it includes in situ. |
| Feldman, A. F., Short Gianotti, D. J., Dong, J., Akbar, R., et al. (2023). Remotely sensed soil moisture can capture dynamics relevant to plant water uptake. *Water Resour. Res.* 59. | 10.1029/2022WR033814 | CC-BY, but the Wiley site blocked automated fetch. Uses in situ depth profiles to test which depth SMAP drydown dynamics represent. Directly relevant to the sensing-depth explanation in P1 and P4. |
| Dirmeyer, P. A., Wu, J., Norton, H. E., Dorigo, W. A., et al. (2016). Confronting weather and climate models with observational data from soil moisture networks over the United States. *J. Hydrometeorol.* 17, 1049–1067. | 10.1175/JHM-D-15-0196.1 | Evaluates models and reanalyses against US in situ networks with process-oriented metrics. Likely includes soil moisture memory or variability diagnostics; not verified. |
| McColl, K. A., Wang, W., Peng, B., Akbar, R., et al. (2017). Global characterization of surface soil moisture drydowns. *Geophys. Res. Lett.* 44, 3682–3690. | 10.1002/2017GL072819 | Baseline SMAP τ climatology with controls (shorter τ in more arid and sandier areas, per P2 and P5). Needed to put SMAP-vs-model τ differences in context. As far as I know it has no in situ comparison. |
| McColl, K. A., He, Q., Lu, H., & Entekhabi, D. (2019). Short-term and long-term surface soil moisture memory time scales are spatially anticorrelated at global scales. *J. Hydrometeorol.* 20, 1165–1182. | 10.1175/JHM-D-18-0141.1 | Defines the τ_L / τ_S hybrid memory metric used by P6 and He 2023. GEOS-5 (the model family behind SMAP L4) vs SMAP: longer water-limited memory, shorter energy-limited memory. |
| Akbar, R., Short Gianotti, D., McColl, K. A., Haghighi, E., et al. (2018). Estimation of landscape soil water losses from satellite observations of soil moisture. *J. Hydrometeorol.* 19, 871–889. | 10.1175/JHM-D-17-0200.1 | Loss-function (dθ/dt vs θ) and ET-regime framework from SMAP. Useful as the template for a loss-function comparison of L4 and NLDAS against in situ. |

Bibliographic details in this table come from Crossref (first authors listed). He et al. 2023 has three authors (He, Lu, Yang) and article number e2022EF003215.
