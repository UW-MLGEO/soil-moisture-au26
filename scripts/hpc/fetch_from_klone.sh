#!/usr/bin/env bash
# Copy tuned CV run dirs back from Klone scratch into output/models/ (docs/tuning_execution_plan.md).
#
#   bash scripts/hpc/fetch_from_klone.sh [run-dir-name ...]   # default: the three CHIRPS-window runs
#
# Existing local files are updated in place (rsync), never deleted. TUNE_BASE as in sync_to_klone.sh.
set -euo pipefail
cd "$(dirname "$0")/../.."
HOST=${HOST:-klone-login}
if [ -z "${TUNE_BASE:-}" ]; then
    # Klone scratch belongs to the Klone login (UW NetID), which may differ from the local $USER: KLONE_USER sets
    # it, otherwise it is read from the Klone side of the ssh connection.
    KLONE_USER=${KLONE_USER:-$(ssh "$HOST" 'echo "$USER"')}
    TUNE_BASE=/gscratch/scrubbed/$KLONE_USER/sm-drydown/tuning-2026-12-10
fi
LOCAL=${SM_DRYDOWN_DATA:-output}/models
RUNS=("$@")
[ ${#RUNS[@]} -gt 0 ] || RUNS=(2015-2025_nldas_rainwin10e2_cv 2015-2025_l4_rainwin10e2_cv_layer-surface
                               2015-2025_l4_rainwin10e2_cv_layer-rootzone)
mkdir -p "$LOCAL"
for r in "${RUNS[@]}"; do
    rsync -a "$HOST:$TUNE_BASE/output/models/$r" "$LOCAL/"
    echo "$r: $(du -sh "$LOCAL/$r" | cut -f1)"
done
