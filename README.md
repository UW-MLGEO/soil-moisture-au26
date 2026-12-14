# soil-moisture-au26

Learned corrections of how SMAP L4 and NLDAS-2 Noah soil moisture dry down after rain, trained on ISMN probes.

## environment

```sh
git clone --recurse-submodules https://github.com/UW-MLGEO/soil-moisture-au26.git
cd soil-moisture-au26
pixi install          # also installs the package sm_drydown (src/) in editable mode
pixi run test         # offline unit tests: synthetic fixtures, mocked providers, no credentials or downloads
pixi run smoke        # imports the dependencies and every sm_drydown subpackage
```

The locked environment targets macOS ARM64 and Linux x86-64 (Hyak). Two more environments:

- `report` (Tectonic LaTeX): `pixi run -e report report` writes `output/report/report.pdf`; the first build downloads
  TeX packages. See [docs/report/README.md](docs/report/README.md).
- `cuda` (Linux x86-64 only): PyTorch 2.15.0 built for CUDA 13, for GPU training (`--device cuda`). It needs an
  NVIDIA driver for CUDA 13 and a GPU of compute capability 7.5 or higher; its first install downloads about 17 GB.

Drydown detection and fitting use [drydown-q](https://github.com/bbuchovecky/drydown-q), a submodule at
`external/drydown-q` with its own pixi environment (`cd external/drydown-q && pixi run smoke`).

## repository layout

| Path | Contents |
| --- | --- |
| `src/sm_drydown/` | the package: `ingest` (downloads and point reads), `prepare` (windows, inputs), `models`, `evaluate`, `utils` |
| `scripts/` | command-line entry points, one per step; each docstring gives its usage, inputs and outputs |
| `config/` | protocol parameters (`drydown_correction.json`), frozen station split (`split_assignment.csv`), window inputs (`features.json`), model configurations (`models/`), data provenance, Hyak settings (`hyak.env`) |
| `docs/` | [report](docs/report/), generated result tables, the tuning run record ([tuning_execution_plan.md](docs/tuning_execution_plan.md)), [literature](docs/literature/), [course deliverables](docs/course/) |
| `tests/` | unit tests and the smoke test |
| `output/` | git-ignored data and results (`SM_DRYDOWN_DATA` overrides the location) |

## data

| Input and citation | Version / retrieval | License or rights | Access |
| --- | --- | --- | --- |
| ISMN soil moisture and in situ precipitation; [Dorigo et al. (2021)](https://doi.org/10.5194/hess-25-5749-2021), [network references](config/ismn_network_provenance.json) | CONUS, 14 networks, 2002-07-04 to 2025-12-31; exported 2026-11-04 with [scripts/ingest/pull_ismn.py](scripts/ingest/pull_ismn.py) | [ISMN terms](https://ismn.earth/terms-and-conditions): scientific use; no onward transfer of original data; cite contributing networks | Free ISMN account |
| SMAP L4 surface and root-zone soil moisture; [SPL4SMGP v008](https://doi.org/10.5067/T5RUATAQREF8) | 3-hourly, 9 km; 2015-03-31 to 2025-12-31, retrieved 2026-12-09 | See the provider's terms | Earthdata Login |
| SMAP L4 land-model constants; [SPL4SMLM v008](https://doi.org/10.5067/PXQIBL2ALDZD) | static, retrieved 2026-12-08 | See the provider's terms | Earthdata Login |
| NLDAS-2 Noah 0–10 cm soil moisture and SWE; [NLDAS_NOAH0125_H v2.0](https://doi.org/10.5067/T4OW83T8EXDO) | hourly, 0.125°; 2015-01-01 to 2025-12-31 via Giovanni, last verified 2026-12-08 | See the provider's terms | Earthdata Login |
| CHIRPS daily precipitation; [Funk et al. (2015)](https://doi.org/10.1038/sdata.2015.66) | v2.0 global daily 0.05°, 2002–2025, retrieved 2026-11-13 | [Provider public-domain waiver](https://www.chc.ucsb.edu/data/chirps) | Public HTTPS |
| Reference ET (drydown-q's PET); [gridMET](https://www.climatologylab.org/gridmet.html), [Abatzoglou (2013)](https://doi.org/10.1002/joc.3413) | `eto`, daily, 1/24°, Earth Engine `IDAHO_EPSCOR/GRIDMET` | See the provider's terms | Earth Engine project |
| MODIS LAI, land cover and tree cover; [MOD15A2H](https://doi.org/10.5067/MODIS/MOD15A2H.061), [MCD12Q1](https://doi.org/10.5067/MODIS/MCD12Q1.061), [MOD44B](https://doi.org/10.5067/MODIS/MOD44B.061) | v6.1 via Earth Engine; LAI retrieved 2026-11-13 | [NASA mission-data CC0 default](https://science.data.nasa.gov/about/license) | Earth Engine project |
| GLDAS soil fractions; [Rodell et al. (2004)](https://doi.org/10.1175/BAMS-85-3-381), [Reynolds et al. (2000)](https://doi.org/10.1029/2000WR900130) | `GLDASp4_soilfraction_025d.nc4`, 0.25°, SHA-256 pinned in the script, retrieved 2026-12-09 | NASA scientific-data distribution policy | Public HTTPS |
| TerraClimate 1991–2020 climatology; [Abatzoglou et al. (2018)](https://doi.org/10.1038/sdata.2017.191) | monthly, ~4 km, Earth Engine `IDAHO_EPSCOR/TERRACLIMATE`, retrieved 2026-12-08 | See the provider's terms | Earth Engine project |
| Published drydowns; [Morgan et al. (2025)](https://doi.org/10.1038/s41559-025-02810-8) | [pinned commit `ece5bbc5d741`](https://github.com/ecohydro/ismn-drydowns/tree/ece5bbc5d741526e7440aef21a903d94d7ffc2e8), used by drydown-q's reproduction checks | Repository GPLv3 coverage inferred; provider restrictions remain | Public GitHub |

Retrieval records are in [config/source_provenance.json](config/source_provenance.json) and next to each download.
No synthetic observations or augmentation are added.

## reproducing the results

Run from the repository root. The reported models use the CHIRPS windows: day 0 follows a day with ≥ 10 mm of
CHIRPS rain, and a window ends before the next ≥ 2 mm day (5–30 days). Three datasets are trained and scored
separately: NLDAS surface, L4 surface and L4 root zone. Parameters are in
[config/drydown_correction.json](config/drydown_correction.json).

```sh
# 1. probe tables: drydown-q prepare on Klone (bash scripts/hpc/setup_hyak.sh once, then the steps of
#    scripts/hpc/hyak_job.sh in order, as its header lists), or the published tables from Kopah:
aws --profile kopah --endpoint-url https://s3.kopah.uw.edu s3 sync \
  s3://gaia/ml4geo_sm_drydown/drydown-q/morgan2025-pet_gridmet/0e8d3040787f/prepared/ output/drydown_q_prepared/

# 2. product values at the stations (Earthdata Login). NLDAS is fetched in two parts and merged
X=scripts/ingest/extract_gridded_points.py; P=output/gridded_points
pixi run python $X select --start 2015-04-01 --stop 2025-12-31 --out-dir $P/2015-04-01_2025-12-31 \
  --nldas-networks COSMOS --nldas-all-surface
pixi run python $X fetch --out-dir $P/2015-04-01_2025-12-31 --skip-l4 --nldas-workers 8
pixi run python $X select --start 2015-01-01 --stop 2015-03-31 --out-dir $P/2015-01-01_2015-03-31 \
  --stations-from $P/2015-04-01_2025-12-31
pixi run python $X fetch --out-dir $P/2015-01-01_2015-03-31 --skip-l4 --nldas-variables SoilM_0_10cm SWE
pixi run python $X select --start 2015-03-31 --stop 2025-12-31 --out-dir $P/2015-2025 \
  --stations-from $P/2015-04-01_2025-12-31
pixi run python $X fetch --out-dir $P/2015-2025 --cache-dir $P/cache --skip-nldas --l4-workers 16
pixi run python scripts/ingest/merge_points.py --product nldas --out-dir $P/2015-2025 \
  --parts $P/2015-01-01_2015-03-31 $P/2015-04-01_2025-12-31
pixi run python $X land-constants --out-dir $P/2015-2025

# 3. station covariates (TerraClimate needs `earthengine authenticate` and your own Cloud project)
pixi run python scripts/ingest/fetch_gldas_texture.py
pixi run python scripts/ingest/fetch_terraclimate.py --project <your Earth Engine Cloud project>

# 4. CHIRPS windows and window inputs
P=output/gridded_points/2015-2025
pixi run python scripts/prepare/build_windows.py --points-dir $P --product nldas --start 2015-01-01 --window-method rain_event
pixi run python scripts/prepare/build_windows.py --points-dir $P --product l4 --window-method rain_event
pixi run python scripts/prepare/build_features.py --points-dir $P --product nldas --windows-dir $P/windows/nldas_rainwin10e2
pixi run python scripts/prepare/build_features.py --points-dir $P --product l4 --windows-dir $P/windows/l4_rainwin10e2

# 5. tuned 5-fold spatial cross-validation, per dataset (nldas_surface, l4_surface, l4_rootzone); on Klone use
#    scripts/hpc/sync_to_klone.sh, sky_tune.yaml and fetch_from_klone.sh (docs/tuning_execution_plan.md)
pixi run python scripts/models/tune_cv.py --dataset l4_rootzone --cores 8
for R in output/models/2015-2025_nldas_rainwin10e2_cv \
         output/models/2015-2025_l4_rainwin10e2_cv_layer-surface output/models/2015-2025_l4_rainwin10e2_cv_layer-rootzone; do
  pixi run python scripts/evaluate/evaluate.py --run-dir $R --jobs 8
  pixi run python scripts/evaluate/interpret.py --run-dir $R
done
pixi run python scripts/evaluate/cv_summary.py > docs/tuning_cv_tables.md
pixi run python scripts/evaluate/cv_diagnostics.py > docs/tuning_cv_diagnostics.md
pixi run python scripts/evaluate/grid_tables.py > docs/tuning_grids.md
OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 pixi run python scripts/evaluate/time_models.py

# 6. final models on all training stations, per dataset (LSTMs on GPUs: scripts/hpc/sky_final_gpu.yaml)
pixi run python scripts/models/final_grids.py > config/final_grids.json
pixi run python scripts/models/tune_final.py --dataset l4_rootzone --cores 16
pixi run -e cuda python scripts/models/tune_final.py --dataset l4_rootzone --cores 8 --device cuda \
  --models sequence_lstm sequence_lstm_no_covariates
pixi run python scripts/evaluate/learning_curves.py --dataset l4_rootzone --models parametric_end_to_end
pixi run python scripts/evaluate/final_tuning_report.py > docs/final_tuning.md

# 7. held-out test regions, scored with the final models (no refit); repeat for the L4 run dirs with
#    --layers surface / rootzone
pixi run python scripts/models/train.py --windows-dir $P/windows/nldas_rainwin10e2 \
  --mode final_test --confirm-final-test --fitted-from output/models/2015-2025_nldas_rainwin10e2_final_fit \
  --models uncorrected climatology global_rescale boosting boosting_no_covariates parametric_end_to_end \
  sequence_lstm sequence_lstm_no_covariates
pixi run python scripts/evaluate/evaluate.py --run-dir output/models/2015-2025_nldas_rainwin10e2_final_test --jobs 8
pixi run python scripts/evaluate/interpret.py --run-dir output/models/2015-2025_nldas_rainwin10e2_final_test
pixi run python scripts/evaluate/test_summary.py > docs/test_results.md
# fit and predict time of the final models on Klone (report §4.5; scripts/hpc/sky_time_{cpu,gpu}.yaml), e.g.
pixi run python scripts/benchmark/time_final_models.py --dataset l4_rootzone --models boosting \
  parametric_end_to_end --out output/benchmarks/final_models/times.csv

# 8. RQ1 (probe vs product drying), from the CHIRPS windows plus probe- and product-guided windows (folders
#    windows/<product> and windows/<product>_productwin, each with its inputs and daily forcing)
for M in probe_decline:"" product_decline:_productwin; do
  pixi run python scripts/prepare/build_windows.py --points-dir $P --product nldas --start 2015-01-01 --window-method ${M%%:*}
  pixi run python scripts/prepare/build_windows.py --points-dir $P --product l4 --window-method ${M%%:*}
  for D in nldas l4; do
    pixi run python scripts/prepare/build_features.py --points-dir $P --product $D --windows-dir $P/windows/$D${M#*:}
  done
done
pixi run python scripts/evaluate/rq1.py --out-dir output/reports/2015-2025_rq1 --jobs 8

# 9. report figures
F=output/reports/2015-2025/figures
pixi run python scripts/evaluate/station_map.py --out $F/paper/F1_stations.png
pixi run python scripts/evaluate/model_diagrams.py --out-dir $F
pixi run python scripts/evaluate/learning_curve_figure.py --out $F/paper/learning_curves.png
pixi run python scripts/evaluate/test_skill_figure.py --out $F/paper/test_skill_groups.png
pixi run python scripts/evaluate/example_drydowns.py --out $F/example_drydowns.png   # slides: example test windows
pixi run python scripts/evaluate/example_drydowns.py --failures --out $F/example_drydowns_failures.png   # slides: high-RMSE corrections
pixi run python scripts/evaluate/covariate_figures.py --out-dir $F            # slides: RQ3 covariate gain + importance
pixi run python scripts/evaluate/split_figures.py --out-dir $F                 # slides: train/test climate + season mix, stations per cell
pixi run python scripts/evaluate/tau_aridity_figure.py --out $F/test_tau_aridity.png      # slides: test drydown timescale by aridity
pixi run python scripts/evaluate/test_tau_table.py                              # report: drydown timescale before/after correction, test regions (Table tab:testtau)
pixi run python scripts/benchmark/lstm/compute_table.py > docs/compute_table.md   # timings from scripts/benchmark/lstm/ on Klone
```

## license

This repository is licenced under the [MIT License](LICENSE) to make this code easy to reuse, modify and share.

## AI use disclosure

We used Codex (GPT 6.1) to draft and revise data-acquisition, homogenization and inspection code, tests, documentation and rubric assessments. Claude (Opus 5.5) helped review acquisition and homogenization code to identify bugs. We provided datasets and processing policies, reviewed outputs and specified corrections for identified bugs. Claude (Opus 5.5) drafted the project outline, the self-contained SMAP L4/NLDAS readers, the drydown-window code, and the repository reorganization for our review.

## earth science topics

Megan
- Satellite remote sensing of soil moisture.
- Spatiotemporal fusion of satellite and in situ obervations.
- Uncertainty propagation and calibration in environmental models.

Ben
- The role of plants and land-atmosphere feedbacks in terrestrial hydroclimate.
- Characterizing uncertainty in Earth system models.
- Global carbon cycle dynamics.

## literature review

- Yu et al. (2025), [“Spatial Soil Moisture Prediction From In Situ Data Upscaled to Landsat Footprint: Assessing Area of Applicability of Machine Learning Models”](https://doi.org/10.1109/TGRS.2025.3565818), *IEEE TGRS*, 63. The study combines machine learning and spatiotemporal fusion to upscale in situ soil moisture to the Landsat footprint, showing that predictions within the models’ area of applicability have lower uncertainty.
- Lesinger & Tian (2025), [“Skillful subseasonal soil moisture drought forecasts with deep learning-dynamic models”](https://doi.org/10.1038/s41467-025-62761-3), *Nature Communications*, 16(1), 7461. This study develops a hybrid model combining a deep learning model with subseasonal forecasts from dynamical models to predict root-zone soil moisture. Compared to ECMWF and GEFS models, the hybrid model generally shows greater skill in predicting flash droughts at greater than two week lead times.
