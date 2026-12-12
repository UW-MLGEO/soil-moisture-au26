#!/usr/bin/env bash
# Timing of the final models on Klone (scripts/benchmark/time_final_models.py), run by
# scripts/hpc/sky_time_{cpu,gpu}.yaml after the final runs exist in $TUNE_BASE/output/models (no re-scoring):
#   JOB=cpu: boosting and parametric_end_to_end, one thread, on a ckpt-all node
#   JOB=gpu: sequence_lstm with the GPU loop on one RTX 6000 (its predict runs on the CPU)
# The datasets run one after another, so each timing has the node to itself. Rows are appended to
# $TUNE_BASE/output/benchmarks/final_models/times.csv (a rerun after a preemption appends again; keep the last row
# per dataset and model). On exit the node-local copy ($LOCAL) is removed.
set -uo pipefail
: "${TUNE_BASE:=/gscratch/scrubbed/$USER/sm-drydown/final-2026-12-11}"
JOB=${JOB:?JOB=cpu or gpu}
LOCAL=${LOCAL_ROOT:-/tmp}/$USER-smdd-time-$JOB-${SLURM_JOB_ID:-local}
REAL_HOME=$(getent passwd "$USER" | cut -d: -f6)
export PATH="$REAL_HOME/.pixi/bin:$PATH" PIXI_CACHE_DIR=$TUNE_BASE/../pixi-cache SM_DRYDOWN_DATA=$TUNE_BASE/output
OUT=$TUNE_BASE/output/benchmarks/final_models/times.csv
stamp() { echo "$(date -u +%FT%TZ) $*"; }
cleanup() { trap - EXIT INT TERM; pkill -TERM -P $$ 2>/dev/null; rm -rf "$LOCAL"; stamp "cleaned up $LOCAL"; }
trap cleanup EXIT INT TERM
stamp "time $JOB on $(hostname), job ${SLURM_JOB_ID:-?}, GPUs ${CUDA_VISIBLE_DEVICES:-none}"
mkdir -p "$LOCAL"
rsync -a --delete --exclude .pixi/ "$TUNE_BASE/repo/" "$LOCAL/repo/" && cd "$LOCAL/repo" || exit 1
if [ "$JOB" = gpu ]; then
    ENV=cuda; ARGS=(--models sequence_lstm --device cuda)
else
    ENV=default; ARGS=(--models boosting parametric_end_to_end)
fi
pixi install --locked -e $ENV > "$TUNE_BASE/logs/time_${JOB}_env_${SLURM_JOB_ID:-local}.log" 2>&1 || { stamp "env failed"; exit 1; }
stamp "environment ready ($ENV)"
for D in ${DATASETS:-nldas_surface l4_surface l4_rootzone}; do
    pixi run -e $ENV python scripts/benchmark/time_final_models.py --dataset $D "${ARGS[@]}" --out "$OUT" \
        && stamp "$D: timed" || stamp "$D: failed"
done
stamp "finished $JOB"
