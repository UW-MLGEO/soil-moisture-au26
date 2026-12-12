# Execution plan: tuned cross-validation on the CHIRPS windows (Hyak, SkyPilot)

Status: approved 2026-12-10. Decided with the user that day:

- Klone CPU nodes only, no GPUs.
- Partition `ckpt-all` with account `ckpt-ml4ml`.
- A local SkyPilot API server; the remote CloudBank endpoint is logged out.
- One 3-node task, with outer folds in parallel within each node (run as three single-node jobs instead; see
  "As run").
- LSTM epochs [80, 160] in the grid.

Built: `scripts/models/tune_cv.py`; `train.py --folds/--grid/--known-scores`; `scripts/hpc/{sync_to_klone.sh, fetch_from_klone.sh, tune_job.sh, sky_tune.yaml}`. The held-out test regions are not touched: every
run below is `--mode cv` over the `train_cv` stations.

**As run (2026-12-10/11 UTC), where it differs from the plan below:**

- **One single-node job per dataset**, not one 3-node task. The 3-node request waited 30+ min for three free
  ckpt-all nodes and was cancelled. Clusters `smdd-nldas`, `smdd-l4s` and `smdd-l4rz` each have 40 CPUs, 64 GB and a
  4 h limit. Each runs 5 outer-fold processes at once with 8 grid workers each.
- **Pilot** (`PILOT=1`, root zone, fixed settings, 8 CPUs): tests and smoke passed on the node, and the predictions
  matched the local fixed-settings run. The driver reproduces the earlier single-process runs; the LSTM is the
  exception, because its epochs changed.
- **The LSTM was about 2× slower than estimated:** 3,318 s per fold for the root zone at 3 workers. The first
  16-CPU jobs could not finish within their limit, so the driver was changed:
  - **Per-model saving:** each fold runs the baselines in one `train.py` call, then each tuned model in its own
    `--update` call. A job stopped at its time limit or preempted loses at most the model in progress, and a
    relaunch skips what is done.
  - **Known-score caching:** an extension round reuses the inner-fold scores of combinations already fitted in an
    earlier round, through `train.py --known-scores <part>/tuning.csv`. The inner splits are seeded, so this gives
    the same scores as refitting them; `tests/test_tune_cv.py` checks both. Only the new combinations are fitted.
    `tuning.csv` marks reused rows `cached=True`.
- **Relaunching:** to resume or to pick up new code on a cluster that is up, use `sky cancel <cluster> <job>`,
  sync, then `sky exec <cluster> scripts/hpc/sky_tune.yaml --num-nodes 1 --env DATASET=<dataset> -d`. This
  avoids a new allocation and SkyPilot's runtime setup.
- **SkyPilot runtime setup** took 10–16 s on most nodes and 7–17 min on two (n3111, n3039), with
  `UV_PYTHON_INSTALL_DIR` set in the Klone `~/.bashrc`. SkyPilot sets `HOME` to `~/.sky_clusters/<cluster>` and
  exports `OMP_NUM_THREADS=1`, so `tune_job.sh` finds pixi through the real home (`getent passwd`) and counts
  cores with `env -u OMP_NUM_THREADS nproc`.
- **Completion.** L4 root zone and L4 surface finished on 2026-12-11 at 05:28Z and 06:09Z. NLDAS finished at
  12:23Z, after the LSTM's last extension round was rerun (user, 2026-12-11: complete the search as planned):
  - The first NLDAS job (44034841) ran its LSTM round 2 for 1 h 47 min without a fold finishing. The node
    was oversubscribed: load ~70 on 40 cores, from 40 grid workers plus SkyPilot status processes left by
    queries that had hung. That job was cancelled at 08:29Z, close to its 4 h limit.
  - The resume (job 44039578, from 08:35Z) used `--env TUNE_CORES=30`, which gives 6 grid workers per fold
    (`tune_job.sh`). Load stayed ~30. The LSTM round took 3 h 32–48 min per fold, and the job's total
    elapsed time was 3 h 50 min.
  - Progress was checked only by reading the log on the login node (`squeue`, `grep` on `$TUNE_BASE/logs`),
    never through SkyPilot.
  - The NLDAS LSTM is about 3.6× slower per round than L4 surface, with the same grids.
- **Unresolved grid edges after the last round:**
  - NLDAS: `sequence_lstm` lr low.
  - L4 surface: `boosting` max_leaf_nodes high; `sequence_lstm` lr low.
  - L4 root zone: `boosting_no_covariates` learning_rate high; `parametric_end_to_end` lr low; `sequence_lstm`
    hidden high and epochs low.
  - These are recorded in each run's `grid_edges.json`.
- **Scoring:** `scripts/evaluate/evaluate.py --run-dir <run> --jobs 8` (CV only), then
  `scripts/evaluate/interpret.py --run-dir <run>`.

## 1. What runs

Three runs, one per dataset, all on the CHIRPS windows (`*_rainwin10e2`, protocol P1):

| Run | Windows | Windows (cells) | Output dir |
|---|---|---|---|
| NLDAS surface | `windows/nldas_rainwin10e2` | 26,646 (604) | `output/models/2015-2025_nldas_rainwin10e2_cv` |
| L4 surface | `windows/l4_rainwin10e2 --layers surface` | 22,614 (626) | `output/models/2015-2025_l4_rainwin10e2_cv_layer-surface` |
| L4 root zone | `windows/l4_rainwin10e2 --layers rootzone` | 11,213 (507) | `output/models/2015-2025_l4_rainwin10e2_cv_layer-rootzone` |

Models in each run:

- **Baselines** (no tuning): persistence, climatology, uncorrected, global_rescale, global_rescale_t; swi for the
  root zone.
- **Reported models** (tuned): boosting, parametric_end_to_end, sequence_lstm (80 epochs).
- **RQ3 only** (tuned, reported only in answering RQ3): boosting_no_covariates.
- **Not run:** parametric_two_stage and parametric_two_stage_valid. The report notes them from the fixed-settings
  runs. Also not run: boosting_dayrain, the temporal check, and site_climatology.

Tuning is the existing `GridSearch`. Each of the 5 outer folds scores every grid combination on 3 inner folds of
whole spatial blocks, then refits the best combination on the whole training set. Grids are as in `config/models/`:

| Model | Grid | Inner fits per outer fold |
|---|---|---|
| boosting, boosting_no_covariates | learning_rate 0.01–0.1 (4) × max_leaf_nodes 15/31 × min_samples_leaf 20/100 | 48 |
| parametric_end_to_end | lr 0.001/0.003/0.01 × hidden 32/64 | 18 |
| sequence_lstm | lr 0.0003/0.001/0.003 × hidden 32/64 × epochs 80/160 | 36 |

## 2. Exploring past a grid edge (automatic, inside each job)

This rule makes "explore more values if training points there" happen while you are offline.

- **Trigger:** after a model's tuning, a parameter's chosen value sits at the same lowest or highest grid value in
  ≥ 3 of the 5 outer folds. For two-value grids the threshold is 4 of 5, since a 3–2 split carries no signal.
- **Extension:** add one value past that edge: edge × (edge / its neighbour), rounded to 1, 2, 3 or 5 × 10^k for
  real values and to an integer for integer values. For example:

  | Parameter | Below the grid | Above the grid |
  |---|---|---|
  | boosting learning_rate | 0.005 | 0.2 |
  | end-to-end lr | 0.0003 | 0.03 |
  | LSTM lr | 0.0001 | 0.01 |
  | hidden | 16 | 128 |
  | max_leaf_nodes | 7 | 64 |
  | min_samples_leaf | 4 | 500 |
  | LSTM epochs | 40 | 320 |

  Then retune that model alone (`--update --models <model>`) with the extended grid.
- **Limit:** at most 2 extension rounds per model. A value still at the edge after round 2 is reported as such.
- **Record:** every round is recorded in the run's `manifest.json` (grid used, chosen values per fold) and in
  `grid_edges.json`. The final grid is written back to `config/models/<model>.json` with a `grid_status` note, only
  after you review it.

**LSTM epochs** (approved): the base is 80, and `epochs: [80, 160]` is in the grid, so the inner folds decide; the
edge rule extends to 320 if 160 wins.

## 3. Code changes needed before launch (local, then `pixi run test` and `pixi run smoke`)

1. `train.py --grid <model>=<json>`: override a model's grid for one run, recorded in the manifest. The config
   files stay as they are.
2. `scripts/models/tune_cv.py`, the driver for one dataset:
   - runs `train.py --mode cv` with the model list above;
   - applies the edge rule (§2);
   - resumes at model granularity, skipping models already in the run's manifest with the same grid, so a
     preempted job can be relaunched safely;
   - refuses any mode other than `cv`.
3. `scripts/hpc/sky_tune.yaml`, the SkyPilot task (§5); `scripts/hpc/sync_to_klone.sh` and
   `scripts/hpc/fetch_from_klone.sh` (§6).
4. `config/drydown_correction.json`: `window.method` becomes `rain_event`; status notes on the comparison window
   sets and the temporal check; a `models` block with the lineup. Tests that assume the old default method
   (`tests/test_windows.py`) are updated.
5. Tests:
   - edge detection: values at the low edge, at the high edge, or interior, in 2 vs 3 folds;
   - grid override: it is applied, and it is recorded in the manifest;
   - resume: the driver skips a model that is done.
6. README: the tuning commands.

## 4. Compute and parallelism

Measured locally (tuned, `--jobs 4`, ~11k probe-guided windows): the whole lineup took 12–17 min per dataset, and the
LSTM was the longest step (4–6 min). The CHIRPS windows are about 2× as many and the LSTM epochs double, so a run is
roughly 1 h at 4 workers.

- **Plan (approved):** one SkyPilot task with 3 nodes, 32 CPUs and 64 GB each; node rank 0, 1, 2 runs NLDAS surface,
  L4 surface, L4 root zone. On each node `tune_cv.py` runs the 5 outer folds as 5 `train.py --folds k` processes at
  once, each with 6 grid workers, and merges them. Each run should take about 15–30 min, even with one edge
  round.
- **Environment:** the pixi environment is installed per node in node-local `/tmp` at job start, not on GPFS.
- **Limits:** a 3 h Slurm time limit per job. About 3 × 32 × 3 = 288 core-hours at most; the expected use is under 50.
- **Results:** results are deterministic for a given worker count. Inner fits run one thread each; the refit
  thread count is fixed in the task, with `OMP_NUM_THREADS` and torch threads set explicitly.

Splitting folds or models across more nodes is not worth it at this size. If the runs prove slower than estimated,
the driver can take `--models` so each model gets its own node, with a separate output dir per model and a merge
step.

## 5. SkyPilot on Hyak

Findings so far:

- skypilot-hyak is cloned at `../skypilot-hyak`, with its pixi environment and `sky` 0.14.
- `~/.ssh/hyak.conf` (from its setup script) shares one Duo login with SkyPilot for 24 h.
- `~/.slurm/config` lists klone and tillicum.
- `~/.sky/config.yaml` sets the klone sbatch account `cse` and an `api_server.endpoint` on a remote CloudBank
  server.

Checks before launch (each needs a live `ssh klone-login`, which only you can open because of Duo):

1. **API server.** The skypilot-hyak setup assumes a local API server, which reuses the laptop's Duo socket. With
   the remote endpoint set, `sky` commands run on the CloudBank server, which cannot use that socket. Check with
   `pixi run sky api info` and `pixi run sky check slurm`. If Slurm is not enabled there, use a local API server
   for this work: `sky api login -e http://127.0.0.1:46580`, or comment out the endpoint.
2. **Account and partition** (`hyakalloc` on the login node). Prefer a partition your group owns: no preemption,
   with a time limit set per job. Otherwise use `ckpt-all`, as `scripts/hpc/hyak_job.sh` does. ckpt-all is
   preemptible and capped at about 5 h; jobs this short are rarely preempted, and the driver resumes (§3).
   **Resolved 2026-12-10:** `ckpt-all` with `ckpt-ml4ml`. hyakalloc shows no CPU partition of the user's own: cse
   has gpu-a100 and gpu-l40s, and ml4ml has gpu-rtx6k. The SkyPilot API server is now local: the CloudBank endpoint
   was unreachable and was logged out with the user's approval, and `sky check slurm` enables klone.
3. **Klone `~/.bashrc`:** `export UV_PYTHON_INSTALL_DIR=/tmp/uv-python-$USER`. Without it, SkyPilot's runtime
   setup can take 10+ minutes on GPFS (skypilot-hyak `docs/remote-paths.md`).
4. **pixi on Klone:** `scripts/hpc/setup_hyak.sh` installs it and this repo's environment. Only this repo's
   environment is needed; drydown-q is not used in training.

The task (`scripts/hpc/sky_tune.yaml`, one launch per dataset):

```yaml
resources:
  infra: slurm/klone/<partition from check 2>
  cpus: 32
  memory: 64
envs:
  DATASET: nldas_surface          # or l4_surface, l4_rootzone
config:
  slurm:
    sbatch_options: {account: <from check 2>, time: "3:00:00"}
run: |
  export OMP_NUM_THREADS=1
  cd /gscratch/scrubbed/$USER/sm-drydown/repo
  SM_DRYDOWN_DATA=/gscratch/scrubbed/$USER/sm-drydown/output \
    pixi run python scripts/models/tune_cv.py --dataset $DATASET --jobs 32
```

- There is no SkyPilot `workdir:` sync. The repo and the pixi environment live on scratch, installed once from the
  login node, because many small files on GPFS from a compute node are very slow.
- Launch detached: `pixi run sky launch -c smdd-<dataset> scripts/hpc/sky_tune.yaml --env DATASET=<dataset> -d -y`.
- Once submitted, a Slurm job runs whether or not the laptop is connected; only log streaming and status polling
  stop. On Slurm, SkyPilot cannot stop an idle node by itself, so the run ends with `scancel $SLURM_JOB_ID` to free
  the node right away. I verify this in the pilot; otherwise the node is held until its time limit, and
  `sky down smdd-<dataset>` cleans up afterwards.

## 6. Data movement (no Kopah)

- **To Klone** (`scripts/hpc/sync_to_klone.sh`, rsync over the `klone-login` connection):
  - the working tree, without `output/`, `.pixi/`, `.git/` and `external/`, to
    `/gscratch/scrubbed/$USER/sm-drydown/repo/`. The code is uncommitted, so it is copied, not cloned. The
    manifest records the local `git rev-parse HEAD` plus `git status --short` at sync time.
  - `output/gridded_points/2015-2025/windows/{nldas,l4}_rainwin10e2/` (114 MB) to
    `/gscratch/scrubbed/$USER/sm-drydown/output/gridded_points/2015-2025/windows/`. Checksums are compared after
    the copy.
- **Back** (`scripts/hpc/fetch_from_klone.sh`): the three run dirs to `output/models/`. They hold predictions,
  manifests, `tuning.csv`, `grid_edges.json`, `fitted/` and logs.
- **Records:**
  - `../DATA_INVENTORY.md` gets the Hyak scratch copy (temporary; `/gscratch/scrubbed` is purged after
    inactivity) and the three local run dirs.
  - Nothing goes to Kopah, and nothing local is deleted.

## 7. Order of work

1. **You:** review this plan, then answer the open items: the LSTM epochs grid (§2) and the account/partition
   (§5, check 2).
2. **Me:**
   - make the §3 changes;
   - run `pixi run test` and `pixi run smoke`;
   - update `config/drydown_correction.json`.
3. **You:** `ssh klone-login` (Duo; the connection lasts 24 h).
4. **Me:**
   - run the §5 checks;
   - sync code and data;
   - `pixi install --locked` on the login node.
5. **Pilot** (one 30 min job on the root zone, the smallest run):
   - `pixi run test`, `pixi run smoke`, then `tune_cv.py --no-tune`;
   - compare against the local fixed-settings run: the baselines and boosting must match exactly, and the neural
     models within 1e-5;
   - confirm the timings and the end-of-job `scancel`.
6. **Launch** the three runs, detached. You can go offline from here.
7. **Monitor** (whenever a session is live):
   - `pixi run sky queue` / `sky logs smdd-<dataset>`;
   - each run's `progress.log` on scratch;
   - `squeue -u $USER` on the login node.
   - A preempted or failed job is relaunched with the same command, and resumes.
8. **Retrieve and check locally:**
   - fetch the run dirs;
   - `scripts/evaluate/evaluate.py` on the CV runs only;
   - read `grid_edges.json`;
   - compare against the fixed-settings runs;
   - update `../DATA_INVENTORY.md`;
   - send the results, the lineup and the two-stage note to the report agent.
9. **Stop:** no held-out evaluation until you say so.

## 8. What could go wrong

| Risk | Handling |
|---|---|
| The Duo connection expires mid-run | Jobs keep running; reconnect only to monitor or fetch results |
| ckpt-all preemption | The driver resumes at model granularity; relaunch with the same command |
| Slow GPFS environment startup | The environment is installed once on scratch; `UV_PYTHON_INSTALL_DIR` on `/tmp` |
| The scratch purge | Fetch results as soon as the runs finish; the windows can be synced again from local |
| Results differ from the laptop | The pilot comparison (step 5) catches it before the full launch |
| The grid keeps moving after 2 rounds | Stop and report the edge; no open-ended search |

## 9. LSTM ablation (stopped by the user 2026-12-11 ~17:58Z, incomplete)

Stopped at the user's request, pending new instructions: the local Mac GPU run and the three Klone clusters (`sky down`, no jobs left). Locally only the root zone's first round of all three ablation models finished (in the `_lstm-ablation` copies; its first grid extension had started); L4 surface and NLDAS did not start. The Klone runs hold partial ablation parts in place; `tune_cv.py` resumes from them if relaunched.

**As run.** Locally on the Apple M3 GPU (user, 2026-12-11), with the GPU loop of `sm_drydown.models.neural`
(`train.py --device`). The loop keeps the same batches, loss and optimizer. It keeps the data on the GPU, cuts
each batch to its longest window, drops packing (the forward LSTM never sees the padded tail) and syncs once per
epoch. The CPU loop is unchanged.

On real NLDAS fold-1 tensors (4,000 training windows, 2,000 held out), checked against the CPU loop:

| Fit | Max prediction difference from CPU | Held-out RMSE | Repeat run on the GPU | Time, CPU → GPU |
|---|---|---|---|---|
| hidden 64, 80 epochs | 1.8e-7 | identical (0.140135) | bitwise identical | 28 s → 7.7 s |
| hidden 128, 20 epochs | 1.2e-7 | identical | bitwise identical | 16.4 s → 2.2 s |

The models are added to copies of the three runs (`<run>_lstm-ablation`; the scored originals are unchanged),
one dataset at a time (L4 root zone, L4 surface, NLDAS):

    pixi run python scripts/models/tune_cv.py --dataset l4_rootzone \
        --out-dir output/models/2015-2025_l4_rainwin10e2_cv_layer-rootzone_lstm-ablation --cores 5 --device mps \
        --extra-models sequence_lstm_no_covariates sequence_lstm_no_daily_forcing sequence_lstm_daily_forcing_only

The full LSTM it is compared with was trained on Klone CPUs. Given the check above, the device difference is far
below the skill differences being compared.

**Also on Klone (user, 2026-12-11 ~17:40Z).** The same ablations run on Klone CPUs as prepared below, while the
local runs continue. Setup:
- the code synced at 17:35Z; the lockfile is identical to the tuning runs';
- three single-node clusters `smdd-abl-{nldas,l4s,l4rz}` on ckpt-all;
- `TUNE_CORES=30` and `TUNE_EXTRA_MODELS` as below.

These add the models to the Klone copies of the runs (the CPU training loop, unchanged). The local GPU runs and
the Klone CPU runs can then be compared directly.

The plan as prepared (Klone CPUs) follows.

RQ3 asks what the covariates add. For boosting the answer comes from `boosting_no_covariates`; these configs ask the
same of the LSTM, and split its covariates into the window-level ones and the daily rain and PET series. Each
differs from `sequence_lstm` only in its inputs (checked by `tests/test_core_models.py`, `test_ablation_configs`):

| Config | Window inputs (groups) | Daily series |
|---|---|---|
| `sequence_lstm` (as run) | all 8 groups | product s(t), Δs(t); CHIRPS rain, PET and their running sums |
| `sequence_lstm_no_covariates` | product, window_extent (as `boosting_no_covariates`) | product s(t), Δs(t) |
| `sequence_lstm_no_daily_forcing` | all 8 groups | product s(t), Δs(t) |
| `sequence_lstm_daily_forcing_only` | product, window_extent | all six |

- **Comparisons.** Skill of `sequence_lstm` vs each ablation, with cell and block intervals:
  - vs no covariates: everything the covariates add (the LSTM's RQ3);
  - vs no daily forcing: what the daily series add beyond the window-level summaries;
  - vs daily forcing only: what the window-level covariates add beyond the daily series.

  `evaluate.py` pairs them by default (`LSTM_ABLATIONS`), and `cv_summary.py` prints the table when they are in
  the run.
- **Grid.** The ablations use a narrower grid than `sequence_lstm`'s final one (12 combinations instead of 80):
  - lr 3e-5 or 1e-4, epochs 20 or 80: where the full LSTM's folds chose;
  - hidden 32, 64 or 128: hidden 32 is included in case fewer inputs want a smaller network.

  The grid-edge rule still applies, at most 2 rounds per model. `tune_cv.py` now counts rounds per model, so
  models added to a finished run get their own rounds. The finished models are not rerun or extended: every
  model with an edge already used both rounds.
- **Launch (when approved).** Same output directories, so the ablations land in the existing CV runs:
  - sync the repo with `scripts/hpc/sync_to_klone.sh`;
  - launch `sky_tune.yaml` per dataset with
    `--env "TUNE_EXTRA_MODELS=sequence_lstm_no_covariates sequence_lstm_no_daily_forcing sequence_lstm_daily_forcing_only"`
    and `--env TUNE_CORES=30` (example in the yaml header);
  - fetch, then rerun `evaluate.py`, `interpret.py` and `cv_summary.py`.
- **Cost (estimate, CPU).** This is derived from the NLDAS LSTM's final round, not measured for these configs:
  - That round took 3.6 h per fold with 6 workers for 44 new combinations × 3 inner splits, about 0.16
    worker-hours per inner fit at a mean of 60 epochs.
  - At a mean of 50 epochs, each ablation costs about 37 fits × 0.13 ≈ 5 worker-hours per fold, about 50 min per
    fold with 6 workers.
  - The configs without covariates have fewer inputs and should be somewhat cheaper.

  | Run | Estimated wall time |
  |---|---|
  | NLDAS, all three ablations | ~2.5 h, plus up to two edge rounds (~1–2 h) |
  | NLDAS, `sequence_lstm_no_covariates` only | ~50 min plus edge rounds |
  | L4 surface | about a quarter of NLDAS |
  | L4 root zone | about an eighth of NLDAS |

  The ckpt-all time limit is 4 h; the driver resumes per model.

## 10. Final models on all development stations (plan 2026-12-11: GPU pilot approved by the user and run on cluster smdd-pilot, 10.5 step 3 and 10.6; full run approved by the user and launched 2026-12-11, 10.7)

Decisions (user, 2026-12-11): one grid search per model and dataset on
all 974 train_cv stations with the same spatial-block inner folds (3), then the best setting refitted on all of
them. **Tune and fit only**: no test-region predictions until the user has reviewed the tuning and fit results.

### 10.1 What runs

| Model | NLDAS surface | L4 surface | L4 root zone | Where |
|---|---|---|---|---|
| uncorrected, climatology (pooled), global_rescale | fit only | fit only | fit only | Klone CPU |
| boosting | 64 combinations (shared grid) | 48 (shared) | 32 (shared) | Klone CPU |
| boosting_no_covariates | 64 (the same grid) | 48 (the same) | 32 (the same) | Klone CPU |
| parametric_end_to_end | 10 × 3 batch sizes = 30 | 30 | 20 × 3 = 60 | Klone CPU |
| sequence_lstm | 80 × 3 batch sizes = 240 | 240 | 240 | Klone RTX 6000 |
| sequence_lstm_no_covariates | 240 (sequence_lstm's grid) | 240 | 240 | Klone RTX 6000 |

Starting grid = every value the tuned CV run of that dataset searched (`tuning.csv`, extensions included;
docs/tuning_grids.md), plus batch size 64, 256, 1024 for the two neural families. Both boosting models start from
the same grid (user, 2026-12-11): the union of the values either searched in that dataset's CV run (learning_rate
0.01–0.1 (4); max_leaf_nodes 7–64 / 7–31 / 3–31; min_samples_leaf 20–2500 / 20–2500 / 20–100), so the RQ3
ablation differs from boosting only in its inputs at the start; each then widens on its own. Each combination is scored on
the 3 inner folds, then the best is refitted on all train_cv windows (26,646 / 22,614 / 11,213). Persistence,
the rescale with t and the soil water index are not part of this run.

### 10.2 Grid widening (replaces "at most 2 rounds" here)

After each round, for each model:
- A parameter is at an edge when the best setting (lowest inner MSE) sits at its lowest or highest value. Each
  such parameter gets one value past the edge (the same step rule as before: x (edge / neighbour), rounded to
  1-2-3-5 x 10^k or to an integer), crossed with every value of the other parameters.
- After the round, improvement = (best inner MSE before − best after) / best before. The model keeps extending
  only while improvement > 0.5% and some parameter is still at an edge.
- A parameter stops when its best value moves off the edge or its next value is invalid (integers < 1,
  max_leaf_nodes < 2, boosting learning_rate > 1, batch_size larger than the training windows). All of a model's
  parameters stop when a round improves the best inner MSE by 0.5% or less. At most 6 rounds per model.
- LSTM lr and epochs at edges in the same round extend together (one new value each, all combinations).
- The first round (the starting grid) has no improvement test. Every round's edges, new values, best setting and
  best inner MSE go to `grid_edges.json` and the manifest.

### 10.3 Code changes (local; `pixi run test` and `pixi run smoke` before anything runs)

1. `train.py --mode final_fit` (done 2026-12-11): train_cv stations only, tune + refit, save the fitted models, write **no** test
   predictions. (`--mode final_test` stays as it is; it is not used now.)
2. `scripts/models/tune_final.py`: the driver for 10.2: rounds, resume after interruption, grids taken from a CV
   run dir, `--device`.
3. GPU workers (done 2026-12-11): with `--device cuda` and several GPUs, the grid's inner fits are dealt to the
   GPUs in turn (`sm_drydown.models.tuning.gpu_devices`); every tuning row records its fit wall time
   (`fit_seconds`). `train.py --compile reduce-overhead` compiles the LSTM's training loss (CUDA graphs,
   batches padded to 30 days, fused Adam), off by default.
4. `scripts/split/05_test_blocks.py`: block ids of the test stations on the CV grid,
   written to `config/split_assignment.csv`; checks that the rule reproduces every stored CV block id. Station
   locations only; no results.
5. A per-epoch loss log for the two neural families (training loss and an optional held-out loss); results are
   unchanged when it is off.
6. A pixi `cuda` environment (approved and done 2026-12-11): linux-64 only, PyTorch 2.15.0 from PyPI (built for
   CUDA 13; conda-forge's CUDA builds need the GPU's compute capability declared at solve time, which pixi 0.81
   cannot do). The default environment's conda PyTorch moved to feature `cpu-torch`; the default and report
   environments are package-identical to before.

### 10.4 Compute and estimates

- **Nothing runs on the Mac** (user, 2026-12-11: it loses connectivity). Klone jobs are launched detached and
  keep running when the Mac is offline; Slurm requeues a preempted `ckpt` job and the driver resumes. Monitoring
  needs the user's `ssh klone-login` (Duo), reopened after the Mac drops it.
- **Klone CPU, `ckpt-all`** (references, boosting x2, end-to-end MLP; one node per dataset or one shared node,
  about 16–30 workers): about 1–2 h with the widening rounds (fit times from `output/models/model_times.csv`).
- **LSTMs on Klone `gpu-rtx6k`, account `gpu-rtx6k-ml4ml`** (not preemptible; the node has 8 GPUs, 40 CPUs:
  12 CPUs and all 8 GPUs free on 2026-12-11 ~18:05Z). Estimate from docs/compute_table.md (2.0–2.3 ms per step,
  4 fits per GPU at ~2.3–3x the throughput of one): the starting grid is about 1.7 / 1.4 / 0.7 GPU-hours per
  LSTM model (NLDAS / L4 surface / root zone), so about 8 GPU-hours for both models, about 11 with widening
  rounds. With 2 GPUs (8 fits at a time, 8 CPUs, 32 GB) about 5–6 h; with 3 GPUs (12 CPUs, all that is free)
  about 4 h. Batch 64 dominates (4x the steps of 256); its step time is not yet measured.
- CPU alternative for the LSTMs (`ckpt-all`): about 440 worker-hours, from the CV run's measured times scaled
  to 3 batch sizes and the larger training sets, or 3 nodes at 30 workers for about 5 h, preemptible.

### 10.5 Order

1. Code changes 10.3 (1–5) and their tests; with approval, 10.3 (6).
2. Klone CPU (`ckpt-all`): references, boosting, boosting_no_covariates and the end-to-end MLP on all three
   datasets.
3. Klone GPU pilot: 2 GPUs, 30 min limit (a cap; the 2026-12-11 GPU test took 17 min with setup), root zone,
   `sequence_lstm` at one setting per batch size. Checks the cuda environment and that workers spread over
   both GPUs; measures step time and memory per worker at batch 64, 256, 1024; and tests
   `torch.compile(mode="reduce-overhead")` (CUDA graphs; batches padded to 30 days, the Adam step in the graph:
   step time, compile time per fit, prediction difference from the CPU path) against the current loop. The
   faster one with compile time included is used for the run if it matches the CPU path to float32 rounding
   (user, 2026-12-11). `sky down` after.
4. Klone GPU run: both LSTMs, three datasets in one job on all 8 RTX 6000s of the ml4ml node (user,
   2026-12-11), fits per GPU set by the free CPUs at launch (24 free CPUs: 3 per GPU), 8 h limit (resumable).
   Log-only monitoring (ssh, squeue, progress.log); fetch; `sky down`.
5. For the user's review (`docs/final_tuning.md`): per model and dataset, the chosen setting next to the CV
   per-fold choices, every widening round with its best inner MSE, and the fit wall time.
6. Learning curves (decision D): the final settings of the end-to-end MLP and the LSTM on each CV fold, per-epoch
   training and held-out loss; on Klone (the MLP on CPU, the LSTM on the GPU job).
7. After the user's review only: test scoring.

### 10.6 GPU pilot results (2026-12-11, job 44049476, node g3026, 2 RTX 6000s; raw: output/benchmarks/lstm/klone_pilot/)

- **cuda environment:** PyTorch 2.15.0+cu132 (CUDA 13.2, cuDNN 9.26) runs on the RTX 6000 (compute capability
  7.5). The first install took 6 min and left a 17 GB package cache on scratch; later jobs reuse it (about 1 min).
- **train.py --mode final_fit** on the root-zone windows (3 batch sizes x 3 inner folds, 6 workers): fits on both
  GPUs (3 processes each, 160–410 MiB of GPU memory per process), no predictions written, 17 s.
- **Accuracy** (hidden 64, 20 epochs, 4,000 training windows): both GPU loops match the CPU loop to 5e-7 on
  held-out predictions; weighted RMSE 0.0922272 in all three.
- **Step time** (root zone, 11,213 windows; warm-up fit first; `timing2/`):

  | Loop | Batch 64 | Batch 256 | Batch 1024 | Setup per fit |
  |---|---|---|---|---|
  | GPU loop, hidden 64 | 1.98 ms | 2.11 ms | 2.09 ms | 0.2 s |
  | GPU loop, hidden 128 | 1.84 ms | 1.92 ms | 5.44 ms | 0.2 s |
  | reduce-overhead, hidden 64 | 2.31 ms | 2.24 ms | 2.78 ms | 0.6 s (5–7 s cold compile) |
  | reduce-overhead, hidden 128 | 2.13 ms | 2.18 ms | 6.76 ms | 0.6 s (2–7 s cold compile) |

  `reduce-overhead` (CUDA graphs) is slower per step and adds compile time, so the run uses the GPU loop as it
  is. The step time barely depends on batch size or hidden size, and CUDA graphs did not lower it, so the floor
  is not the CPU's kernel launches; most likely it is the LSTM's 30 sequential time steps on the GPU.
- **Memory:** about 1.8–2.0 GB of CPU memory per process (root zone; NLDAS more).

### 10.7 Launch (approved by the user 2026-12-11: "launch both, use as many CPUs as will be useful")

- **GPU job** `scripts/hpc/sky_final_gpu.yaml`: all 8 RTX 6000s and the node's 40 CPUs (36 concurrent fits, 4–5
  per GPU; the user allowed the whole node), 320 GB, 8 h limit,
  not preemptible. The three datasets run at once (6 workers per model), then the LSTM's learning curves.
  Estimate: about 17 GPU-hours of single-fit time for the starting grids (pilot step times); at 3 fits per GPU
  on 8 GPUs about 1 h, plus the widening rounds: about 2–3 h in all, NLDAS last.
- **CPU job** `scripts/hpc/sky_final_cpu.yaml`: one ckpt-all node, 40 CPUs, 128 GB, 4 h limit, preemptible (relaunch
  the same command to resume): references, boosting x2 and the MLP for the three datasets, then the MLP's
  learning curves. Estimate 1–2 h.
- Both write `$TUNE_BASE/output/models/2015-2025_<windows>_final_fit[_layer-*]/`; monitoring by ssh and logs only;
  each cluster is torn down when its job finishes.
- Launched 2026-12-11: GPU Slurm job 44049783 (g3036), CPU job 44049815 (n3479). On the CPU job, l4_rootzone
  tuned in 7 minutes and nldas_surface in 9.5 (environment install 3 minutes before).
- Fix during the run: `scripts/evaluate/learning_curves.py` built the default run dir as `..._final_fit_layer-<x>`,
  which fails for NLDAS (no layer). The nldas_surface tuning and fits finished; only its learning curves failed
  (the LSTM's will fail the same way, since the GPU job started with the old code). Both scripts now share
  `tune_final.default_run_dir`; tested in `tests/test_tune_final.py`. The rerun (SkyPilot job 2 on smdd-final-cpu)
  then failed at a second place of the same kind (`load` filtered windows with `layer.isin(None)`); fixed, and
  `tests/test_tune_final.py` now runs learning_curves.py end to end for l4_rootzone and nldas_surface; rerun as
  job 3. After each main job ends, the curves are
  rerun on the same cluster with `DATASETS=nldas_surface` (`sky exec ... --env DATASETS=nldas_surface`; the
  driver skips the finished tuning).
- Time limit (2026-12-11, user approved "step 1 and plan on step 2"): from round 0's fit times, sequence_lstm's
  round 1 adds batch 16 (about 400 s a fit against 111 s at 64) and nldas_surface is about 2.8x the l4_rootzone
  windows, so the nldas LSTMs would not finish before the GPU job's 8 h limit (03:06Z), and train.py saved scores
  only at the end of a round. Step 1 (done in code, tested): the grid search logs each combination's score as soon
  as its inner splits finish (`parts/<model>/scores_<model>.csv`, `train.py --score-log-dir`); the driver reads
  it back with `--known-scores`, so a stopped round resumes; `final_job.sh` splits CORES over the datasets it runs
  and keeps an installed environment. Step 2 (planned): when the L4 LSTMs are done, stop the GPU job and relaunch
  it with `DATASETS=nldas_surface`, so its two LSTMs get all 39 cores (19 grid workers each instead of 6); the
  running nldas round restarts, minus whatever the new code logged.
- Replaced by (user, 2026-12-11, about 12:50 PM PST): stop the GPU job as soon as both nldas_surface LSTMs finish
  round 0 (finished rounds are kept; the rounds in progress then, mainly l4_rootzone's sequence_lstm round 1, are
  lost), take the cluster down and relaunch all three datasets with the new code on a fresh 8 h allocation. When
  the L4 LSTMs are done, nldas_surface alone can be restarted with all cores at the cost of only its fits in
  flight.
- CPU job done 2026-12-11 12:56 PM PST (tuning, final fits and MLP learning curves for all three datasets);
  cluster smdd-final-cpu taken down.
- Monitoring lost (about 1:30 PM PST): the Duo ssh connection dropped. The log pollers kept retrying it, and each
  retry is a failed Hyak login. By 1:45 PM both Klone login nodes refused ssh (port 22). Pollers stopped. From now
  on every poll checks the live connection first (`ssh -O check klone-login`) and stops if it is gone. The GPU
  job runs on unattended. If the stop after nldas round 0 is missed, it keeps the old plan: finished rounds kept,
  8 h limit at 7:06 PM PST.
- GPU job failure found at 2:19 PM PST (reconnected through bicycle.cs.washington.edu): the l4_surface and
  nldas_surface LSTM searches (both models) had failed at 12:29 PM, about 70 minutes into round 0, with "No space
  left on device". joblib memmaps each task's training rows in /dev/shm, the folder kept growing during a round,
  and /dev/shm counts toward the job's memory: the job reached its 320 GB limit (sacct MaxRSS 277 GB). The
  restarted monitor had taken the existing log lines as its baseline and so never reported the failure. Monitors
  now report any failure line present when they start. l4_rootzone kept running: sequence_lstm round 1 gained 0.877% (best lr 0.003,
  hidden 64, 20 epochs, batch 16), so round 2 planned 875 combinations including batch 4 (about 14 h at 6 workers).
- Decisions (user, 2026-12-11 2:30 PM PST): (1) the LSTMs' batch size is not extended below 16
  (`tune_final.FLOORS`; values below it in an unfinished round are dropped on resume and recorded); (2) stop the GPU
  job; (3) relaunch with fixes, and clean up every memory resource of the stopped and finished runs.
- Done 2:40 PM PST: job cancelled (SkyPilot job 1); on g3036 no job processes remained, 14 joblib memmap folders
  and loky semaphores removed from /dev/shm (10.6 GB), the 7.8 GB node-local copy removed from /tmp; cluster taken
  down. The CPU node (n3479) is not reachable without a job; its runs ended normally (joblib removes its memmaps
  when a search ends, and final_job.sh removed its /tmp copy).
- Fixes for the relaunch: grid search without memmapping (`max_nbytes=None`, tuning.py); score log (above);
  `final_job.sh` puts any joblib temp files on node-local disk, logs memory every 5 minutes
  (`logs/final_gpu_mem_<jobid>.log`), and on exit or cancellation stops its processes and removes its /tmp copy;
  360 GB; grid workers per model 4 (nldas_surface), 5 (l4_surface), 6 (l4_rootzone), set by DATASET_CORES and
  raised after the first memory readings if there is room. A fixed driver bug: resuming a round stopped part-way
  read the gain baseline from the unfinished round.
- Relaunch (3:08 PM PST, Slurm job 44054581, g3033): no failures; memory 54-79 GB, /dev/shm flat at 1 GB.
  l4_rootzone finished tuning at 3:49 PM: sequence_lstm chose batch 16 (inner MSE 0.007534), the LSTM without
  covariates batch 1024 (0.007880).
- Batch-size analysis (tuning tables, 2026-12-11 4 PM): see the review doc. Decisions (user, 4:15 PM): both LSTMs
  follow one rule with the batch floor at 64 (`FLOORS`); no seed check. l4_rootzone's sequence_lstm is re-selected
  under the floor: its part (batch-16 result, learning curves) moves to `superseded/sequence_lstm_floor16/` in the
  run dir, and the rerun starts from a score log seeded with the 525 batch >= 64 scores of the old part (written
  with tuning._append_row, read back identical), so only new widening values are fitted.
- 4:18 PM PST: Klone's Slurm controller unreachable ("Unable to contact slurm controller"); jobs keep running, but
  nothing can be stopped or started until it returns. At 4:19 PM: l4_surface round 0 done (both LSTMs; round 1
  started on the floor-16 code), nldas_surface round 0 ~46%, l4_rootzone learning curves done (batch-16 setting,
  to be redone).
- 4:31 PM PST: Slurm answered again. Job 1 cancelled (`sky cancel`); SkyPilot kills the script outright, so its
  exit handler did not run: no job processes remained on g3033, but 42 loky semaphore files (1.2 MB) were left in
  /dev/shm (removed) and the node-local copy in /tmp (kept: the restart in the same allocation reuses it, and its
  exit handler removes it). l4_rootzone's sequence_lstm part moved to `superseded/sequence_lstm_floor16/` (with a
  copy of learning_curves.csv); the new part holds the 525-row seeded score log.
- 4:35 PM PST: restart as SkyPilot job 2 in the same allocation (time limit 10:56 PM PST), DATASET_CORES
  nldas_surface=18, l4_surface=16, l4_rootzone=4 (9, 8 and 2 grid workers per model).
- 5:09 PM PST: all three datasets tuned, refitted and their learning curves written. The three run dirs were
  fetched (`TUNE_BASE=/gscratch/scrubbed/<netid>/sm-drydown/final-2026-12-11 bash scripts/hpc/fetch_from_klone.sh
  <run names>`) to `output/models/2015-2025_*_final_fit*` (NLDAS 2.6 MB, L4 surface 3.3 MB, L4 root zone 4.0 MB
  with its 380 kB `superseded/`); the CPU and GPU clusters were taken down, the Slurm queue was empty, and g3033
  had no job processes and nothing left in /dev/shm or /tmp. The Klone scratch copy (`final-2026-12-11/` and
  `pixi-cache/`) is kept. Review tables: `docs/final_tuning.md` (`scripts/evaluate/final_tuning_report.py`). No
  test-region scoring until the user has reviewed them.
- 2026-12-12, about 12:30 AM PST (user: "run the evaluation on the held out test set"): the test regions scored
  once, locally on the Mac, with the final settings as chosen. `train.py --mode final_test --fitted-from
  <final_fit run>` loads each final model and predicts the test windows without refitting (training-window counts
  checked against the final fits: 26,646, 22,614, 11,213); then evaluate.py (pooled and per test region) and
  interpret.py. After scoring (about 12:36-12:38 AM), the prediction step was rerun only to record predict times
  in ms (12:38-12:39 AM; NLDAS twice, the first time still at 0.1 s resolution). Copies of the scored
  predictions.parquet files, taken before the reruns, equal the rerun files row for row (sorted by model,
  window_id, t; checked twice with DataFrame.equals and a row hash), so metrics.csv, window_scores.csv,
  tau_fits.parquet and the importance files describe the current predictions; they were not recomputed. Only
  manifest.json changed in substance (predict times), and metrics_manifest.json still embeds the run manifest as
  it was at scoring time. Results: docs/test_results.md (`scripts/evaluate/test_summary.py`).

### 10.8 LSTM re-tuned with boosting's inputs; test regions re-scored (2026-12-12)

- About 9:10 AM PST, user: the LSTM should not be the only model with daily rain and reference ET ("we shouldn't
  have given daily rain and reference ET to the LSTM only"). `config/models/sequence_lstm.json` `day_inputs` is now
  the product's s(t) and Δs(t) only; rain and PET enter as boosting's window-level groups. On the CHIRPS windows the
  daily rain series was nearly all zero (2.0% of NLDAS and 1.9% of L4 window days after day 0 have any rain, at
  most 2 mm), so the change is mainly daily PET. The user stated that the test results did not influence the
  change ("it is only for compatability, so it's ok to retrain and rescore"). The test regions have therefore been
  scored twice: the first pass (2026-12-12 ~12:30 AM) with the old LSTM, this pass with the new one. Every other
  model is unchanged and its test predictions are identical in both passes (checked row for row).
- Re-tuning: the old LSTM searches moved on Klone and locally from `parts/sequence_lstm` to
  `superseded/sequence_lstm_daily_forcing` (not deleted); full local copies of the old run dirs in
  `output/models/*_final_fit_lstm-daily-forcing*`. Same starting grids (config/final_grids.json) and widening rule.
  SkyPilot cluster `smdd-lstm-retune` (`sky_final_gpu.yaml` with `--gpus RTX6K:4 --cpus 20 --memory 128 --env
  GPU_MODELS=sequence_lstm --env TUNE_CORES=16 --env "DATASET_CORES=nldas_surface=6 l4_surface=6 l4_rootzone=4"
  --down`), Slurm job 44086824 on g3031 (half of the group's gpu-rtx6k allocation; the other half was not needed).
  Training 10:24 AM - 12:11 PM PST, no stops; the cluster autodowned. Search wall time: NLDAS 104 min (2 rounds),
  L4 surface 89 min (2), L4 root zone 56 min (2; round 1 gained 0.43%, below the 0.5% rule, with lr, hidden and
  epochs still at edges). Chosen: NLDAS lr 3e-5, hidden 128, epochs 40, batch 64; L4 surface lr 3e-3, hidden 16,
  epochs 20, batch 64; L4 root zone lr 1e-2, hidden 128, epochs 10, batch 256. Inner MSE vs boosting -1.6%, -5.2%,
  -0.3% (old LSTM -2.7%, -5.8%, +0.2%). Learning curves rerun in the same job.
- `final_tuning_report.py` now compares a superseded search's scores (§5, §7) only when its manifest records the
  same model inputs; searches of earlier inputs appear only in §6 ("earlier inputs").
- Test pass (local Mac, 12:12-12:15 PM PST): the old `*_final_test*` dirs moved to `*_final_test_lstm-daily-forcing*`;
  `train.py --mode final_test --confirm-final-test --fitted-from <final_fit run>` for all eight models, then
  evaluate.py and interpret.py (README step 7). Results: docs/test_results.md.
- The tuned CV LSTM results (5-fold CV, docs/tuning_cv_results.md, the CV column of docs/test_results.md) still
  come from the LSTM with daily rain and PET series; they were not rerun.

### 10.9 Fit and predict timing on Klone (2026-12-12; report §4.5, Table C1)

- Plan approved by the user ("Approve both"). `scripts/benchmark/time_final_models.py` rebuilds each final model's
  chosen setting with train.py's factory, fits it once on all train_cv windows and predicts all test-region windows,
  timed apart (inputs built beforehand); nothing is scored or saved besides the rows of
  `output/benchmarks/final_models/times.csv`. `scripts/hpc/time_job.sh` runs the datasets one after another.
- CPU (`sky_time_cpu.yaml`, cluster smdd-time-cpu, ckpt-all, 4 CPUs, 32 GB, 1.5 h limit, `--down`; job 44088865 on
  n3384, Xeon Gold 6230, one thread), 11:09-11:35 AM PST: boosting and the end-to-end MLP. Boosting reproduces the
  final models exactly; the MLP's refit differs from the saved model (largest prediction difference 0.29 NLDAS,
  0.16 L4 surface, 1e-9 root zone): torch CPU training is not bit-reproducible across machines and thread counts.
  The scored models are the saved ones.
- GPU (`sky_time_gpu.yaml`, cluster smdd-time-gpu, one RTX 6000, 4 CPUs, 32 GB, 1 h limit, `--down`; job 44092001
  on g3031), 12:13-12:15 PM PST: the new LSTM, after the re-tune; it reproduces the final models exactly. The LSTM's
  predict runs on the CPU (the node's Xeon Gold 6230).
- Fit / predict seconds (NLDAS surface, L4 surface, L4 root zone; sum): boosting 5.8, 4.1, 6.8 (16.6) / 0.54, 0.48,
  0.12 (1.14); end-to-end MLP 21.9, 764.9, 14.3 (801.2) / 0.058, 0.052, 0.036 (0.145); LSTM 35.6, 14.4, 2.3 (52.2)
  / 0.47, 0.16, 0.24 (0.86). Both clusters autodowned; the Slurm queue was empty afterwards.
