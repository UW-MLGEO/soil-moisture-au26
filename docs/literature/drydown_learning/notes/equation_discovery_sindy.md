# Data-driven equation discovery (SINDy / sparse regression / symbolic regression / neural ODEs / Koopman) for soil moisture dynamics and adjacent land-surface hydrology

Retrieval date for all sources: 2026-12-08.

Verification method (applies to every entry below): each DOI was resolved against the Crossref REST API (`api.crossref.org/works/<DOI>`) and the returned title, authors, journal, volume, and year were matched to the citation. Abstracts were read from Crossref, OpenAlex, or Semantic Scholar metadata, or from the arXiv/Copernicus page. Wiley (AGU), ScienceDirect, and Nature pages refused automated fetches (HTTP 403 or login redirect), so **full texts of the WRR, Journal of Hydrology, JCP, and Communications Earth & Environment papers were NOT read**; details for those come from abstracts only. Anything not confirmed from a source is labelled "unverified".

Verification-status tags used below:
- **[A]** = DOI + bibliographic metadata + abstract confirmed.
- **[F]** = as [A], plus full text (or an open preprint of it) read.
- **[T]** = DOI + title/authors/journal confirmed only; no abstract or full text could be read.

---

## Key Question 1: Has SINDy/PySINDy (or related equation discovery) been applied to soil moisture dynamics or drydowns specifically? Which papers, with what data?

### Takeaway
The literature is genuinely sparse. Sparse-regression equation discovery in the SINDy/PDE-FIND family has been applied to soil moisture, but essentially by one research lineage (Song, Shi and co-authors, Wuhan University, with Vereecken/Rahmati at Jülich on later papers), and the target is always the depth-resolved Richards (Richardson-Richards) PDE, not a lumped drydown loss function. I found 6 peer-reviewed soil-moisture-specific equation-discovery papers (plus 2 PINN constitutive-relationship papers that are borderline); 5 of the 6 use only synthetic numerical data, 1 (Song et al., 2026, WRR) uses real laboratory column data, and **zero** use field in situ networks or satellite (SMAP/SMOS) soil moisture. I found no peer-reviewed study, and no preprint, that applies SINDy/PySINDy, symbolic regression, neural ODEs, or Koopman/DMD to soil moisture *drydowns*.

### Cited Findings

#### Corrections to the candidate list supplied in the brief
- "Song & Jiang et al. (2021-2023), WRR" does not exist under that author pairing. The WRR sparse-regression soil moisture papers are by **Song, Shi, et al.** (2022, 2023, 2025, 2026). **Song & Jiang** are the first two authors of a different paper: the 2024 *Communications Earth & Environment* Perspective on equation discovery in geosciences. — [Crossref 10.1029/2022WR031926](https://doi.org/10.1029/2022WR031926); [Crossref 10.1038/s43247-024-01760-6](https://doi.org/10.1038/s43247-024-01760-6)
- "Chang & Zhang 2019" is two distinct papers: one in *Journal of Computational Physics* (demonstrated on contaminant solute transport, not on a flow equation) and one in *Computational Geosciences* (LASSO, groundwater flow and contaminant transport). Neither treats unsaturated/soil moisture flow according to their abstracts. — [JCP](https://doi.org/10.1016/j.jcp.2019.05.008); [Comput. Geosci.](https://doi.org/10.1007/s10596-019-09847-2)
- "Xu, Chang, Zhang (DL-PDE)" was published in *Communications in Computational Physics* in 2021 (arXiv 2019); its subsurface example is the (saturated) groundwater flow equation, not soil moisture. — [arXiv:1908.04463](https://arxiv.org/abs/1908.04463); [CiCP DOI](https://doi.org/10.4208/cicp.OA-2020-0142)
- Brunton et al. 2016, de Silva et al. 2020, Kaptanoglu et al. 2022, Höge et al. 2022, and Kirchner 2009 all exist as described (records below).
- Koopman/DMD on soil moisture: no peer-reviewed paper found (see Gaps).

#### (a) Soil-moisture-specific equation discovery (peer-reviewed)

**A1. Song, W., Shi, L., Wang, L., Wang, Y., & Hu, X. (2022). Data-Driven Discovery of Soil Moisture Flow Governing Equation: A Sparse Regression Framework. *Water Resources Research*, 58(8), e2022WR031926.** [A]
- Link: [https://doi.org/10.1029/2022WR031926](https://doi.org/10.1029/2022WR031926)
- Data: synthetic only ("several numerical experiments"). Input is volumetric water content observations only. Site/region: none (numerical). Which solver generated the data is unverified (full text not accessible).
- Method: sparse regression with "linear approximations and group sparsity techniques"; requires no specific constitutive model, boundary conditions, or initial conditions; assumes homogeneous soil. Exact candidate library is unverified.
- Discovered: the "time-dependent nonlinear soil moisture flow equation" (Richardson-Richards type) with state-dependent nonlinear coefficients representing soil hydraulic properties.
- Key results: the abstract claims this is "the first time" the nonlinear soil moisture flow equation was discovered from only volumetric water content observations; the framework "tends to discover the parsimonious equation governed by dominant physical processes"; identified nonlinear coefficients "fit well with the actual coefficients, although they deviate slightly at near-saturated ends". Stated limitation: homogeneous-soil assumption. A search summary indicates the experiments include a root-water-extraction case and noise tests, but I could not confirm this from the full text (unverified).
- Source: [Crossref/Semantic Scholar abstract for 10.1029/2022WR031926](https://doi.org/10.1029/2022WR031926)

**A2. Song, W., Shi, L., Hu, X., Wang, Y., & Wang, L. (2023). Reconstructing the Unsaturated Flow Equation From Sparse and Noisy Data: Leveraging the Synergy of Group Sparsity and Physics-Informed Deep Learning. *Water Resources Research*, 59(5), e2022WR034122.** [A]
- Link: [https://doi.org/10.1029/2022WR034122](https://doi.org/10.1029/2022WR034122)
- Data: synthetic only ("a series of comprehensive numerical experiments"), made "highly noisy and scarce". No site.
- Method: **DeepGS** (deep-learning-based group sparsity). Splits the problem into (i) determining the PDE structure via group sparse regression and (ii) reconstructing the nonlinear coefficients via physics-informed deep learning; the network simultaneously reconstructs the soil moisture field and the governing equation.
- Discovered: structure and nonlinear coefficients of the unsaturated flow equation.
- Key results: abstract states DeepGS "significantly outperform[s] previous methods" and that "accurately reconstructing soil moisture dynamics and spatiotemporal derivatives from noisy and scarce data play a critical role in governing equation discovery". Noise levels and error numbers are unverified (full text not accessible).
- Source: [Crossref abstract for 10.1029/2022WR034122](https://doi.org/10.1029/2022WR034122)

**A3. Song, W., Shi, L., He, L., Zha, Y., Hu, X., Rahmati, M., & Vereecken, H. (2025). Deep Learning Identification of the Governing Equation for Water Flow in Heterogeneous Soils From Data. *Water Resources Research*, 61(3), e2024WR037786.** [A]
- Link: [https://doi.org/10.1029/2024WR037786](https://doi.org/10.1029/2024WR037786)
- Data: synthetic numerical experiments; input is only time series of volumetric soil water content. No site.
- Method: a "coarse-grained group sparsity theory" built on a generalized water-content-based governing equation, embedded in **Extended-DeepGS**.
- Discovered: governing equations for soil water flow in heterogeneous (rather than homogeneous) soils, with simultaneous reconstruction of soil moisture dynamics.
- Key results: abstract reports robustness in numerical tests, summarizes "potential effects of soil heterogeneity on the discovery of equations", and discusses limitations; it states prior data-driven discovery approaches "cannot deal with heterogeneous soil scenarios". No quantitative figures in the abstract.
- Source: [Crossref abstract for 10.1029/2024WR037786](https://doi.org/10.1029/2024WR037786)

**A4. Song, W., Shi, L., Wang, Y., He, L., Rahmati, M., & Vereecken, H. (2026). From Soil Moisture Observations to Governing Flow Equations: What Data-Driven Equation Discovery Reveals. *Water Resources Research*, 62(11), e2026WR045026.** [A] — **the only real-data soil moisture equation-discovery paper found**
- Link: [https://doi.org/10.1029/2026WR045026](https://doi.org/10.1029/2026WR045026)
- Data: (i) numerical experiments; (ii) **laboratory measurements from sand and loamy-sand columns under wetting, drying, and alternating conditions**, observed at sparse fixed depths. Not field data, not satellite data.
- Method: **Spline-SR**, a spline-regularized sparse regression. It reconstructs continuous water-content dynamics, evaluates candidate derivatives by automatic differentiation, and selects governing terms with state-dependent spline coefficients.
- Discovered: for both soils, "a parsimonious structure containing the three terms expected from the water-content form of the Richards equation".
- Key results: in numerical tests the method "reliably recovers the known three-term structure of the water-content form of the Richards equation under sparse and noisy sampling". On real columns the structure is recovered, but "the inferred coefficient functions vary across forcing conditions"; conclusion: sparse experimental observations can identify governing *structure*, "while coefficient relationships remain more sensitive to observational coverage and flow conditions". The abstract itself notes that "previous applications to soil moisture flow have relied mainly on numerical experiments".
- Source: [Crossref abstract for 10.1029/2026WR045026](https://doi.org/10.1029/2026WR045026)

**A5. Wang, Y., Zhang, Q., Shi, L., Chang, H., Song, W., Lin, L., Hu, X., & Hu, X. (2023). Identification of a soil water flow equation using a two-step data-driven method. *Journal of Hydrology*, 622, 129707.** [T]
- Link: [https://doi.org/10.1016/j.jhydrol.2023.129707](https://doi.org/10.1016/j.jhydrol.2023.129707)
- Confirmed: title, author list, journal, volume, article number (Crossref + OpenAlex).
- Unverified: a web-search summary describes it as combining sparse regression with an iterative smoother (data assimilation) to identify the Richardson-Richards equation. I could not read the abstract (ScienceDirect returned 403; no abstract in Crossref/OpenAlex/Semantic Scholar), so data source, library, and results are unverified.
- Source: [Crossref/OpenAlex record for 10.1016/j.jhydrol.2023.129707](https://doi.org/10.1016/j.jhydrol.2023.129707)

**A6. Ghorbani, A., Sadeghi, M., & Jones, S. B. (2021). Towards new soil water flow equations using physics-constrained machine learning. *Vadose Zone Journal*, 20(4), e20136.** [A]
- Link: [https://doi.org/10.1002/vzj2.20136](https://doi.org/10.1002/vzj2.20136)
- Data: "noisy synthetic soil moisture data obtained from the linear RRE subject to real flux boundary conditions" (i.e. synthetic states, real boundary fluxes). No field soil moisture used for discovery.
- Method: physically constrained machine learning (PCML) to derive the governing soil water flow PDE from moisture observations. The abstract does not say whether the regression engine is SINDy-style sparse regression (unverified).
- Discovered: PDEs checked against the linear Richardson-Richards equation as the reference.
- Key results: explicitly a feasibility study; performance "highly dependent upon the sample size in time and space". Motivation stated: "field soil moisture observations do not always satisfy RRE".
- Source: [Crossref abstract for 10.1002/vzj2.20136](https://doi.org/10.1002/vzj2.20136)

**Borderline (non-symbolic constitutive discovery, not sparse regression):**

**A7. Bandai, T., & Ghezzehei, T. A. (2021). Physics-Informed Neural Networks With Monotonicity Constraints for Richardson-Richards Equation: Estimation of Constitutive Relationships and Soil Water Flux Density From Volumetric Water Content Measurements. *Water Resources Research*, 57(2), e2020WR027642.** [A]
- Link: [https://doi.org/10.1029/2020WR027642](https://doi.org/10.1029/2020WR027642)
- Data: synthetic volumetric water content with artificial noise from a numerical RRE solution for three soil textures.
- Method: three linked feedforward networks (PINN); two constrained to be monotonic to represent the water retention curve and hydraulic conductivity function. The RRE structure is assumed, not discovered; the constitutive functions are learned in nonparametric (non-symbolic) form. No initial/boundary conditions needed.
- Key results: recovered true VWC dynamics and the underlying WRC/HCF nonparametrically, but "the reconstructed WRCs and HCFs at wet and dry ends were unsatisfactory because of the strong nonlinearity".
- Source: [Crossref abstract for 10.1029/2020WR027642](https://doi.org/10.1029/2020WR027642)

**A8. Bandai, T., & Ghezzehei, T. A. (2022). Forward and inverse modeling of water flow in unsaturated soils with discontinuous hydraulic conductivities using physics-informed neural networks with domain decomposition. *Hydrology and Earth System Sciences*, 26(16), 4469-4495.** [T]
- Link: [https://doi.org/10.5194/hess-26-4469-2022](https://doi.org/10.5194/hess-26-4469-2022)
- Confirmed: citation metadata only. Layered-soil PINN; parameter/inverse estimation rather than equation-structure discovery. Details unverified in this session.

**Soil-moisture-specific counts (honest tally):**
- Equation-structure discovery for soil moisture flow, peer-reviewed: **6** (A1-A6), of which 4 have confirmed abstracts from one group (A1-A4), 1 is title-only verified (A5), 1 is a feasibility study (A6).
- Using real observations: **1** (A4, lab columns of sand and loamy sand).
- Using field in situ networks (e.g. ISMN/SCAN/USCRN) or satellite soil moisture (SMAP/SMOS): **0 found**.
- Targeting drydown / lumped loss function L(theta) rather than the Richards PDE: **0 found**.
- Explicitly using the PySINDy package: **0 confirmed** (none of the abstracts name PySINDy; full texts not read).
- All of these come from abstract statements: [A1](https://doi.org/10.1029/2022WR031926), [A2](https://doi.org/10.1029/2022WR034122), [A3](https://doi.org/10.1029/2024WR037786), [A4](https://doi.org/10.1029/2026WR045026), [A6](https://doi.org/10.1002/vzj2.20136)

#### (a') Nonparametric, data-driven inference of the soil moisture loss function (not sparse/symbolic regression, but the closest existing work to "learning the drydown law from data")

**N1. Salvucci, G. D. (2001). Estimating the moisture dependence of root zone water loss using conditionally averaged precipitation. *Water Resources Research*, 37(5), 1357-1365.** [A]
- Link: [https://doi.org/10.1029/2000WR900336](https://doi.org/10.1029/2000WR900336)
- Data: sparsely sampled soil moisture ("approximately weekly to monthly") plus daily precipitation for sites in Illinois.
- Method: under stationarity, the expected storage change conditioned on storage is zero, so precipitation conditionally averaged on soil moisture estimates the moisture-dependent loss (ET + runoff + drainage). No time-derivative of soil moisture is needed.
- Result: the estimated loss function "is consistent in magnitude and shape with conventional models of evapotranspiration efficiency and percolation"; observed and derived soil moisture distributions (Rodriguez-Iturbe et al. 1999 model) are in close agreement.
- Source: [Crossref abstract for 10.1029/2000WR900336](https://doi.org/10.1029/2000WR900336)

**N2. Akbar, R., Short Gianotti, D. J., McColl, K. A., Haghighi, E., Salvucci, G. D., & Entekhabi, D. (2018). Estimation of Landscape Soil Water Losses from Satellite Observations of Soil Moisture. *Journal of Hydrometeorology*, 19(5), 871-889.** [A]
- Link: [https://doi.org/10.1175/JHM-D-17-0200.1](https://doi.org/10.1175/JHM-D-17-0200.1)
- Data: SMAP surface soil moisture (about top 5 cm, tens of km), three summer seasons, CONUS.
- Method: the loss function is estimated as "the conditional expectation of negative increments in the soil moisture series conditioned on soil moisture itself"; unsupervised classification of regions by loss-function shape.
- Result: identifies water-limited ET, energy-limited ET, and percolation regimes; east-west divide over CONUS with the western US strongly water-limited, Midwest/Great Plains transitional; applies only to landscape-scale effective conditions for the surface layer.
- Source: [Crossref abstract for 10.1175/JHM-D-17-0200.1](https://doi.org/10.1175/JHM-D-17-0200.1)

#### (b) Adjacent hydrology equation discovery (peer-reviewed)

**B1. Kirchner, J. W. (2009). Catchments as simple dynamical systems: Catchment characterization, rainfall-runoff modeling, and doing hydrology backward. *Water Resources Research*, 45(2), W02429 (article ID 2008WR006912).** [A]
- Link: [https://doi.org/10.1029/2008WR006912](https://doi.org/10.1029/2008WR006912)
- Data: streamflow, precipitation, ET from the headwaters of the Severn and Wye rivers, Plynlimon, mid-Wales.
- Method: treats catchments in which discharge depends on storage as first-order nonlinear dynamical systems; "the form of their governing equations can be inferred directly from measurements of streamflow fluctuations" (classic pre-SINDy data-driven dynamics inference; no sparse regression).
- Discovered: "a first-order nonlinear differential equation that can be used to directly simulate the streamflow hydrograph from precipitation and evapotranspiration time series."
- Key results: the single-equation model "predicts streamflow at Plynlimon as accurately as other models that are much more highly parameterized"; analytically invertible ("doing hydrology backward"), with inferred precipitation agreeing with gauges "as closely as two rain gauges in each catchment agree with each other"; inferred ET agrees "semiquantitatively" with Penman-Monteith.
- Source: [Crossref abstract for 10.1029/2008WR006912](https://doi.org/10.1029/2008WR006912)

**B2. Höge, M., Scheidegger, A., Baity-Jesi, M., Albert, C., & Fenicia, F. (2022). Improving hydrologic models for predictions and process understanding using neural ODEs. *Hydrology and Earth System Sciences*, 26(19), 5085-5102.** [F]
- Link: [https://doi.org/10.5194/hess-26-5085-2022](https://doi.org/10.5194/hess-26-5085-2022)
- Data: CAMELS-US, 569 of 671 catchments (continental US); Daymet forcings (day length, temperature, precipitation); training 1 Oct 1980 - 30 Sep 2000, testing 1 Oct 2000 - 30 Sep 2010; basin-specific calibration.
- Method: neural ODEs built on the EXP-Hydro bucket model (two storages: snow and water; five processes). M0 = conceptual baseline; **M50** replaces the ET and discharge formulas with two small networks (2 hidden layers x 16 nodes each); **M100** replaces all five processes with one network (5 hidden layers x 32 nodes, five outputs). Implemented in Julia; pre-trained to mimic M0 then fine-tuned on NSE.
- Discovered (learned, not symbolic): storage-discharge and ET relations as neural functions. M0's hard-coded exponential discharge-storage form was replaced by learned sigmoidal relations that flatten at high storage; M100's ET increases regularly with temperature but is smaller overall than M0's.
- Key results: abstract claims the neural ODE models "perform as well as state-of-the-art deep learning methods in stream flow prediction while maintaining the ease of interpretability of conceptual hydrologic models". From the full text: M50 improved on M0 with mean/median NSE rising by about 0.15/0.23; M100 beat all compared models on NSE except a hybrid CNN, with small differences. Author-stated limitations: 20 years of data per catchment often insufficient to constrain extremes; lumped snow storage; only two basins analysed in detail; LSTM comparison is basin-specific rather than multi-basin.
- Source: [HESS full text](https://hess.copernicus.org/articles/26/5085/2022/)

**B3. Dantzer, T. A., & Kerkez, B. (2024). Generating interpretable rainfall-runoff models automatically from data. *Advances in Water Resources*, 193, 104796.** [A]
- Link: [https://doi.org/10.1016/j.advwatres.2024.104796](https://doi.org/10.1016/j.advwatres.2024.104796)
- Data: rainfall and runoff measurements at "nearly 400 stream gaging sites across the US"; also emulation of a more complex process-based model.
- Method: automated discovery of "differential equations and latent state estimations within hydrologic systems using only rainfall and runoff measurements". A secondary (blog) source describes the tool ("modpods") as a SINDy-inspired least-squares fit with gamma-distributed input lags; that description is unverified against the paper.
- Discovered: interpretable models of 6 to 18 parameters; a search summary says the latent states represent transient catchment storage such as soil moisture, overland flow, and groundwater (unverified against full text).
- Key results: abstract reports catchment dynamics "can be reconstructed solely from rainfall and runoff measurements" and that surrogates replicate a more complex process-based model at a fraction of the cost. Skill metrics unverified.
- Source: [Semantic Scholar abstract for 10.1016/j.advwatres.2024.104796](https://doi.org/10.1016/j.advwatres.2024.104796)

**B4. Farlessyost, W., & Singh, S. (2022). Reduced order dynamical models for complex dynamics in manufacturing and natural systems using machine learning. *Nonlinear Dynamics*, 110(2), 1613-1631.** [F via arXiv preprint] — **the clearest published case of SINDy applied to real hydrologic time series, and a cautionary one**
- Links: [https://doi.org/10.1007/s11071-022-07695-x](https://doi.org/10.1007/s11071-022-07695-x); preprint [arXiv:2110.08313](https://arxiv.org/abs/2110.08313)
- Data: observed USGS streamflow (gauge 03338780, North Fork Vermilion River near Bismarck, Illinois; 15-minute data Nov 1988 - Sep 2010 aggregated to daily, gaps linearly interpolated) and watershed-averaged daily climate (precipitation, solar radiation, min/max temperature, vapour pressure deficit, etc.); 5,589 overlapping daily points (1988-2005).
- Method: SINDy with inputs, second-order polynomial library; modified to include time derivatives of the inputs as additional inputs (to capture hysteresis/past-input effects), plus bounded nonlinear optimization of the nonzero coefficients (MATLAB fmincon). PySINDy is not mentioned.
- Discovered: a nonlinear ODE for dQ/dt with about 25 polynomial terms; a larger model with input-derivative terms. Not a recognizable recession or storage-discharge law.
- Key results: models captured seasonal trends but missed abrupt changes and "fail to reach the upper ranges of streamflow values"; several candidate models diverged on integration. Published abstract: the modification "improves dynamical transitions, but falls short of accurate state estimation"; the approach "works well for non-chaotic systems with minimal hysteresis, but is limited when this condition is not met".
- Source: [ar5iv full text of arXiv:2110.08313](https://ar5iv.labs.arxiv.org/html/2110.08313); [Semantic Scholar abstract of the journal version](https://doi.org/10.1007/s11071-022-07695-x)

**B5. Chadalawada, J., Herath, H. M. V. V., & Babovic, V. (2020). Hydrologically Informed Machine Learning for Rainfall-Runoff Modeling: A Genetic Programming-Based Toolkit for Automatic Model Induction. *Water Resources Research*, 56(4), e2019WR026933.** [A]
- Link: [https://doi.org/10.1029/2019WR026933](https://doi.org/10.1029/2019WR026933)
- Data/site: Blackwater River basin, Alabama, USA.
- Method: genetic programming searching model space assembled from building blocks of the flexible frameworks SUPERFLEX and FUSE (structure discovery from a physically meaningful component library rather than free-form symbolic regression).
- Key results: evolved model configurations "are consistent with the fieldwork investigations and previously reported research findings".
- Source: [Crossref abstract for 10.1029/2019WR026933](https://doi.org/10.1029/2019WR026933)

**B6. Matin, N., Herath, H. M. V. V., Saha, A., Marshall, L., & Babovic, V. (2026). Hydrologically constrained genetic programming for interpretable rainfall-runoff model discovery: A process-informed machine learning approach. *Journal of Hydrology*, 680, 136493.** [A]
- Link: [https://doi.org/10.1016/j.jhydrol.2026.136493](https://doi.org/10.1016/j.jhydrol.2026.136493)
- Data: CAMELS-US (one snow-dominated proof-of-concept basin; then 18 basins, one per US hydrologic region).
- Method: **HydroXGP**; GP jointly optimizes model structure and parameters from a modular flux/routing component library adapted from MARRMoT, enforcing mass balance.
- Key results: test-period NSE = 0.849 in the proof-of-concept basin; NSE = 0.724 when the learned structure is transferred to a similar basin; median NSE = 0.702 across 18 basins, "generally outperforming the mean performance of an ensemble of conceptual benchmark models while remaining competitive with some regional LSTM baselines".
- Source: [OpenAlex abstract for 10.1016/j.jhydrol.2026.136493](https://doi.org/10.1016/j.jhydrol.2026.136493)

**B7. Wang, Y.-H., & Gupta, H. V. (2025). Using Machine Learning to Discover Parsimonious and Physically-Interpretable Representations of Catchment-Scale Rainfall-Runoff Dynamics. *Water Resources Research*, 61(12), e2025WR040178.** [A]
- Link: [https://doi.org/10.1029/2025WR040178](https://doi.org/10.1029/2025WR040178) (companion: Wang & Gupta 2024, WRR, [10.1029/2024WR037224](https://doi.org/10.1029/2024WR037224), title-only verified)
- Method: networks of Mass-Conserving Perceptrons (physically interpretable units), not symbolic regression. Spatially lumped catchment modelling.
- Key results: "MCP-based ML models with only a few layers (up to two) and relativity few physical flow pathways (up to three) can play a significant role in ML-based streamflow modeling". Dataset unverified from the abstract.
- Source: [Crossref abstract for 10.1029/2025WR040178](https://doi.org/10.1029/2025WR040178)

**B8. Lin, Y., Wang, D., Mei, Y., Zhu, J., Wu, H., Wang, S., Xu, Z., & Shamseldin, A. Y. (2026). Symbolic regression-based regionalization of baseflow separation parameter using catchment-scale characteristics. *Hydrology and Earth System Sciences*, 30(11), 3425-3438.** [A]
- Link: [https://doi.org/10.5194/hess-30-3425-2026](https://doi.org/10.5194/hess-30-3425-2026)
- Data: 855 catchments across CONUS. Method: symbolic regression (engine not named in abstract) for a static parameter (Smooth Minima Method segment length N), not for dynamics.
- Key results: three expressions with R2 = 0.48, 0.52, 0.55 versus 0.23 (power function) and -0.84 (constant); N follows a power law in catchment area and saturated hydraulic conductivity and increases linearly with snow-day fraction; median KGE of at least 0.84 in baseflow separation.
- Source: [OpenAlex abstract for 10.5194/hess-30-3425-2026](https://doi.org/10.5194/hess-30-3425-2026)

**B9. Chang, H., & Zhang, D. (2019). Machine learning subsurface flow equations from data. *Computational Geosciences*, 23(5), 895-910.** [A]
- Link: [https://doi.org/10.1007/s10596-019-09847-2](https://doi.org/10.1007/s10596-019-09847-2)
- Data: synthetic. Method: LASSO. Discovered: single-phase groundwater flow equation and contaminant transport equation; "a procedure for learning partial differential equations with heterogeneous model parameters for the first time"; discusses "how to calculate derivatives from noisy data". Saturated flow, not soil moisture.
- Source: [OpenAlex abstract for 10.1007/s10596-019-09847-2](https://doi.org/10.1007/s10596-019-09847-2)

**B10. Chang, H., & Zhang, D. (2019). Identification of physical processes via combined data-driven and data-assimilation methods. *Journal of Computational Physics*, 393, 337-350.** [A]
- Link: [https://doi.org/10.1016/j.jcp.2019.05.008](https://doi.org/10.1016/j.jcp.2019.05.008)
- Data: synthetic contaminant solute transport. Method: data-driven (sparse regression) step to identify active processes and select an empirical model on training data, then data assimilation to estimate uncertain nonlinear-model parameters from prediction error on test data.
- Key results: identifies the processes and infers parameters of nonlinear models "even in the presence of measurement errors"; motivated by the limitation that prior PDE discovery assumed parameters were known or entered linearly.
- Source: [Semantic Scholar abstract for 10.1016/j.jcp.2019.05.008](https://doi.org/10.1016/j.jcp.2019.05.008)

**B11. Xu, H., Chang, H., & Zhang, D. (2021). DL-PDE: Deep-Learning Based Data-Driven Discovery of Partial Differential Equations from Discrete and Noisy Data. *Communications in Computational Physics*, 29(3), 698-728.** [A via arXiv]
- Links: [https://doi.org/10.4208/cicp.OA-2020-0142](https://doi.org/10.4208/cicp.OA-2020-0142); [arXiv:1908.04463](https://arxiv.org/abs/1908.04463)
- Data: synthetic. Method: train a neural network on sparse data, generate meta-data, compute derivatives by automatic differentiation, then sparse regression. Tested on groundwater flow, convection-diffusion, Burgers, and KdV equations. Claims satisfactory results "when data are noisy and limited" (no noise levels in the abstract).
- Related: Xu, Chang & Zhang (2020), DLGA-PDE, *J. Comput. Phys.* 418, 109584, [10.1016/j.jcp.2020.109584](https://doi.org/10.1016/j.jcp.2020.109584) (title-only verified [T]; handles an incomplete candidate library with a genetic algorithm).
- Source: [arXiv:1908.04463](https://arxiv.org/abs/1908.04463)

**B12. Libero, G., Ciriello, V., & Tartakovsky, D. M. (2024). Dynamic mode decomposition of GRACE satellite data. *Advances in Water Resources*, article 104834.** [T]
- Link: [https://doi.org/10.1016/j.advwatres.2024.104834](https://doi.org/10.1016/j.advwatres.2024.104834)
- Confirmed: title, authors, journal. A search summary says it applies DMD to GRACE total water storage anomalies (soil moisture is a component of TWS but not the target). Details unverified. A follow-up exists: Ciriello, Libero & Tartakovsky (2026), *Journal of Hydrology*, [10.1016/j.jhydrol.2026.136674](https://doi.org/10.1016/j.jhydrol.2026.136674) (title-only verified).

**Other adjacent items, title-level verification only [T]:**
- Klotz, D., Herrnegger, M., & Schulz, K. (2017). Symbolic Regression for the Estimation of Transfer Functions of Hydrological Models. *Water Resources Research*, 53(11), 9402-9423. [https://doi.org/10.1002/2017WR021253](https://doi.org/10.1002/2017WR021253)
- Feigl, M., Herrnegger, M., Klotz, D., & Schulz, K. (2020). Function Space Optimization: A Symbolic Regression Method for Estimating Parameter Transfer Functions for Hydrological Models. *Water Resources Research*, 56(10), e2020WR027385. [https://doi.org/10.1029/2020WR027385](https://doi.org/10.1029/2020WR027385)
- Ruiz-Ortega, F. J., Clemente, E., Martínez-Rebollar, A., & Flores-Prieto, J. J. (2024). An evolutionary parsimonious approach to estimate daily reference evapotranspiration. *Scientific Reports*, 14, 6736. [https://doi.org/10.1038/s41598-024-56770-3](https://doi.org/10.1038/s41598-024-56770-3) (genetic programming for a compact *reference* ET0 formula; not actual ET or a dynamical law; quantitative claims unverified)
- Zhao, W. L., Gentine, P., Reichstein, M., et al. (2019). Physics-Constrained Machine Learning of Evapotranspiration. *Geophysical Research Letters*, 46(24), 14496-14507. [https://doi.org/10.1029/2019GL085291](https://doi.org/10.1029/2019GL085291) (hybrid NN, not symbolic; details unverified in this session)
- Feng, D., Liu, J., Lawson, K., & Shen, C. (2022). Differentiable, Learnable, Regionalized Process-Based Models With Multiphysical Outputs can Approach State-Of-The-Art Hydrologic Prediction Accuracy. *Water Resources Research*, 58(10), e2022WR032404. [https://doi.org/10.1029/2022WR032404](https://doi.org/10.1029/2022WR032404) (differentiable/UDE-style hydrology; details unverified in this session)
- Im, J., de Barros, F. P. J., Masri, S., Sahimi, M., & Ziff, R. M. (2023). Data-driven discovery of the governing equations for transport in heterogeneous media by symbolic regression and stochastic optimization. *Physical Review E*, 107, L013301. [https://doi.org/10.1103/PhysRevE.107.L013301](https://doi.org/10.1103/PhysRevE.107.L013301)

**Review/perspective:**
- Song, W., Jiang, S., Camps-Valls, G., Williams, M., Zhang, L., Reichstein, M., Vereecken, H., He, L., Hu, X., & Shi, L. [author list beyond the first eight unverified] (2024). Towards data-driven discovery of governing equations in geosciences. *Communications Earth & Environment*, 5, 589. [https://doi.org/10.1038/s43247-024-01760-6](https://doi.org/10.1038/s43247-024-01760-6) [A]. A Perspective; the abstract says equation discovery "provides a practical approach for geoscientists to model and understand complex geoscience processes based on big Earth data" and that "challenges in this field should be addressed by interdisciplinary collaborations". Full text not read (login redirect). — [OpenAlex/Semantic Scholar abstract](https://doi.org/10.1038/s43247-024-01760-6)

#### (c) Method references (all [A] or [T] as marked)

- **SINDy (original):** Brunton, S. L., Proctor, J. L., & Kutz, J. N. (2016). Discovering governing equations from data by sparse identification of nonlinear dynamical systems. *PNAS*, 113(15), 3932-3937. [https://doi.org/10.1073/pnas.1517384113](https://doi.org/10.1073/pnas.1517384113) [T]
- **PDE-FIND:** Rudy, S. H., Brunton, S. L., Proctor, J. L., & Kutz, J. N. (2017). Data-driven discovery of partial differential equations. *Science Advances*, 3(4), e1602614. [https://doi.org/10.1126/sciadv.1602614](https://doi.org/10.1126/sciadv.1602614) [T]
- **PySINDy v1:** de Silva, B. M., Champion, K., Quade, M., Loiseau, J.-C., Kutz, J. N., & Brunton, S. L. (2020). PySINDy: A Python package for the sparse identification of nonlinear dynamical systems from data. *Journal of Open Source Software*, 5(49), 2104. [https://doi.org/10.21105/joss.02104](https://doi.org/10.21105/joss.02104) [T]
- **PySINDy v2:** Kaptanoglu, A. A., de Silva, B. M., Fasel, U., Kaheman, K., Goldschmidt, A. J., Callaham, J., Delahunt, C. B., Nicolaou, Z. G., et al. (2022). PySINDy: A comprehensive Python package for robust sparse system identification. *Journal of Open Source Software*, 7(69), 3994. [https://doi.org/10.21105/joss.03994](https://doi.org/10.21105/joss.03994) [F via arXiv:2111.08481]. (Author list beyond the first eight not retrieved.)
- **SINDYc (control/inputs):** Brunton, S. L., Proctor, J. L., & Kutz, J. N. (2016). Sparse Identification of Nonlinear Dynamics with Control (SINDYc). *IFAC-PapersOnLine*, 49(18), 710-715. [https://doi.org/10.1016/j.ifacol.2016.10.249](https://doi.org/10.1016/j.ifacol.2016.10.249) [A]
- **Weak SINDy (ODE):** Messenger, D. A., & Bortz, D. M. (2021). Weak SINDy: Galerkin-Based Data-Driven Model Selection. *Multiscale Modeling & Simulation*, 19(3), 1474-1497. [https://doi.org/10.1137/20M1343166](https://doi.org/10.1137/20M1343166) [A]
- **Weak SINDy (PDE):** Messenger, D. A., & Bortz, D. M. (2021). Weak SINDy for partial differential equations. *Journal of Computational Physics*, 443, 110525. [https://doi.org/10.1016/j.jcp.2021.110525](https://doi.org/10.1016/j.jcp.2021.110525) [T]
- **Weak form, noisy/incomplete data:** Reinbold, P. A. K., Gurevich, D. R., & Grigoriev, R. O. (2020). Using noisy or incomplete data to discover models of spatiotemporal dynamics. *Physical Review E*, 101, 010203. [https://doi.org/10.1103/PhysRevE.101.010203](https://doi.org/10.1103/PhysRevE.101.010203) [T]
- **Ensemble-SINDy:** Fasel, U., Kutz, J. N., Brunton, B. W., & Brunton, S. L. (2022). Ensemble-SINDy: Robust sparse model discovery in the low-data, high-noise limit, with active learning and control. *Proceedings of the Royal Society A*, 478(2260), 20210904. [https://doi.org/10.1098/rspa.2021.0904](https://doi.org/10.1098/rspa.2021.0904) [A]
- **SINDy-PI:** Kaheman, K., Kutz, J. N., & Brunton, S. L. (2020). SINDy-PI: a robust algorithm for parallel implicit sparse identification of nonlinear dynamics. *Proceedings of the Royal Society A*, 476(2242), 20200279. [https://doi.org/10.1098/rspa.2020.0279](https://doi.org/10.1098/rspa.2020.0279) [A]
- **SINDy autoencoders (coordinates + equations):** Champion, K., Lusch, B., Kutz, J. N., & Brunton, S. L. (2019). Data-driven discovery of coordinates and governing equations. *PNAS*, 116(45), 22445-22451. [https://doi.org/10.1073/pnas.1906995116](https://doi.org/10.1073/pnas.1906995116) [T]
- **Symbolic regression (classic):** Schmidt, M., & Lipson, H. (2009). Distilling Free-Form Natural Laws from Experimental Data. *Science*, 324(5923), 81-85. [https://doi.org/10.1126/science.1165893](https://doi.org/10.1126/science.1165893) [T]

#### Preprints / non-peer-reviewed items (clearly separate; none is a soil moisture drydown equation-discovery study)
- Kim, Y., & Suh, H. S. (2026). Physics-constrained symbolic regression for discovering closed-form equations of multimodal water retention curves from experimental data. arXiv:2603.03346 (submitted 24 Feb 2026; no journal reference listed). Genetic programming over binary expression trees with physical constraints in the loss; experimental retention data for porous materials with multimodal pore-size distributions. Static soil hydraulic function, not dynamics. — [arXiv:2603.03346](https://arxiv.org/abs/2603.03346)
- Mokhtari, Sadeghi, Ahmadi, Verfaillie, & Yu (2025). A Closed-Form Equation Linking Soil Moisture and Evaporation. ESS Open Archive preprint, DOI 10.22541/essoar.176350647.77247190/v1. Title-only verified; whether it uses data-driven equation discovery is unverified. — [Crossref record](https://doi.org/10.22541/essoar.176350647.77247190/v1)
- "Physiology-Informed Sparse Identification of Dynamic Crop Models", arXiv:2610.18920. Surfaced by search only; a search summary says it applies SINDy to crop models with soil moisture approximated by a simple water-balance model. Authors and content unverified. — [arXiv:2610.18920](https://arxiv.org/pdf/2610.18920)
- "Inferring Soil Drydown Behaviour with Adaptive Bayesian Online Changepoint Analysis", arXiv:2509.13293. Surfaced by search only; treats drydown as exponential decay and uses Bayesian changepoint detection, not equation discovery. Unverified beyond the search summary. — [arXiv:2509.13293](https://arxiv.org/pdf/2509.13293)
- Shadaydeh, M., Denzler, J., & Migliavacca, M. (2022). Partitioning of Net Ecosystem Exchange Using Dynamic Mode Decomposition and Time Delay Embedding. *Engineering Proceedings* 18(1), 13 (conference proceedings). DMD with control where soil water content can be a driver input for ecosystem respiration; soil moisture is an input, not the modelled state. — [https://doi.org/10.3390/engproc2022018013](https://doi.org/10.3390/engproc2022018013)

### Inferences
- The soil moisture equation-discovery literature is a single-lineage literature: four WRR papers (2022, 2023, 2025, 2026) share first author W. Song and senior author L. Shi, and the 2023 *Journal of Hydrology* paper shares Shi, Song, and H. Chang (who links back to the Chang & Zhang subsurface PDE-discovery work). Independent replication by other groups is essentially absent (Ghorbani et al. 2021 is an independent feasibility study).
- All soil-specific work targets the depth-resolved PDE (needs theta(z,t) with spatial derivatives). Satellite surface soil moisture provides a single layer with no vertical profile, so these methods do not transfer directly; a drydown-oriented application would be an ODE problem d(theta)/dt = P - L(theta, forcing), which is closer in spirit to Kirchner (2009), Salvucci (2001), Akbar et al. (2018), and Höge et al. (2022) than to the Song et al. series.
- "SINDy applied to soil moisture" is only true in the broad sense (sparse regression over a candidate library of PDE terms). I found no confirmation that any of these papers used the PySINDy package or the canonical STLSQ SINDy algorithm; the Song et al. methods use group sparsity with state-dependent (nonparametric/spline/neural) coefficients because Richards-equation coefficients are functions of theta, which a constant-coefficient SINDy library cannot represent directly.
- A SINDy/PySINDy or symbolic-regression study of soil moisture drydowns from in situ networks or SMAP appears to be an open niche as of December 2026.

### Gaps
- Full texts of A1-A5 were inaccessible (publisher 403), so the exact candidate libraries, optimizers, noise levels (percent), sampling densities, and error metrics are not recorded. A5 (Wang et al. 2023) has no confirmed abstract at all.
- I could not confirm whether any soil moisture paper used PySINDy by name.
- No peer-reviewed Koopman or DMD study with soil moisture as the modelled state was found in two web searches and two Crossref queries. A 2014 AGU conference abstract (DMD + DEIM for choosing soil moisture monitoring locations in a watershed) surfaced but is not peer-reviewed and was not verified. — [AGU FM14 abstract page](https://agu.confex.com/agu/fm14/webprogram/Paper20202.html)
- No peer-reviewed neural ODE / universal differential equation paper with soil moisture as the primary target was found; neural-ODE hydrology (Höge et al. 2022) treats a lumped catchment water store validated against streamflow.
- No peer-reviewed symbolic regression (PySR, GP) paper discovering an actual-ET or soil-evaporation law from flux-tower data was confirmed. A 2026 EGUsphere preprint reportedly cites "Li et al., 2024" for ET equation discovery; I could not identify or verify that paper.
- Coverage limits: searches were web + Crossref keyword queries, not Scopus/Web of Science; papers that describe the method only as "system identification" or are in agricultural-engineering/control venues (e.g. irrigation MPC) may have been missed.

---

## Key Question 2: What are the practical obstacles for equation discovery on satellite soil moisture (2-3 day revisit, derivative noise, irregular sampling, discontinuous rainfall forcing), and which SINDy variants address them?

### Takeaway
No study has attempted equation discovery on satellite soil moisture, so the obstacles are documented only indirectly: the soil-specific papers show that reconstructing derivatives from sparse, noisy data is the bottleneck, and the one real-streamflow SINDy study shows that naive polynomial SINDy with forcing inputs handles episodic, input-driven hydrologic dynamics poorly. The method literature offers matching remedies: weak/integral-form SINDy (no pointwise derivatives), Ensemble-SINDy (low-data, high-noise robustness and uncertainty), SINDYc (explicit forcing inputs), and SINDy-PI (implicit/rational loss functions), all of which the PySINDy v2 paper reports as implemented.

### Cited Findings

**Evidence on the obstacles**
- Derivative reconstruction is the critical step: Song et al. (2023) conclude that "accurately reconstructing soil moisture dynamics and spatiotemporal derivatives from noisy and scarce data play a critical role in governing equation discovery". — [10.1029/2022WR034122](https://doi.org/10.1029/2022WR034122)
- Sample size dependence: in Ghorbani et al. (2021), performance of PDE derivation "was shown to be highly dependent upon the sample size in time and space". — [10.1002/vzj2.20136](https://doi.org/10.1002/vzj2.20136)
- Structure is easier than coefficients: with real lab-column data, Song et al. (2026) recover the Richards three-term structure, but "the inferred coefficient functions vary across forcing conditions" and "coefficient relationships remain more sensitive to observational coverage and flow conditions". — [10.1029/2026WR045026](https://doi.org/10.1029/2026WR045026)
- Extremes of the state range are poorly constrained: Song et al. (2022) report coefficients that "deviate slightly at near-saturated ends"; Bandai & Ghezzehei (2021) report that reconstructed retention and conductivity functions "at wet and dry ends were unsatisfactory because of the strong nonlinearity". — [10.1029/2022WR031926](https://doi.org/10.1029/2022WR031926); [10.1029/2020WR027642](https://doi.org/10.1029/2020WR027642)
- Sparse SINDy is noise sensitive in the low-data limit: "Sparse model identification enables the discovery of nonlinear dynamical systems purely from data; however, this approach is sensitive to noise, especially in the low-data limit." — [Fasel et al. 2022](https://doi.org/10.1098/rspa.2021.0904)
- Episodic, input-driven hydrologic series defeat naive SINDy: on real daily streamflow with climate inputs, a second-order polynomial SINDy model with about 25 terms captured seasonal trends but missed abrupt changes and failed to reach high flows; several models diverged on integration; the authors conclude the approach "works well for non-chaotic systems with minimal hysteresis, but is limited when this condition is not met". — [Farlessyost & Singh 2022, arXiv full text](https://ar5iv.labs.arxiv.org/html/2110.08313); [journal abstract](https://doi.org/10.1007/s11071-022-07695-x)
- Derivatives from noisy data are a recognized issue in subsurface PDE learning: Chang & Zhang (2019) state that "derivative calculation from discrete data is required for implementing equation learning, and we discuss how to calculate derivatives from noisy data". — [10.1007/s10596-019-09847-2](https://doi.org/10.1007/s10596-019-09847-2)
- Default numerical differentiation in PySINDy is simple: "PySINDy defaults to second order finite differences for computing derivatives"; alternatives listed include Savitzky-Golay and total-variation derivatives. The same paper assumes "a set of state measurements sampled at time steps" t1...tm and does not discuss irregular time steps. — [Kaptanoglu et al. 2022 (arXiv:2111.08481 via ar5iv)](https://ar5iv.labs.arxiv.org/html/2111.08481)

**SINDy variants and what each addresses**
- **Weak-form / integral SINDy (WSINDy):** belongs to "a new class of algorithms that replace pointwise derivative approximations with linear transformations and variance reduction techniques"; "allows for reliable model identification from data with large noise (often with ratios greater than 0.1)"; "the coefficient error scales linearly with the noise level". — [Messenger & Bortz 2021](https://doi.org/10.1137/20M1343166)
- **Ensemble-SINDy:** bagging of SINDy models "from subsets of limited and noisy data"; yields "inclusion probabilities of the candidate functions, which enables uncertainty quantification and probabilistic forecasts"; "uncovers partial differential equations models from data with more than twice as much measurement noise as has been previously reported"; learned Lotka-Volterra dynamics from yearly lynx-hare data, 1900-1920 (a real, very short, coarsely sampled series). — [Fasel et al. 2022](https://doi.org/10.1098/rspa.2021.0904)
- **SINDYc (SINDy with control):** generalizes SINDy "to include external inputs and feedback control"; demonstrated on Lotka-Volterra and Lorenz with forcing; connects to DMD and Koopman theory. This is the mechanism for including precipitation/PET as exogenous inputs. — [Brunton, Proctor & Kutz 2016, IFAC](https://doi.org/10.1016/j.ifacol.2016.10.249)
- **SINDy-PI:** identifies "implicit dynamics and rational nonlinearities" and is "several orders of magnitude more noise robust than previous approaches" for implicit identification. Relevant if the loss function is rational (e.g. saturating/Michaelis-Menten-like forms). — [Kaheman et al. 2020](https://doi.org/10.1098/rspa.2020.0279)
- **PySINDy v2 implements these:** "Robust formulations, including the integral form of SINDy and ensembling techniques, are also implemented"; the library "is extended for the identification of actuated systems", PDEs, and implicit differential equations; control terms and partial derivatives are accommodated "by adding them as columns" of the library; it "can now approximate algebraic systems of PDEs (and corresponding weak forms)"; supports "models trained using multiple dynamic trajectories"; the stated aim is "the discovery of more general differential equations from noisy and limited data". — [Kaptanoglu et al. 2022, arXiv abstract](https://arxiv.org/abs/2111.08481); [ar5iv full text](https://ar5iv.labs.arxiv.org/html/2111.08481)
- **Neural-network-assisted differentiation as an alternative to weak form:** DL-PDE fits a neural network to sparse noisy data, generates meta-data, and takes derivatives by automatic differentiation before sparse regression; DeepGS and Spline-SR follow the same "reconstruct a smooth field, then differentiate" idea for soil moisture. — [Xu et al. 2021 (arXiv:1908.04463)](https://arxiv.org/abs/1908.04463); [Song et al. 2023](https://doi.org/10.1029/2022WR034122); [Song et al. 2026](https://doi.org/10.1029/2026WR045026)

**Derivative-free alternatives already proven on sparse/satellite soil moisture (non-SINDy)**
- Salvucci (2001) estimated a daily-timescale loss function from soil moisture sampled only "approximately weekly to monthly" by conditionally averaging daily precipitation on soil moisture, avoiding any soil moisture time derivative. — [10.1029/2000WR900336](https://doi.org/10.1029/2000WR900336)
- Akbar et al. (2018) estimated the loss function from SMAP as the conditional expectation of negative soil moisture increments given soil moisture, for the approximately top 5 cm at tens-of-km resolution; they caution it "only applies to landscape-scale effective conditions and does not directly account for deeper soil water storage". — [10.1175/JHM-D-17-0200.1](https://doi.org/10.1175/JHM-D-17-0200.1)

### Inferences
(These are my reasoning from the cited findings and general knowledge of the methods; none has been tested on satellite soil moisture in the literature I found.)
- **2-3 day revisit:** a typical surface drydown lasting on the order of one to two weeks yields only a handful of SMAP samples, so finite-difference derivatives are coarse and biased toward the secant slope. Weak/integral formulations (integrating the candidate terms between observation times rather than differentiating theta) are the natural fit; the Akbar et al. increment-based estimator is in effect a first-order integral form.
- **Many short trajectories instead of one long one:** treating each inter-storm drydown as a separate trajectory and pooling them is supported in principle by PySINDy's multiple-trajectory fitting; whether it supports trajectories with different, irregular time stamps cleanly was not confirmed from documentation in this session (unverified).
- **Discontinuous rainfall forcing:** rainfall makes the full series non-smooth, which violates the smoothness assumption of derivative estimators and polynomial libraries. Two workable designs follow from the literature: (i) restrict discovery to rain-free drydown segments (autonomous ODE d(theta)/dt = -L(theta)), or (ii) include precipitation and PET as SINDYc inputs. Farlessyost & Singh (2022) is evidence that design (ii) with a generic polynomial library on daily data performs poorly without hydrologically informed structure (lags, storage states), and Dantzer & Kerkez (2024) is evidence that adding latent states/lag structure makes input-driven discovery workable for rainfall-runoff.
- **Library choice matters more than optimizer choice for drydowns:** canonical loss functions are piecewise (stage I constant rate, stage II linear/nonlinear decline, residual), which are hinge-like and not sparse in a polynomial basis. A drydown-oriented library would need hinge/threshold, power-law (theta^q), and possibly rational terms (the SINDy-PI case); a pure polynomial library would likely return a non-parsimonious, non-interpretable fit (as in Farlessyost & Singh's 25-term model).
- **Noise:** satellite retrieval noise is large relative to day-to-day drydown increments; Ensemble-SINDy's inclusion probabilities offer a principled way to report which library terms are robustly supported per pixel or per region.
- **Identifiability across the state range:** the repeated finding that wet- and dry-end coefficients are poorly constrained (Song 2022; Bandai & Ghezzehei 2021) suggests pixels whose sampled soil moisture range is narrow will not support discrimination between, e.g., exponential and power-law loss forms.
- **Surface-layer limitation:** satellite data see only the top few centimetres, so drainage/redistribution to deeper layers appears as "loss"; any discovered equation is an effective landscape-scale surface-layer law (as Akbar et al. caution), not a Richards-type law.

### Gaps
- No source directly evaluates SINDy (any variant) on SMAP/SMOS/ASCAT soil moisture, so there is no empirical evidence on which variant works best under 2-3 day revisit.
- PySINDy class-level details (e.g. `WeakPDELibrary`, `EnsembleOptimizer`, `SINDyPI`, `SmoothedFiniteDifference`, handling of non-uniform time arrays) could not be confirmed: the documentation landing page fetched did not include them, and the JOSS paper text names only `GeneralizedLibrary`. Those class names are from my background knowledge and should be checked against the current PySINDy docs before being cited.
- The Song et al. (2024) Perspective probably discusses data challenges (noise, sparsity, unobserved variables) for geoscience equation discovery in detail, but its full text could not be fetched (Nature login redirect); only the abstract was read.
- I found no quantitative statement of the noise level or minimum sampling frequency at which soil moisture equation discovery fails (those numbers are presumably in the inaccessible full texts of Song et al. 2023 and 2026).

---

## Key Question 3: Did discovered equations recover a recognizable loss function (linear/exponential decay, power-law, stage I/II regimes) or Richards-type terms?

### Takeaway
Richards-type terms: yes. The soil-specific sparse-regression studies recover the structure of the water-content form of the Richards equation, on synthetic data (2022-2025) and, in 2026, on real lab-column data, with coefficient functions less reliably recovered than structure. Drydown loss functions: no sparse- or symbolic-regression study has recovered (or attempted to recover) exponential, power-law, or stage I/II loss laws; recognizable loss-function shapes have so far only been recovered by nonparametric conditional-averaging methods (Salvucci 2001; Akbar et al. 2018), and by Kirchner-style inference for the analogous catchment storage-discharge problem.

### Cited Findings
- Richards structure recovered from synthetic data: the Song et al. (2022) framework "successfully discovers the underlying soil moisture flow equation from data and tends to discover the parsimonious equation governed by dominant physical processes", with nonlinear coefficients (soil hydraulic properties) that "fit well with the actual coefficients, although they deviate slightly at near-saturated ends". — [10.1029/2022WR031926](https://doi.org/10.1029/2022WR031926)
- Richards structure recovered from real lab data: Song et al. (2026) find, for both sand and loamy sand columns, "a parsimonious structure containing the three terms expected from the water-content form of the Richards equation", but coefficient functions "vary across forcing conditions" (wetting, drying, alternating). — [10.1029/2026WR045026](https://doi.org/10.1029/2026WR045026)
- Linear Richards as reference: Ghorbani et al. (2021) checked machine-derived PDEs against the linear RRE used to generate the data, confirming feasibility with strong sample-size dependence. — [10.1002/vzj2.20136](https://doi.org/10.1002/vzj2.20136)
- Heterogeneous soils: Song et al. (2025) extend recovery to heterogeneous profiles under "the generalized soil-water content-based governing equation" assumption, in numerical experiments only. — [10.1029/2024WR037786](https://doi.org/10.1029/2024WR037786)
- Motivation for looking beyond Richards: "field soil moisture observations do not always satisfy RRE" (Ghorbani et al. 2021). — [10.1002/vzj2.20136](https://doi.org/10.1002/vzj2.20136)
- Loss function shape recovered nonparametrically from in situ data: Salvucci (2001) found the estimated loss function "consistent in magnitude and shape with conventional models of evapotranspiration efficiency and percolation" (Illinois sites). — [10.1029/2000WR900336](https://doi.org/10.1029/2000WR900336)
- Loss function regimes recovered nonparametrically from SMAP: Akbar et al. (2018) delineate water-limited ET, energy-limited ET, and percolation regimes from estimated loss functions across CONUS. — [10.1175/JHM-D-17-0200.1](https://doi.org/10.1175/JHM-D-17-0200.1)
- Catchment analogue: Kirchner (2009) inferred "a first-order nonlinear differential equation" for storage-discharge dynamics directly from streamflow fluctuations at Plynlimon, with skill matching more heavily parameterized models. — [10.1029/2008WR006912](https://doi.org/10.1029/2008WR006912)
- Neural ODE analogue: Höge et al. (2022) found the learned discharge-storage relation to be sigmoidal and flattening at high storage, departing from the hard-coded exponential form in EXP-Hydro; i.e. the data-driven component revised rather than reproduced the assumed functional form. — [HESS full text](https://hess.copernicus.org/articles/26/5085/2022/)
- SINDy on real streamflow did not return a recognizable law: Farlessyost & Singh (2022) obtained a roughly 25-term second-order polynomial ODE that "falls short of accurate state estimation". — [arXiv full text](https://ar5iv.labs.arxiv.org/html/2110.08313); [journal abstract](https://doi.org/10.1007/s11071-022-07695-x)
- Interpretable rainfall-runoff discovery yields small ODE models rather than named laws: Dantzer & Kerkez (2024) report learned models of 6 to 18 parameters at nearly 400 US gauging sites. — [10.1016/j.advwatres.2024.104796](https://doi.org/10.1016/j.advwatres.2024.104796)
- Symbolic regression recovering power-law forms in hydrology (static, not dynamic): Lin et al. (2026) found a baseflow-separation parameter increasing as a power law with catchment area and saturated hydraulic conductivity and linearly with snow-day fraction. — [10.5194/hess-30-3425-2026](https://doi.org/10.5194/hess-30-3425-2026)

### Inferences
- The "three terms expected from the water-content form of the Richards equation" are most plausibly the expansion of d(theta)/dt = d/dz[D(theta) d(theta)/dz] + dK(theta)/dz, i.e. a D(theta)·theta_zz term, a D'(theta)·(theta_z)^2 term, and a K'(theta)·theta_z gravity term. The abstract does not list them, so this identification is my inference and should be checked against the paper.
- The consistent pattern across A1-A4, A7, and B2 is that *structure* (which terms/processes) is recoverable from data while *functional coefficients* (D(theta), K(theta), Q(S)) are data-range- and forcing-dependent. For drydown work this suggests discovered loss functions may differ between seasons or forcing regimes even when the selected functional form is stable.
- Because lab-column Richards recovery only arrived in November 2026, claims that equation discovery "works for soil moisture" rest almost entirely on synthetic data; nothing yet shows it recovers known physics from field or satellite observations.
- Whether SINDy or symbolic regression would rediscover exponential (linear loss), power-law, or two-stage drydown forms from observed drydowns is an untested question and would be a novel contribution; the nonparametric results of Salvucci (2001) and Akbar et al. (2018) indicate the signal for regime-structured loss functions is present in both in situ and SMAP data.

### Gaps
- No source reports a sparse-regression or symbolic-regression test of exponential vs power-law vs stage I/II loss forms on observed soil moisture drydowns; I cannot report which form such methods prefer.
- The exact discovered equations (term lists, coefficient functions) in Song et al. 2022-2026 and Wang et al. 2023 are not recorded because full texts were inaccessible.
- Kirchner's specific functional form for the sensitivity function g(Q) (and whether it reduces to a power-law recession) is not stated in the abstract and was not verified from the full text in this session.
- Whether Dantzer & Kerkez's discovered latent states correspond quantitatively to soil moisture was stated only in a search summary and not verified from the paper.
