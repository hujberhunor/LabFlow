#!/usr/bin/env bash
set -euo pipefail

IMAGE_NAME="labflow:local"

if ! podman image exists "${IMAGE_NAME}"; then
  podman build -t "${IMAGE_NAME}" -f Containerfile .
fi

mkdir -p input/pdf output/text output/plots

podman run --rm \
  -v "$(pwd):/work:Z" \
  -w /work \
  "${IMAGE_NAME}" \
  python -m src.main
