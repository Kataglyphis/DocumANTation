#!/usr/bin/env bash
# A PDF and one PNG per slide of a finished deck, as LibreOffice draws them, in a container without a network.
set -euo pipefail

if [ "$#" -lt 2 ] || [ "$#" -gt 3 ]; then
    printf 'usage: %s DECK.pptx OUTPUT_DIR [DPI]\n' "$0" >&2
    exit 2
fi
deck="$1"
[ -f "$deck" ] || { printf 'no deck at %s\n' "$deck" >&2; exit 2; }
mkdir -p "$2"
here="$(cd "$(dirname "$0")" && pwd)"
deck_dir="$(cd "$(dirname "$deck")" && pwd)"
out_dir="$(cd "$2" && pwd)"
# Git Bash would rewrite the container paths, so the host paths become Windows ones here and the rest stays as written.
case "$(uname -s)" in
    MINGW*|MSYS*)
        here="$(cygpath -m "$here")"
        deck_dir="$(cygpath -m "$deck_dir")"
        out_dir="$(cygpath -m "$out_dir")"
        export MSYS_NO_PATHCONV=1
        ;;
esac
runtime="${CONTAINER_RUNTIME:-nerdctl}"
image="${PREVIEW_IMAGE:-deck_preview}"

"$runtime" image inspect "$image" > /dev/null 2>&1 \
    || "$runtime" build -t "$image" -f "$here/preview.Dockerfile" "$here"
# shellcheck disable=SC2016
"$runtime" run --rm --network none -v "${deck_dir}:/deck:ro" -v "${out_dir}:/out" "$image" bash -c '
    set -euo pipefail
    name="$(basename "$1" .pptx)"
    soffice --headless --convert-to pdf --outdir /tmp "/deck/$1" > /tmp/log 2>&1
    [ -s "/tmp/$name.pdf" ] || { cat /tmp/log >&2; echo "LibreOffice made no PDF" >&2; exit 1; }
    find /out -maxdepth 1 -name "$name-slide-*.png" -delete
    cp "/tmp/$name.pdf" /out/
    pdftoppm -r "$2" -png "/tmp/$name.pdf" "/out/$name-slide"
    printf "%s slides\n" "$(find /out -maxdepth 1 -name "$name-slide-*.png" | wc -l)"
' preview "$(basename "$deck")" "${3:-110}"
