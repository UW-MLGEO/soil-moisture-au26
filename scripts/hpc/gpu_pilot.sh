#!/usr/bin/env bash
# GPU pilot for the final LSTM tuning (docs/tuning_execution_plan.md §10.5 step 3), run on a Klone gpu-rtx6k node
# by scripts/hpc/sky_gpu_pilot.yaml (2 GPUs). Root-zone windows only. Steps, most important first; results in
# $TUNE_BASE/pilot/, a log per step:
#   1. the pixi cuda environment (installed in node-local /tmp from the synced code; package cache on scratch)
#   2. train.py --mode final_fit on both GPUs: a 3-combination grid (batch 64, 256, 1024) x 3 inner folds with
#      6 workers, sampling which GPU each worker uses (nvidia-smi every 5 s)
#   3. scripts/benchmark/lstm/pilot_gpu.py: timing on GPU 0 and accuracy on GPU 1, at the same time
set -uo pipefail
TUNE_BASE=${TUNE_BASE:-/gscratch/scrubbed/$USER/sm-drydown/final-2026-12-11}
OUT=$TUNE_BASE/pilot
LOCAL=/tmp/$USER-smdd-pilot-${SLURM_JOB_ID:-local}
REAL_HOME=$(getent passwd "$USER" | cut -d: -f6)
export PATH="$REAL_HOME/.pixi/bin:$PATH" PIXI_CACHE_DIR=$TUNE_BASE/../pixi-cache
export SM_DRYDOWN_DATA=$TUNE_BASE/output
WIN=$SM_DRYDOWN_DATA/gridded_points/2015-2025/windows/l4_rainwin10e2
stamp() { echo "$(date -u +%FT%TZ) $*"; }
mkdir -p "$OUT" "$LOCAL"
stamp "node $(hostname), job ${SLURM_JOB_ID:-?}, CUDA_VISIBLE_DEVICES=${CUDA_VISIBLE_DEVICES:-unset}"
nvidia-smi --query-gpu=index,uuid,name,driver_version,memory.total --format=csv | tee "$OUT/gpus.csv"

stamp "1. pixi cuda environment"
rsync -a --delete "$TUNE_BASE/repo/" "$LOCAL/repo/" && cd "$LOCAL/repo" || exit 1
pixi install --locked -e cuda > "$OUT/1_env.log" 2>&1 || { tail -20 "$OUT/1_env.log"; stamp "env failed"; exit 1; }
pixi run -e cuda python -c "import torch; print('torch', torch.__version__, 'cuda', torch.version.cuda, \
'cudnn', torch.backends.cudnn.version(), [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())], \
torch.cuda.get_device_capability(0))" 2>&1 | tee "$OUT/1_torch.txt"
stamp "env ready"

if [ "${PILOT_TIMING_ONLY:-0}" = 1 ]; then   # rerun of step 3's timing only: hidden 64 on GPU 0, 128 on GPU 1
    stamp "3. timing only (hidden 64 on GPU 0, hidden 128 on GPU 1)"
    for i in 0 1; do
        CUDA_VISIBLE_DEVICES=$i pixi run -e cuda python scripts/benchmark/lstm/pilot_gpu.py --windows-dir "$WIN" \
            --layers rootzone --out "$OUT/timing2" --part timing --hidden $((64 * (i + 1))) > "$OUT/3_timing2_$i.log" 2>&1 &
    done
    wait; rm -rf "$LOCAL"; stamp "done"; exit 0
fi

stamp "2. final_fit on both GPUs (6 workers)"
nvidia-smi --query-compute-apps=timestamp,pid,gpu_uuid,used_memory --format=csv,noheader -l 5 > "$OUT/2_gpu_apps.csv" &
SMI=$!
pixi run -e cuda python scripts/models/train.py --windows-dir "$WIN" --layers rootzone --mode final_fit \
    --models sequence_lstm --jobs 6 --device cuda --out-dir "$OUT/final_fit_spread" \
    --grid 'sequence_lstm={"lr": [0.0001], "hidden": [64], "epochs": [10], "batch_size": [64, 256, 1024]}' \
    > "$OUT/2_final_fit.log" 2>&1
stamp "final_fit exit $?"; tail -3 "$OUT/2_final_fit.log"
kill $SMI 2>/dev/null

stamp "3. timing (GPU 0) and accuracy (GPU 1)"
P=scripts/benchmark/lstm/pilot_gpu.py
CUDA_VISIBLE_DEVICES=0 pixi run -e cuda python $P --windows-dir "$WIN" --layers rootzone --out "$OUT" \
    --part timing > "$OUT/3_timing.log" 2>&1 &
CUDA_VISIBLE_DEVICES=1 OMP_NUM_THREADS=1 pixi run -e cuda python $P --windows-dir "$WIN" --layers rootzone \
    --out "$OUT" --part accuracy > "$OUT/3_accuracy.log" 2>&1 &
wait
tail -2 "$OUT/3_timing.log" "$OUT/3_accuracy.log"
rm -rf "$LOCAL"
stamp "done"
