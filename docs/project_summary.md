# Project summary: correcting gridded drydowns toward in situ probes

Status: 2026-12-08. MLGEO final project, research-paper track.

## Change of direction

The project began by predicting the drydown exponent q of in situ probes from site covariates. The course documents for that phase are in [docs/course/](course/). The project now targets the gap between gridded products and the probes they are validated against. Over the same drying episodes, how differently does a gridded product dry than the colocated probe, and can that difference be learned and translated to regions the model has never seen?

The products are SMAP L4 (SPL4SMGP v008, 9 km) and NLDAS-2 Noah (0.125°). No published study compares either product's drydowns with probes; see [docs/literature/](literature/).

## Research questions

| | Question | Hypothesis |
|---|---|---|
| RQ1 | Over probe-guided drydown windows, does the product dry differently from the probe, once each is in its own normalized units? | The product's normalized drop is smaller than the probe's. |
| RQ2 | Given the product's trajectory and covariates, can a model predict the probe's drydown in held-out regions? | Positive skill over both the uncorrected product and a global linear rescale, including within stations. |
| RQ3 | Do covariates (rain, PET, LAI, tree cover, land cover, soil texture, aridity, L4 land-model constants) add skill beyond the product trajectory? | An ablation with and without covariates shows a gain whose CI excludes zero. |

## Target

For each window, predict the probe's normalized change Δs(t) = s(t) − s(0), where s = (θ − θ_lo)/(θ_hi − θ_lo) is computed with the series' own 1st and 99th percentiles. Derived quantities are drops, late drying rates, τ and drydown-q's q. Absolute θ is not a target. A station's mean bias is a level offset that a model could learn by memorizing locations.

## Protocol

These rules govern all training and evaluation. 

### P1 Event windows

- **Detection.** Windows come from drydown-q's event detection on each probe series, with Morgan et al. 2025 settings:
  - A window starts after ≥ 4 consecutive days on which the probe declines faster than 0.5 mm/d over the sensor depth and CHIRPS rain is ≤ 2 mm.
  - It ends when the decline stops or at a data gap.
- **No fit filter.** No fit-quality rule is applied.
- **Length.** Windows are capped at 30 days and need ≥ 5 days.

### P2 Layer pairings

| Product layer | Probe series |
|---|---|
| L4 surface 0–5 cm; NLDAS-2 Noah 0–10 cm | One series per station: the mean of the sensors at the station's shallowest depth ≤ 0.105 m |
| L4 root zone 0–100 cm | The station's 0–1 m trapezoid profile: ≥ 3 depths spanning ≤ 0.10 m to ≥ 0.50 m |

Each product and layer gets its own models, surface first. NLDAS has no root-zone model.

### P3 Shared masks

- **Same masks on both series.** A day masked in either series is masked in both.
- **Masks:**
  - L4 snow mass > 0.
  - drydown-q's ISMN frozen and quality flags.
  - L4 needs ≥ 6 of 8 three-hourly values per day.
- **Window coverage.** A window needs ≥ 80% valid days, and day 0 must be valid.

### P4 Normalization

Each series is normalized with its own 1st/99th percentiles, taken over the days on which both series are valid. A pair needs ≥ 365 such days. Normalization constants are never model inputs.

### P5 Training rules

1. **Targets.** Normalized change in soil moisture.
2. **Spatial split.** Split by region ([config/spatial_partitions.json](../config/spatial_partitions.json)). Use leave-one-region-out cross-validation for development and one held-out region for a single final evaluation. The region design is still under review.
3. **No identifying inputs.** No coordinates; no station, sensor or network IDs; and no statistics of the probe's own record. Probe depth is allowed.
4. **Weighting.** Each station carries equal weight in the loss and the metrics. Unweighted metrics are reported alongside.
5. **Skill decomposition.** Skill is reported overall, within stations and between stations.
6. **The probe stands in for its cell.** Stations in the same cell are not averaged.

## Methods and evaluation

- **Baselines.** Persistence, the uncorrected product (the primary reference), a global linear rescale and global CDF matching. Per-site oracles are reported separately.
- **Models.** Gradient boosting on window features; a physics-constrained parametric drydown (q_stage2 parameters predicted from covariates); and a sequence model (e.g. LSTM). The stretch goal is SINDy.
- **Primary metric.** Station-equal trajectory RMSE of Δs, reported as skill against the uncorrected product.
- **Uncertainty.** Station-cluster bootstrap CIs and paired Wilcoxon tests.

## Data and status

- **Truth.** ISMN probes at 1,388 CONUS stations, prepared by drydown-q (daily, with QC flags).
- **Products and covariates.**
  - **Products:** SMAP L4 and NLDAS-2 Noah, read at the stations.
  - **Rain and demand:** CHIRPS, gridMET PET.
  - **Vegetation:** MODIS LAI, land cover and tree cover.
  - **Soil:** ISMN soil texture.
- **Period.** The target period is full-year 2015–2025. L4 starts on 2015-03-31, at the start of the SMAP record. The current windows cover only April–October 2015–2017, the first extract.
- **Downloads** (status 2026-12-08):

  | Source | Coverage | Status |
  |---|---|---|
  | ISMN probes | 2002-07-04 to 2025-12-31, all months | Complete |
  | CHIRPS, gridMET PET, MODIS | 2002–2025, all months | Complete |
  | NLDAS-2 Noah 0–10 cm, SWE | 2015-01-01 to 2025-12-31, all months | **In progress**: April 2015 onward complete; January–March 2015 downloading |
  | SMAP L4 surface, root zone, snow, rain | 2015-03-31 to 2025-12-31, all months | **In progress**: April–October done (from cache); November–March downloading |
- **Not started.** Models and evaluation.
