# Tuned CV results on the CHIRPS windows (for review, 2026-12-11)

Spatial-block cross-validation over the `train_cv` stations, 5 outer folds, hyperparameters tuned inside each
training fold with the grid-edge rule (at most 2 extension rounds; docs/tuning_execution_plan.md). **The held-out
test regions have not been scored.** Full tables, with every interval, the importance rankings and the settings
chosen per fold: [tuning_cv_tables.md](tuning_cv_tables.md).

Regenerate:

    bash scripts/hpc/fetch_from_klone.sh            # the three tuned runs, into output/models/
    pixi run python scripts/evaluate/evaluate.py --run-dir output/models/<run> --jobs 8
    pixi run python scripts/evaluate/interpret.py --run-dir output/models/<run>
    pixi run python scripts/evaluate/cv_summary.py > docs/tuning_cv_tables.md

Conventions:
- **Skill** is 1 − RMSE_model / RMSE_ref of the probe's Δs(t), in normalized units, cell-equal.
- **Intervals** are 95%, paired. The first resamples product cells; the second (written *block*) resamples
  the 300 km CV blocks (75–80 per dataset). The block intervals are the wider and more honest ones, because
  neighbouring cells share errors.
- **Drydown-timescale error** is the cell-equal median of τ_model − τ_probe, in days. It is computed on
  windows where the probe's exponential fit is valid: 60–63% of windows (NLDAS 16,011; L4 surface 13,819; L4
  root zone 7,026). A negative value means the model's drydown timescale is too short.

| Dataset | Cells | Stations | Windows | Run |
|---|---|---|---|---|
| NLDAS (surface) | 604 | 753 | 26,646 | `output/models/2015-2025_nldas_rainwin10e2_cv` |
| L4 surface | 626 | 738 | 22,614 | `output/models/2015-2025_l4_rainwin10e2_cv_layer-surface` |
| L4 root zone | 507 | 548 | 11,213 | `output/models/2015-2025_l4_rainwin10e2_cv_layer-rootzone` |

## 1. Skill against the uncorrected product (RQ2)

Value and block interval:

| Model | NLDAS | L4 surface | L4 root zone |
|---|---|---|---|
| Climatology (pooled) | −0.069 [−0.114, −0.028] | 0.270 [0.189, 0.328] | −0.011 [−0.099, 0.062] |
| Global rescale | 0.063 [0.045, 0.083] | 0.327 [0.261, 0.372] | 0.110 [0.059, 0.149] |
| Parametric end-to-end | 0.058 [0.025, 0.096] | 0.362 [0.300, 0.410] | 0.118 [0.049, 0.178] |
| Boosting | 0.119 [0.096, 0.148] | 0.379 [0.321, 0.424] | **0.160** [0.104, 0.210] |
| LSTM | **0.131** [0.107, 0.162] | **0.399** [0.342, 0.441] | 0.158 [0.100, 0.206] |

- **Every learned model beats the uncorrected product on all three datasets.** The block intervals exclude
  zero.
- **How hard the product is to correct differs by dataset.**
  - L4 surface leaves the most room: even the pooled climatology beats it by 0.27.
  - On NLDAS and the L4 root zone, the pooled climatology is no better than the product.
- **Against the pooled climatology** (the second primary reference), boosting and the LSTM have skill:
  - NLDAS: 0.176 and 0.187;
  - L4 surface: 0.150 and 0.177;
  - L4 root zone: 0.169 and 0.167.
  - All their block intervals are above zero.

## 2. Model against model

Skill of the row model against the column model (block interval):

| Comparison | NLDAS | L4 surface | L4 root zone |
|---|---|---|---|
| Boosting vs global rescale | 0.060 [0.047, 0.074] | 0.078 [0.061, 0.098] | 0.056 [0.032, 0.078] |
| LSTM vs global rescale | 0.072 [0.058, 0.090] | 0.108 [0.093, 0.124] | 0.054 [0.030, 0.075] |
| Parametric e2e vs global rescale | −0.006 [−0.032, 0.020] | 0.053 [0.032, 0.076] | 0.009 [−0.028, 0.041] |
| LSTM vs boosting | 0.013 [0.004, 0.023] | 0.032 [0.023, 0.040] | −0.003 [−0.018, 0.009] |
| Boosting vs parametric e2e | 0.065 [0.043, 0.087] | 0.027 [0.013, 0.039] | 0.047 [0.029, 0.071] |

- **Boosting and the LSTM beat the global linear rescale on every dataset.**
- **The physics-constrained end-to-end model** beats the rescale only on L4 surface. On NLDAS and the root
  zone its block interval spans zero.
- **The LSTM is slightly better than boosting** on the two surface datasets (by 0.013 and 0.032). There is no
  difference in the root zone.

## 3. RQ3: what the covariates add to boosting

Skill of boosting against the same model without covariates (product trajectory only), with cell and block
intervals:

| NLDAS | L4 surface | L4 root zone |
|---|---|---|
| 0.040 [0.033, 0.048] / [0.030, 0.050] | 0.050 [0.041, 0.059] / [0.035, 0.063] | 0.037 [0.026, 0.046] / [0.019, 0.052] |

**Covariates add a small, consistent gain** of about 4–5% lower RMSE.

**Permutation importance** (RMSE rise when the group is permuted, mean over folds):
- Boosting and the LSTM on the surface datasets:
  - PET ranks highest or close to it: 4.3–7.0%.
  - CHIRPS rain before day 0: 1.6–7.9% (smallest for NLDAS boosting).
  - The product trajectory matters to the LSTM: 5.3–5.7%.
  - Vegetation and soil add 0.5–2.4%.
- Boosting in the root zone: aridity ranks first (4.7%), then PET (2.9%).
- The end-to-end parametric model leans most on the product trajectory: 12–18%.

## 4. By aridity class and season

Skill of boosting and the LSTM against the uncorrected product (cell interval; every group has ≥ 10 cells):

| Group | NLDAS boosting / LSTM | L4 surface boosting / LSTM | L4 root zone boosting / LSTM |
|---|---|---|---|
| Humid | 0.180 / 0.193 | 0.270 / 0.287 | 0.032 / 0.019 [−0.003, 0.040] |
| Dry subhumid | 0.121 / 0.130 | 0.431 / 0.451 | 0.144 / 0.167 |
| Semi-arid | 0.074 / 0.079 | 0.438 / 0.454 | 0.273 / 0.269 |
| Arid (24–30 cells) | −0.040 [−0.137, 0.044] / 0.008 [−0.053, 0.069] | 0.362 / 0.420 | 0.146 / 0.157 |
| DJF | 0.211 / 0.206 | 0.164 / 0.171 | 0.006 [−0.082, 0.084] / −0.013 [−0.105, 0.066] |
| MAM | 0.201 / 0.212 | 0.332 / 0.345 | 0.126 / 0.116 |
| JJA | 0.078 / 0.093 | 0.380 / 0.400 | 0.176 / 0.181 |
| SON | 0.131 / 0.135 | 0.399 / 0.417 | 0.176 / 0.154 |

Intervals are shown only where they reach zero; every other group's interval is above zero.

- **NLDAS:** skill falls from Humid to Arid, and in the Arid class it is indistinguishable from zero. It is
  lowest in summer (JJA).
- **L4 surface:** skill is positive in every group, and lowest in the Humid class and in winter.
- **L4 root zone:** skill is near zero in the Humid class and in winter, and highest in the Semi-arid class.
- The Arid class has only 24–30 cells, so its intervals are wide.

## 5. Drydown-timescale error (secondary metric)

Cell-equal median, valid fits, in days (block interval):

| Model | NLDAS | L4 surface | L4 root zone |
|---|---|---|---|
| Uncorrected | −3.03 [−3.80, −2.44] | −4.78 [−5.86, −3.31] | −3.05 [−4.04, −1.53] |
| Climatology (pooled) | +2.12 [0.53, 4.04] | +3.28 [1.70, 6.05] | +22.29 [18.03, 32.37] |
| Global rescale | −2.80 [−3.45, −2.12] | −3.52 [−4.30, −2.52] | −0.39 [−2.10, 1.24] |
| Parametric e2e | +2.27 [1.01, 4.85] | +2.19 [0.86, 4.04] | +9.24 [7.44, 11.05] |
| Boosting | −0.69 [−1.13, −0.23] | −1.90 [−2.52, −1.32] | −2.22 [−3.24, −1.26] |
| LSTM | +2.73 [1.69, 3.48] | +1.79 [1.17, 2.31] | +4.05 [2.39, 5.89] |

- **The uncorrected products' drydown timescales are 3–5 days too short** on all three datasets.
- **Boosting shortens that gap but stays too short.** It is the closest on the surface datasets.
- **The LSTM overshoots by about 2–4 days.**
- **In the root zone:**
  - The global rescale has the smallest timescale error (−0.4 days), although its RMSE skill is lower.
  - The pooled climatology's average trajectory has very little curvature, so its fitted timescale is very
    long (+22 days).
  - The end-to-end model's error is +9 days.
- **Fit shares, on windows where the probe's fit is valid:**
  - 2–13% of model fits fail. The uncorrected product fails most often, at 13% on L4 surface.
  - 3–35% of fits are invalid, for example R² < 0.7.
  - The all-fits results are close to the valid-fits results (see the tables file).

## 6. Tuning record

- **Compute:**
  - L4 root zone and surface finished on 2026-12-11 at 05:28Z and 06:09Z.
  - NLDAS finished at 12:23Z, after its LSTM's last extension round was rerun. That round took about 3.5 h
    per fold.
- **Edges still open after the second extension round** (`grid_edges.json` in each run):
  - NLDAS: LSTM learning rate at the low edge (3e-5).
  - L4 surface: boosting max_leaf_nodes high (31); LSTM learning rate low.
  - L4 root zone: boosting without covariates learning rate high; end-to-end learning rate low; LSTM hidden
    size high (128) and epochs low (20).
- **Spread of chosen settings:** across folds, the LSTM's chosen settings vary widely. On NLDAS, for
  example, they run from 20 to 160 epochs and from hidden size 32 to 128. This suggests the inner scores are
  close across these settings; I have not checked that in `tuning.csv`.
- **Not reported, run as explored references:** persistence, the global rescale with a term in t, and the soil
  water index (root zone). Their scores are in each run's `metrics.csv`.

## Points for review

1. **Whether to report the unresolved grid edges as they stand.** The protocol allows 2 extension rounds,
   and the LSTM's learning rate still sits at its low edge on two datasets.
2. **The NLDAS Arid class and the root-zone Humid class and winter.** Here the learned models are no better
   than the uncorrected product.
3. **Whether to include the drydown-timescale results.** On that metric the ranking differs from RMSE:
   - boosting's timescales stay too short;
   - the LSTM's are too long;
   - the global rescale is closest in the root zone.
4. **Next step:** the held-out test regions, scored only after your review.
