#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
# A portfolio deck may live in another, private repository; its output then lands in that directory's out/.
PORTFOLIO_DIR="$(cd "${PORTFOLIO_DIR:-${PROJECT_ROOT}/data/portfolio}" && pwd)"
PORTFOLIO_DOC="${PORTFOLIO_DOC:-portfolio}"
# A CV may live in a private repository too, with its profiles/ and letters/.
CV_DIR="$(cd "${CV_DIR:-${PROJECT_ROOT}/data/cv}" && pwd)"
# A PowerPoint deck may live in the repository it is about; its output then lands in that directory's out/.
DECK_DIR="$(cd "${DECK_DIR:-${PROJECT_ROOT}/data/deck}" && pwd)"
DECK_NAME="${DECK_NAME:-deck}"
# Git Bash would rewrite the container paths, so the host paths become Windows ones here and the rest stays as written.
case "$(uname -s)" in
    MINGW*|MSYS*)
        PROJECT_ROOT="$(cygpath -m "$PROJECT_ROOT")"
        PORTFOLIO_DIR="$(cygpath -m "$PORTFOLIO_DIR")"
        DECK_DIR="$(cygpath -m "$DECK_DIR")"
        CV_DIR="$(cygpath -m "$CV_DIR")"
        export MSYS_NO_PATHCONV=1
        ;;
esac
CONTAINER_RUNTIME="${CONTAINER_RUNTIME:-nerdctl}"
IMAGE="${IMAGE:-pandoc_all}"
STRICT_WARNINGS="${STRICT_WARNINGS:-0}"
CV_LANG="${CV_LANG:-english}"
# CV section set and summary, one file per target; see data/cv/profiles/README.md.
CV_PROFILE="${CV_PROFILE:-default}"
# Replaces CV_LANG in the basename of a tailored CV; the name half never comes from the caller.
CV_JOB_SUFFIX="${CV_JOB_SUFFIX:-}"

# The author name comes from the brand; identity is last in the tokens, so this skips brand.name.
BRAND_TOKENS="${PROJECT_ROOT}/style/brand.tokens.json"
identity_value() {
    sed -n '/"identity"/,$p' "$BRAND_TOKENS" \
        | sed -n "s/.*\"$1\"[[:space:]]*:[[:space:]]*\"\([^\"]*\)\".*/\1/p" \
        | head -1
}

usage() {
    printf 'Usage: %s <book|beamer|demo|example|pptx|deck|cv|letter|portfolio>\n' "$0" >&2
    printf '       letter: the cover letter data/cv/letters/<CV_PROFILE>.tex, typeset with that CV profile\n' >&2
    printf '       portfolio: the project slides <PORTFOLIO_DIR>/<PORTFOLIO_DOC>.tex\n' >&2
    printf '       deck: the PowerPoint deck <DECK_DIR>/deck.yml with its NN-*.md slides\n' >&2
    printf 'Environment: CONTAINER_RUNTIME=<nerdctl|docker> IMAGE=<container-image> STRICT_WARNINGS=0|1\n' >&2
    printf '             CV_LANG=<english|german>          (cv target only)\n' >&2
    printf '             CV_PROFILE=<data/cv/profiles/*>   (cv target only, default: default)\n' >&2
    printf '             CV_JOB_SUFFIX=<tag>               (cv target only, default: the language)\n' >&2
    printf '             CV_JOB=<output basename>          (cv target only, overrides both)\n' >&2
    printf '             CV_DIR=<directory>                (cv and letter, default: data/cv)\n' >&2
    printf '             PORTFOLIO_DIR=<directory>         (portfolio only, default: data/portfolio)\n' >&2
    printf '             PORTFOLIO_DOC=<basename>          (portfolio only, default: portfolio)\n' >&2
    printf '             DECK_DIR=<directory>              (deck only, default: data/deck)\n' >&2
    printf '             DECK_NAME=<basename>              (deck only, default: deck)\n' >&2
    exit 2
}

if [ $# -ne 1 ]; then
    usage
fi

# The strict gate's condition, written once; book passes --strict-warnings to its own script instead.
strict_step() {
    if [ "$STRICT_WARNINGS" = "1" ]; then
        CMD+=" && $1"
    fi
}

# finalize_deck.py is not a strict step: it draws every slide's look.
pptx_steps() {
    local preset="$1" output="/data/out/$2.pptx" metadata="${3:-}"
    CMD=". md2pdf/bin/activate && uv run python /md2pdfLib/presentation/pptx/make_reference.py /data/out/reference.pptx"
    CMD+=" && uv run python /md2pdfLib/build.py ${preset} $2.pptx"
    CMD+=" && uv run python /md2pdfLib/presentation/pptx/finalize_deck.py ${output} ${metadata}"
    strict_step "uv run python /md2pdfLib/check_build_log.py /data/out/${preset}.json --format pandoc-json"
    # The log gate cannot see a clean build that came out off-brand, so check the deck.
    strict_step "uv run python /md2pdfLib/presentation/pptx/verify_brand.py ${output}"
}

TARGET="$1"
MOUNTS=(-v "${PROJECT_ROOT}/md2pdfLib:/md2pdfLib" -v "${PROJECT_ROOT}/data:/data")

case "$TARGET" in
    book)
        CMD='. md2pdf/bin/activate && chmod +x /md2pdfLib/scripts/compile_with_glossaries.sh && /md2pdfLib/scripts/compile_with_glossaries.sh'
        if [ "$STRICT_WARNINGS" = "1" ]; then
            CMD+=" --strict-warnings"
        fi
        CMD+=" --type book"
        ;;
    beamer|demo)
        # demo is the showcase deck (presets.demo).
        CMD=". md2pdf/bin/activate && uv run python /md2pdfLib/build.py ${TARGET}"
        strict_step "uv run python /md2pdfLib/check_build_log.py /data/out/${TARGET}.json --format pandoc-json"
        ;;
    example)
        # The starter document: one pandoc call, no glossary/bibliography pass.
        CMD='. md2pdf/bin/activate && uv run python /md2pdfLib/build.py example'
        strict_step "uv run python /md2pdfLib/check_build_log.py /data/out/example.json --format pandoc-json"
        ;;
    pptx)
        pptx_steps pptx presentation
        ;;
    deck)
        if [ ! -f "${DECK_DIR}/deck.yml" ]; then
            printf 'No deck metadata %s/deck.yml\n' "$DECK_DIR" >&2
            exit 2
        fi
        # The name goes into the container's shell command.
        if [[ ! "$DECK_NAME" =~ ^[A-Za-z0-9._-]+$ ]]; then
            printf 'DECK_NAME "%s": use only letters, digits, dot, underscore and hyphen\n' "$DECK_NAME" >&2
            exit 2
        fi
        if [ "$DECK_DIR" != "${PROJECT_ROOT}/data/deck" ]; then
            mkdir -p "${DECK_DIR}/out"
            # Ignores itself, so a consumer needs no rule for build output.
            printf '*\n' > "${DECK_DIR}/out/.gitignore"
            MOUNTS+=(-v "${DECK_DIR}:/data/deck" -v "${DECK_DIR}/out:/data/out")
        fi
        pptx_steps deck "$DECK_NAME" /data/deck/deck.yml
        ;;
    cv|letter)
        # letter is the CV document with a letter body: only \cvletter and the prefix differ.
        case "$CV_LANG" in
            english|german) ;;
            *)
                printf 'Unknown CV_LANG "%s" (expected english or german)\n' "$CV_LANG" >&2
                exit 2
                ;;
        esac
        # The job name is the published filename, so the CV is a build output, not a committed binary.
        if [ ! -f "${CV_DIR}/profiles/${CV_PROFILE}.tex" ]; then
            printf 'Unknown CV_PROFILE "%s": %s/profiles/%s.tex does not exist\n' \
                "$CV_PROFILE" "$CV_DIR" "$CV_PROFILE" >&2
            exit 2
        fi
        CV_PREFIX="CV"
        if [ "$TARGET" = "letter" ]; then
            if [ ! -f "${CV_DIR}/letters/${CV_PROFILE}.tex" ]; then
                printf 'No cover letter for CV_PROFILE "%s": %s/letters/%s.tex does not exist\n' \
                    "$CV_PROFILE" "$CV_DIR" "$CV_PROFILE" >&2
                exit 2
            fi
            CV_PREFIX="Cover_Letter"
        fi
        if [ "$CV_DIR" != "${PROJECT_ROOT}/data/cv" ]; then
            mkdir -p "${CV_DIR}/out"
            MOUNTS+=(-v "${CV_DIR}:/data/cv" -v "${CV_DIR}/out:/data/out")
        fi
        # The tag is set with the profile (see the Makefile), never derived from its slug.
        CV_NAME="$(identity_value first_name)_$(identity_value last_name)"
        if [ "$CV_NAME" = "_" ]; then
            printf 'Could not read the author name from %s\n' "$BRAND_TOKENS" >&2
            printf 'Run: python style/generate_style.py --write\n' >&2
            exit 1
        fi
        CV_JOB="${CV_JOB:-${CV_PREFIX}_${CV_NAME}_${CV_JOB_SUFFIX:-$CV_LANG}}"
        # Language and profile go in as class option and \def, so cv.tex needs no edit.
        CV_ARG="\\def\\cvprofile{${CV_PROFILE}}"
        if [ "$TARGET" = "letter" ]; then
            CV_ARG="${CV_ARG}\\def\\cvletter{${CV_PROFILE}}"
        fi
        CV_ARG="${CV_ARG}\\PassOptionsToClass{${CV_LANG}}{myCV_METADATA}\\input{cv.tex}"
        CV_RUN="lualatex -interaction=nonstopmode -halt-on-error"
        CV_RUN+=" -output-directory=/data/out -jobname=${CV_JOB} '${CV_ARG}'"
        # Twice: the second pass resolves the hyperref bookmarks written by the first.
        CMD=". md2pdf/bin/activate && mkdir -p /data/out && cd /data/cv"
        CMD+=" && ${CV_RUN} && ${CV_RUN}"
        strict_step "uv run python /md2pdfLib/check_build_log.py /data/out/${CV_JOB}.log --format latex"
        ;;
    portfolio)
        if [ ! -f "${PORTFOLIO_DIR}/${PORTFOLIO_DOC}.tex" ]; then
            printf 'No portfolio %s/%s.tex\n' "$PORTFOLIO_DIR" "$PORTFOLIO_DOC" >&2
            exit 2
        fi
        if [ "$PORTFOLIO_DIR" != "${PROJECT_ROOT}/data/portfolio" ]; then
            mkdir -p "${PORTFOLIO_DIR}/out"
            MOUNTS+=(-v "${PORTFOLIO_DIR}:/data/portfolio" -v "${PORTFOLIO_DIR}/out:/data/out")
        fi
        PORTFOLIO_RUN="lualatex -interaction=nonstopmode -halt-on-error -output-directory=/data/out '${PORTFOLIO_DOC}.tex'"
        # Twice: the second pass reads the labels and bookmarks that the first one wrote.
        CMD="mkdir -p /data/out && cd /data/portfolio && ${PORTFOLIO_RUN} && ${PORTFOLIO_RUN}"
        strict_step ". /md2pdf/bin/activate && uv run python /md2pdfLib/check_build_log.py '/data/out/${PORTFOLIO_DOC}.log' --format latex"
        ;;
    *)
        usage
        ;;
esac

# Brand snippets and classes resolve by name from anywhere; the trailing colon keeps the default path.
BRAND_TEXINPUTS="/md2pdfLib/style:/md2pdfLib/cv/template/latex:/md2pdfLib/common/latex:/md2pdfLib/portfolio/latex:/md2pdfLib/presentation/latex:"

"${CONTAINER_RUNTIME}" run --rm \
  --entrypoint "" \
  -e "TEXINPUTS=${BRAND_TEXINPUTS}" \
  "${MOUNTS[@]}" \
  "$IMAGE" \
  sh -c "$CMD"
