# AGENTS.md — DocumANTation

Rules and commands for agents and contributors. An explicit instruction from the user overrides
them. The family's own rules hold here too. Read them in
[the hub's AGENTS.md](https://github.com/Kataglyphis/ANTfrastructure/blob/develop/AGENTS.md), section
"Rules for every family repository".

## 1. What this project is

DocumANTation turns Markdown into a book, Beamer slides, a PowerPoint deck, a CV, a letter and a
portfolio, with Pandoc and LuaLaTeX in one container image (`pandoc_all`). It also ships
`sphinx-kataglyphis-theme`, the Sphinx theme and family menu of every Kataglyphis docs site. Every
colour, font and identity value comes from `style/brand.json`.

| Path | What lives there |
| --- | --- |
| `data/` | The Markdown and TeX sources of each document; output goes to `data/out/` |
| `md2pdfLib/` | Templates, presets, filters and scripts the container mounts |
| `md2pdfLib/pandoc_builder.py` | The shared Pandoc build logic |
| `md2pdfLib/presentation/pptx/` | The OOXML post-processing of the PowerPoint deck |
| `md2pdfLib/film/` | Pictures, films and sound through ArtCraft's programs; runs on the host, never in CI |
| `md2pdfLib/style/`, `md2pdfLib/themes/` | Generated from `style/brand.json`; never edit |
| `md2pdfLib/book/template/latex/` | The only copy of the book templates |
| `md2pdfLib/third_party/` | The `awesome-beamer` and `smile` submodules |
| `sphinx-kataglyphis-theme/` | The docs theme package `sphinx_kataglyphis`, with `family.json` |
| `style/` | `brand.json` and `generate_style.py`, which writes every brand copy |
| `scripts/` | Build wrappers, CI checks, `make_repo_logos.py` |
| `images/logos/` | Every family repository's logo |
| `docs-tooling/` | The start-page template for a docs site |

## 2. What ANTfrastructure owns — links only

The hub is a separate checkout here (`../ANTfrastructure` locally, `antfrastructure-tools/` in CI),
never a submodule: it vendors this repository, so a link back would be a cycle.

| Topic | Where |
| --- | --- |
| Every topic, by owning page | [INDEX.md](https://github.com/Kataglyphis/ANTfrastructure/blob/develop/docs/INDEX.md) |
| Family rules | [the hub's AGENTS.md](https://github.com/Kataglyphis/ANTfrastructure/blob/develop/AGENTS.md) |
| How the docs sites are built and checked | [docs-sites.md](https://github.com/Kataglyphis/ANTfrastructure/blob/develop/docs/docs-sites.md) |
| Version pins synced from the hub | [dependency-updates.md](https://github.com/Kataglyphis/ANTfrastructure/blob/develop/docs/dependency-updates.md) |
| Writing docs | [writing-docs.md](https://github.com/Kataglyphis/ANTfrastructure/blob/develop/docs/writing-docs.md) |

## 3. Critical invariant: submodule pins

- `md2pdfLib/third_party/awesome-beamer` and `md2pdfLib/third_party/smile` are recorded gitlinks.
  `git submodule update --init --recursive` restores them; `lint-gates.yml` checks them.
- A change adds a file to `changelog.d/` and leaves `CHANGELOG.md` alone
  ([how](https://github.com/Kataglyphis/ANTfrastructure/blob/develop/docs/changelog-entries.md)).
- Pandoc, uv and Python in the `Dockerfile` are synced from the hub's `versions.env`. Bump them
  there, never here ([how](docs/project-info.md#external-dependencies)).
- The hub vendors this repository and pins it. A theme change reaches a family site only after the
  hub's `third_party/DocumANTation` pin moves, and each consumer's hub pin after it.
- `family.json` lists every family site. A new repository needs an entry and a logo here first
  ([how](docs/docs-theme.md#adding-or-renaming-a-site)).

## 4. Pitfalls specific to this project

Python:

- Annotate every function; use `str | None` unions. Code stays 3.14-compatible.
- Use `pathlib.Path` for every path, `check=True` on every `subprocess.run()`.
- Give every public function a docstring: one summary line, Args and Returns only where not obvious.
- A `__main__` block calls `main()`, which parses the arguments; nothing else reads `sys.argv`.
- Raise `BuildError` (from `md2pdfLib.pandoc_builder`) or `sys.exit(1)`; never fail silently.
- `pyproject.toml` is authoritative for Ruff, ty and pytest; read it, not a copy.
- In `md2pdfLib/presentation/pptx/`, use the helpers in `pptx_common.py` and never add a bare
  `import pptx_common` fallback ([why](docs/build-pipeline.md#the-pptx-package)).

Shell:

- Start every script with `#!/usr/bin/env bash` and `set -euo pipefail`.
- Name outputs through `OUTPUT_NAME` or an argument, never a fixed name.
- Run `biber`, `makeglossaries` and `makeindex` in `data/out/`, in a subshell: `(cd data/out && ...)`.
- Guard every `rm -rf` with `${VAR:?}`; reach sibling scripts through `"$(dirname "$0")"`.
- `md2pdfLib/scripts/compile_with_glossaries.sh` takes only `--type` and `--strict-warnings`.

LaTeX, Pandoc and the brand:

- Never set a colour, a font or an identity value by hand. They come from
  [`style/`](style/README.md) and the [profile](style/README.md#personal-details).
  `tests/test_identity_is_single_source.py` fails a copy.
- Use `\providecommand`, never `\newcommand`, in LaTeX headers, so metadata can override a value.
- Use LuaLaTeX only, with `-output-directory=data/out`.
- Keep book templates only in `md2pdfLib/book/template/latex/`; never copy one.
- Write `documentclass:` paths relative to the repository root. Set code highlighting in
  `md2pdfLib/presets.py`, through Pandoc's `--syntax-highlighting`.
- `md2pdfLib/pandoc/base.yml` holds the `book` metadata; a type's own `md2pdfLib/<type>/pandoc/metadata.yml` holds the
  rest. Never repeat a value in both a metadata file and preset arguments.
- A new metadata file goes into `YAML_TARGETS` in `style/generate_style.py`, or it builds without the
  brand ([adding a document type](docs/build-pipeline.md#adding-a-document-type)).
- Keep a real portfolio in a private repository ([how](docs/getting-started.md#portfolio)).
- Keep a real CV and its letters in a private repository; `data/cv/` holds placeholders
  ([how](docs/getting-started.md#cv)).

Builds and CI:

- Use `nerdctl` locally; the scripts take `CONTAINER_RUNTIME=docker` where nerdctl is missing.
  Check that BuildKit runs before `nerdctl build`: `systemctl --user status buildkit.service`.
- Add no workflow that builds the `Dockerfile` or a document: the `texlive-full` image costs more per
  push than it catches. So build strict locally before a release
  ([strict checks](docs/build-pipeline.md#strict-warning-checks)).
- Keep `texlive-full` ([why](docs/project-info.md#external-dependencies)). Never commit `data/out/`.
- Add no per-document wrapper script; use `build.py` or `scripts/build_in_container.sh`.
- Change theme colours in `style/brand.json`, then `generate_style.py --write`; check a theme change
  in light and dark mode and at 400 px ([the docs theme](docs/docs-theme.md#changing-the-look)).

## 5. Build, run, test

| Task | Command | Runs in |
| --- | --- | --- |
| Build the image, once | `nerdctl build . -t pandoc_all` | host |
| Build a document | `./scripts/build_in_container.sh {book\|beamer\|demo\|example\|pptx\|deck\|cv\|letter\|portfolio}` | the image, started by the script |
| The same through make | `make {book\|beamer\|demo\|example\|pptx\|deck\|cv\|portfolio}` | the image |
| A CV or letter in another repository | `CV_DIR=<dir> CV_PROFILE=<profile> ./scripts/build_in_container.sh {cv\|letter}` ([how](docs/getting-started.md#cv)) | the image |
| A deck in another repository | `DECK_DIR=<dir> DECK_NAME=<name> ./scripts/build_in_container.sh deck` ([how](docs/deck-components.md)) | the image |
| Pictures of a deck's slides | `./scripts/preview_deck.sh <deck>.pptx <dir>` | its own image |
| Strict build | `STRICT_WARNINGS=1 ./scripts/build_in_container.sh book` | the image |
| A Pandoc target on the host | `uv run python build.py {book\|beamer\|demo\|example\|pptx}` | host |
| Ruff | `bash ../ANTfrastructure/linux/scripts/refactor-python.sh --root "$PWD" --check` | host |
| ty | `ANTFRASTRUCTURE_DIR=../ANTfrastructure bash scripts/check-python-types.sh` | host |
| ShellCheck | `git ls-files -z '*.sh' \| xargs -0 uv run --extra dev shellcheck` | host |
| Tests | `uv run --extra dev --extra film pytest tests/ -q` | host |
| Brand drift | `uv run python style/generate_style.py --check` | host |
| Logos | `python scripts/make_repo_logos.py` | host |
| Docs site | `uv run --extra docs sphinx-build -W -b html docs docs/_build/html` | host |
| Dependency updates | `bash scripts/renovate-local.sh --apply --dry-run` | host |

`--extra dev` brings ty, pytest and the theme package. `--extra film` brings OpenCV. Free-threaded
Python has none. The Pandoc filter tests skip without `pandoc`; run them in the image ([how](docs/project-info.md#development-tooling)). Debug one stage
by hand: [getting-started.md § Running the container manually](docs/getting-started.md#running-the-container-manually).

Workflows, each described in [docs/ci.md](docs/ci.md): `linux-x64.yml`, `docs.yml`, `release.yml`,
`lint-gates.yml`, `python-refactor.yml`, `code-quality-report.yml`, `security-audit.yml`, `codeql.yml`. Only the owner moves `main`,
and every push to `main` is a theme release ([how](docs/ci.md#releasing-the-theme)).

## 6. Docs owned by this repo

| Page | Holds |
| --- | --- |
| [docs/getting-started.md](docs/getting-started.md) | Clone, build the image, build each document, live rebuilds |
| [docs/overview.md](docs/overview.md) | The document types, the layout and the entry points |
| [docs/build-pipeline.md](docs/build-pipeline.md) | Each target's stages, the pptx package, strict checks, a new document type |
| [docs/rendering-evidence.md](docs/rendering-evidence.md) | Scoped B1/B2 builder evidence; regenerate with `python3 ../ANTfrastructure/linux/scripts/parity_manifest.py --root . --write` |
| [docs/deck-components.md](docs/deck-components.md) | The `deck` target: its Markdown, slide tones, and how to add a component |
| [docs/deck-figures.md](docs/deck-figures.md) | The figures of a deck: what each one is for and its Markdown |
| [docs/films.md](docs/films.md) | Slides, cut-out pictures, films and sound from start to end, and the `md2pdfLib/film/` package |
| [docs/film-city.md](docs/film-city.md) | A film of a speaker over a chip city: the clock, the cut-out, the flight |
| [docs/docs-theme.md](docs/docs-theme.md) | `setup_theme()`, the family menu, `family.json`, a start page |
| [docs/ci.md](docs/ci.md) | The workflows and the theme release |
| [docs/project-info.md](docs/project-info.md) | Tooling, the version table, dependency updates |
| [docs/gallery.md](docs/gallery.md) | What each output looks like |
| [style/README.md](style/README.md) | The brand and every file generated from it |
| [data/cv/README.md](data/cv/README.md) | The example CV and letter |
