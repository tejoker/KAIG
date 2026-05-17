#!/usr/bin/env bash
# Upload the KAIG HuggingFace dataset.
#
# Prerequisites:
#   1. pip install huggingface_hub
#   2. huggingface-cli login   (paste a write token)
#   3. python scripts/build_hf_dataset.py   (or `make hf-data`) to produce hf/data/*.parquet
#
# Usage:
#   HF_OWNER=tejoker bash hf/upload.sh
#   HF_OWNER=tejoker HF_REPO=kaig bash hf/upload.sh
#
# This script does NOT push anything until you explicitly run it. The
# parent `make hf-upload` target is the recommended entry point.

set -euo pipefail

OWNER="${HF_OWNER:?set HF_OWNER e.g. tejoker}"
REPO_NAME="${HF_REPO:-kaig}"
REPO_ID="${OWNER}/${REPO_NAME}"

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${REPO_ROOT}"

if [[ ! -d hf/data ]]; then
  echo "hf/data does not exist; run 'make hf-data' first." >&2
  exit 1
fi

if ! command -v huggingface-cli >/dev/null 2>&1; then
  echo "huggingface-cli not on PATH. Install with: pip install huggingface_hub" >&2
  exit 1
fi

echo "uploading to dataset repo: ${REPO_ID}"

# Parquet data dir
huggingface-cli upload "${REPO_ID}" hf/data \
  --repo-type=dataset --path-in-repo=data

# Dataset card (must be at repo root as README.md)
huggingface-cli upload "${REPO_ID}" hf/README.md \
  --repo-type=dataset --path-in-repo=README.md

# Loader convenience script
huggingface-cli upload "${REPO_ID}" hf/load_kaig.py \
  --repo-type=dataset --path-in-repo=load_kaig.py

# Data license
huggingface-cli upload "${REPO_ID}" hf/DATA-LICENSE \
  --repo-type=dataset --path-in-repo=DATA-LICENSE

# gitattributes hint (HF handles LFS automatically but this is courteous)
if [[ -f hf/.gitattributes ]]; then
  huggingface-cli upload "${REPO_ID}" hf/.gitattributes \
    --repo-type=dataset --path-in-repo=.gitattributes
fi

echo "done. view at https://huggingface.co/datasets/${REPO_ID}"
