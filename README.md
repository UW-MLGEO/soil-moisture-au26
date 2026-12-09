# soil-moisture-au26

## environment

Clone the repository and set up the [Pixi](https://pixi.sh) environment:

```sh
git clone --recurse-submodules https://github.com/UW-MLGEO/soil-moisture-au26.git
cd soil-moisture-au26
pixi install
pixi shell
```

`pixi install` also installs this repository's package, `sm_drydown`, in editable mode
([pyproject.toml](pyproject.toml)), so scripts and tests import it directly. The locked environment
targets macOS ARM64 and Linux x86-64 (Hyak). Drydown detection and
fitting use [drydown-q](https://github.com/bbuchovecky/drydown-q), a git submodule at
`external/drydown-q` with its own pixi environment. Its branch `optional-dpet` lets
`prepare` run without dPET (PET missing; fitting uses `pet_default_mm_day`), to be
proposed upstream. This project gives drydown-q gridMET reference ET in place of dPET
(`PET_SOURCE=gridmet` in [config/hyak.env](config/hyak.env); `none` reproduces the no-PET baseline).

Run the offline suite and environment smoke test from the repository root:

```sh
pixi run test
pixi run smoke
```

The suite uses synthetic fixtures and mocked providers, without credentials or downloads.
It checks the ISMN acquisition (request identity, cache repair, archive extraction and
immutable uploads), the CHIRPS downloader (skipping verified files, retrying rate limits,
resuming transfers, rejecting incomplete files), the gridMET and MODIS writers, the SMAP L4 and
NLDAS readers, the ISMN station-ID match, the drydown windows and the station-equal metrics.
The smoke check imports the dependencies and every `sm_drydown` subpackage. drydown-q has its
own checks: `cd external/drydown-q && pixi run smoke`.

## repository layout

| Path | Contents |
| --- | --- |
| `src/sm_drydown/ingest/` | downloads and point reads: ISMN exports, CHIRPS, gridMET PET, MODIS (Earth Engine), Census state boundaries, ISMN station headers, SMAP L4 and NLDAS-2 Noah |
| `src/sm_drydown/prepare/` | numeric ISMN station IDs (`stations.py`) and the probe-guided drydown windows (`windows.py`) |
| `src/sm_drydown/models/` | baselines and correction models (to be added) |
| `src/sm_drydown/evaluate/` | station-equal metrics and the between/within-station split (`metrics.py`) |
| `src/sm_drydown/utils/` | data paths (`paths.py`), files and Kopah storage, HTTP, map drawing |
| `scripts/ingest/`, `scripts/prepare/` | command-line entry points, one per step; usage in each docstring |
| `scripts/hpc/` | Hyak (Klone) setup, Slurm job steps, Kopah upload example |
| `config/` | protocol parameters (`drydown_correction.json`), ISMN selection, spatial partitions, provenance, Hyak settings |
| `docs/` | [project summary](docs/project_summary.md) (direction and protocol), [literature reviews](docs/literature/), [course deliverables of the earlier q phase](docs/course/) |
| `tests/` | offline unit tests (`pixi run test`) and the smoke test |
| `output/` | git-ignored data and results (`SM_DRYDOWN_DATA` overrides the location) |

## uploading data to kopah

Clone [skypilot-hyak](https://github.com/gaia-hazlab/skypilot-hyak) separately and follow its setup.

Kopah Project storage is under `s3://gaia/ml4geo_sm_drydown/` and `s3://gaia/scratch/ml4geo_sm_drydown/`. Follow the [Kopah setup instructions](https://github.com/gaia-hazlab/skypilot-hyak/blob/main/docs/kopah.md) to configure access to these locations.

[scripts/hpc/upload_to_kopah.sh](scripts/hpc/upload_to_kopah.sh) is a minimal example for fetching HTTPS files into Kopah through Hyak. 
If you need to configure provider-specific authentication, use provider API calls or want a more robust pipeline (e.g. checksum validation, resuming partial downloads), you will probably want to write your own Python script instead.

```sh
cd /path/to/skypilot-hyak
ssh klone-login
pixi run ssh klone-login \
  'bash -s -- "https://provider.example/file.nc" "s3://gaia/scratch/ml4geo_sm_drydown/dataset/version/file.nc" "/tmp/provider-cache/file.nc"' \
  < /path/to/soil-moisture-au26/scripts/hpc/upload_to_kopah.sh
```

## drydown pipeline on Hyak

Goal: drydown-q's prepared probe tables (`sensors`, `station_day`: daily probe soil moisture with
ISMN flag masking, CHIRPS rain, gridMET PET, MODIS covariates, soil texture), the probe input of the
drydown windows below. drydown-q is a reimplementation of Morgan et al. 2025. The pipeline runs on
Hyak (Klone), next to the raw data. Raw inputs are mirrored to Kopah scratch (`s3://gaia/scratch/ml4geo_sm_drydown/`), and
results will be published under `s3://gaia/ml4geo_sm_drydown/`.

On a Klone login node, from a clone of this repository, run `bash scripts/hpc/setup_hyak.sh` once. It
installs pixi (without editing `~/.bashrc`) and both environments, then runs both test suites. Then
submit the steps of [scripts/hpc/hyak_job.sh](scripts/hpc/hyak_job.sh) in order with
`sbatch -p ckpt-all -A ckpt-ml4ml -J <step> <resources> scripts/hpc/hyak_job.sh <step>`. The resources
for each step are listed in the script's header. Settings (paths, Kopah prefixes, Earth Engine
project) are in [config/hyak.env](config/hyak.env). `ckpt-all` jobs can be preempted and are capped
at about 5 h; every step skips work that is already done and verified, so re-submitting resumes it.

| Step | Does |
| --- | --- |
| `stage-ismn` | copies the raw ISMN ZIPs from Kopah, checks their SHA-256 against acquisition provenance, and unpacks them into one archive folder |
| `fetch-chirps` | restores the CHIRPS mirror from Kopah, downloads missing years with [scripts/ingest/fetch_chirps.py](scripts/ingest/fetch_chirps.py) (resumed transfers, HTTP 429 retries, `SHA256SUMS` and `provenance.tsv`), and mirrors back |
| `prepare` | drydown-q `prepare`. Without CHIRPS and MODIS it stops after its ISMN step, which writes the station table `fetch-modis` needs; once both are in place it writes the `sensors` and `station_day` tables |
| `fetch-modis` | MODIS at each station's native pixel from Earth Engine with [scripts/ingest/fetch_modis_ee.py](scripts/ingest/fetch_modis_ee.py) (~1 min; needs `~/.config/earthengine/credentials`), in drydown-q's `appeears_dir` format, mirrored to Kopah |
| `fetch-pet` | daily gridMET reference ET at each station's cell from Earth Engine with [scripts/ingest/fetch_gridmet_pet.py](scripts/ingest/fetch_gridmet_pet.py), written as drydown-q's dPET files (`<year>_daily_pet.nc`, variable `pet`), mirrored to Kopah |
| `analyze` | drydown-q `analyze --run morgan2025`: events, fits, covariates (including AI₆₀), filters, bins and surfaces; then `publish-analyze` |
| `publish-analyze` | publishes drydown-q's `prepared/` tables (`sensors`, `station_day`; not `prepared/work`), `runs/<run>/` and the run's cache entries (every event, unfiltered, with its fits and `pass_<rule>` flags) to `s3://gaia/ml4geo_sm_drydown/drydown-q/<run>-pet_<source>/<run manifest hash>/` |
| Input and citation | Version / retrieval | License or rights | Access | Status |
| --- | --- | --- | --- | --- |
| ISMN soil moisture and in situ precipitation; [Dorigo et al. (2021)](https://doi.org/10.5194/hess-25-5749-2021), [network references](config/ismn_network_provenance.json) | CONUS, 14 networks, 2002-07-04 to 2025-12-31; exported 2026-11-04 with [scripts/ingest/pull_ismn.py](scripts/ingest/pull_ismn.py) | [ISMN terms](https://ismn.earth/terms-and-conditions): registered-user/organisation scientific use; no onward transfer of original data; cite contributing networks | Free ISMN account | 6,122 sensors at 1,388 stations |
| CHIRPS daily precipitation; [Funk et al. (2015)](https://doi.org/10.1038/sdata.2015.66) | v2.0 global daily 0.05°, 2002–2025, retrieved 2026-11-13 | [Provider public-domain waiver](https://www.chc.ucsb.edu/data/chirps) | Public HTTPS | complete (28.4 GB) |
| MODIS LAI; [Myneni et al. (2021)](https://doi.org/10.5067/MODIS/MOD15A2H.061) | MOD15A2H v6.1, 8-day, via Earth Engine, retrieved 2026-11-13 | [NASA mission-data CC0 default](https://science.data.nasa.gov/about/license) | Earth Engine project | complete |
| MODIS land cover; [Friedl and Sulla-Menashe (2022)](https://doi.org/10.5067/MODIS/MCD12Q1.061) | MCD12Q1 v6.1 IGBP, annual, via Earth Engine | NASA mission-data CC0 default | Earth Engine project | complete (2025 not yet published) |
| MODIS tree cover; [DiMiceli et al. (2022)](https://doi.org/10.5067/MODIS/MOD44B.061) | MOD44B v6.1, annual, via Earth Engine | NASA mission-data CC0 default | Earth Engine project | complete |
| Published drydowns and fitted labels; [Morgan et al. (2025)](https://doi.org/10.1038/s41559-025-02810-8) | [Pinned commit `ece5bbc5d741`](https://github.com/ecohydro/ismn-drydowns/tree/ece5bbc5d741526e7440aef21a903d94d7ffc2e8), cloned by the `prepare` step for drydown-q's reproduction checks | Repository GPLv3 coverage of the CSV is inferred; original-provider restrictions remain applicable | Public GitHub | |
| Reference evapotranspiration (drydown-q's PET); [gridMET](https://www.climatologylab.org/gridmet.html), [Abatzoglou (2013)](https://doi.org/10.1002/joc.3413) | `eto` (ASCE Penman–Monteith grass reference), daily, 1/24° CONUS, via [Earth Engine `IDAHO_EPSCOR/GRIDMET`](https://developers.google.com/earth-engine/datasets/catalog/IDAHO_EPSCOR_GRIDMET) | See the provider's terms | Earth Engine project | replaces dPET (Singer et al. 2021), which drydown-q was built for: same equation family, different forcing |

This project adds no synthetic observations or augmentation.

## product extracts and drydown windows

Daily SMAP L4 (SPL4SMGP v008) and NLDAS-2 Noah values at the ISMN stations come from
[scripts/ingest/extract_gridded_points.py](scripts/ingest/extract_gridded_points.py), in this repository's
environment (`src/sm_drydown/ingest/`; needs an Earthdata Login). The probe-guided drydown windows
(probe vs L4, each series in its own normalized units; the protocol is in
[the protocol in docs/project_summary.md](docs/project_summary.md#protocol), its parameters in
[config/drydown_correction.json](config/drydown_correction.json)) come from
[scripts/prepare/build_windows.py](scripts/prepare/build_windows.py). Each script's docstring lists its
inputs and outputs.

```sh
# drydown-q prepared probe tables (run 0e8d3040787f) from Kopah
aws --profile kopah --endpoint-url https://s3.kopah.uw.edu s3 sync \
  s3://gaia/ml4geo_sm_drydown/drydown-q/morgan2025-pet_gridmet/0e8d3040787f/prepared/ output/drydown_q_prepared/
# product extracts
pixi run python scripts/ingest/extract_gridded_points.py select --start 2015-04-01 --stop 2017-10-31 --months 4-10 \
  --out-dir output/gridded_points/2015-2017_apr-oct --stations-from output/gridded_points/2015-04-01_2025-12-31
pixi run python scripts/ingest/extract_gridded_points.py fetch --out-dir output/gridded_points/2015-2017_apr-oct \
  --cache-dir output/gridded_points/cache
pixi run python scripts/ingest/extract_gridded_points.py land-constants --out-dir output/gridded_points/2015-2017_apr-oct
# windows
pixi run python scripts/prepare/build_windows.py --points-dir output/gridded_points/2015-2017_apr-oct
```

Other ingest helpers: [scripts/ingest/fetch_us_states.py](scripts/ingest/fetch_us_states.py) (Census state
outlines for maps, checked against [config/us_states_boundary.json](config/us_states_boundary.json)) and
[scripts/ingest/fetch_ismn_elevation.py](scripts/ingest/fetch_ismn_elevation.py) (station elevations from the
ISMN file headers).

## AI readiness (earlier q phase)

The AI-readiness assessment of the earlier q-prediction corpus is kept with the other course
deliverables in [docs/course/](docs/course/README.md).

## AI use disclosure

We used Codex (GPT 6.1) to draft and revise data-acquisition, homogenization and inspection code, tests, documentation and rubric assessments. Claude (Opus 5.5) helped review acquisition and homogenization code to identify bugs. We provided datasets and processing policies, reviewed outputs and specified corrections for identified bugs. In December 2026, Claude (Opus 5.5) drafted the project outline, the self-contained SMAP L4/NLDAS readers, the drydown-window code, and the repository reorganization (package layout, removal of exploratory and q-phase code, documentation updates) for our review.

## earth science topics

Megan
- Satellite remote sensing of soil moisture.
- Spatiotemporal fusion of satellite and in situ obervations.
- Uncertainty propagation and calibration in environmental models.

Ben
- The role of plants and land-atmosphere feedbacks in terrestrial hydroclimate.
- Characterizing uncertainty in Earth system models.
- Global carbon cycle dynamics.

## license

This repository is licenced under the [MIT License](LICENSE) to make this code easy to reuse, modify and share.

## literature review

- Yu et al. (2025), [“Spatial Soil Moisture Prediction From In Situ Data Upscaled to Landsat Footprint: Assessing Area of Applicability of Machine Learning Models”](https://doi.org/10.1109/TGRS.2025.3565818), *IEEE TGRS*, 63. The study combines machine learning and spatiotemporal fusion to upscale in situ soil moisture to the Landsat footprint, showing that predictions within the models’ area of applicability have lower uncertainty.
- Lesinger & Tian (2025), [“Skillful subseasonal soil moisture drought forecasts with deep learning-dynamic models”](https://doi.org/10.1038/s41467-025-62761-3), *Nature Communications*, 16(1), 7461. This study develops a hybrid model combining a deep learning model with subseasonal forecasts from dynamical models to predict root-zone soil moisture. Compared to ECMWF and GEFS models, the hybrid model generally shows greater skill in predicting flash droughts at greater than two week lead times.
