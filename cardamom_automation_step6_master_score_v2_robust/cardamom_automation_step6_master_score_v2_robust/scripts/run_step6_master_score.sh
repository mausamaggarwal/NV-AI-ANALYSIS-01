#!/usr/bin/env bash
set -e
cd "$(dirname "$0")/.."
echo "Running NV Cardamom Market Intelligence - Step 6 Master Score"
python3 src/master_score_combiner.py
echo "Done. Check outputs/"
