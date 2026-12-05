<div align="center">
  <a href="https://jonasheinle.de">
    <img src="images/logos/documantation.svg" alt="DocumANTation logo: an open book with the ant as its figure" width="200" />
  </a>

  <h1>DocumANTation</h1>

  <h4>One brand, one toolchain → book, slides, PowerPoint, CV and a docs site. Containerized, reproducible, pixel-perfect.</h4>
</div>

<!-- readme-badges:start -->
<table align="center">
<tr><td align="right"><b>Build</b></td><td><a href="https://github.com/Kataglyphis/DocumANTation/actions/workflows/linux-x64.yml"><img alt="Linux x64" src="https://img.shields.io/github/actions/workflow/status/Kataglyphis/DocumANTation/linux-x64.yml?branch=develop&amp;label=Linux%20x64&amp;style=flat-square"></a> <a href="https://github.com/Kataglyphis/DocumANTation/actions/workflows/docs.yml"><img alt="Docs" src="https://img.shields.io/github/actions/workflow/status/Kataglyphis/DocumANTation/docs.yml?branch=develop&amp;label=Docs&amp;style=flat-square"></a></td></tr>
<tr><td align="right"><b>Release</b></td><td><a href="https://github.com/Kataglyphis/DocumANTation/actions/workflows/release.yml"><img alt="Release" src="https://img.shields.io/github/actions/workflow/status/Kataglyphis/DocumANTation/release.yml?branch=main&amp;label=Release&amp;style=flat-square"></a></td></tr>
<tr><td align="right"><b>Quality</b></td><td><a href="https://github.com/Kataglyphis/DocumANTation/actions/workflows/submodule-pins.yml"><img alt="Submodule pins" src="https://img.shields.io/github/actions/workflow/status/Kataglyphis/DocumANTation/submodule-pins.yml?branch=develop&amp;label=Submodule%20pins&amp;style=flat-square"></a> <a href="https://github.com/Kataglyphis/DocumANTation/actions/workflows/code-quality-report.yml"><img alt="Code quality" src="https://img.shields.io/github/actions/workflow/status/Kataglyphis/DocumANTation/code-quality-report.yml?branch=develop&amp;label=Code%20quality&amp;style=flat-square"></a> <a href="https://github.com/Kataglyphis/DocumANTation/actions/workflows/python-static.yml"><img alt="Python static" src="https://img.shields.io/github/actions/workflow/status/Kataglyphis/DocumANTation/python-static.yml?branch=develop&amp;label=Python%20static&amp;style=flat-square"></a> <a href="https://github.com/Kataglyphis/DocumANTation/actions/workflows/lint-gates.yml"><img alt="Quality gates" src="https://img.shields.io/github/actions/workflow/status/Kataglyphis/DocumANTation/lint-gates.yml?branch=develop&amp;label=Quality%20gates&amp;style=flat-square"></a></td></tr>
<tr><td align="right"><b>Security</b></td><td><a href="https://github.com/Kataglyphis/DocumANTation/actions/workflows/security-audit.yml"><img alt="Security audit" src="https://img.shields.io/github/actions/workflow/status/Kataglyphis/DocumANTation/security-audit.yml?branch=develop&amp;label=Security%20audit&amp;style=flat-square"></a> <a href="https://github.com/Kataglyphis/DocumANTation/actions/workflows/github-code-scanning/codeql"><img alt="CodeQL" src="https://img.shields.io/github/actions/workflow/status/Kataglyphis/DocumANTation/github-code-scanning/codeql?label=CodeQL&amp;style=flat-square"></a> <a href="https://github.com/Kataglyphis/DocumANTation/actions/workflows/renovate-entrypoint.yml"><img alt="Renovate" src="https://img.shields.io/github/actions/workflow/status/Kataglyphis/DocumANTation/renovate-entrypoint.yml?branch=develop&amp;label=Renovate&amp;style=flat-square"></a></td></tr>
<tr><td align="right"><b>Tools</b></td><td><a href="https://github.com/Kataglyphis/DocumANTation/actions/workflows/python-refactor.yml"><img alt="Refactor preview" src="https://img.shields.io/github/actions/workflow/status/Kataglyphis/DocumANTation/python-refactor.yml?branch=develop&amp;label=Refactor%20preview&amp;style=flat-square"></a></td></tr>
<tr><td align="right"><b>Community</b></td><td><a href="https://github.com/Kataglyphis/DocumANTation"><img alt="Top language" src="https://img.shields.io/github/languages/top/Kataglyphis/DocumANTation?style=flat-square"></a> <a href="https://www.youtube.com/channel/UC3LZiH4sZzzaVBCUV8knYeg"><img alt="YouTube" src="https://img.shields.io/badge/YouTube-Kataglyphis-FF0000?logo=youtube&amp;logoColor=white&amp;style=flat-square"></a> <a href="https://twitter.com/Cataglyphis_"><img alt="X" src="https://img.shields.io/badge/X-@Cataglyphis__-000000?logo=x&amp;logoColor=white&amp;style=flat-square"></a> <a href="https://www.paypal.com/donate/?hosted_button_id=BX9AVVES2P9LN"><img alt="Donate" src="https://img.shields.io/badge/Donate-PayPal-00457C?logo=paypal&amp;logoColor=white&amp;style=flat-square"></a></td></tr>
</table>
<!-- readme-badges:end -->

[**Docs site**](https://kataglyphis.github.io/DocumANTation/)

Formulate everything in Markdown, use LaTeX's power through Pandoc, and build it in one
container. A print-ready book, a Beamer slide deck, a PowerPoint deck, a bilingual CV, a
primitives showcase and a Sphinx docs site all take their colours, fonts, code-block palette
**and author details** from a single `style/brand.json`: change one value, run
`generate_style.py --write`, and every output rebrands at once. The same brand ships as
`sphinx-kataglyphis-theme`, the theme the Kataglyphis docs sites use.

<p align="center">
  <a href="images/book-title.png"><img src="images/book-title.png" alt="Book title page with desert ant logo" width="200" /></a>
  <a href="images/book-page.png"><img src="images/book-page.png" alt="Book page with dark code block" width="280" /></a>
  <a href="images/beamer-slide.png"><img src="images/beamer-slide.png" alt="Beamer slide" width="280" /></a>
  <a href="images/cv-page.png"><img src="images/cv-page.png" alt="CV page" width="280" /></a>
</p>

## Highlights

- **Slides and deck from one source**: `data/presentation/` renders to Beamer and to pptx, so the two cannot disagree.
- **Brand-consistent code blocks**: `brand.json` → Pandoc, Pygments, LaTeX and CSS, the same dark palette everywhere.
- **Identity is a token too**: author, URL, GitHub handle and institute are generated, never retyped.
- **Containerized builds**: one Dockerfile, pinned Pandoc (SHA256-verified) and uv; the host needs only a container runtime.
- **Strict build gates**: `STRICT_WARNINGS=1` turns Pandoc and LaTeX warnings into failures, locally, since CI compiles no LaTeX.
- **Bilingual CV from one source**: `CV_LANG=english|german`, with application profiles including SkillCorner and cover letters in the same class.

## Quick start

`make cv-scaleway-backend letter-scaleway-backend STRICT_WARNINGS=1` builds the separate English Scaleway Python / DevOps application.

`make letter-skillcorner-cv STRICT_WARNINGS=1` builds the English SkillCorner Computer Vision Scientist cover letter.

For Chipiron's AI Engineer application, run `make cv-chipiron-ai STRICT_WARNINGS=1`.
This English profile emphasizes vision model deployment, datasets, diffusion-based evaluation and GPU optimization.
It includes medical-imaging coursework from both degrees; `make letter-chipiron-ai STRICT_WARNINGS=1` builds the matching cover letter.

For the Scaleway Software Engineer application, run `make cv-scaleway-software STRICT_WARNINGS=1`.
The profile emphasizes Go gateway plugins, Linux, CI/CD, monitoring and runbooks.
It also includes institute GitLab repository maintenance in Python, Rust and C++.

```bash
git clone --recurse-submodules --branch develop https://github.com/Kataglyphis/DocumANTation.git
cd DocumANTation
nerdctl build . -t pandoc_all            # once; BuildKit must be running
./scripts/build_in_container.sh book     # or beamer, demo, example, pptx, cv, letter
```

Everything lands in `data/out/`. With `make` installed, `make book` (and every other target)
does the same. Prerequisites, every target, live rebuilds and the docs site:
[docs/getting-started.md](docs/getting-started.md).

## Documentation

| Topic | Read |
| --- | --- |
| What each output looks like | [docs/gallery.md](docs/gallery.md) |
| Layout, document types, features, and why not just Pandoc | [docs/overview.md](docs/overview.md) |
| Prerequisites, every target, live demo mode, the docs site | [docs/getting-started.md](docs/getting-started.md) |
| The Pandoc and LuaLaTeX stages of each target | [docs/build-pipeline.md](docs/build-pipeline.md) |
| Tooling, the image's dependencies and their pins | [docs/project-info.md](docs/project-info.md) |
| Update dependencies with Renovate | [docs/project-info.md](docs/project-info.md#dependency-updates) |
| Quality reports, Ruff, ty, refactor previews | [quality tooling](https://github.com/Kataglyphis/ANTfrastructure/blob/develop/docs/code-quality-tooling.md) |
| Known work | [BACKLOG.md](BACKLOG.md) |
| Changes | [CHANGELOG.md](CHANGELOG.md) |
| The brand and the files generated from it | [style/README.md](style/README.md) |
| CV profiles and cover letters | [data/cv/README.md](data/cv/README.md) |
| The Sphinx templates downstream repositories consume | [docs-tooling/README.md](docs-tooling/README.md) |
| Reporting a vulnerability | [SECURITY.md](SECURITY.md) |
| Rules for agents and contributors, including shared Bash/PowerShell reuse | [AGENTS.md](AGENTS.md) |

The Linux Ruff and ty gates use ANTfrastructure's shared tracked-file helper, so they scan this
repository's Python files without descending into theme submodules.

## Contributing and contact

DocumANTation is one of the [Kataglyphis repositories](https://github.com/Kataglyphis/ANTfrastructure/blob/develop/docs/repository-family.md),
which share one way to contribute and one contact. Licence: MIT, see [LICENSE](LICENSE).
