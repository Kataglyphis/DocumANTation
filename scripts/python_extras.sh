#!/usr/bin/env bash
# Prints uv's options for all that the checks need and the interpreter can have.
set -euo pipefail

free_threaded="$(uv run --locked python -c 'import sysconfig; print(sysconfig.get_config_var("Py_GIL_DISABLED") or 0)')"
if [[ "${free_threaded}" == 1 ]]; then
  # OpenCV has no wheel for it, and a source build needs a compiler and many minutes.
  printf 'Free-threaded Python: md2pdfLib/film/person.py and its tests are left out\n' >&2
  printf '%s\n' '--extra dev'
else
  printf '%s\n' '--extra dev --extra film'
fi
