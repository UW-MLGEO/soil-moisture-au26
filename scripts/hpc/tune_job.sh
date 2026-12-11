#!/usr/bin/env bash
# One node's work in the tuned CV run on Klone (launched by scripts/hpc/sky_tune.yaml; docs/tuning_execution_plan.md).
#
#   DATASET=l4_rootzone bash scripts/hpc/tune_job.sh          # or nldas_surface, l4_surface
#   DATASET=l4_rootzone PILOT=1 bash scripts/hpc/tune_job.sh  # pilot: tests, smoke, fixed-settings run
#
# The synced code ($TUNE_BASE/repo) is copied to node-local /tmp, and the pixi environment is installed there:
# creating many small files on GPFS from a compute node is very slow on Klone (skypilot-hyak docs/remote-paths.md).
# Data are read from and results written to $TUNE_BASE/output (a few large files). With SKYPILOT_NODE_RANK set
# and DATASET unset, rank 0, 1, 2 run nldas_surface, l4_surface, l4_rootzone.
set -euo pipefail
TUNE_BASE=${TUNE_BASE:-/gscratch/scrubbed/$USER/sm-drydown/tuning-2026-12-10}
RANKS=(nldas_surface l4_surface l4_rootzone)
DATASET=${DATASET:-${RANKS[${SKYPILOT_NODE_RANK:-0}]}}
LOCAL=/tmp/$USER-smdd-${SLURM_JOB_ID:-local}-$DATASET
# SkyPilot exports OMP_NUM_THREADS=1, which GNU nproc obeys: count the allocated CPUs without it.
# TUNE_CORES caps the cores given to tune_cv.py (grid workers = cores // folds); leaving some of the node free
# keeps it from being oversubscribed (2026-12-11: 40 workers on 40 cores ran at load ~70)
CORES=${TUNE_CORES:-$(env -u OMP_NUM_THREADS nproc)}
# SkyPilot sets HOME to a per-cluster folder: find pixi under the real home directory
REAL_HOME=$(getent passwd "$USER" | cut -d: -f6)
export PATH="$REAL_HOME/.pixi/bin:$PATH" PIXI_CACHE_DIR=/tmp/$USER-pixi-cache
command -v pixi > /dev/null || { echo "pixi not found in $REAL_HOME/.pixi/bin"; exit 1; }
echo "$(date -u +%FT%TZ) $DATASET on $(hostname), $CORES cores, job ${SLURM_JOB_ID:-?}, pilot=${PILOT:-0}"

mkdir -p "$LOCAL"
rsync -a --delete "$TUNE_BASE/repo/" "$LOCAL/repo/"
cd "$LOCAL/repo"
pixi install --locked
echo "$(date -u +%FT%TZ) environment ready"
export SM_DRYDOWN_DATA=$TUNE_BASE/output
if [ "${PILOT:-0}" = 1 ]; then
    pixi run test 2>&1 | tail -3
    pixi run smoke 2>&1 | tail -1
    pixi run python scripts/models/tune_cv.py --dataset "$DATASET" --cores "$CORES" --no-tune \
        --out-dir "$SM_DRYDOWN_DATA/models/pilot_$DATASET"
else
    # TUNE_EXTRA_MODELS (space-separated): models added to the finished run, e.g. the LSTM ablation configs
    # shellcheck disable=SC2086
    pixi run python scripts/models/tune_cv.py --dataset "$DATASET" --cores "$CORES" \
        ${TUNE_EXTRA_MODELS:+--extra-models $TUNE_EXTRA_MODELS}
fi
echo "$(date -u +%FT%TZ) finished $DATASET"
rm -rf "$LOCAL"
