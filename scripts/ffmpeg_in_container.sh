#!/usr/bin/env bash
# ffmpeg from the family image on the files of the current folder, without a network.
set -euo pipefail

IMAGE="${FFMPEG_IMAGE:?name an image with ffmpeg; the family image comes from ci-image-ref.sh in ANTfrastructure}"

exec "${CONTAINER_RUNTIME:-nerdctl}" run --rm --network none \
  -v "${PWD}:/films" -w /films \
  --entrypoint /opt/ffmpeg/bin/ffmpeg \
  "$IMAGE" "$@"
