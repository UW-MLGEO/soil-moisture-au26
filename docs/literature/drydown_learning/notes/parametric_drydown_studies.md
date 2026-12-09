# Parametric / statistical loss-function studies of soil moisture drydown dynamics

Retrieval date for all sources: 2026-12-08.

Verification legend used throughout:

- **[V-meta]** = citation and DOI confirmed against the Crossref record for that DOI (title, authors, journal, volume, pages match). The `https://doi.org/...` links below are those Crossref-registered DOIs.
- **[V-abs]** = the statement is taken from the paper's own abstract (as deposited in Crossref) or from the open-access full text.
- **[SEC]** = taken from a secondary source (a citing paper, a repository README, a news release, or a search-engine summary); not confirmed in the primary text.
- **[UNVERIFIED]** = could not be confirmed; do not treat as fact.

Access note: Wiley (AGU), AMS, Nature and ESSOAr pages returned HTTP 403 or a login redirect to the fetch tool, so for paywalled/blocked papers only abstracts and metadata were read. Full text was read only for Shellito et al. 2018 (HESS), Koster et al. 2017 (via PMC), Jiang et al. 2025 and Dong S. et al. 2026 (MDPI). No DOI in this file was guessed: each was returned by Crossref.

## Key Question 1: Which studies fit drydown curves to satellite soil moisture (SMAP/SMOS) globally or over CONUS (and to in situ / flux data), and what did they find?

### Takeaway

All of the named studies exist and were confirmed, with two corrections: "Akbar et al. 2018" is two papers (J. Hydrometeorology and WRR), and "Sehgal et al. 2021" is "Global Surface Soil Moisture Drydown Patterns" (WRR 57(1)), distinct from the same authors' flash-drought paper. The field has moved from a single exponential timescale tau (McColl 2017; Shellito 2016) to non-parametric / piecewise loss functions (Akbar 2018; Sehgal 2021; Dong 2023) to a nonlinear power-law loss function with shape exponent q (Araki 2025 on SMAP; Morgan 2025 on ISMN).

### Cited Findings

#### A. Core satellite drydown / loss-function studies

**1. McColl, Wang, Peng, Akbar, Short Gianotti, Lu, Pan, Entekhabi (2017). "Global characterization of surface soil moisture drydowns." Geophysical Research Letters 44(8), 3682-3690.** [V-meta]
- Link: [https://doi.org/10.1002/2017GL072819](https://doi.org/10.1002/2017GL072819)
- Data: 1 year of SMAP surface soil moisture, global. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1002/2017GL072819)
- Method: drydowns (soil moisture series directly after a precipitation event, infiltration input zero) characterized by an exponential decay time scale tau, which is "directly related to the shape of the loss function." [V-abs] — [Crossref record](https://api.crossref.org/works/10.1002/2017GL072819)
- Result: tau is lower (faster drying) in regions with sandier soils and in more arid regions; presented as the first observation-only global estimates of tau at weather/climate-model scales. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1002/2017GL072819)
- Data release: per-grid-cell median tau (`tau_median`) and drydown count (`count_all`) reproducing the paper's Fig. 2 are public. — [github.com/kaighin/tau](https://github.com/kaighin/tau)
- Later papers describe this study as fitting SMAP observations to an exponential decay function. [SEC] — [Shellito et al. 2018, HESS](https://hess.copernicus.org/articles/22/1649/2018/hess-22-1649-2018.html)
- [SEC, not confirmed in primary text] A search-engine summary of citing papers states that drydowns were identified as runs of consistently negative soil moisture change with more than three SMAP observations, without using model precipitation. A different citing paper is summarized as attributing a ">= 7 days of continuous decrease" criterion to McColl 2017. These conflict; see Gaps.
- Conflict noted: one search summary of a citing (UK) paper said tau "increases with sand content"; the paper's own abstract says tau is lower in sandier soils. The abstract is the primary source and is what is reported here. — [Crossref record](https://api.crossref.org/works/10.1002/2017GL072819)

**2. McColl, Alemohammad, Akbar, Konings, Yueh, Entekhabi (2017). "The global distribution and dynamics of surface soil moisture." Nature Geoscience 10(2), 100-104.** [V-meta]
- Link: [https://doi.org/10.1038/ngeo2868](https://doi.org/10.1038/ngeo2868)
- Data/method: one full year of global SMAP observations; introduces a soil moisture memory metric (stored precipitation fraction). [SEC, abstract as quoted in search results] — [doi.org/10.1038/NGEO2868](https://www.doi.org/10.1038/NGEO2868); [MIT News](https://news.mit.edu/2017/smap-satellite-memory-soil-moisture-0116)
- Result: surface soil moisture retains a median 14% of land precipitation after three days. [SEC, abstract as quoted in search results] — [doi.org/10.1038/NGEO2868](https://www.doi.org/10.1038/NGEO2868)
- Relevance: memory metric rather than a fitted drydown curve; companion to study 1.

**3. McColl, He, Lu, Entekhabi (2019). "Short-Term and Long-Term Surface Soil Moisture Memory Time Scales Are Spatially Anticorrelated at Global Scales." Journal of Hydrometeorology 20(6), 1165-1182.** [V-meta]
- Link: [https://doi.org/10.1175/JHM-D-18-0141.1](https://doi.org/10.1175/JHM-D-18-0141.1)
- Argument: the autocorrelation e-folding memory metric assumes the land water budget is a red-noise process, which "does not apply at finer spatial and temporal resolutions relevant to modern satellite observations and models." [V-abs] — [Crossref record](https://api.crossref.org/works/10.1175/JHM-D-18-0141.1)
- Method: defines two metrics, long-term memory tau_L and short-term memory tau_S. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1175/JHM-D-18-0141.1)
- Result: tau_S and tau_L are spatially anticorrelated globally in both a model and satellite observations, so land-atmosphere coupling hot spots differ by feedback timescale; the two should be characterized separately. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1175/JHM-D-18-0141.1)
- Numeric tau_S / tau_L values and the exact hybrid model form: not retrieved (AMS page 403).

**4. Shellito, Small, Colliander, Bindlish, Cosh, Berg, Bosch, Caldwell, Goodrich, McNairn, Prueger, Starks, van der Velde, Walker (2016). "SMAP soil moisture drying more rapid than observed in situ following rainfall events." Geophysical Research Letters 43(15), 8068-8075.** [V-meta]
- Link: [https://doi.org/10.1002/2016GL069946](https://doi.org/10.1002/2016GL069946)
- Data: SMAP surface soil moisture vs networks of in situ probes upscaled to the SMAP footprint (SMAP core validation sites). [V-abs] — [Crossref record](https://api.crossref.org/works/10.1002/2016GL069946)
- Method: exponential curve fitted to 63 drydown events; plus drying rates between consecutive observations from 193 events. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1002/2016GL069946)
- Results: median SMAP drying timescale 44% shorter and drying magnitude 35% greater than in situ; for 6 days after rainfall SMAP dries at twice the in situ rate. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1002/2016GL069946)
- Sampling test: restricting in situ data to SMAP overpass times does not change timescale, magnitude or rate, so the difference is attributed to sensing depth (SMAP shallower than probes, especially after rain). [V-abs] — [Crossref record](https://api.crossref.org/works/10.1002/2016GL069946)

**5. Shellito, Small, Livneh (2018). "Controls on surface soil drying rates observed by SMAP and simulated by the Noah land surface model." Hydrology and Earth System Sciences 22(3), 1649-1663.** [V-meta; full text read]
- Link: [https://doi.org/10.5194/hess-22-1649-2018](https://doi.org/10.5194/hess-22-1649-2018)
- Data: SMAP enhanced L3 (Version 1) on the 9 km EASE-2 grid, morning overpasses only; NLDAS-2 precipitation and potential evaporation (modified Penman, Mahrt and Ek 1984); STATSGO-derived NLDAS-2 soil texture; MODIS 16-day NDVI; NLDAS-2 Noah 0-10 cm layer. Period 31 March 2015 to 27 January 2017; NLDAS-2 (CONUS-scale) domain; 79,987 active pixels. — [HESS full text](https://hess.copernicus.org/articles/22/1649/2018/hess-22-1649-2018.html)
- Event detection: > 5 mm precipitation within 24 h; dry period starts when event rain stops and ends the day before >= 2 mm of further rain; minimum 3 days. — [HESS full text](https://hess.copernicus.org/articles/22/1649/2018/hess-22-1649-2018.html)
- Method: no exponential fit; finite-difference drying rates over 1-3 day intervals (4,738,702 rates, about 75 per pixel), stratified by soil moisture, PE, NDVI and texture; evaporative efficiency = equivalent water loss / PE (SMAP rates x 50 mm, Noah x 100 mm). — [HESS full text](https://hess.copernicus.org/articles/22/1649/2018/hess-22-1649-2018.html)
- Results: SMAP drying about twice as fast as Noah immediately after rain and faster through roughly the first 8-10 days; both about 0.8 mm/day equivalent right after rain; 90% of evaporative-efficiency values below 0.27 (SMAP) and 0.21 (Noah). — [HESS full text](https://hess.copernicus.org/articles/22/1649/2018/hess-22-1649-2018.html)
- Controls: SMAP drying fastest when soil moisture is high, PE is high and vegetation cover is low; soil texture plays a minor role in SMAP rates (but a large one in Noah). SMAP evaporative efficiency falls by a factor of 2-3 from sparsest to densest vegetation. [V-abs + full text] — [HESS full text](https://hess.copernicus.org/articles/22/1649/2018/hess-22-1649-2018.html)
- Depth test: changing Noah's top layer from 0-10 cm to 0-5 cm raised drying rates by only 6%. — [HESS full text](https://hess.copernicus.org/articles/22/1649/2018/hess-22-1649-2018.html)

**6. Rondinelli, Hornbuckle, Patton, Cosh, Walker, Carr, Logsdon (2015). "Different Rates of Soil Drying after Rainfall Are Observed by the SMOS Satellite and the South Fork in situ Soil Moisture Network." Journal of Hydrometeorology 16(2), 889-903.** [V-meta]
- Link: [https://doi.org/10.1175/JHM-D-14-0137.1](https://doi.org/10.1175/JHM-D-14-0137.1)
- Data/region: SMOS near-surface soil moisture vs the USDA in situ network in the South Fork Iowa River watershed (Iowa, USA). [V-abs] — [Crossref record](https://api.crossref.org/works/10.1175/JHM-D-14-0137.1)
- Result: drying rate after significant rainfall is higher for SMOS than for the network; interpreted as SMOS sensing a surface layer a few centimetres thick while the network senses a deeper layer centred at the sensor burial depth. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1175/JHM-D-14-0137.1)
- Also: SMOS is drier on average than the network; the depth difference cannot explain that dry bias but can account for some RMSE; SMOS is noisier. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1175/JHM-D-14-0137.1)
- [SEC] Shellito et al. 2016 describe this study as using an unsaturated soil-water flow model to show observation-depth differences could account for the drying-rate difference. — [Shellito 2016 manuscript copy](https://core.ac.uk/download/484079228.pdf)

**7. Akbar, Short Gianotti, McColl, Haghighi, Salvucci, Entekhabi (2018a). "Estimation of Landscape Soil Water Losses from Satellite Observations of Soil Moisture." Journal of Hydrometeorology 19(5), 871-889.** [V-meta]
- Link: [https://doi.org/10.1175/JHM-D-17-0200.1](https://doi.org/10.1175/JHM-D-17-0200.1) (open copy listed at [MIT DSpace](https://dspace.mit.edu/handle/1721.1/119399))
- Data/region: SMAP surface soil moisture, three consecutive summer seasons, CONUS. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1175/JHM-D-17-0200.1)
- Method: non-parametric loss function = conditional expectation of negative soil moisture increments conditioned on soil moisture itself; then unsupervised classification (with cross validation) of pixels into dominant regimes (energy-limited ET, water-limited ET, percolation/drainage). [V-abs] — [Crossref record](https://api.crossref.org/works/10.1175/JHM-D-17-0200.1)
- Results: east-west divide; large parts of the western US strongly water-limited most of the time; Midwest and Great Plains transitional with both regimes; year-to-year regime shifts tied to drought or above-average precipitation. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1175/JHM-D-17-0200.1)

**8. Akbar, Short Gianotti, McColl, Haghighi, Salvucci, Entekhabi (2018b). "Hydrological Storage Length Scales Represented by Remote Sensing Estimates of Soil Moisture and Precipitation." Water Resources Research 54(3), 1476-1492.** [V-meta]
- Link: [https://doi.org/10.1002/2017WR021508](https://doi.org/10.1002/2017WR021508)
- Data/region: SMAP surface soil moisture and gauge-corrected CPC daily global precipitation; CONUS. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1002/2017WR021508)
- Method: loss function estimated from drydown negative increments; an effective control-volume depth (length scale) Delta-z is found by minimizing RMS difference between SMAP observations and water-balance predictions. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1002/2017WR021508)
- Results: median Delta-z across CONUS = 135 mm; > 200 mm in wetter regions; clear east-west gradient. Spatial variance of Delta-z is predominantly explained by precipitation characteristics; sand fraction and mean soil moisture have a lesser influence. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1002/2017WR021508)

**9. Koster, Reichle, Mahanama (2017). "A Data-Driven Approach for Daily Real-Time Estimates and Forecasts of Near-Surface Soil Moisture." Journal of Hydrometeorology 18(3), 837-843.** [V-meta; full text read via PMC]
- Link: [https://doi.org/10.1175/JHM-D-16-0285.1](https://doi.org/10.1175/JHM-D-16-0285.1)
- Data/region: SMAP Level 2 (Version 3) retrievals, 36 km; CPCU gauge precipitation or GEOS-5 forecasts; CONUS; loss functions fitted on May-September 2015 and evaluated on May-September 2016. — [PMC full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC6006515)
- Method: a site-specific empirical loss function L(soil moisture) (evaporation plus drainage combined) fitted by brute-force search under a monotonicity constraint (loss never decreases as soil moisture rises), then used to step the latest retrieval forward hourly. — [PMC full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC6006515)
- Results: beats persistence at almost all leads; gauge-driven RMSE mostly below 0.04 m3/m3 in the West and along the East Coast; forecast-driven RMSE mostly below 0.06 m3/m3. Loss-function accuracy weaker under dense eastern vegetation and in the very dry Southwest. — [PMC full text](https://pmc.ncbi.nlm.nih.gov/articles/PMC6006515)

**10. Sehgal, Gaur, Mohanty (2021a). "Global Surface Soil Moisture Drydown Patterns." Water Resources Research 57(1), e2020WR027588.** [V-meta]
- Link: [https://doi.org/10.1029/2020WR027588](https://doi.org/10.1029/2020WR027588); parameter dataset: [HydroShare, doi 10.4211/hs.e24fdc11692a44368018a790b4d86b27](https://www.hydroshare.org/resource/e24fdc11692a44368018a790b4d86b27/)
- Data: seasonal SMAP surface soil moisture, 2015-2019, 36 km, global. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1029/2020WR027588)
- Method: data-driven non-parametric identification of canonical drydown forms, then nonlinear least-squares parameterization of the seasonal drydown pathway at each footprint; yields effective soil water retention parameters (SWRP_eff), land-atmosphere coupling strength and soil hydrologic regimes. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1029/2020WR027588)
- Results: curves comprise different drydown phases depending on footprint heterogeneity, climate and season; high inter-seasonal variability in grasslands, croplands and savannas; soil texture influences retention/drydown parameters only when footprint-mean soil moisture is low (arid, sparsely vegetated regions); inter-seasonal variability of SWRP_eff driven mainly by land use and climate. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1029/2020WR027588)
- Follow-ons by the same group (verified, lower priority): Sehgal, Gaur, Mohanty (2021b), "Global Flash Drought Monitoring Using Surface Soil Moisture," WRR 57(9), [https://doi.org/10.1029/2021WR029901](https://doi.org/10.1029/2021WR029901) — uses a Relative Rate of Drydown; reports about 5.6% of land experienced flash drought in 2015-2021 [V-abs]. Sehgal and Mohanty (2024), "Preferential Hydrologic States and Tipping Characteristics of Global Surface Soil Moisture," WRR 60(4), e2023WR034858, [https://doi.org/10.1029/2023WR034858](https://doi.org/10.1029/2023WR034858) [V-meta].

**11. Araki, Morgan, McMillan, Caylor (2025). "Nonlinear Soil Moisture Loss Function Reveals Vegetation Responses to Water Availability." Geophysical Research Letters 52(11).** [V-meta; published 3 June 2025; gold open access per Semantic Scholar]
- Link: [https://doi.org/10.1029/2024GL111403](https://doi.org/10.1029/2024GL111403) (preprint, superseded: [ESSOAr 10.22541/essoar.172251989.99347091/v1](https://essopenarchive.org/doi/full/10.22541/essoar.172251989.99347091/v1))
- Premise: earlier drydown characterizations assume a static linear relationship between water-limited transpiration and available moisture; the paper adds a nonlinearity parameter to the loss function. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1029/2024GL111403)
- Results: the nonlinear loss model improves characterization of satellite-observed drydowns; globally, responses are dominated by convex nonlinearity (less ecosystem water loss in dry soils than the linear loss function predicts); non-woody vegetation more frequently shows concave nonlinearity, interpreted as aggressive water use. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1029/2024GL111403)
- Data inputs named in the authors' code repository: SMAP SPL3SMP soil moisture, SMAP SPL4SMGP precipitation, Singer et al. (2020) daily PET, SMAP ancillary land cover, a rangeland cover product; an aridity index is computed from precipitation and PET. [SEC, repository README] — [github.com/RY4GIT/smap-drydown](https://github.com/RY4GIT/smap-drydown)
- [SEC, news release] The nonlinear model outperformed the two most widely used linear models, which tended to predict soils drying faster than observed; the authors acknowledge criticism that the extra parameter makes the model harder to apply. — [UCSB news](https://news.ucsb.edu/2025/021947/nuanced-model-soil-moisture-illuminates-plant-behavior-and-climate-patterns)
- Exact equation, q values, fit statistics, event counts and SMAP period: not retrieved (see Gaps).

**12. Morgan, Araki, Trugman, Caylor (2025). "Ecological and hydroclimatic determinants of vegetation water-use strategies." Nature Ecology & Evolution 9(10), 1791-1799.** [V-meta; added — not in the original list]
- Link: [https://doi.org/10.1038/s41559-025-02810-8](https://doi.org/10.1038/s41559-025-02810-8)
- Why it matters here: it is the in situ (ISMN) counterpart of study 11, and it is the paper that this repository's `external/drydown-q` submodule reimplements.
- [SEC — from the reimplementation README in this repository's `external/drydown-q` submodule and the authors' code, not from the paper text] Pipeline: detect drydowns in ISMN in situ soil moisture; fit a nonlinear loss function per event with q as the shape exponent; attach antecedent aridity (AI60) and LAI; bin by AI60 x LAI within vegetation classes; fit q = a*AI60 + b*LAI + c*AI60*LAI + d to bin medians. — authors' code: [github.com/ecohydro/drydowns](https://github.com/ecohydro/drydowns), [github.com/ecohydro/ismn-drydowns](https://github.com/ecohydro/ismn-drydowns)
- Abstract and quantitative results were not retrieved (Nature page redirected to login; Crossref record has no abstract).

**13. Dong, Akbar, Feldman, Short Gianotti, Entekhabi (2023). "Land Surfaces at the Tipping-Point for Water and Energy Balance Coupling." Water Resources Research 59(2).** [V-meta; added]
- Link: [https://doi.org/10.1029/2022WR032472](https://doi.org/10.1029/2022WR032472)
- Data: global SMAP soil moisture retrievals. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1029/2022WR032472)
- Method: drydown events identified without precipitation information and robust to measurement noise; soil moisture thresholds separating evaporation regimes estimated by Sequential Monte Carlo sampling with a two-stage parameterization (a piecewise loss function). [V-abs] — [Crossref record](https://api.crossref.org/works/10.1029/2022WR032472)
- Results: global observation-based water-availability indices and a tipping-point metric (frequency of regime transitions) identifying regions that switch often between water- and energy-limited regimes. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1029/2022WR032472)

#### B. Plant water uptake / regime thresholds during drydowns

**14. Feldman, Short Gianotti, Konings, McColl, Akbar, Salvucci, Entekhabi (2018). "Moisture pulse-reserve in the soil-plant continuum observed across biomes." Nature Plants 4(12), 1026-1033.** [V-meta]
- Link: [https://doi.org/10.1038/s41477-018-0304-9](https://doi.org/10.1038/s41477-018-0304-9)
- [SEC, abstract as quoted in search results] Plant water uptake following surface soil moisture pulses is investigated across South America, Africa and Australia using satellite estimates of surface soil and canopy water content (SMAP soil moisture and vegetation optical depth). — [Nature PDF listing](https://www.nature.com/articles/s41477-018-0304-9.pdf); [Harvard DASH record](https://dash.harvard.edu/entities/publication/2f2c90a9-4e07-4bdd-b6a1-978aedd3bd41)
- [SEC] Estimates spatially varying soil moisture thresholds at which plant water uptake ceases, which depend on soil texture and proximity to the wilting point. — [SMAP project summary](https://smap.jpl.nasa.gov/internal_resources/535)
- [SEC, project summary; scope differs from the abstract's three continents] "Evidence of pulse-response behavior across more than half of global ecosystems." — [SMAP project summary](https://smap.jpl.nasa.gov/internal_resources/535)

**15. Feldman, Short Gianotti, Trigo, Salvucci, Entekhabi (2019). "Satellite-Based Assessment of Land Surface Energy Partitioning-Soil Moisture Relationships and Effects of Confounding Variables." Water Resources Research 55(12), 10657-10677.** [V-meta]
- Link: [https://doi.org/10.1029/2019WR025874](https://doi.org/10.1029/2019WR025874)
- Data/region/method: satellite surface-temperature diurnal amplitude and soil moisture during 10-20 day surface drying periods across Africa; estimates the water-limited sensitivity m and the regime threshold theta*. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1029/2019WR025874)
- Results: higher m in drier regions; similar theta* distributions across biomes; VPD and insolation increases during drying tend to increase m; soil and atmospheric moisture availability dominate, other forcings have minimal consistent influence. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1029/2019WR025874)

**16. Dong, Akbar, Short Gianotti, Feldman, Crow, Entekhabi (2022). "Can Surface Soil Moisture Information Identify Evapotranspiration Regime Transitions?" Geophysical Research Letters 49(7).** [V-meta]
- Link: [https://doi.org/10.1029/2021GL097697](https://doi.org/10.1029/2021GL097697)
- Data/method: flux tower ET with surface (5 cm) and vertically integrated (0-50 cm) in situ soil moisture during inter-storm drydowns. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1029/2021GL097697)
- Result: surface and integrated soil moisture are hydraulically linked with synchronized regime transitions and comparable regime-prevalence statistics, supporting use of remotely sensed surface soil moisture. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1029/2021GL097697)

**17. Fu, Ciais, Feldman, Gentine, Makowski, Prentice, Stoy, Bastos, Wigneron (2022). "Critical soil moisture thresholds of plant water stress in terrestrial ecosystems." Science Advances 8(44).** [V-meta]
- Link: [https://doi.org/10.1126/sciadv.abq7827](https://doi.org/10.1126/sciadv.abq7827)
- Data/method: global eddy covariance observations; piecewise evaporative fraction (EF) vs soil moisture described by EF_max, critical threshold theta_crit and slope S. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1126/sciadv.abq7827)
- Result: variation in theta_crit, S and EF_max is mostly explained by soil texture, vapour pressure deficit and precipitation respectively, plus vegetation structure; drylands operate at low theta_crit. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1126/sciadv.abq7827)

**18. Fu, Ciais, Wigneron, Gentine, Feldman, Makowski, Viovy, Kemanian, et al. (2024). "Global critical soil moisture thresholds of plant water stress." Nature Communications 15, 4826.** [V-meta]
- Link: [https://doi.org/10.1038/s41467-024-49244-7](https://doi.org/10.1038/s41467-024-49244-7)
- Data/method: satellite diurnal land-surface-temperature amplitude and soil moisture during dry-downs, corroborated with flux towers; explainable machine learning for attribution. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1038/s41467-024-49244-7)
- Results: global mean theta_crit 0.19 m3/m3, from 0.12 (arid) to 0.26 (humid); aridity index, leaf area and soil texture are the most influential drivers; Earth system models overestimate theta_crit in dry areas and underestimate it in wet areas. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1038/s41467-024-49244-7)

#### C. In situ / flux-tower / model-evaluation drydown studies

**19. Teuling, Seneviratne, Williams, Troch (2006). "Observed timescales of evapotranspiration response to soil moisture." Geophysical Research Letters 33(23).** [V-meta]
- Link: [https://doi.org/10.1029/2006GL028178](https://doi.org/10.1029/2006GL028178)
- ET decay timescale during rain-free periods at 15 vegetated flux sites: 15-35 days; longer timescales in regions with seasonal drought or woody vegetation; large inter-model differences in GSWP-2 land surface models. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1029/2006GL028178)

**20. Raoult, Ottlé, Peylin, Bastrikov, Maugis (2021). "Evaluating and Optimizing Surface Soil Moisture Drydowns in the ORCHIDEE Land Surface Model at In Situ Locations." Journal of Hydrometeorology 22(4), 1025-1043.** [V-meta]
- Link: [https://doi.org/10.1175/JHM-D-20-0115.1](https://doi.org/10.1175/JHM-D-20-0115.1)
- Exponential tau from 18 ISMN sites within FLUXNET tower footprints used to calibrate ORCHIDEE; tau-calibrated parameters improved drydowns at 73% of sites on independent data. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1175/JHM-D-20-0115.1)

**21. Tso, Blyth, Tanguy, Levy, Robinson, Bell, Zha, Fry (2023). "Multiproduct Characterization of Surface Soil Moisture Drydowns in the United Kingdom." Journal of Hydrometeorology 24(12), 2299-2319.** [V-meta]
- Link: [https://doi.org/10.1175/JHM-D-23-0018.1](https://doi.org/10.1175/JHM-D-23-0018.1)
- tau computed at 1-2 km for satellite-merged, COSMOS-UK in situ, hydrological, statistical and land-surface-model products; ranges of tau differ across products (sensing depth among the reasons) but spatial patterns correlate with land cover and soil type; soils dry faster in summer than winter; COSMOS tau correlates with LSM tau but is biased low. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1175/JHM-D-23-0018.1)

**22. Kim and Lakshmi (2019). "Global Dynamics of Stored Precipitation Water in the Topsoil Layer From Satellite and Reanalysis Data." Water Resources Research 55(4), 3328-3346.** [V-meta]
- Link: [https://doi.org/10.1029/2018WR023166](https://doi.org/10.1029/2018WR023166)
- Stored precipitation fraction from four satellites and two reanalyses, analysed in a Budyko framework; the topsoil retains 37% +/- 11% of precipitation three days after rain where aridity index > 5, and 21% +/- 2% over wet/forest areas; includes a sensitivity analysis to sampling frequency. [V-abs] — [Crossref record](https://api.crossref.org/works/10.1029/2018WR023166)
- Relevance: memory metric, not a fitted drydown curve.

**Lower-tier (MDPI) but directly on-topic and read in full:**

**23. Jiang, Lv, Hu, Wen (2025). "Contrasting Drydown Time Scales: SMAP L-Band vs. AMSR2 C-Band Brightness Temperatures Against Ground Observations and SMAP Products." Remote Sensing 17(19), 3307.**
- Link: [https://doi.org/10.3390/rs17193307](https://doi.org/10.3390/rs17193307)
- Fitted form: theta(t) = A*exp(-t/tau) + theta_w; fits kept if R2 > 0.7 and 0 < tau < 100 days. Precipitation-based detection: >= 5 mm in the prior 24 h starts a drydown, >= 2 mm ends it, minimum 5 days (GPM IMERG Final). — [MDPI full text](https://www.mdpi.com/2072-4292/17/19/3307)
- Global median tau: SMAP soil moisture (descending) 3.98 days; SMAP L-band TB 4.65-5.10 days; AMSR2 C-band TB 3.27-4.19 days. — [MDPI full text](https://www.mdpi.com/2072-4292/17/19/3307)
- Against 39 NEON sites (2,198 in situ events): satellite tau lower than in situ in 71-79% of cases; bias -5.14 to -7.27 days; RMSE about 17.6-19.1 days; R 0.01-0.19. — [MDPI full text](https://www.mdpi.com/2072-4292/17/19/3307)

**24. Dong S., Zhu, Zhang, Liu, Wu (2026). "Surface Soil Moisture Drydown over the Tibetan Plateau from SMAP: Consistency with In Situ Observations, Spatial Patterns and Controls." Remote Sensing 18(5), 814.**
- Link: [https://doi.org/10.3390/rs18050814](https://doi.org/10.3390/rs18050814)
- SMAP L3 36 km descending (SMAP_L3_SM_P), 2016-2025, vs five Tibetan Plateau networks at 5 cm; same exponential form; R2 >= 0.7, tau bounded 0-50 days; 83 concurrent events. — [MDPI full text](https://www.mdpi.com/2072-4292/18/5/814)
- Median tau 4.41 days (SMAP) vs 10.17 days (in situ), a 56.6% reduction; SMAP drying rates about 150% and 60% higher than in situ on days 1 and 2. — [MDPI full text](https://www.mdpi.com/2072-4292/18/5/814)

**Verified to exist, details not extracted (title/metadata only):**
- Salvucci (2001), "Estimating the moisture dependence of root zone water loss using conditionally averaged precipitation," WRR 37, 1357-1365, [https://doi.org/10.1029/2000WR900336](https://doi.org/10.1029/2000WR900336) — the conditional-averaging antecedent of Akbar et al.'s loss-function estimator. [V-meta only]
- Jalilvand, Tajrishy, Brocca, Massari, Ghazi Zadeh Hashemi, Ciabatta (2018), "Estimating the drainage rate from surface soil moisture drydowns: Application of DfD model to in situ soil moisture data," Journal of Hydrology 565, 489-501, [https://doi.org/10.1016/j.jhydrol.2018.08.035](https://doi.org/10.1016/j.jhydrol.2018.08.035). [V-meta only]
- Martínez-de la Torre, Blyth, Robinson (2019), "Evaluation of Drydown Processes in Global Land Surface and Hydrological Models Using Flux Tower Evapotranspiration," Water 11(2), 356, [https://doi.org/10.3390/w11020356](https://doi.org/10.3390/w11020356). [V-meta + abstract opening only]

### Inferences

- Three families of fitted forms recur: (a) single exponential theta(t) = A*exp(-t/tau) + theta_w, equivalent to a linear stage-II loss function (studies 1, 4, 20, 21, 23, 24); (b) non-parametric or piecewise loss functions with explicit regime thresholds (7, 8, 9, 10, 13, 15, 17, 18); (c) a nonlinear power-law loss with shape exponent q (11, 12). Family (c) nests family (a) as the linear special case, per the Araki abstract's framing of the linear model as the prior assumption.
- Typical satellite surface tau from exponential fits is a few days (medians about 4-5 days in studies 23 and 24), whereas ET-based or deeper in situ timescales are much longer (15-35 days in study 19; about 10 days at 5 cm in study 24). These are different quantities and should not be compared as if they measured the same store.
- Two event-detection conventions coexist: precipitation-thresholded (5 mm start / 2 mm end, studies 5 and 23) and precipitation-free, soil-moisture-only detection (studies 13, 24, and reportedly 1). A training dataset should record which convention produced each event.
- For a project fitting q to ISMN drydowns, studies 11 and 12 are the direct methodological precedents and study 4 / 23 / 24 quantify the expected satellite-vs-in-situ offset.

### Gaps

- **McColl et al. 2017 (GRL) specifics** — the exact SMAP product/version and dates, the fitted equation as written, the minimum-observation rule, global median tau and fit skill were not confirmed in the primary text (Wiley 403). Secondary summaries disagree on the detection criterion (more than three SMAP observations vs. at least 7 days of continuous decrease). The released `tau.mat` could be inspected directly to obtain the tau distribution.
- **Araki et al. 2025 specifics** — the equation and q definition, global and per-vegetation median q, R2/AIC comparisons, event counts and SMAP period were not retrieved. The form commonly associated with this work, -d(theta)/dt = k*((theta - theta_w)/(theta* - theta_w))^q with q = 1 recovering the exponential, q > 1 convex and q < 1 concave, is consistent with the abstract and with the parameter names (`k_per_day`, `q`, `theta_star_m3m3`, `theta_w_m3m3`, `tau_days`) in this repository's `external/drydown-q` README, but is [UNVERIFIED] against the paper text. The paper is gold open access, so it can be read directly in a browser.
- **Morgan et al. 2025 specifics** — abstract, station/event counts, regression coefficients and skill were not retrieved; everything recorded is from code READMEs.
- **Feldman et al. 2018 specifics** — threshold values, drydown detection and timescales not retrieved (paywalled).
- **Sehgal et al. 2021 specifics** — the canonical-form equations, breakpoints and parameter values not retrieved; the HydroShare dataset holds the parameters.
- **McColl et al. 2019 specifics** — numeric tau_S / tau_L values not retrieved.
- **Akbar et al. 2018a specifics** — number of classes, thresholds and loss magnitudes not retrieved (AMS 403; an open PDF is listed at MIT DSpace but was not parsed because no PDF text tool was available in this environment).
- No peer-reviewed SMOS-specific global drydown-fitting study was found beyond Rondinelli et al. 2015 (single watershed).
- An IEEE IGARSS 2023 conference paper (Xu, He, Yao, Lu, Yang, Feldman, Gianotti, Entekhabi, "Global Characterizations of Drydown Events from a Long-Term Satellite Soil Moisture Dataset," doi 10.1109/IGARSS52108.2023.10282498) exists in Crossref but is a conference proceeding, not a journal article; excluded from the main list.

## Key Question 2: What covariates (antecedent rainfall, soil texture, land cover/vegetation, ET/PET or aridity, slope/topography) have been shown to explain drydown rate or shape?

### Takeaway

Aridity / evaporative demand and vegetation are the most consistently reported controls on drydown rate and shape; soil texture matters in some analyses (global tau maps, flux-tower thresholds) but is weak or conditional in others (CONUS SMAP drying rates, low-moisture footprints only). Topography and antecedent rainfall are barely tested: only one lower-tier regional study regresses tau on elevation, and no study found regresses tau or q on slope.

### Cited Findings

**Aridity, PET and evaporative demand**
- tau is lower (faster drying) in more arid regions (global SMAP). — [McColl et al. 2017, GRL](https://doi.org/10.1002/2017GL072819)
- SMAP drying rates are fastest when potential evaporation is high; SMAP is more sensitive to PE than Noah; normalizing by PE (evaporative efficiency) removes the PE dependence. — [Shellito et al. 2018, HESS](https://hess.copernicus.org/articles/22/1649/2018/hess-22-1649-2018.html)
- tau increases with climatic wetness across aridity classes (linear-fit R2 > 0.9), with a steeper slope at L-band than C-band. — [Jiang et al. 2025](https://www.mdpi.com/2072-4292/17/19/3307)
- Aridity index is among the three most influential drivers of the critical soil moisture threshold (with leaf area and soil texture); theta_crit ranges 0.12 m3/m3 (arid) to 0.26 m3/m3 (humid). — [Fu et al. 2024, Nature Communications](https://doi.org/10.1038/s41467-024-49244-7)
- Water-limited sensitivity m is higher in drier regions; VPD and insolation increases during drying raise m. — [Feldman et al. 2019, WRR](https://doi.org/10.1029/2019WR025874)
- VPD mostly explains variation in the EF-soil moisture slope S; precipitation mostly explains EF_max. — [Fu et al. 2022, Science Advances](https://doi.org/10.1126/sciadv.abq7827)
- Western CONUS is strongly water-limited most of the time; Midwest and Great Plains are transitional. — [Akbar et al. 2018a, JHM](https://doi.org/10.1175/JHM-D-17-0200.1)
- Drylands and sparsely vegetated areas retain more precipitation in the topsoil three days after rain (37% +/- 11% where aridity index > 5) than wet/forest areas (21% +/- 2%). — [Kim and Lakshmi 2019, WRR](https://doi.org/10.1029/2018WR023166)
- [SEC] Antecedent aridity (AI60) is one of the two predictors of q in the ISMN analysis, via q = a*AI60 + b*LAI + c*AI60*LAI + d. — [Morgan et al. 2025, NEE](https://doi.org/10.1038/s41559-025-02810-8); code: [ecohydro/ismn-drydowns](https://github.com/ecohydro/ismn-drydowns)

**Vegetation and land cover**
- SMAP evaporative efficiency from the surface layer falls by a factor of 2-3 from the sparsest to the densest vegetation (NDVI); SMAP drying is fastest when vegetation cover is low. — [Shellito et al. 2018, HESS](https://hess.copernicus.org/articles/22/1649/2018/hess-22-1649-2018.html)
- Degree of loss-function nonlinearity differs among vegetation types; non-woody vegetation more often shows concave nonlinearity (aggressive water use), while convex nonlinearity dominates globally. — [Araki et al. 2025, GRL](https://doi.org/10.1029/2024GL111403)
- Drydown parameters show high inter-seasonal variability in grasslands, croplands and savannas; land use and climate drive seasonal variability of effective retention parameters. — [Sehgal et al. 2021, WRR](https://doi.org/10.1029/2020WR027588)
- ET decay timescales are longer (weaker ET sensitivity) at sites with woody vegetation or seasonal drought. — [Teuling et al. 2006, GRL](https://doi.org/10.1029/2006GL028178)
- tau increases with NDVI below 0.7 and decreases above it (R2 > 0.9). — [Jiang et al. 2025](https://www.mdpi.com/2072-4292/17/19/3307)
- Spatial patterns of tau across UK products correlate with land cover and soil type; drying is quicker in summer than winter. — [Tso et al. 2023, JHM](https://doi.org/10.1175/JHM-D-23-0018.1)
- Leaf area is among the three most influential drivers of theta_crit. — [Fu et al. 2024, Nature Communications](https://doi.org/10.1038/s41467-024-49244-7)
- [SEC] LAI is the second predictor of q in the ISMN analysis. — [Morgan et al. 2025, NEE](https://doi.org/10.1038/s41559-025-02810-8)
- [SEC] Loss-function accuracy is weaker under dense eastern US vegetation. — [Koster et al. 2017, via PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC6006515)

**Soil texture**
- tau is lower in regions with sandier soils (global SMAP). — [McColl et al. 2017, GRL](https://doi.org/10.1002/2017GL072819)
- Soil texture plays a minor role in SMAP-observed drying rates over the NLDAS-2 domain, while Noah gives sand an evaporative efficiency about five times that of other textures in wet soils. — [Shellito et al. 2018, HESS](https://hess.copernicus.org/articles/22/1649/2018/hess-22-1649-2018.html)
- Soil texture influences retention and drydown parameters only when footprint-mean soil moisture is low (arid, sparsely vegetated regions). — [Sehgal et al. 2021, WRR](https://doi.org/10.1029/2020WR027588)
- No clear relationship between tau and clay fraction (low R2). — [Jiang et al. 2025](https://www.mdpi.com/2072-4292/17/19/3307)
- Negative sensitivity of tau to sand fraction over the Tibetan Plateau (PLSR standardized coefficients). — [Dong S. et al. 2026](https://www.mdpi.com/2072-4292/18/5/814)
- Soil texture mostly explains variation in theta_crit across flux sites. — [Fu et al. 2022, Science Advances](https://doi.org/10.1126/sciadv.abq7827)
- Plant-uptake cessation thresholds depend on soil texture and proximity to wilting point. [SEC] — [Feldman et al. 2018, via SMAP summary](https://smap.jpl.nasa.gov/internal_resources/535)
- Sand fraction has a lesser influence than precipitation on the effective storage depth Delta-z. — [Akbar et al. 2018b, WRR](https://doi.org/10.1002/2017WR021508)

**Antecedent / precipitation characteristics**
- Spatial variance of the effective storage length scale Delta-z (median 135 mm over CONUS) is predominantly explained by precipitation characteristics. — [Akbar et al. 2018b, WRR](https://doi.org/10.1002/2017WR021508)
- Year-to-year shifts in loss-function regime follow drought or above-average precipitation. — [Akbar et al. 2018a, JHM](https://doi.org/10.1175/JHM-D-17-0200.1)
- Soil moisture state itself: drying rate rises roughly linearly with soil moisture; SMAP shows a plateau above 0.15 cm3/cm3 only in the lowest PE tercile. — [Shellito et al. 2018, HESS](https://hess.copernicus.org/articles/22/1649/2018/hess-22-1649-2018.html)
- Mean annual precipitation and PET have weaker positive effects on tau than elevation and NDVI on the Tibetan Plateau. — [Dong S. et al. 2026](https://www.mdpi.com/2072-4292/18/5/814)

**Topography**
- Elevation and NDVI show the strongest positive sensitivity of tau over the Tibetan Plateau (PLSR; moderate skill overall, weakest in forest). — [Dong S. et al. 2026](https://www.mdpi.com/2072-4292/18/5/814)
- Steep terrain is typically removed rather than modelled: Shellito et al. 2018 drop SMAP pixels flagged for steep terrain, dense vegetation, frozen or snowy surfaces. — [Shellito et al. 2018, HESS](https://hess.copernicus.org/articles/22/1649/2018/hess-22-1649-2018.html)

### Inferences

- Soil texture findings are not contradictory once conditioned on wetness and scale: texture appears to matter where soils are dry and vegetation sparse (Sehgal 2021) and for the stress threshold theta_crit (Fu 2022), but is masked at 9-36 km in vegetated, wetter footprints (Shellito 2018; Jiang 2025).
- The direction of the vegetation effect depends on the quantity fitted: denser vegetation slows surface-layer drying (Shellito 2018) and lengthens tau up to NDVI about 0.7 (Jiang 2025), while vegetation type shifts the shape (q) of the loss function (Araki 2025).
- Because aridity and vegetation co-vary strongly, single-covariate attributions (most of the studies above) cannot separate them; the AI60 x LAI interaction design attributed to Morgan et al. 2025 and the explainable-ML attribution in Fu et al. 2024 are the only approaches found that address this jointly.

### Gaps

- No peer-reviewed study was found that regresses tau or q on slope, aspect or topographic wetness index; topography is covered only by elevation in one lower-tier regional study.
- No study was found that directly tests antecedent rainfall amount or event size as a predictor of tau or q at the event level; the evidence is indirect (precipitation climatology, soil moisture state, antecedent aridity).
- Effect sizes (variance explained, regression coefficients) are rarely given in abstracts; only Akbar 2018b (median Delta-z), Fu 2024 (theta_crit range) and the MDPI papers provided numbers.
- The regression coefficients and skill of the q ~ AI60 x LAI model in Morgan et al. 2025 were not retrieved.

## Key Question 3: What are known limitations (SMAP sampling interval, shallow sensing depth, satellite vs in situ drydown mismatch)?

### Takeaway

Satellite L-band drydowns are consistently about twice as fast as in situ drydowns at 5 cm, and the evidence points to sensing depth rather than revisit interval as the main cause. The 1-3 day SMAP sampling still means the earliest, fastest drying is rarely observed, and the single-exponential model assumes stage-II dominance, which biases tau where that assumption fails.

### Cited Findings

**Satellite vs in situ mismatch (magnitude)**
- Median SMAP drying timescale 44% shorter and drying magnitude 35% greater than upscaled in situ (63 events); SMAP dries at twice the in situ rate for 6 days after rain (193 events). — [Shellito et al. 2016, GRL](https://doi.org/10.1002/2016GL069946)
- SMOS dries faster after significant rain than the South Fork (Iowa) network; SMOS is also drier on average and noisier. — [Rondinelli et al. 2015, JHM](https://doi.org/10.1175/JHM-D-14-0137.1)
- Tibetan Plateau: median tau 4.41 days (SMAP) vs 10.17 days (in situ), 56.6% lower; SMAP amplitude A larger by 0.04 cm3/cm3. — [Dong S. et al. 2026](https://www.mdpi.com/2072-4292/18/5/814)
- NEON sites (US): satellite tau below in situ in 71-79% of cases, with essentially no event-level correlation (R 0.01-0.19, RMSE about 17.6-19.1 days). — [Jiang et al. 2025](https://www.mdpi.com/2072-4292/17/19/3307)
- SMAP drying is also faster than the Noah land surface model (about 2x immediately after rain). — [Shellito et al. 2018, HESS](https://hess.copernicus.org/articles/22/1649/2018/hess-22-1649-2018.html)
- COSMOS-UK in situ tau is biased low relative to land-surface-model tau, and tau ranges differ across products partly because of sensing depth. — [Tso et al. 2023, JHM](https://doi.org/10.1175/JHM-D-23-0018.1)

**Sensing depth**
- The SMAP-in situ difference is attributed to sensing depth: SMAP measures shallower soil moisture than probes, especially after rainfall. — [Shellito et al. 2016, GRL](https://doi.org/10.1002/2016GL069946)
- L-band sensing depth varies with moisture, which may exaggerate SMAP drying just after rain; SMAP's roughly top 5 cm does not capture deeper evaporation or deep-root transpiration. — [Shellito et al. 2018, HESS](https://hess.copernicus.org/articles/22/1649/2018/hess-22-1649-2018.html)
- Depth alone may not explain everything: shrinking Noah's top layer from 0-10 cm to 0-5 cm raised drying rates only 6%. — [Shellito et al. 2018, HESS](https://hess.copernicus.org/articles/22/1649/2018/hess-22-1649-2018.html)
- tau orders by sensing depth: C-band TB (0-3 cm) < L-band TB (0-5 cm) < NEON in situ (4-8 cm). — [Jiang et al. 2025](https://www.mdpi.com/2072-4292/17/19/3307)
- Multi-layer in situ data: tau is typically about 10-30 days larger at 20-40 cm than at 5-10 cm. — [Dong S. et al. 2026](https://www.mdpi.com/2072-4292/18/5/814)
- Loss-function regime classification from SMAP applies only to landscape-scale effective conditions in roughly the top 5 cm and "does not directly account for deeper soil water storage." — [Akbar et al. 2018a, JHM](https://doi.org/10.1175/JHM-D-17-0200.1)
- Counterpoint: surface (5 cm) and integrated (0-50 cm) soil moisture show synchronized ET regime transitions at flux towers, supporting surface-only analysis. — [Dong et al. 2022, GRL](https://doi.org/10.1029/2021GL097697)
- Counter-counterpoint (conference abstract, NOT peer-reviewed): Chen et al., EGU 2026, report near-surface and root-zone critical thresholds are significantly inconsistent (RMSE 0.11 m3/m3) over 666 drydowns at 34 flux sites. — [EGU26 abstract, doi 10.5194/egusphere-egu26-4133](https://doi.org/10.5194/egusphere-egu26-4133)

**Sampling interval**
- SMAP drying rates span 1-3 day intervals; only 6.5% of calculated rates include an observation within the first 12 h after precipitation, and the first observation often comes about 2 days after rain. — [Shellito et al. 2018, HESS](https://hess.copernicus.org/articles/22/1649/2018/hess-22-1649-2018.html)
- However, subsampling in situ data to SMAP overpass times does not change the fitted timescale, magnitude or rate. — [Shellito et al. 2016, GRL](https://doi.org/10.1002/2016GL069946)
- SMAP revisit is 2-3 days; a 4-day lead could not be evaluated because the orbit yields too few such pairs. — [Koster et al. 2017, via PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC6006515)
- Stored-precipitation metrics are sensitive to sampling frequency (explicit sensitivity analysis). — [Kim and Lakshmi 2019, WRR](https://doi.org/10.1029/2018WR023166)

**Model-form and retrieval limitations**
- The autocorrelation e-folding memory metric rests on a red-noise assumption that fails at satellite resolutions; short- and long-term memory must be separated. — [McColl et al. 2019, JHM](https://doi.org/10.1175/JHM-D-18-0141.1)
- The single exponential assumes stage II dominates; under low evaporative demand or high clay content stage II is reached later and tau may be biased low. — [Jiang et al. 2025](https://www.mdpi.com/2072-4292/17/19/3307); [Dong S. et al. 2026](https://www.mdpi.com/2072-4292/18/5/814)
- Prior drydown characterizations assume a static linear water-limited loss; observed drydowns are mostly convex, so the linear model over-predicts loss in dry soil. — [Araki et al. 2025, GRL](https://doi.org/10.1029/2024GL111403)
- SMAP retrieval noise up to about 0.04 cm3/cm3 produces some negative evaporative efficiencies; results are correlational. — [Shellito et al. 2018, HESS](https://hess.copernicus.org/articles/22/1649/2018/hess-22-1649-2018.html)
- Noise and limited sampling can create spurious events or miss real ones (selection effects); R2 >= 0.7 filters and tau bounds are routinely applied. — [Dong S. et al. 2026](https://www.mdpi.com/2072-4292/18/5/814)
- Scale mismatch: point or 0.2 km in situ footprints vs 9-36 km pixels; precipitation product accuracy affects event windows. — [Jiang et al. 2025](https://www.mdpi.com/2072-4292/17/19/3307)
- Loss functions cannot be estimated where precipitation is poorly measured; irrigation may corrupt them in the dry Southwest. — [Koster et al. 2017, via PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC6006515)
- Flagged pixels (dense vegetation, steep terrain, frozen/snow) are removed, so forests and mountains are under-represented in SMAP drydown statistics. — [Shellito et al. 2018, HESS](https://hess.copernicus.org/articles/22/1649/2018/hess-22-1649-2018.html)
- Drydown event identification that depends on precipitation data and fixed thresholds is a recognized weakness; Dong et al. 2023 designed a precipitation-free, noise-robust alternative. — [Dong et al. 2023, WRR](https://doi.org/10.1029/2022WR032472)

### Inferences

- A model trained on in situ (ISMN, about 5 cm) drydowns should not be expected to reproduce SMAP drydown timescales: a roughly factor-of-two offset in tau is the documented baseline (44% shorter in Shellito 2016; 56.6% shorter in Dong S. 2026).
- The sampling-interval and depth explanations are separable in the evidence: Shellito 2016's subsampling test rules out revisit interval as the cause of the tau offset, but Shellito 2018 shows the interval still hides the first 12 h of drying, which is where stage-I and drainage losses are concentrated.
- Fit-quality filtering (R2 thresholds, tau bounds, minimum event length) is applied before any covariate analysis in the recent studies, so reported tau distributions are conditional on events that an exponential fits well; this is a selection effect that any comparison across studies should account for.

### Gaps

- McColl et al. 2017's own stated limitations (sampling, stage I vs II, drainage) could not be read from the primary text.
- Araki et al. 2025's stated limitations (parameter identifiability of q with few SMAP samples per event, equifinality with theta* and k) were not retrieved; only a news release mentions the added-complexity criticism.
- No source was found that quantifies how tau or q bias scales with revisit interval through a controlled thinning experiment beyond Shellito 2016's subsampling test and Kim and Lakshmi 2019's sensitivity analysis (whose numeric results were not retrieved).
- No peer-reviewed quantification was found of uncertainty in fitted drydown parameters arising from ISMN sensor type or calibration differences.
