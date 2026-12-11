#!/usr/bin/env bash
# Final models on Klone (docs/tuning_execution_plan.md §10), run by scripts/hpc/sky_final_{cpu,gpu}.yaml. Tune and
# fit only: no test-region predictions. Both jobs write the same per-dataset run dirs under
# $TUNE_BASE/output/models/ (2015-2025_<windows>_final_fit[_layer-*]); each model has its own part.
#   JOB=cpu: references, boosting, boosting_no_covariates, parametric_end_to_end (the three datasets at once,
#            CORES / 3 each), then the end-to-end MLP's learning curves (CV folds)
#   JOB=gpu: sequence_lstm and sequence_lstm_no_covariates on every visible GPU (the three datasets at once,
#            CORES / 3 each), then the LSTM's learning curves
# Rerunning (or a requeue after preemption) resumes: finished models are skipped, interrupted ones continue.
set -uo pipefail
: "${TUNE_BASE:=/gscratch/scrubbed/$USER/sm-drydown/final-2026-12-11}"
JOB=${JOB:?JOB=cpu or gpu}
LOCAL=/tmp/$USER-smdd-final-$JOB-${SLURM_JOB_ID:-local}
REAL_HOME=$(getent passwd "$USER" | cut -d: -f6)
export PATH="$REAL_HOME/.pixi/bin:$PATH" PIXI_CACHE_DIR=$TUNE_BASE/../pixi-cache SM_DRYDOWN_DATA=$TUNE_BASE/output
# SkyPilot exports OMP_NUM_THREADS=1, which GNU nproc obeys: count the allocated CPUs without it
CORES=${TUNE_CORES:-$(env -u OMP_NUM_THREADS nproc)}
stamp() { echo "$(date -u +%FT%TZ) $*"; }
stamp "final $JOB on $(hostname), job ${SLURM_JOB_ID:-?}, $CORES cores, GPUs ${CUDA_VISIBLE_DEVICES:-none}"
mkdir -p "$LOCAL"
rsync -a --delete "$TUNE_BASE/repo/" "$LOCAL/repo/" && cd "$LOCAL/repo" || exit 1
if [ "$JOB" = gpu ]; then
    ENV=cuda
    ARGS=(--models sequence_lstm sequence_lstm_no_covariates --device cuda)
    CURVES=(--models sequence_lstm --device cuda)
else
    ENV=default
    ARGS=()
    CURVES=(--models parametric_end_to_end)
fi
pixi install --locked -e $ENV > "$TUNE_BASE/logs/final_${JOB}_env_${SLURM_JOB_ID:-local}.log" 2>&1 || { stamp "env failed"; exit 1; }
stamp "environment ready ($ENV)"
pids=()
for D in nldas_surface l4_surface l4_rootzone; do
    ( pixi run -e $ENV python scripts/models/tune_final.py --dataset $D --cores $((CORES / 3)) "${ARGS[@]}" \
          > "$TUNE_BASE/logs/final_${JOB}_${D}.log" 2>&1 \
      && stamp "$D: tuned" \
      && pixi run -e $ENV python scripts/evaluate/learning_curves.py --dataset $D "${CURVES[@]}" \
          > "$TUNE_BASE/logs/final_${JOB}_${D}_curves.log" 2>&1 \
      && stamp "$D: learning curves done" || stamp "$D: failed (see $TUNE_BASE/logs/final_${JOB}_${D}*.log)" ) &
    pids+=($!)
done
wait "${pids[@]}"
rm -rf "$LOCAL"
stamp "finished $JOB"
