#!/usr/bin/env bash
# Final models on Klone (docs/tuning_execution_plan.md §10), run by scripts/hpc/sky_final_{cpu,gpu}.yaml. Tune and
# fit only: no test-region predictions. Both jobs write the same per-dataset run dirs under
# $TUNE_BASE/output/models/ (2015-2025_<windows>_final_fit[_layer-*]); each model has its own part.
#   JOB=cpu: references, boosting, boosting_no_covariates, parametric_end_to_end (the datasets at once, CORES
#            split evenly between them), then the end-to-end MLP's learning curves (CV folds)
#   JOB=gpu: sequence_lstm and sequence_lstm_no_covariates on every visible GPU (the datasets at once, CORES split
#            evenly), then the LSTM's learning curves. GPU_MODELS limits the models (e.g. GPU_MODELS=sequence_lstm:
#            tune_final.py splits its cores over the models it is given, finished ones included)
# Rerunning (or a requeue after preemption) resumes: finished models are skipped, interrupted ones continue from
# their score logs (tune_final.py). DATASETS (default: all three) limits a rerun, e.g. DATASETS=nldas_surface: its
# models then get all CORES. DATASET_CORES overrides the even split per dataset, e.g.
# "nldas_surface=8 l4_surface=10 l4_rootzone=12" (grid workers per model = cores / 2 for the GPU job).
# Memory (2026-12-11: the first GPU job hit its 320 GB limit, 4 LSTM searches failed): joblib's copies of the
# training data go to the node's local disk ($LOCAL/joblib) instead of /dev/shm, which counts toward the job's
# memory, and the job logs its memory use every 5 minutes to $TUNE_BASE/logs/final_${JOB}_mem_<jobid>.log.
# On exit (finished, failed or cancelled) the job's child processes are stopped and $LOCAL (code copy, environment,
# joblib folder) is removed. Logs are appended to, never replaced.
set -uo pipefail
: "${TUNE_BASE:=/gscratch/scrubbed/$USER/sm-drydown/final-2026-12-11}"
JOB=${JOB:?JOB=cpu or gpu}
LOCAL=${LOCAL_ROOT:-/tmp}/$USER-smdd-final-$JOB-${SLURM_JOB_ID:-local}   # node-local disk
REAL_HOME=$(getent passwd "$USER" | cut -d: -f6)
export PATH="$REAL_HOME/.pixi/bin:$PATH" PIXI_CACHE_DIR=$TUNE_BASE/../pixi-cache SM_DRYDOWN_DATA=$TUNE_BASE/output
# SkyPilot exports OMP_NUM_THREADS=1, which GNU nproc obeys: count the allocated CPUs without it
CORES=${TUNE_CORES:-$(env -u OMP_NUM_THREADS nproc)}
stamp() { echo "$(date -u +%FT%TZ) $*"; }
stamp "final $JOB on $(hostname), job ${SLURM_JOB_ID:-?}, $CORES cores, GPUs ${CUDA_VISIBLE_DEVICES:-none}"
mkdir -p "$LOCAL/joblib"
export JOBLIB_TEMP_FOLDER=$LOCAL/joblib
cleanup() {
    trap - EXIT INT TERM
    [ -n "${MEMPID:-}" ] && { pkill -TERM -P "$MEMPID" 2>/dev/null; kill "$MEMPID" 2>/dev/null; }
    pkill -TERM -P $$ 2>/dev/null; sleep 2
    pkill -KILL -u "$USER" -f "$LOCAL/" 2>/dev/null
    rm -rf "$LOCAL"
    stamp "cleaned up $LOCAL"
}
trap cleanup EXIT INT TERM
memlog() {   # used/available node memory, /dev/shm, this job's cgroup memory and its processes' summed RSS (GB)
    local cg="" f
    for f in /sys/fs/cgroup/memory/slurm*/uid_*/job_${SLURM_JOB_ID:-x}/memory.usage_in_bytes \
             /sys/fs/cgroup/system.slice/slurmstepd.scope/job_${SLURM_JOB_ID:-x}/memory.current; do
        [ -r "$f" ] && cg=$f && break
    done
    while true; do
        echo "$(date -u +%FT%TZ) $(free -g | awk '/Mem:/{print "node_used="$3" node_avail="$7}')" \
             "shm=$(du -s -BG /dev/shm 2>/dev/null | cut -f1) local=$(du -s -BG "$LOCAL" 2>/dev/null | cut -f1)" \
             "job_cgroup=$([ -n "$cg" ] && awk '{printf "%dG", $1/2^30}' "$cg" || echo n/a)" \
             "rss_sum=$(ps -u "$USER" -o rss= | awk '{s+=$1} END {printf "%dG", s/2^20}')"
        sleep "${MEMLOG_SECONDS:-300}"
    done >> "$TUNE_BASE/logs/final_${JOB}_mem_${SLURM_JOB_ID:-local}.log" 2>&1
}
memlog &
MEMPID=$!
rsync -a --delete --exclude .pixi/ "$TUNE_BASE/repo/" "$LOCAL/repo/" && cd "$LOCAL/repo" || exit 1
if [ "$JOB" = gpu ]; then
    ENV=cuda
    ARGS=(--models ${GPU_MODELS:-sequence_lstm sequence_lstm_no_covariates} --device cuda)
    CURVES=(--models sequence_lstm --device cuda)
else
    ENV=default
    ARGS=()
    CURVES=(--models parametric_end_to_end)
fi
pixi install --locked -e $ENV >> "$TUNE_BASE/logs/final_${JOB}_env_${SLURM_JOB_ID:-local}.log" 2>&1 || { stamp "env failed"; exit 1; }
stamp "environment ready ($ENV)"
pids=()
SETS=(${DATASETS:-nldas_surface l4_surface l4_rootzone})
for D in "${SETS[@]}"; do
    C=$((CORES / ${#SETS[@]}))
    for kv in ${DATASET_CORES:-}; do [ "${kv%%=*}" = "$D" ] && C=${kv#*=}; done
    stamp "$D: $C cores"
    ( pixi run -e $ENV python scripts/models/tune_final.py --dataset $D --cores $C "${ARGS[@]}" \
          >> "$TUNE_BASE/logs/final_${JOB}_${D}.log" 2>&1 \
      && stamp "$D: tuned" \
      && pixi run -e $ENV python scripts/evaluate/learning_curves.py --dataset $D "${CURVES[@]}" \
          >> "$TUNE_BASE/logs/final_${JOB}_${D}_curves.log" 2>&1 \
      && stamp "$D: learning curves done" || stamp "$D: failed (see $TUNE_BASE/logs/final_${JOB}_${D}*.log)" ) &
    pids+=($!)
done
wait "${pids[@]}"
stamp "finished $JOB"
