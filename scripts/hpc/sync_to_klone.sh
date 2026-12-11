#!/usr/bin/env bash
# Copy this working tree (code only) and the CHIRPS windows to Klone scratch for the tuned CV runs
# (docs/tuning_execution_plan.md). Uses the live `ssh klone-login` connection (Duo, 24 h); nothing goes to Kopah.
#
#   bash scripts/hpc/sync_to_klone.sh            # TUNE_BASE overrides the remote folder; KLONE_USER the NetID in it
#
# Remote layout: $TUNE_BASE/repo (code, plus SYNC_INFO.txt with the local commit and `git status --short`) and
# $TUNE_BASE/output/gridded_points/2015-2025/windows/{nldas,l4}_rainwin10e2 (checked by SHA-256 after the copy).
set -euo pipefail
cd "$(dirname "$0")/../.."
HOST=${HOST:-klone-login}
if [ -z "${TUNE_BASE:-}" ]; then
    # Klone scratch belongs to the Klone login (UW NetID), which may differ from the local $USER: KLONE_USER sets
    # it, otherwise it is read from the Klone side of the ssh connection.
    KLONE_USER=${KLONE_USER:-$(ssh "$HOST" 'echo "$USER"')}
    TUNE_BASE=/gscratch/scrubbed/$KLONE_USER/sm-drydown/tuning-2026-12-10
fi
WIN=output/gridded_points/2015-2025/windows
DATA=${SM_DRYDOWN_DATA:-output}/gridded_points/2015-2025/windows

ssh "$HOST" "mkdir -p '$TUNE_BASE/repo' '$TUNE_BASE/logs' '$TUNE_BASE/output/gridded_points/2015-2025/windows'"
{ echo "synced $(date -u +%Y-%m-%dT%H:%M:%SZ)"; echo "commit $(git rev-parse HEAD)"; echo "status:"; git status --short; } \
    > /tmp/sm-drydown-sync-info.txt
# drydown-q: only its src/, config/ and data/tables/ (window detection, used by the window tests; not by training)
rsync -a --delete --exclude __pycache__/ --exclude '*.pyc' \
    --include external/ --include external/drydown-q/ --include 'external/drydown-q/src/***' \
    --include 'external/drydown-q/config/***' --include external/drydown-q/data/ \
    --include 'external/drydown-q/data/tables/***' --exclude 'external/drydown-q/data/*' \
    --exclude 'external/drydown-q/*' --exclude 'external/*' \
    --exclude output/ --exclude .pixi/ --exclude .git/ --exclude docs/ --exclude logs/ ./ "$HOST:$TUNE_BASE/repo/"
rsync -a /tmp/sm-drydown-sync-info.txt "$HOST:$TUNE_BASE/repo/SYNC_INFO.txt"
for d in nldas_rainwin10e2 l4_rainwin10e2; do
    rsync -a "$DATA/$d" "$HOST:$TUNE_BASE/$WIN/"
    local_sums=$(cd "$DATA/$d" && shasum -a 256 * | sort)
    remote_sums=$(ssh "$HOST" "cd '$TUNE_BASE/$WIN/$d' && sha256sum * | sort")
    [ "$local_sums" = "$remote_sums" ] || { echo "checksum mismatch: $d"; exit 1; }
    echo "$d: $(echo "$local_sums" | wc -l | tr -d ' ') files, checksums match"
done
echo "synced to $HOST:$TUNE_BASE"
