#!/usr/bin/env bash
# Set up a clone of this repository on a Hyak (Klone) login node: install pixi (if
# missing), this repository's environment and drydown-q's (git submodule
# external/drydown-q), then run both test suites.
#
#   bash scripts/hpc/setup_hyak.sh
#
# Settings: config/hyak.env. pixi is installed without editing ~/.bashrc.
set -euo pipefail
source "$(dirname "$0")/../../config/hyak.env"

if ! command -v pixi > /dev/null; then
    curl -fsSL https://pixi.sh/install.sh | PIXI_HOME="$PIXI_HOME" PIXI_NO_PATH_UPDATE=1 bash
fi
mkdir -p "$WORK" "$REPO_DIR/logs"
cd "$REPO_DIR"
[ -f "$DRYDOWN_Q_DIR/pixi.toml" ] || git submodule update --init external/drydown-q

pixi install --locked                       # this repo: acquisition scripts, dataset build
pixi run test
(cd "$DRYDOWN_Q_DIR" && pixi install --locked && pixi run smoke)
echo "ready: drydown-q $(git -C "$DRYDOWN_Q_DIR" rev-parse --short HEAD 2>/dev/null || echo '?') in $DRYDOWN_Q_DIR"
