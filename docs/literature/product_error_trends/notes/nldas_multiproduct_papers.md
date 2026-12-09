# NLDAS-2 / SMAP L4 / gridded soil moisture vs in situ probes: regime-dependent trends from six validation papers

Compiled 2026-12-08 from the PDFs in `output/reference/papers/`.

## How these notes were produced (reading method and limits)

- The `Read` tool's PDF page mode failed for all six PDFs (`pdftoppm is not installed`). Instead, the full text of every page was pulled out with macOS PDFKit (a small Swift script in a session scratch folder, not in the repo). Pages holding figures or image-only tables were then rendered to PNG and read visually: Ford Figs. 4–7, Ayres Tables IV–V and Figs. 3, 5, 6, 7, Tavakol Fig. 2, Fig. 6 and Table 2, Xia 2014 Table 3 and Fig. 16, and Xia 2015a Figs. 2–3.
- All body text, tables and figure captions were read in full for every paper. Reference lists were skimmed only.
- The text extraction lost minus signs in the AMS tables (Xia 2015a Tables 3–5, Xia 2015b Tables 1–3): "−" became "2" fused to the next number. I put the signs back from the column structure and checked them against the papers' own statements. Each row built from those tables is marked.
- Column "Src" (last column) is one of:
  - **FT**: stated in the paper's text, table or caption.
  - **INF-tab**: my own derivation from table numbers.
  - **INF-fig**: a value I read off a figure by eye. Treat it as approximate (±0.02 for R, ±5% for relative bias).
- Abbreviations: AC = anomaly correlation; R = Pearson correlation; ρ = Spearman correlation; RB = relative bias (bias / observed mean); MD = mean difference (product minus in situ); VWC = volumetric water content (m³ m⁻³).
- Bias sign convention is model minus observation in every paper, so negative means the product is too dry.

---

## 1. Xia et al. 2014, Journal of Hydrology

### Metadata

| Field | Value |
|---|---|
| Citation | Xia, Y., Sheffield, J., Ek, M.B., Dong, J., Chaney, N., Wei, H., Meng, J., Wood, E.F. (2014). Evaluation of multi-model simulated soil moisture in NLDAS-2. *J. Hydrol.* 512, 107–125. |
| DOI | 10.1016/j.jhydrol.2014.02.027 |
| Products / versions | NLDAS-2 Noah, Mosaic, SAC (Sacramento), VIC. Offline retrospective run, 1/8°, hourly, no data assimilation. The paper gives no model version numbers. For context only, the anomaly R of reanalyses GR2, NARR and CFSR (from Meng et al. 2012) is quoted. |
| In situ networks and sensors | (1) Illinois Climate Network: 17 grassland sites, neutron probe, 0–10 cm then 20-cm layers to 2 m, read every two weeks in the growing season and monthly otherwise. (2) Oklahoma Mesonet: 72 sites, Campbell 229-L heat dissipation sensors at 5, 25, 60 and 75 cm. The paper gives maximum uncertainty as ~0.05 and notes the sensors read too wet when soil is very dry. (3) SCAN: 121 sites, Hydra Probe at 5, 10, 20, 50 and 100 cm. QC follows Liu et al. 2011, with frozen periods removed. |
| Depth matching | In situ values were linearly interpolated to Noah layer midpoints (5, 25, 70, 150 cm), i.e., layers 0–10, 10–40, 40–100 and 100–200 cm. Mosaic was linearly interpolated. VIC was converted by a depth-weighted average over overlapping layers, assumed uniform below its deepest layer (about 1.5 m). SAC storages were mapped to five layers by SAC-HT post-processing, then weighted to Noah layers. For SCAN, 5/20/50/100 cm were mapped to 5/25/70 cm. Root zone is taken as 0–100 cm ("top 1 m"); 0–200 cm is also reported. |
| Region / extent | Illinois: model grid average over 37–43°N, 90–88°W vs. a 17-site mean. Oklahoma: mean of 72 sites, with model and observations sampled at the same sites and times. CONUS: six SCAN sub-regions, each with 6–31 sites. Southeast and Northeast are forest, Great Plains grassland, Midwest crop/grass, Northwest grass, Southwest open shrubland. There are no western forest sites. |
| Time period | IL Jan 1985–Dec 2004. OK 1 Jan 1997–31 Dec 2002. SCAN 1 Jan 2002–31 Dec 2009 (the Fig. 2 caption says data run to 30 Sep 2009). |
| Temporal aggregation | IL monthly and annual means. OK daily and monthly. SCAN daily. All are spatial averages over sites, which the authors say removes noise "at the expense of averaging out error (i.e., bias) characteristics". |
| Metrics | Anomaly correlation (monthly, annual, daily), RMSE of standardized SM, MAE, RMSE, bias, relative MAE, relative bias, and month-to-month autocorrelation (persistence). |
| Anomaly definition | Removal of the mean seasonal cycle. IL: monthly climatology for 1985–2004. SCAN: an 8-year mean seasonal cycle of daily values, subtracted from spatially averaged daily SM. OK: the same approach (Section 3.2). |
| Quirks | (a) Table 2 prints all OK "Bias" values as positive, yet the text says all models except VIC 0–10 cm underestimate. The values are probably magnitudes. (b) The SCAN text says "Noah, Mosaic and VIC model have higher soil moisture values … for all six sub-regions", but Fig. 16 and the same page say all models are dry in the Midwest and Noah is dry in the Southeast. (c) The Fig. 4 caption says 19 Illinois sites; the text says 17. |

### Trend rows

| # | Product | Metric | Regime dim. | Regime value | Direction / magnitude | Region | Period | Networks / depths | Location | Quote (≤25 words) | Src |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Noah, Mosaic, SAC, VIC | Monthly AC | model | top 2 m | Noah 0.82, Mosaic 0.63, SAC 0.78, VIC 0.76 | Illinois | 1985–2004 | ICN, 0–200 cm | p.110, Fig. 5 | "For the top 2 m, Noah, Mosaic, SAC and VIC have an anomaly correlation of 0.82, 0.63, 0.78 and 0.76" | FT |
| 2 | NLDAS-2 vs reanalyses (all Noah-based) | Monthly AC | model / spatial scale | top 2 m | NLDAS beats GR2 0.47, NARR 0.67, CFSR 0.61 | Illinois | 1985–2004 | ICN | p.110 | "the NLDAS data are better than any of the reanalysis products" | FT |
| 3 | Mosaic | Variability, persistence (recovery after anomalies) | model; dynamics | all layers | Overestimates variability (clearest for 1993 wet event). Recovery from both wet and dry anomalies is slow, so persistence is too strong. | Illinois | 1985–2004 | ICN | p.110–111, Fig. 3 | "The Mosaic model shows slow recovery for both positive and negative anomalies, indicating stronger anomaly persistence than observations" | FT |
| 4 | Mosaic | Drying and recovery mechanism | soil parameters | max active water-holding capacity | Domain-mean capacity: Mosaic 826 mm vs Noah 643, SAC 435, VIC 436 (largest over Illinois). Mosaic also extracts water below wilting point, so dry anomalies deepen and recover slowly. | NLDAS domain / Illinois | — | — | p.115 | "During dry anomalies, the Mosaic model does not limit its extraction of water from below the wilting point" | FT |
| 5 | All four | Bias | depth | top 1 m, top 2 m | All too dry. SAC strongly too dry in top 1 m; VIC strongly too dry in top 2 m. | Illinois | 1985–2004 | ICN | p.111 | "all models underestimate the absolute value of soil moisture in the top 1 m and 2 m soil layers" | FT |
| 6 | All four | Bias | irrigation / groundwater | IL, OK, Midwest | Dry bias attributed to irrigation and groundwater capillary rise being absent from the models. This is the authors' hypothesis and was not tested. | IL, OK, Midwest | — | ICN, Mesonet, SCAN | Abstract, p.111, p.123 | "all models simulate less soil moisture due to lack of modeled irrigation and ground water processes in Illinois, Oklahoma, and the other Midwest states" | FT |
| 7 | All four (Noah included) | Bias | layer | 0–10 and 10–40 vs 40–100 and 100–200 cm | Absolute SM near observed in the first two layers (except SAC, which is dry). All models too dry in the bottom two layers. VIC worst at 100–200 cm because of extrapolation. | Illinois | 1985–2004 | ICN | p.111–112 | "All models underestimate observed soil moisture for the bottom two layers." | FT |
| 8 | VIC | Seasonal amplitude (damped) | vegetation / land-cover parameter | bare-soil fraction, 0–10 cm | VIC seasonal cycle too flat. Raising bare-soil fraction from ~5% to 50% increases amplitude, but it stays below observed. | Illinois | 2000–2009 (experiment) | ICN, 0–10 cm | p.112, Fig. 4 | "The VIC model show less seasonal variation when compared with the observations and the other three models for the first layer." | FT |
| 9 | All four | Monthly AC | layer | 0–10, 10–40, 40–100, 100–200 cm | Lowest in the shallowest and deepest layers. 0–10 cm ranges from Noah 0.54 to SAC 0.72; middle layers from 0.57 (Mosaic, 40–100) to 0.81 (SAC, 10–40). | Illinois | 1985–2004 | ICN | p.112, Fig. 5a | "the smallest anomaly correlations appear in the deepest soil layer and the most shallow soil layer for all four models" | FT |
| 10 | Noah (also Mosaic) | Annual AC | layer | 10–40, 40–100, top 1 m, top 2 m | Noah annual AC highest in layers 2–3 and the integrated columns, lowest in the bottom layer. Mosaic smallest of all models at every layer except the first. | Illinois | 1985–2004 | ICN | p.112, Fig. 5b | "For Noah, the largest correlations are for the second layer, third layer, top 1 m and 2 m soil layer." | FT |
| 11 | All four | Monthly AC by calendar month | season | winter vs May–June, September | Not significant in winter for the top and bottom layers. Peaks in May–June and September. Noah and SAC strongest (>0.90), Mosaic weakest (<0.7). Skill starts at the surface in April and moves downward through May–June. | Illinois | 1985–2004 | ICN | p.112, Fig. 7 | "significant correlations … for all models, depths, and seasons except for winter soil moisture in the top and bottom layers" | FT |
| 12 | Noah | Interannual variability (Feb), frozen soil | season / cold processes | February, 10–40 cm | Noah's February interannual variability is far larger than observed, driven by modelled frozen water. Noah soil temperature has a 2–3 °C low bias. | Illinois | 1985–2004 | ICN, 10–40 cm | p.112–113, Fig. 9 | "large interannual variability in Noah-simulated soil moisture, which is mainly related to variability in the modeled frozen soil moisture" | FT |
| 13 | All four | RMSE of standardized SM | season | May–Oct vs Nov–Apr | Lower in the warm season for every model. Noah and SAC smallest, Mosaic largest. Cold-season errors reach deeper layers in Noah and Mosaic. | Illinois | 1985–2004 | ICN | p.115, Fig. 10 | "The RMSE values are smaller in the warm season (May–October) than in the cold season (November–April) for all models." | FT |
| 14 | All four | Persistence (lagged autocorrelation) | layer / dynamics | top two layers | Observed significant lag: 1–1.5 months (L1), 1–2 (L2), 2–3 (L3), 2–4 (L4). Models persist too long in the top two layers, except SAC and VIC at 0–10 cm. Models also show January persistence in L2 that observations lack. | Illinois | 1985–2004 | ICN | p.115, Fig. 11 | "All models have stronger persistence for the top two layers compared with the observed ACC magnitude, except for SAC and VIC for the top 10 cm" | FT |
| 15 | Noah | Persistence | season × depth | January, 40–100 cm | Noah alone fails to reproduce the high observed January persistence, especially at 40–100 cm. | Illinois | 1985–2004 | ICN | p.115 | "the Noah model alone cannot simulate high persistence in the observations in January, in particular for the third soil layer" | FT |
| 16 | Noah, Mosaic, SAC, VIC | Daily / monthly AC | model × layer | 0–10, 10–40, 40–100 cm | Daily AC: Noah 0.77/0.83/0.82; Mosaic 0.81/0.76/0.75; SAC 0.88/0.83/0.83; VIC 0.69/0.75/0.87. Monthly AC: Noah 0.86/0.88/0.87. VIC lowest in the top two layers, highest at 40–100 cm. | Oklahoma | 1997–2002 | Mesonet 5/25/60/75 cm | Table 1, p.116 | "All models show high correlation for the three soil layers (>0.69 for daily and 0.74 for monthly)" | FT |
| 17 | Noah, Mosaic, SAC, VIC | MAE, RMSE, relative bias | model × layer | 0–10, 10–40, 40–100 cm | Noah MAE 0.036/0.048/0.056, relative bias 12.2/16.7/19.2% (too dry). SAC relative bias 35.7–39.9% (too dry). VIC 26.9% too wet at 0–10 cm but smallest MAE deeper (0.020, 0.022). | Oklahoma | 1997–2002 | Mesonet | Table 2, p.116–117 | "Soil moisture is underestimated by all four models and for the three soil layers except for VIC in the top 10 cm" | FT (signs from text) |
| 18 | Noah | Dry bias vs depth | layer | 0–10 → 40–100 cm | Noah's dry bias grows with depth: 12.2% → 16.7% → 19.2%. | Oklahoma | 1997–2002 | Mesonet | Table 2 | — | INF-tab |
| 19 | All four | Anomaly amplitude (variability) | wetness level | very wet 1998, very dry 2002 | Simulated anomalies larger than observed in every season, most of all in extreme wet and dry years. Part may be sensor error: heavy rain after long dry spells. | Oklahoma | 1997–2002 | Mesonet | p.117, Fig. 12 | "the amplitude of the fluctuations of the simulated soil moisture anomaly is larger than those observed in all seasons, in particular for very wet (1998) and dry years (2002)" | FT |
| 20 | All four (VIC most) | Daily AC by month | season × layer | spring and early summer; top layers | Minimum AC in spring and early summer, linked to frequent heavy May rain. August is better. AC is lower in top layers than bottom layers. | Oklahoma | 1997–2002 | Mesonet | p.117, Figs. 13–14 | "Minimum correlation values occur in spring and early summer." | FT |
| 21 | SAC, Noah, VIC, Mosaic | Timing (lag of maximum correlation) | model | May, top three layers | Lag of maximum correlation: SAC 0 days; Noah and VIC 1 day; Mosaic 2 days. Interpreted as infiltration errors during heavy rain. | Oklahoma | May 1997–2002 | Mesonet | p.119 | "occur at zero day lag for SAC, 1-day for Noah and VIC and 2-days for MOSAIC" | FT |
| 22 | All four | AC | climate (cold vs warm) | Oklahoma vs Illinois | Oklahoma daily AC high. Illinois winter monthly AC not significant, because of frozen soil and snowmelt. | OK vs IL | — | — | p.119 | "Cold-season processes play a smaller role in soil moisture variation over Oklahoma because of the warmer climate." | FT |
| 23 | Noah, Mosaic, SAC, VIC | Climatology: bias and seasonal cycle | model × season | 0–10 cm | Noah closest to observations. Mosaic close to Noah except summer, when it is much too dry. SAC driest. VIC consistently too wet with a much flatter seasonal cycle. | Oklahoma | 1997–2002 | Mesonet | p.119, Fig. 15 | "Noah is much closer to the observations. Mosaic is closer to Noah in all seasons except for summer" | FT |
| 24 | All four | Response to rain events | layer | 10–40, 40–100 cm | Event response weakens at 10–40 cm and is much smaller at 40–100 cm. VIC closest to observations at 10–40 cm. SAC driest year-round. | Oklahoma | 1997–2002 | Mesonet | p.119 | "The response of soil moisture to individual precipitation events in the second soil layer (10–40 cm) becomes weaker." | FT |
| 25 | Noah | Daily AC | region × layer | 0–10 cm | SE 0.78, NE 0.19, GP 0.78, MW 0.56, NW 0.62, SW 0.59 | CONUS sub-regions | 2002–2009 | SCAN | Table 3 | — | FT |
| 26 | Noah | Daily AC | region × layer | 10–40 cm | SE 0.74, NE 0.22, GP 0.68, MW 0.50, NW 0.51, SW 0.61 | CONUS | 2002–2009 | SCAN | Table 3 | — | FT |
| 27 | Noah | Daily AC | region × layer | 40–100 cm | SE 0.44, NE 0.51, GP 0.91, MW 0.63, NW 0.82, SW 0.66 | CONUS | 2002–2009 | SCAN | Table 3 | — | FT |
| 28 | Noah, ensemble mean | Daily AC | region | 0–100 cm (root zone) | Noah: SE 0.56, NE 0.65, GP 0.89, MW 0.72, NW 0.88, SW 0.59. Ensemble: 0.72, 0.77, 0.89, 0.70, 0.92, 0.71. Noah is the best model in GP and MW. | CONUS | 2002–2009 | SCAN | Table 3, p.121 | "Noah has the highest simulation skill for the Great Plains and Midwest, Mosaic has the highest skill in the Southeast" | FT |
| 29 | Noah | AC, seasonal amplitude | region / land cover / ET physics | Northeast (forest), 0–10 and 10–40 cm | Noah AC very low (0.19, 0.22). Cause: the stable-boundary-layer exchange-coefficient constraint (a snow-sublimation fix) suppresses spring and early-summer ET, giving wetter soils and a damped seasonal cycle. | Northeast | 2002–2009 | SCAN | p.119–121, Fig. 18 | "Noah has a too small seasonal variation because of low evaporation and high total runoff, which results in wetter soils" | FT |
| 30 | VIC | Daily AC | region (arid) | Southwest, 0–10 cm | AC −0.06. Matters little for the top 1 m because 0–10 cm holds <10% of 0–1 m storage. | Southwest | 2002–2009 | SCAN | Table 3, p.121 | "The poor skill of VIC for the first soil layer in the southwest is less important to the skill for the top 1 m" | FT |
| 31 | Noah, Mosaic, SAC, VIC, ensemble | Daily AC, 0–100 cm | model | mean over six sub-regions | Noah 0.72, Mosaic 0.71, SAC 0.73, VIC 0.74, ensemble 0.79 | CONUS | 2002–2009 | SCAN | p.121 | "The anomaly correlation averaged over six sub-regions is 0.72 for Noah, 0.71 for Mosaic, 0.73 for SAC, 0.74 for VIC, and 0.79 for ensemble mean" | FT |
| 32 | All four | Relative bias | climate / wetness level | wetter regions (SE, NE, MW) vs drier (GP, NW, SW) | Small (<25%) where soils are wetter; large (>75%) where soils are drier. | CONUS | 2002–2009 | SCAN, three layers | p.121, Fig. 16 | "small relative biases (<25%) for the Southeast, Northeast, and Midwest where the soil is generally wetter" | FT |
| 33 | Noah, Mosaic, VIC (SAC) | Bias sign | climate (dry) / soil parameters | Great Plains, Northwest, Southwest, top 1 m | Noah, Mosaic and VIC strongly too wet; SAC close to observations. Attributed to their larger maximum water-holding and field capacity. | GP, NW, SW | 2002–2009 | SCAN | p.121, p.123 | "Noah, Mosaic and VIC have large wet biases in the Great Plains, Northwest, and Southwest due to their large maximum water holding capacity and field capacity" | FT |
| 34 | All four | Bias sign | region / irrigation | Midwest | All models strongly too dry, attributed to missing irrigation and groundwater pumping or too much runoff and ET. | Midwest | 2002–2009 | SCAN | p.121, p.123 | "In the Midwest, all models display large dry biases." | FT |
| 35 | Noah, SAC (Mosaic, VIC) | Bias sign | region / land cover | Southeast (forest) | Noah and SAC too dry. Mosaic and VIC close, except VIC in summer. | Southeast | 2002–2009 | SCAN | p.121, Fig. 18 | "In the Southeast, Mosaic and VIC are closer to the observations … and Noah and SAC are too dry." | FT |
| 36 | Noah | Relative bias, 0–100 cm | region | six sub-regions | ≈ SE −13%, NE −2%, GP +45%, MW −13%, NW +51%, SW +41% | CONUS | 2002–2009 | SCAN | Fig. 16d | — | INF-fig |
| 37 | Noah | Relative bias by layer | region × layer | 0–10 vs 40–100 cm | 0–10 cm: ≈ SE −2, NE +11, GP +16, MW +8, NW +88, SW ≥+100%. 40–100 cm: ≈ SE −22, NE −9, GP +28, MW −12, NW ≥+100, SW +53%. Noah's wet bias in the dry West is large at every depth; in SE and MW it turns dry with depth. | CONUS | 2002–2009 | SCAN | Fig. 16a, c | — | INF-fig |
| 38 | All four | Temporal variability | dynamics | overall | Simulated variability higher than observed, even though seasonal and interannual features are captured. | IL, OK | — | ICN, Mesonet | p.122 (Summary) | "although the temporal variability of the simulated soil moisture is higher than observed" | FT |
| 39 | NLDAS-2 vs NLDAS-1 | Bias | model version | Oklahoma | No significant improvement for soil moisture: every model except VIC still strongly too dry at all depths. | Oklahoma | — | Mesonet | p.123 | "all models except for VIC still greatly underestimate the observed soil moisture for all depths" | FT |

### Explicit null results

- Oklahoma Mesonet sensor uncertainty (~0.05 VWC) is much smaller than the spread between models, "indicating that measurement uncertainty does not influence the evaluations" (p.109).
- Varying station records bias the SCAN regional averages by less than 0.05 VWC (estimated for the Midwest, p.119).
- Why every model has lower skill in the Northeast and Southwest "is unclear" (p.119). This is an unexplained pattern rather than a tested null.

### Drydowns

The paper has no event-based drydown or recession analysis. Its closest content is rows 3–4 (Mosaic's slow recovery and extraction below wilting point), rows 14–15 (persistence), row 19 (anomaly amplitude too large in wet and dry years), row 21 (1–2-day timing lag in May) and rows 8, 23 and 29 (seasonal cycle damped in VIC, and in Noah in the Northeast).

---

## 2. Xia et al. 2015, Part I, Journal of Hydrometeorology

### Metadata

| Field | Value |
|---|---|
| Citation | Xia, Y., Ek, M.B., Wu, Y., Ford, T., Quiring, S.M. (2015). Comparison of NLDAS-2 simulated and NASMD observed daily soil moisture. Part I: Comparison and analysis. *J. Hydrometeor.* 16, 1962–1980. |
| DOI | 10.1175/JHM-D-14-0096.1 |
| Products / versions | NLDAS-2 Noah, Mosaic, SAC and VIC (1/8°, hourly), plus their multimodel ensemble mean (MM). No version numbers here; the companion Part II says Noah v2.8. |
| In situ networks (NASMD, 385 sites) | AL: 22 sites (19 SCAN, 3 USCRN), Hydra Probe at 5/10/20/50/100 cm, 2002–2012. CO: 26 SNOTEL, Hydra Probe at 5/10/20/50, 2002–2012. MI: 64 MAWN, water content reflectometer at 4/10, 1999–2012. NE: 39 AWDN, Theta/Vitel at 10/25/50/100, 2006–2010. OK: 97 Mesonet, heat dissipation at 5/25/65/75, 2000–2012. WTX: 59 West Texas Mesonet, water content reflectometer at 5/20/60/75, 2000–2010. UT: 78 SNOTEL, Hydra Probe at 5/20/50, 1999–2012. Measurement error ~0.03 VWC (0.03–0.06). |
| Depth matching | Linear interpolation or rescaling of in situ data to Noah layer midpoints (5, 25, 70 cm = 0–10, 10–40, 40–100 cm). Model layers converted as in Xia 2014. Sites per layer: 385 at 0–10, 321 at 10–40, and 217 at 40–100 (AL, NE, OK and WTX only). |
| Region | Seven state-level means, each a spatial average over that state's sites. |
| Period | 1999–2012, 5–14 years depending on network. Cold season (Oct–Apr) excluded in CO, MI, NE and UT because sensors cannot read frozen water. |
| Temporal aggregation | Daily, after averaging over sites. |
| Metrics | RMSE, bias, relative bias (BiasR), daily anomaly correlation (AC), and Taylor skill score S. |
| Anomaly definition | "The soil moisture anomaly is the temporal anomaly after the mean seasonal cycle is removed." |
| Quirks | Minus signs were lost in extraction from Tables 3–5 and restored by me (see top). The abstract says AC is weak at 10–40 cm in WTX, but Fig. 3 shows WTX 25-cm AC at ≈0.65–0.87; only the Taylor score (Fig. 2b) is low there. Table 4 repeats OK's BiasR row for WTX, which looks like a typesetting error. |

### Trend rows

| # | Product | Metric | Regime dim. | Regime value | Direction / magnitude | Region | Period | Networks / depths | Location | Quote | Src |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Mosaic, Noah, SAC, VIC, MM | Taylor S and AC, averaged over layers and states | model | — | S: Mosaic 0.77, Noah 0.68, SAC 0.77, VIC 0.55, MM 0.72. AC: 0.75, 0.73, 0.70, 0.66, 0.72. | 7 states | 1999–2012 | NASMD | Table 2 | "Mosaic, MM, and SAC have the highest simulation skill, VIC has the lowest simulation skill, and Noah's performance is in between." | FT |
| 2 | All four | Bias sign | model | top two layers | Noah and VIC too wet; Mosaic and SAC too dry. MM ends up closest to observations. | 7 states | 1999–2012 | NASMD | Abstract, p.1969 | "Noah and VIC are wetter than the observations while Mosaic and SAC are drier than the observations" | FT |
| 3 | All four | Bias mechanism (ET) | model physics | all six regions with ET plotted | Mosaic and SAC produce more ET than Noah and VIC everywhere. More ET gives drier soil. | AL, CO, MI, NE, OK, WTX | — | — | p.1973, Fig. 9 | "Mosaic and SAC simulate consistently larger ET than Noah and VIC in all six regions." | FT |
| 4 | Noah | Bias (BiasR) at 5 cm | state | AL, CO, MI, NE, OK, WTX, UT | +0.0056 (+2.5%), +0.0259 (+12.7%), −0.0235 (−9.8%), +0.0138 (+7.0%), −0.0290 (−11.0%), −0.0072 (−3.7%), +0.0374 (+22.2%) VWC | 7 states | 1999–2012 | 0–10 cm | Table 3 | — | FT (signs restored) |
| 5 | Noah | Bias sign at 5 cm | climate / terrain | mountain-west SNOTEL (CO, UT) vs MI, OK, WTX | Contrary to the paper's general "Noah wet" claim, Noah is too dry at 5 cm in MI, OK and WTX and too wet in CO and UT. | 7 states | 1999–2012 | 0–10 cm | Table 3 | — | INF-tab |
| 6 | Noah | RMSE at 5 cm | state | — | AL 0.069, CO 0.053, MI 0.054, NE 0.025, OK 0.036, WTX 0.036, UT 0.062. Smallest in NE, largest in AL and UT. | 7 states | 1999–2012 | 0–10 cm | Table 3 | — | FT |
| 7 | Noah | Bias (BiasR) at 25 cm | state | AL, CO, NE, OK, WTX, UT | −0.058 (−20.7%), +0.056 (+28.4%), +0.005 (+2.3%), −0.043 (−15.4%), −0.041 (−17.4%), +0.047 (+26.5%) | 6 states | 1999–2012 | 10–40 cm | Table 4 | — | FT (signs restored) |
| 8 | Noah | Bias (BiasR) at 70 cm | state | AL, NE, OK, WTX | −0.097 (−30.5%), −0.028 (−12.1%), −0.055 (−19.5%), −0.034 (−16.4%): too dry everywhere | 4 states | 1999–2012 | 40–100 cm | Table 5 | "At 70 cm, Noah, Mosaic, and SAC consistently underestimated soil moisture, while VIC did so only in AL and NE." | FT |
| 9 | Noah | Dry bias vs depth | layer | 5 → 25 → 70 cm | Noah's bias becomes more negative with depth: AL +2.5% → −20.7% → −30.5%; OK −11.0% → −15.4% → −19.5%. | AL, OK | 1999–2012 | — | Tables 3–5 | — | INF-tab |
| 10 | All except VIC | Bias | layer | 40–100 cm | All models except VIC too dry | 4 states | 1999–2012 | — | p.1976 (Conclusions) | "In the 40–100-cm soil layer, all models, except for VIC, underestimate the observed soil moisture." | FT |
| 11 | VIC | Bias at 5 cm | climate | arid WTX, mountain UT | VIC most wet: WTX +47.4%, UT +47.6%. The exception is AL (−15.4%). | 7 states | 1999–2012 | 0–10 cm | Table 3 | — | FT (signs restored) |
| 12 | SAC | RMSE, bias | model × state | OK, WTX at 25 and 70 cm | SAC worst: BiasR −43.7 to −46.5%; RMSE up to 0.142 | OK, WTX | 1999–2012 | — | Tables 4–5 | "For both depths, SAC exhibited on average the highest RMSE and Bias values." | FT |
| 13 | Noah (Mosaic) | Skill despite bias | model × state | AL, NE, OK, WTX (Noah); CO, UT (Mosaic at 25 cm) | Noah is the best model in AL, NE, OK and WTX "despite consistently wetter 5-cm soils". Mosaic is best at 25 cm in CO and UT despite drier soils. | — | 1999–2012 | — | p.1968–1969 | "Noah outperformed the other models in AL, NE, OK, and WTX despite consistently wetter 5-cm soils." | FT |
| 14 | Noah | Taylor S at 5 cm | state | AL, MI, UT vs NE, OK, WTX | ≈ AL 0.35, CO 0.60, MI 0.40, NE 0.78, OK 0.87, WTX 0.76, UT 0.38. Low S in AL, MI and UT goes with Noah's damped 5-cm seasonal cycle (row 23). | 7 states | 1999–2012 | 0–10 cm | Fig. 2a | "AL and UT show considerably lower S values for 5-cm soil moisture than the other regions" | INF-fig + FT |
| 15 | Noah | Daily AC | state × layer | 5 / 25 / 70 cm | 5 cm ≈ AL 0.42, CO 0.55, MI 0.67, NE 0.74, OK 0.87, WTX 0.84, UT 0.68. 25 cm ≈ AL 0.57, CO 0.67, NE 0.80, OK 0.84, WTX 0.86, UT 0.71. 70 cm ≈ AL 0.51, NE/OK/WTX ≈ 0.89. AL is the outlier with weak AC at every depth. | 7 states | 1999–2012 | NASMD | Fig. 3 | "except for the 10–40-cm soil layer in WTX and the 40–100-cm soil layer in AL, where the anomaly correlations are weak" | INF-fig + FT |
| 16 | All | Taylor S | state × layer | WTX 25 cm | Every model has low S at 25 cm in WTX. Possible causes: frozen soil or uncorrected data-quality problems; models miss the Feb–May wetting at that depth. | WTX | 2000–2010 | WT Mesonet | p.1967, p.1975 | "the models fail to capture the observed increases in soil moisture that occur during the wet season (February–May) in WTX" | FT |
| 17 | VIC (MM) | Taylor S, AC | layer | 70 cm vs 5–25 cm | VIC much better at 70 cm. Inter-model spread smallest at 70 cm. | 4 states | 1999–2012 | — | p.1968 | "VIC performs much better for 70-cm soil moisture; however, the multimodel ensemble performs best at this depth." | FT |
| 18 | All four | Daily AC | season | May–Sep vs Oct–Apr | AC higher in the warm season. In the cold season sensors measure only liquid water while models give total (liquid + frozen) water. | AL, NE, OK, WTX | 1999–2012 | — | p.1970, Fig. 4 | "Correlations are larger in the warm season (from May to September) than in the cold season (from October to April) for all four models." | FT |
| 19 | All four | RMSE | season × layer | warm vs cold; upper vs lower | Warm-season RMSE lower than cold-season for every model and depth except SAC's deep layers, most clearly in WTX. In AL, RMSE is small in upper layers and large in lower layers. In OK, VIC's RMSE is large in the warm season. | AL, NE, OK, WTX | 1999–2012 | — | p.1970, Fig. 6 | "Warm season RMSE values are smaller than those during the cold season for all models and depths, with the exception of SAC deep soil layers." | FT |
| 20 | All four | Summary of seasonal error | season × layer | summer and lower layers vs winter and upper layers | RMSE smallest in lower layers in summer, largest in upper layers in winter | 7 states | — | — | p.1977 | "There are small RMSEs in lower soil layers in summer and large RMSEs in upper soil layers in winter." | FT |
| 21 | All four | Daily AC by month | season × terrain | July (CO), July–August (UT) | Mid-summer AC dips for every model at 5 and 25 cm in the mountain states. MI has the least month-to-month variability. | CO, UT, MI | — | SNOTEL, MAWN | p.1970, Fig. 5 | "July anomaly correlations in CO decrease in all models at both the 5- and 25-cm depths." | FT |
| 22 | All four | Climatology: range and bias | layer × state | AL 25 and 70 cm; NE 70 cm | Every model sits below the observed soil moisture range | AL, NE | — | — | p.1971, Fig. 7 | "In each of these three cases, model soil moisture is consistently underestimated with regard to the observations." | FT |
| 23 | Noah, VIC | Seasonal amplitude (damped) | climate / terrain | CO, MI, UT at 5 cm | Seasonal variation at 5 cm too small in all three states | CO, MI, UT | — | 0–10 cm | p.1975, Fig. 8 | "although Noah and VIC have small seasonal variation at 5-cm soil depth for all three states" | FT |
| 24 | VIC | Seasonal amplitude (damped) | land-cover parameter | bare-soil fraction; AL, NE, OK, WTX at 5 cm; AL, OK, WTX at 25 cm | VIC shows little seasonal variation. Every other model captures "wet in winter and dry in summer". | 4 states | — | — | p.1971–1975 | "seasonal variations in observed soil moisture (wet in winter and dry in summer) are successfully captured by all four models, except for VIC" | FT |
| 25 | Mosaic, SAC | Drying phases | model × terrain | CO, UT (warm season) | Mosaic and SAC reproduce the observed drying phases. This is the only explicit drying statement in the paper. | CO, UT | warm season | SNOTEL | p.1975 | "Overall, Mosaic and SAC are able to accurately simulate the drying phases in CO and UT." | FT |
| 26 | Noah | Wet bias / ET | terrain / elevation / snow | mountainous SNOTEL (CO, UT) | Noah ET is much smaller in CO. Its aerodynamic-conductance constraint for stable boundary layers (an anti-sublimation fix) suppresses ET in mountains, so Noah overestimates SM in CO and UT. | CO (UT similar) | — | SNOTEL | p.1974–1975 | "this leads to the unexpected small ET simulation in cold regions such as mountainous regions" | FT |
| 27 | Mosaic | Bias at 70 cm | model structure (rooting depth) | 40–100 cm | At 70 cm Mosaic is as wet as or wetter than Noah (AL), because its root zone is fixed at 0–40 cm and deeper water changes only by diffusion. | AL | — | — | p.1973–1974 | "This is because Mosaic sets the first two soil layers (0–10 and 10–40 cm) as root zone for all vegetation types" | FT |
| 28 | SAC | Dry bias | soil parameters | total water-storage capacity | SAC's lower storage capacity and texture-related parameters make it consistently driest | all | — | — | p.1974 | "Soil moisture underestimation is worse in SAC than Mosaic, most likely because of soil texture–related parameters" | FT |
| 29 | All + MM | RMSE vs instrument error | — | — | Most model RMSEs exceed the ~0.03 VWC instrument error, which points to model or forcing limitations | 7 states | — | — | p.1969 | "most of the errors generated by all models and MM are greater than the measurement error range" | FT |

### Explicit null results

- MI 5-cm AC "show[s] the least variability between models and months" (p.1970): month and model make little difference there.
- At 70 cm in NE the four models are almost identical (bias −0.027 to −0.029; Table 5): model choice has no effect at that depth and site.
- The authors say the causes of the performance differences between models "remain unclear" (p.1968). This is an open question rather than a tested null.

### Drydowns

The paper has no event-based drydown or recession analysis. The only explicit drying statement is row 25 (Mosaic and SAC get the CO/UT drying phases right). Rows 23–24 cover damped seasonal amplitude in Noah and VIC, and row 16 covers the missed wet-season wetting in WTX.

---

## 3. Xia et al. 2015, Part II, Journal of Hydrometeorology

### Metadata

| Field | Value |
|---|---|
| Citation | Xia, Y., Ek, M.B., Wu, Y., Ford, T., Quiring, S.M. (2015). Comparison of NLDAS-2 simulated and NASMD observed daily soil moisture. Part II: Impact of soil texture classification and vegetation type mismatches. *J. Hydrometeor.* 16, 1981–2000. |
| DOI | 10.1175/JHM-D-14-0097.1 |
| Products / versions | Noah v2.8 in the NLDAS-2 configuration. Control run (Crun) = NLDAS-2 Noah, using STATSGO 1-km dominant soil texture (top 5 cm applied to all four layers) and UMD AVHRR 1-km dominant vegetation. Sensitivity runs: Srun uses NASMD site soil texture, Vrun uses site vegetation, SVrun uses both. All runs spun up for 10 years from 1 Jan 1989. Root zone: top 1 m for crop, grass and shrub; top 2 m for forest and mixed cover. |
| In situ | The same 385 NASMD sites in 7 states as Part I. |
| Depth matching | As Part I: 5, 25 and 70 cm (0–10, 10–40, 40–100 cm). |
| Period | Statistics computed for 1999–2012 (5–14 years by network). |
| Aggregation / metrics | Daily state averages. Daily AC with Fisher-z confidence intervals and Steiger's z test; RMSE with 95% confidence interval; MAE with a two-sample t test. Monthly-stratified correlations pool all years (n ≥ 140, so AC >0.20 is significant). |
| Anomaly definition | As Part I: daily anomaly after removing the mean seasonal cycle. |
| Quirks | Minus signs lost in extraction; table rows were matched to states by order and checked against the text. Crun NE 5-cm AC is 0.25 here but ≈0.74 for NLDAS-2 Noah in Part I Fig. 3, and Crun NE 5-cm RMSE is 0.085 here vs 0.025 in Part I. The two papers do not agree; the cause is not explained. |

### Trend rows

| # | Product | Metric | Regime dim. | Regime value | Direction / magnitude | Region | Period | Networks / depths | Location | Quote | Src |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Noah (Crun) | Daily AC | state × layer | 5/25/70 cm | AL 0.42/0.57/0.51; CO 0.55/0.67; MI 0.67; NE 0.25/0.66/0.88; OK 0.80/0.85/0.89; WTX 0.84/0.89/0.88; UT 0.68/0.71 | 7 states | 1999–2012 | NASMD | Table 1 | — | FT (row order restored) |
| 2 | Noah (Crun) | MAE (VWC) | state × layer | 5/25/70 cm | AL 0.058/0.060/0.101; CO 0.045/0.056; MI 0.032; NE 0.020/0.013/0.028; OK 0.032/0.043/0.055; WTX 0.027/0.035/0.031; UT 0.062/0.054. Largest error at AL 70 cm. | 7 states | 1999–2012 | NASMD | Table 2 | — | FT |
| 3 | Noah | AC, MAE | soil texture | AL (NLDAS-2 sandy loam at all but one site; observed textures range from clay to loamy sand) | Using site texture improves AC at every depth (0.42→0.56, 0.57→0.70, 0.51→0.62) and MAE at 25 and 70 cm (0.060→0.042, 0.101→0.078; mean gain ≈0.02 VWC) | AL | 1999–2012 | SCAN, USCRN | Tables 1–2, p.1987–1988 | "using observed soil texture resulted in significant increases in soil moisture correlations at all depths in AL, where differences between NLDAS-2 and NASMD soil textures were greatest" | FT |
| 4 | Noah | AC | soil texture | MI, 5 cm | Site texture makes it worse: AC 0.67→0.59. The default texture is more representative. | MI | 1999–2012 | MAWN | p.1987 | "Srun resulted in a large decrease in correlations at the 5-cm depth in MI" | FT |
| 5 | Noah | MAE | soil texture | CO, OK (all depths); NE, WTX | Small but significant MAE increases in CO and OK. NE and WTX improve by less than 0.005 VWC. | CO, OK, NE, WTX | 1999–2012 | — | p.1988 | "Small but statistically significant increases in MAE (deterioration) occurred at all depths in CO and OK for Srun." | FT |
| 6 | Noah | AC vs MAE | vegetation type | OK | Site vegetation raises AC at every depth (to 0.82/0.87/0.91) but raises MAE (0.032→0.034, 0.043→0.049, 0.055→0.068) | OK | 1999–2012 | Mesonet | Tables 1–2, p.1989 | "prescribing the site-specific vegetation type in OK improves the model's ability to capture soil moisture variability and simultaneously increases model error" | FT |
| 7 | Noah | AC, MAE | vegetation type × layer | AL 70 cm | Site vegetation (grass instead of forest) lowers 70-cm AC (0.51→0.47) and raises MAE (0.101→0.137). Attributed to the change in root-zone depth and ET. | AL | 1999–2012 | — | p.1987–1988 | "the 70-cm soil moisture correlations decreased significantly. This could be attributable to differences in root-zone depth" | FT |
| 8 | Noah | Representativeness | land cover (site siting) | AL, OK, MI, WTX grass sites vs crop or forest grid cells; CO/UT; NE | Sites are mostly grassland, which is unrepresentative of the farmland in OK and MI and the forest in AL and MI. CO/UT sites are mixed forest vs NLDAS woodland/grass/ENF. NE grid is cropland vs observed closed shrubland. | 7 states | — | — | p.1987, Fig. 4 | "Differences in land cover between NLDAS-2 and NASMD … are consistently larger than those in soil texture." | FT |
| 9 | Noah | MAE | vegetation type × season × layer | shallow AL and OK; summer | Vegetation mismatch affects magnitude more than texture mismatch does, especially in shallow layers and in summer more than winter | AL, OK | — | — | p.1990–1991 | "the impacts of vegetation mismatches are larger in summer than in winter" | FT |
| 10 | Noah (Crun) | MAE | season | summer vs winter | MAE lower in summer, in line with lower summer water content | AL, NE, OK, WTX | — | — | p.1990, Fig. 7 | "In general, MAE values are smaller in the summer than in the winter" | FT |
| 11 | Noah | Δ monthly AC | season × soil texture | AL, WTX | Run-minus-control differences vary most by month in AL and WTX: large gains Sep–May, small gains Jun–Aug | AL, WTX | — | — | p.1990, Fig. 5 | "large (small) positive differences occur from September to May (from June to August) in SVrun" | FT |
| 12 | Noah | Δ AC | land cover vs texture | CO, UT (vegetation) vs MI (texture) | Vegetation mismatch drives the change in CO and UT; texture mismatch drives it in MI | CO, UT, MI | warm season | — | p.1990 | "Mismatches in vegetation type have significant impacts in CO and UT, while soil texture mismatches have significant impacts in MI." | FT |
| 13 | Noah (Crun) | Monthly AC (warm season) | season × terrain | May–Sep in CO, MI, UT | UT 25 cm: May 0.50 → Jun 0.91 / Jul 0.90 → Sep 0.70. CO 5 cm: 0.57–0.71. MI 5 cm: 0.60–0.74. | CO, MI, UT | — | — | Table 4 | — | FT |
| 14 | Noah (Crun) | ET → bias (drying) | vegetation type × season × layer | deep layers in summer | Default (mismatched) vegetation usually overestimates ET. Extra spring and summer ET in Crun dries deep layers in summer and raises summer MAE. | 6 states | — | — | p.1991–1992 | "Greater evapotranspiration in spring and summer in Crun results in decreased summertime deep-layer soil moisture as compared to Vrun." | FT |
| 15 | Noah | ET, SM, runoff | soil texture (point test) | loam vs clay (MI1, TX1) | Loam soils give more ET, lower SM and less runoff | MI1, TX1 grid points | — | — | p.1992, Fig. 10 | "sites with loam (clay) soils have more (less) evapotranspiration, lower (higher) soil moisture content, and less (more) total runoff" | FT |
| 16 | Noah | ET, SM, runoff | forest vs grass (point test) | AL1 (forest→grass), CO1 (grass→mixed) | Forest gives more ET, less runoff and less SM. Differences in the 1–2 m layer are surprisingly small; 10 years of spinup may be too short. | AL1, CO1 | — | — | p.1993–1994, Fig. 11 | "forest and mixed forest generate larger evapotranspiration, less total runoff, and less soil moisture than grass, as expected" | FT |
| 17 | Noah | Timing | vegetation × terrain / snow | CO1 mountain site | Switching grass to mixed cover shifts the timing of peak runoff and of SM in the top three layers (earlier, faster snowmelt under forest) | CO1 | — | — | p.1994 | "there is a shift in the timing of peak runoff and soil moisture in the first three soil layers when vegetation type is changed from grass to mixed cover" | FT |

### Explicit null results

- Abstract: using site soil texture and vegetation "does not necessarily improve anomaly correlations and reduce mean absolute error"; results are mixed. The authors attribute this to compensating parameter calibration.
- Srun showed "no improvement in CO, OK, and UT" for AC (p.1987).
- Monthly AC differences were significant "in all regions except for OK" (p.1990).
- NE: SVrun MAE differences "not significant" (p.1990). NE 70-cm AC (0.88) and MAE (0.0281) are identical across all four runs.
- Changing soil texture alone "do[es] not result in large changes in evapotranspiration" (p.1991).
- Most MAE differences in CO, MI and UT are not significant (p.1990).

### Drydowns

The paper says nothing about drydowns or recession after rain. The nearest material is the ET-driven drying mechanisms (rows 14–16) and the snowmelt timing shift (row 17).

---

## 4. Ford & Quiring 2019, Water Resources Research

### Metadata

| Field | Value |
|---|---|
| Citation | Ford, T.W., Quiring, S.M. (2019). Comparison of contemporary in situ, model, and satellite remote sensing soil moisture with a focus on drought monitoring. *Water Resour. Res.* 55, 1565–1582. |
| DOI | 10.1029/2018WR024039 |
| Products / versions | NLDAS-2 Noah 2.8 (0–10, 10–40, 40–100 cm). NLDAS-2 Mosaic (0–10, 10–40, and 40–200 cm in the figures; Table 1 says 40–100). NLDAS-2 VIC 4.0.3 (0–10, 10–40, 40–100). All 0.125°, with 39 years used for percentiles. Also: CPC one-layer leaky bucket (1°, 0–160 cm). SMAP L4 "SML4SMGP" (the reference list gives Version 4; 9 km, 0–5 and 0–100 cm, 3-hourly averaged to daily). SMAP L3 radiometer V5 (36 km). SMOS L3 CATDS (40 km). ESA CCI combined v04.2 (0.25°). |
| In situ (NASMD and others, 100 stations, 9 networks) | DEOS: 26 stations, CS616 at 5 cm, DE/PA, 2014–2017. EnvWx: 16, CS616 at 15 and 45 cm, MI, 2008–2017. NOAA HMT: 3, CS616 at 10 and 15 cm, CA. OK Mesonet: 5, CS229L at 5/25/60 cm, north-central OK, 1999–2017. SCAN: 6, Hydraprobe at 5/10/20/50/100 cm, AL/TN, 2004–2017. SNOTEL: 6 in CA and 15 in UT, Hydraprobe at 5/20/50 cm, 2005–2017. SoilSCAPE: 17, EC-5 at 5/20/50 cm, Tonzi CA, all within 1 km², 2013–2017. WTX Mesonet: 6, CS616 at 5/20/60/75 cm, 2002–2017. After screening, 16 stations were dropped, including all 6 SCAN stations. |
| Depth matching | Dirmeyer et al. (2016) layer weighting. Each sensor represents a layer from midway to the sensor above to midway to the sensor below. The in situ value for a model layer is the overlap-weighted mean (e.g., 5-cm SNOTEL → 0–10 cm; 10–40 cm = weighted mix of all three sensors). The shallowest sensor is used against SMAP L3, SMOS and CCI. SMAP L4 and CPC are compared with weighted layers. |
| Spatial | In situ anomalies averaged over all stations in each grid cell; Table 2 gives stations per cell (SoilSCAPE ~15 per NLDAS cell; most networks ~1). |
| Period | Each pair compared over its overlapping record. SMAP ~3 years (to 2017), SMOS ~8 years, CCI to 2016. |
| Temporal aggregation | Daily. |
| Metrics | Relative error variance (from the displacement of autocorrelation at lag 0); triple-collocation (TC) random error with in situ, Noah and SMOS; difference in σ of daily anomalies; R²; drought accuracy A; probability of detection (POD); USDM category accuracy Acat (D1–D4). |
| Anomaly definition | θ minus the climatological mean of a 15-day window centred on the calendar day (TC uses monthly climatology). Percentiles come from the ECDF of the whole anomaly record, not per month. Drought = anomaly at or below the 20th percentile. |
| Quirks | The Fig. 6 caption labels panel (a) POD and (b) accuracy; the text refers to them the other way round. One sentence on SCAN error variance reads as if a word ("not") is missing. |

### Trend rows

| # | Product | Metric | Regime dim. | Regime value | Direction / magnitude | Region | Period | Networks / depths | Location | Quote | Src |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | NLDAS-2 (models), SMAP L3 (satellite) | Overall | model | — | NLDAS-2 is the best model family and SMAP L3 the best satellite product | 8 networks | — | — | Abstract | "North American Land Data Assimilation System Phase 2 is the modeled product that consistently performed best" | FT |
| 2 | All products | Δσ of daily anomalies (variability) | dynamics | all networks | Products mostly underestimate daily anomaly variability (damped), rarely by more than 0.03 VWC. Overestimates are rarer but larger and systematic. | 8 networks | — | — | p.1575, Fig. 4 | "Overall, model and satellite data sets tend to underestimate daily θa variability" | FT |
| 3 | Noah | Δσ (variability), mean over networks | layer | 0–10 / 10–40 / 40–100 cm | −0.007 / −0.010 / −0.013 VWC: Noah's damping grows with depth. Largest damping at WTX (−0.023 to −0.030) and OK Mesonet (−0.016 to −0.030). | 8 networks | — | — | Fig. 4 | — | INF-fig |
| 4 | VIC 40–100 cm | Δσ (variability) | climate / aridity | arid and semi-arid networks vs humid (DEOS, EnvWx) | VIC overestimates variability in dry networks (mean +0.032; NOAA HMT +0.100; SNOTEL CA, SoilSCAPE and WTX +0.048) and matches humid networks (DEOS −0.004, EnvWx 0.000). Noah and Mosaic do not show this. | 8 networks | — | — | p.1575, Fig. 4 | "overestimating θa variability at all networks located in arid or semiarid environments while capturing well θa variability in the two humid environment networks" | FT |
| 5 | All products | Δσ (variability) | network / site | NOAA HMT | Every product has more variability than HMT sites, whose own variability is one-half to one-third that of other stations | CA (American River) | — | CS616, 10/15 cm | p.1575 | "daily θa variability is larger in every model/satellite data set as compared to NOAA HMT sites" | FT |
| 6 | CPC, SMOS L3 | Δσ (variability) | spatial scale | coarsest products (1°, 40 km) | Largest variability differences and the most network-to-network spread. Not a consistent effect of resolution overall. | — | — | — | p.1576 | "the two products with the coarsest resolutions—CPC and SMOS L3—exhibited the largest differences" | FT |
| 7 | SMAP L3, SMAP L4 | Δσ (variability) | model / product | — | SMAP L3 has the smallest mean difference (−0.001). SMAP L4 surface (−0.012) and root zone (−0.009) have the least spread across networks. | 8 networks | — | — | p.1576, Fig. 4 | "the SMAP L4 surface and root zone products exhibited the lowest overall network-to-network variability" | FT |
| 8 | Noah | R² (anomalies) | layer | 0–10 / 10–40 / 40–100 cm | Mean 0.215 / 0.332 / 0.265. Noah 10–40 cm has the highest mean R² of any product. | 8 networks | — | — | Fig. 5 | "When averaged over all three NLDAS‐2 models, shared variance was highest at the 10‐ to 40‐cm layer." | INF-fig + FT |
| 9 | SMAP L4 vs SMAP L3 | R² | product / layer | surface, root zone | L4 surface 0.174 and L4 root zone 0.158 vs L3 0.265. L3 beats L4 even at networks with sensors through the root zone (WTX). | 8 networks | SMAP era | — | p.1576, Fig. 5 | "the SMAP L3 product, which only represents soil moisture only the top 5–10 cm, outperformed the SMAP L4 product" | FT |
| 10 | All (models most) | R² | spatial scale / station density | SoilSCAPE (~15 stations per cell) | Highest R² at SoilSCAPE (Noah 10–40 cm 0.789; Noah 0–10 cm 0.546). Models depend on station density more than satellites do. | Tonzi, CA | 2013–2017 | EC-5 at 5/20/50 cm | p.1576, Fig. 5 | "Station density seems to be more important to the models than to the satellite‐informed products" | FT |
| 11 | Noah | R² | network / terrain | by network, 10–40 cm | DEOS 0.152, EnvWx 0.077, NOAA HMT 0.361, OK 0.416, SNOTEL UT 0.095, SNOTEL CA 0.257, SoilSCAPE 0.789, WTX 0.510. Very low at mountain SNOTEL UT and humid EnvWx/DEOS. | 8 networks | — | — | Fig. 5 | "R² values are generally very low between model/satellite products and SNOTel Utah stations" | INF-fig + FT |
| 12 | SMAP L4 root zone | R² | network | by network | DEOS 0.155, EnvWx 0.216, HMT 0.382, OK 0.110, SNOTEL UT 0.119, SNOTEL CA 0.045, SoilSCAPE 0.071, WTX 0.167. Unlike NLDAS, L4 does not improve at dense SoilSCAPE. | 8 networks | SMAP era | — | Fig. 5 | — | INF-fig |
| 13 | VIC, Noah, Mosaic, SMAP L3 | Drought POD | model × layer | 10–40 vs 0–10 vs deep | VIC 10–40 cm best (0.481), then SMAP L3 (0.442). Mosaic 40–200 cm worst (0.300). For VIC and Noah, 10–40 cm beats 0–10 cm (Noah 0.467 vs 0.412). | 8 networks | — | — | p.1578, Fig. 6 | "the 10‐ to 40‐cm VIC and Noah layers exhibited higher POD than the 0‐ to 10‐cm layers" | FT |
| 14 | SMAP L4 | Drought POD | product / layer | surface, root zone | 0.384 (surface) and 0.374 (root zone): below NLDAS 10–40 cm layers and SMAP L3 | 8 networks | SMAP era | — | Fig. 6 | — | INF-fig |
| 15 | All | Drought POD ceiling | wetness level (dry tail) | ≤20th percentile | No product captures more than 48% of in situ droughts | all | — | — | p.1580 | "no model or satellite data set was able to capture more than 48% of in situ drought events" | FT |
| 16 | All | Drought accuracy A | model | — | A varies little (68–89%) because 80% of days are non-drought by definition | all | — | — | p.1577 | "Drought/nondrought accuracy varied very little between model and satellite products" | FT |
| 17 | Models vs satellites | Drought severity accuracy (Acat) | model / record length | — | All models beat all satellites. Noah 10–40 cm is best (0.196). SMAP L4 0.098/0.085, SMAP L3 0.091, hurt by its short (~3-year) record and unstable percentiles. | all | — | — | p.1578, Fig. 7 | "All of the model data sets exhibit a higher average Acat … than any of the satellite products" | FT + INF-fig |
| 18 | All | Drought skill | record length / network | OK Mesonet (19-year record) | Nearly every product detects drought occurrence and severity well at OK Mesonet, attributed to its long in situ record | OK | 1999–2017 | — | p.1579 | "the Mesonet has the longest data record of all networks (19 years)" | FT |
| 19 | NLDAS-2 | Overall performance | spatial scale | dense vs sparse networks | NLDAS performance rises sharply against high-density SoilSCAPE; SMAP L3 is steadier across networks | — | — | — | p.1579 | "Model performance, particularly NLDAS‐2 model performance, increased dramatically when compared to the high‐density SoilScape stations" | FT |
| 20 | In situ reference quality | Relative error variance | network | SCAN vs SNOTEL / OK / WTX | SCAN >20%; SNOTEL, OK and WTX ≤10%. A SCAN station's CV is twice that of a WTX Mesonet station ~1 km away (0.62 vs 0.32). | AL/TN; Reese Center TX | — | Hydraprobe vs CS616, 5 cm | p.1573–1574, Fig. 3 | "SCAN stations, which exhibited a network‐averaged relative error variance exceeding 20%" | FT |
| 21 | In situ reference quality | TC random error (representativeness) | depth / terrain / elevation | deeper sensors; high-elevation SNOTEL | Deeper sensors are more representative. Representativeness falls significantly with station elevation, and SNOTEL has among the largest random errors. | 8 networks | — | — | p.1575 | "there is a significant, negative correlation between station elevation and spatial representativeness" | FT |

### Explicit null results

- Relative error variance: "no significant (α = 0.05) difference by measurement depth" (p.1573).
- Neither TC error nor relative error variance shows a "noticeable (or significant) relationship with either sensor type or soil texture" (p.1575).
- Variability differences were "unrelated to the in situ station relative error variance and random anomaly error, as well as the density of stations in a single model/satellite grid cell" (p.1575).
- "There is no consistent relationship" between product resolution and variability differences, or overall performance (pp.1576, 1579).
- Drought accuracy: "horizontal resolution … , in situ sensor depth, or site‐specific characteristics such as vegetation density, soil texture, and sensor type" were not significant explanatory factors (p.1579).

### Drydowns

The paper says nothing about drydowns, recession after rain, or loss functions. The dry-end results concern drought occurrence and severity (≤20th percentile anomalies; rows 13–18) and damped daily-anomaly variance (rows 2–4).

---

## 5. Tavakol et al. 2019, Remote Sensing of Environment

### Metadata

| Field | Value |
|---|---|
| Citation | Tavakol, A., Rahmani, V., Quiring, S.M., Kumar, S.V. (2019). Evaluation analysis of NASA SMAP L3 and L4 and SPoRT-LIS soil moisture data in the United States. *Remote Sens. Environ.* 229, 234–246. |
| DOI | 10.1016/j.rse.2019.05.006 |
| Products / versions | SMAP L4 surface (0–5 cm), 9 km, 3-hourly averaged to daily; version not stated. SMAP enhanced L3 radiometer (9 km, 0–5 cm); version not stated. SPoRT-LIS: Noah LSM run in NASA LIS at ~3 km, 0–10 cm layer used; forced by NLDAS-2 analyses, then restarted with NCEP/EMC forcing and MRMS gauge-adjusted radar precipitation; Noah version not stated. **No NLDAS-2 model output is evaluated directly.** SPoRT-LIS is an NLDAS-forced, higher-resolution Noah. No root-zone product is evaluated. |
| In situ | NASMD, 362 stations at 5 cm: SCAN 103, SNOTEL 175, USCRN 36, West Texas Mesonet 48. Only stations with no missing data were kept. |
| Depth matching | None. In situ 5 cm is compared directly with SMAP 0–5 cm and SPoRT 0–10 cm. The authors cite negligible differences between using 5 cm and 10 cm. |
| Region | CONUS. NLCD 2011 land cover (crops 43, grassland 45, pasture 27, shrub 85, forest 133 stations; forests mostly western). EPA Level I ecoregions: West (North American Deserts + NW Forested Mountains) 229 stations, Great Plains 81, East (Northern Forests + Eastern Temperate Forests) 52. |
| Period | Apr 2015 – Nov 2017 (31 months). |
| Temporal aggregation | Daily and monthly, at the station-to-grid-cell level. Correlations across stations are computed per day or month, then summarised by min/mean/max. Days with non-significant correlations, and SMAP L3 days with fewer than 20 stations, were excluded. |
| Metrics | Spearman ρ, Pearson r, anomaly correlation (ACC), bias, RMSE, ubRMSE, normalized SD (SDV), and triple collocation (in situ, SMAP L4, SPoRT-LIS). |
| Anomaly definition | ACC is computed on "anomaly (temporal anomaly average)". The climatology used is **not specified**. The authors say ACC results are "exactly same as" Pearson. |
| Quirks | Fig. 2 caption colours (L3 red, SPoRT blue) conflict with the legend (SPoRT red, L3 blue); the text (SPoRT's winter dip) matches the legend. TC labels SMAP L4 a "satellite-based soil moisture retrieval". The conclusions say L4 "overestimated" in summer in the West, but Fig. 6 shows the CONUS L4 summer bias as negative. |

### Trend rows

| # | Product | Metric | Regime dim. | Regime value | Direction / magnitude | Region | Period | Networks / depths | Location | Quote | Src |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | SMAP L4 | ρ, bias (overall) | model | — | ρ = 0.53, bias = −0.006: the best of the three products | CONUS | 2015–2017 | 362 stations, 5 cm | Abstract | "Strong agreement was observed between SMAP L4 and in situ observations (ρ = 0.53, Bias =−0.006)" | FT |
| 2 | L4, SPoRT-LIS, L3 | Monthly correlation range | model | — | L4 0.44–0.67; SPoRT 0.19–0.59; L3 0.34–0.61 | CONUS | 2015–2017 | — | p.238, Fig. 3 | "SMAP L4 has higher monthly correlation coefficients (0.44–0.67) than SPoRT-LIS (0.19–0.59) and SMAP L3 (0.34–0.61)" | FT |
| 3 | L4 vs SPoRT, L3 | Daily ρ, share of days won | model | — | L4 beats SPoRT on 83% of days. L4 and SPoRT beat L3 on 86% and 57% of days. | CONUS | 2015–2017 | — | p.237 | "SMAP L4 had stronger correlations than SPoRT-LIS in 83% of the days" | FT |
| 4 | SPoRT-LIS (NLDAS-forced Noah) | Correlation | season | winter vs summer | Large winter drop (monthly ρ ≈ 0.19–0.23 in Feb 2016 and Feb 2017); best in summer. Attributed to frozen soil, snow and forcing. | CONUS | 2015–2017 | — | p.237, Fig. 2 | "The most prominent difference between the SPoRT-LIS and SMAP L4 soil moisture values were observed in winter" | FT + INF-fig |
| 5 | SMAP L4, L3 | Correlation | season | spring vs winter and summer | Weakest in spring, strongest in winter and summer | CONUS | 2015–2017 | — | p.237 | "SMAP L4 and L3 had the weakest correlations in spring and the strongest correlation in winter and summer." | FT |
| 6 | SMAP L4 | Bias | season | summer, winter | Smallest bias of the three products overall; largest dry bias in summer and winter. Fig. 6 medians are about −0.015 to −0.03 in Jun–Aug and about 0 in winter. | CONUS | 2015–2017 | 5 cm | p.239, Figs. 5–6 | "The smallest bias values were reported for SMAP L4 with gradual changes in different months and the largest values (underestimation) in summer and winter" | FT + INF-fig |
| 7 | SPoRT-LIS | Bias | season | winter, summer | Too dry in 70% of months, mostly winter and summer. Winter medians about −0.04 to −0.055. | CONUS | 2015–2017 | 0–10 vs 5 cm | p.239, Fig. 6 | "SPoRT-LIS underestimated the soil moisture in 70% of months, mainly in winter and summer." | FT + INF-fig |
| 8 | SMAP L3 | Bias | season | spring | Too wet in every season, worst in spring (medians about +0.09 to +0.10) | CONUS | 2015–2017 | — | p.241, Fig. 6 | "SMAP L3 overestimates soil moisture in all seasons, but this issue is greatest during spring" | FT + INF-fig |
| 9 | L4, SPoRT, L3 | ubRMSE | model × season | winter | L4 0.08–0.10 overall, best in winter. SPoRT worst in winter (about 0.115–0.13). L3 0.11–0.14. | CONUS | 2015–2017 | — | p.239–241, Fig. 6 | "winter has the best and the worst results for SMAP L4 and SPoRT-LIS, respectively" | FT + INF-fig |
| 10 | L4, SPoRT, in situ | TC random error | model × season | daily / monthly | Mean daily error: in situ 0.08, L4 0.06, SPoRT 0.08. L4 has the smallest error on 86% of days. L4 error smallest in March, largest in August. SPoRT smallest in June, largest in January. | CONUS | 2015–2017 | — | Table 3, p.242 | "SPoRT-LIS is most skillful in estimating soil moisture estimation during the summer" | FT |
| 11 | L4, SPoRT, L3 | Daily mean ρ | land cover | crops / grass / pasture / shrub / forest | L4: 0.60 / 0.50 / 0.62 / 0.60 / 0.39. SPoRT: 0.53 / 0.49 / 0.63 / 0.49 / 0.37. L3: 0.55 / 0.48 / 0.65 / 0.54 / 0.31. | CONUS (forest sites mostly western) | 2015–2017 | — | Table 1 | "Pastures and forests had the highest and lowest average daily correlation for all data sets." | FT |
| 12 | All three | ρ, bias | land cover (forest) | forest | Forests have the lowest correlations and the largest monthly bias, attributed to canopy and dense vegetation | West | 2015–2017 | — | p.243 | "forests had the lowest correlations and highest monthly bias, which may be attributed to tree canopy and dense vegetation" | FT |
| 13 | SPoRT-LIS | Bias | land cover | shrub, forest vs crops, pasture | Mean daily bias: shrub −0.04, forest −0.03 (dry); crops +0.02, pasture +0.02 (wet); grass 0.00. Bias range largest in forest (0.19), smallest in grassland (0.08). | CONUS | 2015–2017 | — | Table 2, p.240 | "The SPoRT-LIS data reported the largest (0.19) and smallest (0.08) bias variability (range of bias) in forests and grasslands." | FT |
| 14 | SMAP L4 | Bias, ubRMSE | land cover | all classes | Mean bias −0.01 to +0.01 in every class. Daily ubRMSE: shrub 0.08 (lowest), crops 0.09, forest 0.09, grass 0.11, pasture 0.10. | CONUS | 2015–2017 | — | Table 2 | "All soil moisture products reported the least daily average of ubRMSE in shrub lands." | FT |
| 15 | SMAP L4 | ρ, bias, ubRMSE | region / ecoregion / climate | West, Great Plains, East | ρ 0.44 / 0.57 / 0.42; bias −0.01 / +0.03 / −0.04; ubRMSE 0.09 / 0.09 / 0.10. Best in the drier Great Plains, worst in the East (high vegetation and soil water). | CONUS | 2015–2017 | — | Table 4, p.243 | "Overall, SMAP L4 had the best performance in the Great Plains and the worst performance in the eastern United States" | FT |
| 16 | SPoRT-LIS | ρ, bias, ubRMSE | region / terrain / forcing quality | West, Great Plains, East | ρ 0.39 / 0.48 / 0.51; bias −0.04 / +0.05 / 0.00; ubRMSE 0.10 / 0.10 / 0.09. Worst in the dry, mountainous West, attributed to worse precipitation forcing (sparse gauges, radar blockage) and frozen soil and snow. | CONUS | 2015–2017 | — | Table 4, p.243 | "Over the western United States with the complex terrain, sparser dataset and radar blockage, input precipitation is less reliable" | FT |
| 17 | SMAP L4 | Performance | season × region | summer: East vs West | In summer, L4 does better in eastern than western ecoregions. The authors also say the West is better than the East outside summer, when L4 overestimated. | CONUS | summers 2015–2017 | — | p.243, p.244 | "The western ecoregions had better results than in the east, except for summer when SMAP L4 overestimated the amount of soil moisture" | FT |
| 18 | All products | Correlation | network | USCRN > SCAN > SNOTEL > WTM | USCRN has the highest average daily correlation, then SCAN, SNOTEL and West Texas Mesonet | CONUS | 2015–2017 | — | p.238, Fig. 4 | "USCRN stations reported higher values of average daily correlation coefficients for soil moisture products following by SCAN, SNOTEL, and WTM" | FT |
| 19 | SMAP L4, SPoRT vs L3 | SDV (variability) | model | — | L4 never has monthly SDV above 1 and SPoRT only twice, so both are damped relative to in situ. L3 mostly has SDV above 1 (too variable). | CONUS | 2015–2017 | — | p.238, p.242, Fig. 3 | "SMAP L4 with no record and SPoRT-LIS with only two records of monthly SDV higher than one, presented less variability of data" | FT |
| 20 | SPoRT-LIS vs in situ | Representativeness | layer / depth | 5 cm vs 0–10 cm | The vertical gradient between 5 cm and 0–10 cm may add disagreement, steepest near the surface. Flagged but not quantified. | — | — | — | p.242 | "the vertical soil moisture gradient between in situ (5 cm) and SPoRT-LIS (0–10 cm) can result in differences in volumetric water content" | FT |

### Explicit null results

- Pasture: products differ negligibly (daily ρ: L4 0.62, SPoRT 0.63, L3 0.65), which the authors call "negligible improvements" (p.238).
- "The distribution of ubRMSE for SMAP L4 and SPoRT-LIS is very similar in summer" (p.241).
- Land-cover error metrics are "generally similar for SMAP L4 and SPoRT-LIS" at daily and monthly scales (p.240).
- Correlations against in situ at 10 cm vs 5 cm differ negligibly for SPoRT-LIS (cited from McDonough et al. 2018, not tested here) (p.243).
- 22 of 362 stations (SCAN 4%, SNOTEL 7%, USCRN 14%) show no significant correlation with at least one product (p.238).

### Drydowns

The paper says nothing about drydowns, recession after rain, or event dynamics. It covers only seasonal and land-cover error statistics, and SDV damping (row 19).

---

## 6. Ayres et al. 2024, IEEE JSTARS

### Metadata

| Field | Value |
|---|---|
| Citation | Ayres, E., Reichle, R.H., Colliander, A., Cosh, M.H., Smith, L. (2024). Validation of remotely sensed and modeled soil moisture at forested and unforested NEON sites. *IEEE J. Sel. Top. Appl. Earth Obs. Remote Sens.* 17, 14248–14264. |
| DOI | 10.1109/JSTARS.2024.3430928 |
| Products / versions | SMAP/Sentinel-1 L2 active–passive, 3 km, version 3 (retrieval quality flags ignored so that forests are kept). SMAP L4 version 7, 9 km: surface 0–5 cm and root zone 0–1 m. NLDAS Noah LSM L4 hourly 0.125° **V002** (DOI 10.5067/47Z13FNQODKV): surface 0–10 cm; root zone 0–1 m aggregated from 0–10, 10–40 and 40–100 cm. Of the NLDAS models, only Noah is used. |
| In situ | NEON: 39 CONUS sites, 5 soil plots each (≤40 m apart, sensor profiles down to 2 m). Shallowest sensors at 6, 16 and 26 cm (±1 cm). Site-specific calibration was back-applied; only data with quality flag 0 were used. Sites classed forested (18) or unforested (21) by the dominant IGBP class of the SMAP radiometer footprint. No irrigated crop sites. |
| Depth matching | Surface: the ~6 cm sensor (measurement zone ~1–11 cm) is compared with NLDAS 0–10 cm and SMAP 0–5 cm. Root zone: depth-weighted average of sensors within 0–1 m, requiring at least one valid sensor in each of 0–20, 20–50 and 50–100 cm. The same set of sensors is kept per plot to avoid step changes. 38 sites have a root zone (OAES excluded). |
| Region | CONUS, latitude 28–47°N, elevation 13–3490 m, MAT 0.3–22.5 °C, MAP 271–2451 mm. |
| Period | 1 May of each site's first year (2016 at the earliest) to 30 Apr 2022. |
| Temporal aggregation | Daily site means. Metrics computed per site, then averaged across sites (mean ± SD). Seasonal metrics (DJF/MAM/JJA/SON) normalized by each site's all-season mean, then medians taken; only the 20 sites with at least 10% of match-ups in every season are used, which removes high-latitude and high-elevation sites. |
| Metrics | MD (product minus NEON), absolute MD, RMSD, ubRMSD, Pearson r, regression slope. Linear regressions of each metric against aboveground biomass, NDII (a vegetation water index) and canopy height. |
| Anomaly definition | None. All metrics use raw daily values. |
| Quirks | The authors say their results agree with "a positive MD at SCAN sites" in Xia 2014, yet NLDAS surface MD here is negative (−0.012). |

### Trend rows

| # | Product | Metric | Regime dim. | Regime value | Direction / magnitude | Region | Period | Networks / depths | Location | Quote | Src |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | NLDAS Noah V002 vs SMAP L4 v7 vs SMAP/Sentinel v3 | Surface metrics, all sites | model | — | NLDAS: ubRMSD 0.052, MD −0.012, RMSD 0.093, r 0.61, slope 0.69. L4: 0.047, −0.036, 0.102, 0.70, 0.94. SMAP/Sentinel: 0.081, +0.033, 0.144, 0.37, 0.33. | 39 NEON sites | 2016–2022 | ~6 cm | Table IV, Fig. 2 | "it was substantially smaller for the SMAP-L4 and NLDAS products (0.05 m3 m−3) than the SMAP/Sentinel product (0.08 m3 m−3)" | FT |
| 2 | NLDAS Noah | Surface metrics | land cover (forest) | unforested (21) vs forested (18) | ubRMSD 0.047→0.057 (+21%); r 0.69→0.52; slope 0.63→0.75; MD −0.008→−0.016; absolute MD 0.053→0.082; RMSD 0.077→0.111 | NEON CONUS | 2016–2022 | ~6 cm vs 0–10 cm | Table IV, p.14254 | "changes were more modest for the SMAP-L4 (no difference in ubRMSD) and NLDAS products (21% larger ubRMSD at forested sites)" | FT |
| 3 | SMAP L4 | Surface metrics | land cover (forest) | unforested vs forested | ubRMSD 0.047 in both; r 0.73→0.68; MD −0.034→−0.038; RMSD 0.081→0.126 | NEON | 2016–2022 | ~6 cm vs 0–5 cm | Table IV | — | FT |
| 4 | SMAP/Sentinel | Surface metrics | land cover (forest) | unforested vs forested | ubRMSD 0.058→0.107 (+84%); r 0.59→0.11; MD −0.006→+0.079; RMSD 0.090→0.206. Effectively no skill in forest. | NEON | 2016–2022 | — | Table IV, p.14254 | "indicating that it was largely unable to detect changes in soil moisture at forested sites" | FT |
| 5 | SMAP L4 vs NLDAS | Bias-sensitive vs bias-insensitive metrics | model | forested and unforested | L4 slightly better on ubRMSD, r and slope, credited to assimilated SMAP brightness-temperature anomalies. NLDAS better on MD and RMSD. | NEON | 2016–2022 | — | p.14254 | "the NLDAS product slightly outperformed SMAP-L4 for the bias-sensitive metrics" | FT |
| 6 | SMAP L4, SMAP/Sentinel | Bias sign | model | surface | L4 drier than NEON; SMAP/Sentinel wetter | NEON | 2016–2022 | — | p.14254 | "SMAP-L4 was generally drier than indicated by NEON measurements, and SMAP/Sentinel was generally wetter than NEON." | FT |
| 7 | SMAP/Sentinel vs L4, NLDAS | Surface metrics vs vegetation | vegetation density (biomass, NDII, canopy height) | gradient | SMAP/Sentinel degrades significantly on almost every metric. L4 and NLDAS are "largely insensitive or only weakly related". | NEON | 2016–2022 | — | p.14254, Fig. 3 | "performance metrics for the SMAP-L4 and NLDAS products were largely insensitive or only weakly related to these ecosystem properties" | FT |
| 8 | NLDAS Noah | Surface MD, r, RMSD vs vegetation | vegetation density / canopy height | gradient | NLDAS MD becomes more negative (drier) with canopy height (significant fit, Fig. 3f). NLDAS r falls with NDII (significant fit, Fig. 3n). NLDAS RMSD rises weakly (p<0.1) with biomass and canopy height (Figs. 3j, l). | NEON | 2016–2022 | — | Fig. 3 | — | INF-fig |
| 9 | SMAP L4, NLDAS | Surface absolute MD vs vegetation | vegetation density | gradient | Weak (p<0.1) positive relation of absolute MD with at least one vegetation indicator. No mechanism found. | NEON | 2016–2022 | — | p.14259 | "we did observe weak (i.e., p < 0.1) correlations between absolute MD and at least one of the indicators of vegetation water content for SMAP-L4 and NLDAS" | FT |
| 10 | NLDAS Noah vs L4 | Root-zone metrics, all sites | model | 0–1 m | NLDAS: ubRMSD 0.030, MD −0.003, RMSD 0.077, r 0.67, slope 0.76. L4: 0.032, −0.008, 0.102, 0.67, 0.84. Similar, except NLDAS has lower absolute MD and RMSD. | 38 NEON sites | 2016–2022 | depth-weighted 0–1 m | Table V, p.14254 | "NLDAS had a lower absolute MD, which also resulted in a lower RMSD than SMAP-L4" | FT |
| 11 | NLDAS Noah, SMAP L4 | Root-zone MD (bias sign) | land cover (forest) | unforested vs forested | Sign flips. Unforested: NLDAS −0.026, L4 −0.035 (dry). Forested: NLDAS +0.022, L4 +0.021 (wet). | NEON | 2016–2022 | 0–1 m | Table V, p.14254 | "SMAP-L4 and NLDAS estimates are generally drier than NEON soil moisture at unforested sites and wetter at forested sites." | FT |
| 12 | NLDAS Noah | Root-zone metrics | land cover (forest) | unforested vs forested | ubRMSD 0.029→0.030; r 0.66→0.69; absolute MD 0.074→0.078; RMSD 0.082→0.071 (slightly better in forest) | NEON | 2016–2022 | 0–1 m | Table V | "for NLDAS, these metrics remained essentially unchanged between the two site types" | FT |
| 13 | NLDAS Noah, SMAP L4 | ubRMSD, r | layer | surface vs 0–1 m | ubRMSD lower in the root zone (0.03 vs 0.05), attributed to steadier root-zone dynamics rather than better modelling. NLDAS r rises 0.61→0.67 and slope 0.69→0.76. | NEON | 2016–2022 | — | p.14254 | "this reduction appeared to be primarily due to the more stable temporal dynamics of root-zone soil moisture rather than improved model performance" | FT |
| 14 | NLDAS Noah, SMAP L4 | Root zone vs surface | layer × land cover | forest vs unforested | At forested sites, metrics are more often better in the root zone than at the surface. At unforested sites, the root zone is similar or worse, except for ubRMSD. | NEON | 2016–2022 | — | p.14254 | "at forested sites, the performance metrics of both SMAP-L4 and NLDAS were more often better for root-zone soil moisture than surface soil moisture" | FT |
| 15 | SMAP L4 (NLDAS weaker) | Root-zone ubRMSD vs vegetation | vegetation density / canopy height | taller, wetter canopies | ubRMSD rises slightly with canopy height and NDII, mainly for L4 (Fig. 5a–c, dashed fits for both products in 5b) | NEON | 2016–2022 | 0–1 m | p.14254–14255, Fig. 5 | "there was some indication of increased ubRMSD at sites with taller and wetter canopies, particularly for the SMAP-L4 product" | FT |
| 16 | NLDAS Noah | Surface ubRMSD by season | season × land cover | forested sites, JJA vs DJF | Largest seasonal swing of any product and metric: lowest in summer, higher in winter (normalized ≈1.3 in DJF) | NEON forested (n=8) | 2016–2022 | ~6 cm | p.14255, Fig. 6 | "this was largest for the NLDAS product at forested sites, where ubRMSD was typically lowest in summer months and higher in the winter" | FT + INF-fig |
| 17 | NLDAS Noah | Root-zone normalized ubRMSD by season | season × land cover | Jun–Nov | Higher Jun–Nov at unforested sites; lower Jun–Nov at forested sites | NEON (n=11 unforested, 8 forested) | 2016–2022 | 0–1 m | p.14256, Fig. 7 | "The normalized ubRMSD for the NLDAS product tended to be greater from June to November at unforested sites and lower during those months at forested sites" | FT |
| 18 | SMAP L4 | Root-zone absolute MD and RMSD by season | season × land cover | forested; MAM vs Jun–Nov | Larger in Mar–May, smaller in Jun–Nov at forested sites; nearly constant at unforested sites | NEON | 2016–2022 | 0–1 m | p.14256, Fig. 7 | "greater absolute MD and RMSD from March to May and lower values from June to November" | FT |
| 19 | All three | Bias-insensitive metrics | spatial scale / in situ sampling | NEON 5-plot sites vs sparse and dense networks | For L4, NEON-based metrics fall between those from sparse and dense validation networks. SMAP/Sentinel (3 km) looks like sparse-site results. | — | — | — | p.14256–14257 | "the bias-insensitive metrics based on the NEON validation data reported here lie between the performance metrics previously reported for sparsely and densely instrumented sites" | FT |
| 20 | SMAP L4 | MD, RMSD vs core validation sites | spatial scale | NEON vs core sites | At NEON, L4's MD has the opposite sign to core sites (~0.03 magnitude). Root-zone RMSD is 0.11 at NEON vs 0.06 at core sites (N=7). Surface RMSD is similar (0.08 vs 0.07). | — | — | — | p.14258 | "the MD was similar in magnitude (∼0.03 m3 m−3) but had the opposite sign" | FT |

### Explicit null results

- The hypothesis that SMAP/Sentinel, and to a lesser degree SMAP L4, degrade at forested sites in summer "was not supported" (p.14255).
- Across sites there were "few consistent patterns" by season for any product, surface or root zone (pp.14255–14256). "Their performance was largely insensitive to season when averaging across sites" (Conclusion).
- Root zone: "No changes in RMSD, MD, the correlation coefficient, or the slope of the correlation were associated with the three indicators of vegetation water content" (p.14255).
- SMAP L4 surface ubRMSD shows "no difference" between forested and unforested sites (p.14254).
- Root-zone performance is "not universally worse at forested sites" (p.14254).
- Surface MD for L4 and NLDAS shows "relatively little difference … between forested and unforested sites" (p.14259). RMSD still rises because MD varies more between sites.

### Drydowns

The paper has no drydown or recession analysis. The only related remark is a speculative Discussion sentence that forests resist losing moisture over short "inter-rain periods" compared with croplands and rangelands (p.14261). It was not tested.

---

## Cross-paper synthesis for NLDAS Noah and SMAP L4 (pointers only; see the rows above)

- **Noah's bias sign depends on climate.** Noah is too wet in the dry and mountainous West: Xia 2014 SCAN GP/NW/SW, about +40–50% in 0–1 m; Xia 2015a CO and UT, +13 to +28%. It is too dry in the humid and agricultural East and Midwest, and at depth: Xia 2014 Illinois, Midwest, Southeast; Xia 2015a AL, OK, WTX at 25–70 cm. NEON's root zone flips from dry at unforested sites to wet at forested sites (Ayres 2024).
- **Noah's dry bias grows with depth** in OK and AL (Xia 2014 Table 2; Xia 2015a Tables 3–5).
- **Damped Noah dynamics.** Noah's 5-cm seasonal cycle is too flat in CO, MI and UT, and in the Northeast where an ET-suppressing constraint applies (Xia 2015a; Xia 2014). Daily anomaly variance is underestimated more with depth (Ford 2019 Fig. 4). Yet in Oklahoma, model anomaly amplitude is too large in extreme years (Xia 2014).
- **Season.** Noah skill is worse in winter and the cold season in every paper that tests it: Xia 2014 (IL), Xia 2015a and 2015b, Tavakol (SPoRT-LIS), and Ayres (forest surface ubRMSD). SMAP L4 is best in winter in Tavakol.
- **Forest.** NLDAS degrades modestly in forest at the surface (Ayres: ubRMSD +21%, r 0.69→0.52) and not in the root zone. SMAP L4's surface ubRMSD does not change with forest cover.
- **Drydowns.** None of the six papers runs an event-based drydown or loss-function analysis.
