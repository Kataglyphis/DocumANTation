# Project Information

## Development Tooling

| Tool | Does |
| --- | --- |
| `uv` | Local Python environments and command execution |
| `ruff` | Linting and formatting checks |
| `ty` | Static type checks for the Python build logic |
| Sphinx | Builds this documentation site |

The Linux CI lint and format gate uses ANTfrastructure's tracked-Python helper. It checks every
Python file owned by this repository and skips the contents of nested Git submodules. The ty
wrapper uses the same tracked-file helper for the existing type-check directories. Run
`bash ../ANTfrastructure/linux/scripts/refactor-python.sh --root "$PWD" --check` and
`ANTFRASTRUCTURE_DIR=../ANTfrastructure bash scripts/check-python-types.sh` from this repo when
ANTfrastructure is checked out beside it. Reports go to ignored `logs/code-quality/`.

`tests/test_brand_divs_filter.py` drives `md2pdfLib/common/filters/brand-divs.lua` through a real
`pandoc` and skips where none is installed. `tests/test_slides_filter.py` does so for the slides.
CI installs the Dockerfile's Pandoc first. `tests/test_beamer_build.py` and
`tests/test_portfolio_target.py` build small decks with LuaLaTeX, which CI does not have. So run them
in the image after a change to the slides' theme:

```bash
nerdctl run --rm --entrypoint "" -v "$(pwd):/repo" -w /repo pandoc_all \
  sh -c '. /md2pdf/bin/activate && uv pip install -q pytest sphinx && python -m pytest tests/test_*_filter.py tests/test_beamer_build.py tests/test_portfolio_target.py -o addopts=""'
```

## External Dependencies

The `pandoc_all` container image carries everything the builds need: chiefly `pandoc` for the
Markdown conversion and TeX Live/LuaLaTeX for the PDFs, plus the `awesome-beamer` and `smile`
presentation-theme submodules. No target loads these two any more. `update_own_sty.sh` copies them
into a local TeX tree.

| Component | Version | Source |
| --- | --- | --- |
| Ubuntu | 26.04 | `FROM ubuntu:26.04` in the `Dockerfile` |
| Pandoc | 3.14 | `ARG PANDOC_VERSION`, a SHA256-checked `.deb`, synced from ANTfrastructure |
| TeX Live | 2025 | Ubuntu's `texlive-full`, on purpose |
| uv | 0.13.13 | `ARG UV_VERSION`, a pinned installer, synced from ANTfrastructure |
| Pygments | >=2.17, locked in `uv.lock` | a runtime dependency in `pyproject.toml` |
| Python | 3.15.2 | `ARG PYTHON_VERSION`, uv-managed, synced from ANTfrastructure |

The `Dockerfile` and `uv.lock` are authoritative; `tests/test_docs_versions.py` fails when the
Ubuntu, Pandoc, uv or Python row differs from the `Dockerfile`.

Keep `texlive-full`; do not split it into collections. A document may pull in any LaTeX package,
and a missing collection fails a build late and obscurely.

**ANTfrastructure** keeps the full list, with each component's version, upstream and license:
[Third-Party Software & Licenses](https://github.com/Kataglyphis/ANTfrastructure/blob/develop/docs/third-party-licenses.md#documentation-image-pandoc_all),
under *Documentation Image (`pandoc_all`)*. It vendors this repository as a submodule and holds
the image's Pandoc and uv pins; the image itself is built locally with `nerdctl build`, by no
workflow.

`PANDOC_VERSION` and `UV_VERSION` in the `Dockerfile` are ARG defaults synced from
ANTfrastructure's linux/scripts/01-core/versions.env. Bump them there, not in the `Dockerfile`,
and run `python3 docs/scripts/sync_versions.py --write` **in the ANTfrastructure checkout** (the
script lives there, not here). It rewrites the copy in that checkout's
`third_party/DocumANTation` submodule, and the bump is committed here from there.

This repository is the single source of the shared Kataglyphis docs theme
(`sphinx-kataglyphis-theme/`) and docs tooling (`docs-tooling/`), which downstream repositories
consume as a submodule.
The theme's wheel and sdist carry `sphinx-kataglyphis-theme/LICENSE`, a copy of the root
`LICENSE`: a package cannot include a file outside its project directory. Change both together;
`tests/test_theme.py` fails when they differ.

## Dependency updates

Run `bash scripts/renovate-local.sh --apply --dry-run` to review the plan, then
`bash scripts/renovate-local.sh --apply` to update supported manifests and lockfiles. The wrapper
reads this repository's `.github/renovate.json` and delegates to ANTfrastructure's shared
Renovate driver. It uses a sibling ANTfrastructure checkout (`../ANTfrastructure`),
`antfrastructure-tools/`, or `ANTFRASTRUCTURE_DIR` when available. Otherwise it clones the latest
`develop` into a temporary directory and removes it after the run. It cannot be a submodule here
because ANTfrastructure already vendors DocumANTation. The driver bootstraps pinned Node and
Renovate and reads a GitHub CLI login or `GITHUB_COM_TOKEN` for GitHub dependency lookups.

The shared driver updates the direct `awesome-beamer` and `smile` submodules to the latest commit
on each remote default branch during `--apply`. It initializes missing checkouts first. The report
and dry run show the target commits without cloning the submodules.
The read-only `renovate-entrypoint.yml` workflow checks the wrapper and shared preset on pushes
and pull requests.
See [ANTfrastructure's dependency update guide](https://github.com/Kataglyphis/ANTfrastructure/blob/develop/docs/dependency-updates.md)
for the driver's exit codes and lockfile rules.

Contributing, the licence (MIT) and contact are the family's: [repository-family.md](https://github.com/Kataglyphis/ANTfrastructure/blob/develop/docs/repository-family.md).
