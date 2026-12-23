#!/usr/bin/env bash
# ffmpeg from the family image on the files of the current folder, without a network.
set -euo pipefail

IMAGE="${FFMPEG_IMAGE:-ghcr.io/kataglyphis/kataglyphis_beschleuniger:latest}"

exec "${CONTAINER_RUNTIME:-nerdctl}" run --rm --network none \
  -v "${PWD}:/films" -w /films \
  --entrypoint /opt/ffmpeg/bin/ffmpeg \
  "$IMAGE" "$@"
