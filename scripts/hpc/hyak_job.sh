#!/usr/bin/env bash
#SBATCH --output=logs/%x-%j.log
# Slurm entry point for the drydown pipeline on Hyak (Klone). Cluster and Kopah specifics
# live here and in config/hyak.env; the work itself is done by scripts/ingest/fetch_*.py and
# drydown-q (external/drydown-q). Submit from the repository root:
#
#   sbatch -p ckpt-all -A ckpt-ml4ml -J <step> <resources> scripts/hpc/hyak_job.sh <step>
#
# Steps, in order (each skips verified work, so a preempted or re-submitted job resumes):
#   stage-ismn    raw ISMN ZIPs from Kopah, SHA-256 checked, unpacked into one archive   -c 2 --mem=8G -t 3:00:00
#   fetch-chirps  CHIRPS: restore the Kopah mirror, download missing years, mirror back  -c 2 --mem=4G -t 5:00:00
#   prepare       drydown-q prepare; without CHIRPS and MODIS it stops after its ISMN    -c 16 --mem=64G -t 5:00:00
#                 step, which writes the station table fetch-modis needs
#   fetch-modis   MODIS at the station pixels from Earth Engine, mirrored to Kopah        -c 2 --mem=8G -t 1:00:00
#   fetch-pet     gridMET reference ET at the station cells from Earth Engine, written    -c 4 --mem=32G -t 2:00:00
#                 as drydown-q dPET files and mirrored to Kopah (PET_SOURCE=gridmet)
#   prepare       again, now with CHIRPS, MODIS and PET: the sensors and station_day tables
#   analyze       drydown-q analyze --run $RUN (events, fits, covariates, filters, ...),  -c 32 --mem=128G -t 5:00:00
#                 then publish-analyze
#   publish-analyze  drydown-q's prepared tables and the run's analyze outputs (all events,  -c 2 --mem=4G -t 0:30:00
#                 unfiltered, with pass_<rule> flags) to $DRYDOWN_Q_KOPAH/<run>-pet_<source>/<run manifest sha256 prefix>/
#
# ckpt-all jobs are preemptible (requeued) and capped at ~5 h by the ckpt QoS.
set -euo pipefail
cd "${SLURM_SUBMIT_DIR:-$(dirname "$0")/../..}"
source config/hyak.env
step=${1:?usage: hyak_job.sh stage-ismn|fetch-chirps|prepare|fetch-modis|fetch-pet|analyze|publish-analyze}

seed_work() {
    # A new outputs folder (another PET source) reuses the ISMN, CHIRPS and MODIS work of an
    # existing one as hard links: those steps do not depend on PET. Forcing tables and dPET
    # extractions are not copied, so drydown-q recomputes them with this folder's PET.
    local work=$DRYDOWN_Q_OUTPUTS/prepared/work source item
    [ -f "$work/ismn_sensors.parquet" ] && return 0
    source=$(ls -d "$WORK"/drydown-q-outputs*/prepared/work 2>/dev/null | while read -r d; do
             [ -f "$d/ismn_sensors.parquet" ] && echo "$d" && break; done)
    [ -n "$source" ] || return 0
    mkdir -p "$work"
    for item in "$source"/ismn_meta "$source"/ismn_sensors.parquet "$source"/daily_* \
                "$source"/insitu_precip_* "$source"/chirps_* "$source"/lai_daily.parquet "$source"/landcover.parquet; do
        if [ -e "$item" ]; then cp -al "$item" "$work"/; fi
    done
    echo "seeded $work from $source (ISMN, CHIRPS and MODIS work)"
}

stage_ismn() {
    # Each ZIP holds one <NETWORK>/ folder plus provider documents with the same names in
    # every ZIP (Readme.txt, Metadata.json, ...); unzip -n keeps the first copy of those.
    local raw=$WORK/inputs/ismn_raw remote=$KOPAH_SCRATCH/ismn/$ISMN_COLLECTION name network expected
    mkdir -p "$raw" "$ISMN_DIR"
    for name in $(s5 ls "$remote/raw/*.zip" | awk '{print $NF}'); do
        network=${name%.zip}
        expected=$(s5 cat "$remote/provenance/$ISMN_SELECTION_SHA256/$network.json" \
                   | python3 -c 'import json,sys; print(json.load(sys.stdin)["sha256"])')
        if [ ! -f "$raw/$name" ] || [ "$(sha256sum "$raw/$name" | cut -d' ' -f1)" != "$expected" ]; then
            s5 cp "$remote/raw/$name" "$raw/$name"
            [ "$(sha256sum "$raw/$name" | cut -d' ' -f1)" = "$expected" ] || { echo "$name: checksum mismatch" >&2; exit 1; }
        fi
        if [ ! -d "$ISMN_DIR/$network" ]; then
            unzip -q -n "$raw/$name" -d "$ISMN_DIR.part.$network"
            mv "$ISMN_DIR.part.$network/$network" "$ISMN_DIR/$network"
            cp -n "$ISMN_DIR.part.$network"/*.* "$ISMN_DIR"/ 2>/dev/null || true
            rm -rf "$ISMN_DIR.part.$network"
        fi
        echo "$network: verified and unpacked"
    done
    echo "ISMN archive: $ISMN_DIR ($(find "$ISMN_DIR" -name '*_sm_*.stm' | wc -l) soil moisture files)"
}

fetch_chirps() {
    mkdir -p "$CHIRPS_DIR"
    s5 sync --size-only "$CHIRPS_KOPAH/*" "$CHIRPS_DIR/"     # restore the mirror; files are re-verified below
    pixi run python scripts/ingest/fetch_chirps.py --out-dir "$CHIRPS_DIR" \
        --first-year "$CHIRPS_FIRST_YEAR" --last-year "$CHIRPS_LAST_YEAR"
    s5 sync --size-only "$CHIRPS_DIR/" "$CHIRPS_KOPAH/"
}

station_table() {
    # The station list is the same for every outputs folder; use any ISMN step's table.
    local t
    for t in "$STATIONS" "$WORK"/drydown-q-outputs*/prepared/work/ismn_sensors.parquet; do
        if [ -f "$t" ]; then echo "$t"; return 0; fi
    done
    echo "no station table; run the prepare step first" >&2; exit 1
}

fetch_pet() {
    [ "$PET_SOURCE" = gridmet ] || { echo "fetch-pet supports PET_SOURCE=gridmet only" >&2; exit 2; }
    pixi run python scripts/ingest/fetch_gridmet_pet.py --stations "$(station_table)" --out-dir "$PET_DIR" \
        --first-year "$CHIRPS_FIRST_YEAR" --last-year "$CHIRPS_LAST_YEAR" --project "$EE_PROJECT" --workers 24
    s5 sync "$PET_DIR/" "$PET_KOPAH/"
}

fetch_modis() {
    pixi run python scripts/ingest/fetch_modis_ee.py --stations "$(station_table)" --out-dir "$MODIS_DIR" \
        --project "$EE_PROJECT" --workers 24
    s5 sync "$MODIS_DIR/" "$MODIS_KOPAH/"
}

write_paths() {
    # drydown-q gets only complete inputs: CHIRPS and PET once every year is in their
    # SHA256SUMS, MODIS once all three product files exist. With PET_SOURCE=none, dPET is
    # unset: drydown-q (branch optional-dpet) leaves PET missing and bounds k with
    # fitting.pet_default_mm_day.
    local chirps=null modis=null dpet=null morgan=null years
    years=$((CHIRPS_LAST_YEAR - CHIRPS_FIRST_YEAR + 1))
    [ -f "$CHIRPS_DIR/SHA256SUMS" ] && [ "$(grep -c 'days_p05.nc$' "$CHIRPS_DIR/SHA256SUMS")" -eq "$years" ] && chirps=$CHIRPS_DIR
    [ "$PET_SOURCE" != none ] && [ -f "$PET_DIR/SHA256SUMS" ] && \
        [ "$(grep -c '_daily_pet.nc$' "$PET_DIR/SHA256SUMS")" -eq "$years" ] && dpet=$PET_DIR
    [ "$(ls "$MODIS_DIR"/*__*.parquet 2>/dev/null | wc -l)" -eq 3 ] && modis=$MODIS_DIR
    [ -d "$MORGAN_REPO_DIR/data" ] && morgan=$MORGAN_REPO_DIR
    mkdir -p "$DRYDOWN_Q_OUTPUTS"
    printf '%s\n' "# Written by scripts/hpc/hyak_job.sh from config/hyak.env; do not edit." \
        "ismn_archive: $ISMN_DIR" "chirps_dir: $chirps" "dpet_dir: $dpet" "appeears_dir: $modis" \
        "morgan_repo: $morgan" "outputs_dir: $DRYDOWN_Q_OUTPUTS" "prepared_dir: null" > "$DRYDOWN_Q_PATHS"
    echo "drydown-q inputs ($DRYDOWN_Q_OUTPUTS): chirps=$chirps modis=$modis dpet=$dpet morgan=$morgan"
}

prepare() {
    if [ ! -d "$MORGAN_REPO_DIR/.git" ]; then
        git clone -q "$MORGAN_REPO_URL" "$MORGAN_REPO_DIR" && git -C "$MORGAN_REPO_DIR" checkout -q "$MORGAN_REPO_COMMIT"
    fi
    seed_work
    write_paths
    cd "$DRYDOWN_Q_DIR" && pixi run python scripts/prepare.py --run "$RUN" --paths "$DRYDOWN_Q_PATHS"
}

analyze() {
    [ -f "$DRYDOWN_Q_OUTPUTS/prepared/station_day.parquet" ] || {
        echo "no prepared station_day; run prepare with CHIRPS and MODIS in place" >&2; exit 1; }
    write_paths
    (cd "$DRYDOWN_Q_DIR" && pixi run python scripts/analyze.py --run "$RUN" --paths "$DRYDOWN_Q_PATHS")
    publish_analyze
}

publish_analyze() {
    # The prepared sensors and station_day tables (not prepared/work, which prepare rebuilds),
    # the run folder, and the cache entries the run manifest names: every event (events,
    # event_days) and every fit, covariate and filter flag (analysis), before filtering.
    # Content-addressed by the run manifest, so a different run never overwrites this one.
    local manifest=$DRYDOWN_Q_OUTPUTS/runs/$RUN/manifest.json dest stage key
    [ -f "$manifest" ] || { echo "no run manifest; run analyze first" >&2; exit 1; }
    dest=$DRYDOWN_Q_KOPAH/$RUN-pet_$PET_SOURCE/$(sha256sum "$manifest" | cut -c1-12)
    find "$DRYDOWN_Q_OUTPUTS/prepared" -maxdepth 1 -type f | while read -r f; do
        s5 cp "$f" "$dest/prepared/$(basename "$f")"
    done
    s5 sync "$DRYDOWN_Q_OUTPUTS/runs/$RUN/" "$dest/runs/$RUN/"
    python3 -c 'import json,sys; [print(s, k) for s, k in json.load(open(sys.argv[1]))["stage_keys"].items()]' \
        "$manifest" | while read -r stage key; do
        if [ -d "$DRYDOWN_Q_OUTPUTS/cache/$stage/$key" ]; then
            s5 sync "$DRYDOWN_Q_OUTPUTS/cache/$stage/$key/" "$dest/cache/$stage/$key/"
        fi
    done
    echo "published $dest/"
}

case "$step" in
    stage-ismn) stage_ismn ;;
    fetch-chirps) fetch_chirps ;;
    fetch-modis) fetch_modis ;;
    fetch-pet) fetch_pet ;;
    prepare) prepare ;;
    analyze) analyze ;;
    publish-analyze) publish_analyze ;;
    *) echo "unknown step: $step" >&2; exit 2 ;;
esac
