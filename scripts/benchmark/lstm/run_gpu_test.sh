#!/usr/bin/env bash
# One-GPU LSTM benchmark on Klone (gpu-rtx6k, account gpu-rtx6k-ml4ml), launched by sky_gpu_test.yaml.
# Reads scripts and tensors from $BASE (copied there from scripts/benchmark/lstm/ and output/benchmarks/lstm/), builds a throwaway CUDA torch env in
# node-local /tmp (the repo's pixi env has CPU-only torch), writes results to $BASE/results/, removes the env.
# Steps run most important first, each appending to its own file, so a time-limit kill keeps what finished.
set -uo pipefail
BASE=${BASE:-/gscratch/scrubbed/$USER/sm-drydown/gpu-test-2026-12-11}
OUT=$BASE/results
ENV=/tmp/$USER-lstm-cuda-${SLURM_JOB_ID:-local}
mkdir -p "$OUT"
export UV_PYTHON_INSTALL_DIR=/tmp/uv-python-$USER UV_CACHE_DIR=/tmp/$USER-uv-cache
export CUBLAS_WORKSPACE_CONFIG=:4096:8 PYTHONPATH=$BASE LSTM_BENCH_DATA=$BASE
stamp() { echo "$(date -u +%FT%TZ) $*"; }
cd "$BASE"
stamp "node $(hostname), job ${SLURM_JOB_ID:-?}"
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv | tee "$OUT/nvidia_smi.csv"
lscpu | grep -E "Model name|^CPU\(s\)" | tee "$OUT/lscpu.txt"
df -h /tmp | tail -1

stamp "env: uv venv + torch (cu126 wheels)"
uv venv -q --python 3.12 "$ENV" && \
  uv pip install -q --python "$ENV/bin/python" torch --index-url https://download.pytorch.org/whl/cu126 && \
  uv pip install -q --python "$ENV/bin/python" numpy pandas || { stamp "env setup failed"; exit 1; }
PY=$ENV/bin/python
$PY -c "import torch; print('torch', torch.__version__, 'cuda', torch.version.cuda, 'cudnn', torch.backends.cudnn.version(), torch.cuda.is_available(), torch.cuda.get_device_name(0))" | tee "$OUT/torch.txt"
stamp "env ready"

# 1. step timing on CUDA (same variants and timing as the M3 MPS runs)
stamp "bench cuda"
$PY bench.py --device cuda --warmup -1 --blocks 5 --steps 20 --hidden 16 32 64 128 \
  --variants base nopack trim resident_nosync equiv equiv_bucket equiv_bs1024 equiv_fp16 --out "$OUT/bench_cuda.jsonl"
# 2. long-fit equivalence and determinism, CPU (1 thread) vs CUDA
stamp "cuda_check"
$PY cuda_check.py --out "$OUT/cuda_check.json" > "$OUT/cuda_check.log" 2>&1; tail -3 "$OUT/cuda_check.log"
# 3. this node's CPU at 1 thread (as each Klone grid worker ran)
stamp "bench cpu (1 thread)"
OMP_NUM_THREADS=1 $PY bench.py --device cpu --threads 1 --warmup 5 --blocks 3 --steps 10 --hidden 16 32 64 128 \
  --variants base equiv equiv_bucket --out "$OUT/bench_cpu1.jsonl"
# 4. four fits sharing the GPU at once
stamp "bench cuda x4 concurrent"
for i in 1 2 3 4; do
  $PY bench.py --device cuda --warmup -1 --blocks 5 --steps 20 --hidden 64 128 --variants equiv \
    --out "$OUT/bench_cuda_conc4_$i.jsonl" > /dev/null 2>&1 &
done
wait
# 5. torch.compile (may need a compiler on the node; errors are recorded)
stamp "bench cuda compile"
timeout 300 $PY bench.py --device cuda --warmup -1 --blocks 5 --steps 20 --hidden 32 128 --variants equiv_compile \
  --out "$OUT/bench_cuda_compile.jsonl"
stamp "done"
rm -rf "$ENV"
