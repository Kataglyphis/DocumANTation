# Changelog

## Unreleased

### 2026-12-29 — `main` repeats no check

- `linux-x64.yml` and `docs.yml` no longer run on a push to `main`, which only takes a commit that `develop` has checked.

## 0.3.0

### 2026-12-29 — A release is built once

- `release.yml` with `candidate=true` builds a release on `develop` and keeps its files. `main` then publishes them for
  exactly that commit ([how](docs/ci.md#releasing-the-theme)).

### 2026-12-27 — The same badges as every repository

- The badges follow the hub's one set: the same names in the same order in every repository, and the rest behind
  `All workflows`. A badge turns red only for a run on the default branch.

- `data/cv/` is an example with placeholder text now. The real CV, its profiles and letters moved to a private repository,
  and their make targets with them.
- `CV_DIR` builds a CV and its letters from a folder outside this repository, as `PORTFOLIO_DIR` does for a portfolio.
- The container follows the hub: uv 0.14.0, Python 3.15.3 and Pandoc 3.15.
- Every docs site has a new look. Web rules read roles such as `--kg-panel`, each with a light and a dark side, so
  the theme has no second set of rules for dark mode. The start page opens with a hero: the tagline, the first steps,
  and the demo's picture or the sky compass. Cards became one ruled index, tables lost their filled header, and
  each code block has a copy button. Corners are square and titles large, as on the slides; the shared button in
  `brand.css` and both API sheets follow.
- Personal details come from the Kataglyphis profile. `style/profile.json` is its copy, and
  `generate_style.py --pull-profile` fetches a change. `identity` in `brand.json` keeps only what documents need.
- Every document shows the profile's e-mail, the CV and the portfolio too. `\brandEmail` and the token
  `identity.email` hold it now; `\brandContactEmail` and `identity.contact_email` are gone.
- Slides name no institute by default, so `\brandInstitute` and `identity.institute` are gone. A PDF deck may set
  `institute:` itself.
- `style/brand.json`: `roles` replaces `colors_dark`, and `brand()["roles"]["link"]` is `[light, dark]`. White text on
  the bright accent had a contrast of 1.9 to 1; a test now holds every text role at 4.5 to 1.
- `family.json` names a site's live demo. The family bar, the start page and the demo's pictures link it from there.
- `style/brand.css` also carries the parts that apps share: the button, the sky compass and the start screen. Add
  `rustdoc.css`, the Rust API pages' sheet, beside `dartdoc.css`.
- Add the `deck` target: a PowerPoint deck from Markdown in any repository, named by `DECK_DIR` and `DECK_NAME`. Every
  part is a native object that you can still edit. `data/deck/` shows them all, and `docs/deck-components.md` and
  `docs/deck-figures.md` explain them.
- A deck has a cover picture, a contents slide with one block per slide, numbered sections with a sentence and a
  picture, and a closing slide for links. A heading picks one of five colour tones, as in `{tone=night}`. Plain text,
  tables, pictures and code follow the same look, and a link to a heading jumps to its slide.
- Text for a deck: `points` and `cards` for short texts, `stats` and `hero` for big numbers or one sentence, `wall` for
  many names, `dialog` for a chat, `corrections` for wrong and right answers side by side. `photo` shows a picture with
  frames on what matters, and `band` sets a part of the slide in another tone.
- Figures for a deck:
  - `table` holds exact values, `chart` compares bars, and `chart .stack` shows the parts of a sum.
  - `scatter` shows two qualities at once and `dots` counts one by one. `lanes` shows how often a quick one finishes while
    a slow one works, and `area` how small one amount is beside another.
  - `path` shows steps and how far you are, `plugs` what plugs into what, `chip` the cores of a chip, and `spec` the
    length of their vectors.
- `scripts/preview_deck.sh` turns a finished deck into a PDF and one picture per slide, drawn by LibreOffice.
- `charts: shapes` in `deck.yml` draws bar charts as plain shapes, for programs that show an Excel chart differently.
- A deck is drawn right or the build stops: an unknown attribute, a lost picture, covered words or text without room is
  an error with the slide's name. The build log names a slide whose text got small.
- `md2pdfLib/film/` makes pictures, films and their sound in the brand's look with ArtCraft: cut a subject out of a photo,
  set it on a new ground, plan a film with texts, frames and camera moves, and score it. `docs/films.md` goes the whole
  way, and `data/film/` is a complete example.
- A talk over a chip city: `md2pdfLib/film/` cuts a speaker out of a recording, keeps picture and voice together over
  every cut, and flies over a city whose districts light up when they are named. `docs/film-city.md` explains it, and
  the new extra `film` brings NumPy and OpenCV for the cut-out.
- A film on a slide: `film=` beside a picture in a `photo` plays it on the place of its still, and `opening` in `deck.yml`
  plays one over the title slide by itself.
- The Beamer slides have the look of the PowerPoint decks: tones, cover, contents, sections, quiet panels and a contact
  slide. They come from our own theme, `beamerthemebrand`, which replaces `awesome-beamer`. Headings take `tone`,
  `picture`, `focus`, `line` and `layout=closing`, and `::: source` sets the source line. The metadata key `background` is
  now `cover`; `theme`, `toc-color` and `sec-num-depth` are gone.
- The portfolio has the look of the slides, from the same theme: tones, large titles and flat key figures. A deck needs
  new commands: `\portfoliocover` and `\portfoliocontact` replace `\darkpage` and `\contactlist`, `\stat` replaces
  `\tile`, `\portfoliobar` takes no colour, and the colour names `accent`, `mint`, `deep`, `night`, `ink` and `muted`
  are gone.
- The one look of slides, portfolio, documents, sites and apps is named kataglyphis-theme.
- A line that runs off a cover, a contact slide or a portfolio page stops the build and says which line it is.
- A full Beamer slide shrinks its code, then its pictures, then its text. What still does not fit stops the build with
  the slide's title and page. A `###` heading is a bold line, no longer a block, and an `{.unnumbered}` section counts
  like the others.
- Slides render `warning`, `tip`, `note` and `important` as blocks; before, beamer did not know them or took them for
  speaker notes. `::: {.column width="58%"}` now works on slides, and columns always keep a gap.
- The `pptx` target has the look of the decks and takes the cover and the date from the metadata of the Beamer slides.
- Fix PowerPoint files that strict readers refused: a title image had no content type, and a deck without speaker notes
  held an unused theme. The strict build now fails on a part without a content type.
- Fix the `beamer` and `demo` targets: the old theme's closing slide loaded a deleted picture, so no PDF came out.
- Fix the step that copies the old Beamer theme into the TeX tree: it looked in a folder that no longer exists.
- Fix the strict build of `book` and `example`: Pandoc's setup for table captions counted as a warning in a document
  without one.
- CI runs on pushes to `main` and `develop` and on pull requests into them, one run per ref. CodeQL
  runs from `codeql.yml`, weekly and on `main`.
- Remove `.github/actionlint.yaml`: the hub's lint gate brings the runner labels.
- The flags of the lint gates stand once, in `quality-report.toml`. `docs.yml` takes the Python version from
  ANTfrastructure instead of naming it.

## 0.2.0

- The README shows the newest release in its Release row, by the
  [family's versioning rule](https://github.com/Kataglyphis/ANTfrastructure/blob/develop/docs/versioning.md).
- The docs theme ships Roboto (`_static/fonts/`, SIL Open Font License) and uses it for every text and heading. Until
  now pages loaded it from Google and still showed the system font. `fonts.main_weights` left `brand.json`.
- On a phone, cards stand in one column and a long project name shrinks instead of breaking. A card grid is as wide
  as the text above it.
- A link to a page's HTML anchor (`<a id="…">`) works on the site; the build no longer reports it as unknown.
- `family.json`: the OxidANT, ANThology and jotrockenmitlocken sites publish their Markdown pages, so links into them
  land there.
- Add the `portfolio` target: project slides in the brand, styled by `brand-portfolio.sty`, with a
  neutral example in `data/portfolio/`. `PORTFOLIO_DIR` and `PORTFOLIO_DOC` build a deck that lives in
  a private repository, whose output stays there. `build_in_container.sh` also runs from Git Bash.
- The docs theme adds the Kataglyphis family menu to every page of every site: a bar above the
  header with a switcher of all family sites, the current one marked. Every footer gets one line
  to the hub's contributing, licence and contact. `sphinx_kataglyphis/family.json` is the one list
  of the sites, with their logos, which `make_repo_logos.py` now also writes into the theme. No
  `conf.py` changes; `tests/test_family.py` holds both.
- The theme's start page is calmer: the hero is a lead paragraph, the cards are flat and tint on
  hover, and the card and caption greens are dark enough on white.
- `AGENTS.md` keeps rules and commands only. The pptx package, the strict gate, adding a document
  type, the version table, the workflows and the release moved to `docs/build-pipeline.md`,
  `docs/project-info.md` and the new `docs/ci.md` and `docs/docs-theme.md`.
- `AGENTS.md` takes the family template's six sections, as the code repositories' do: what this is,
  the hub's links, the submodule pins with the version table, the conventions and pitfalls, the
  commands with every workflow, the docs. No rule changed; the workflow history and a restated
  `pyproject.toml` left it. The hub's `agents-drift` gate is on, reading `docs/index.rst` as the
  build list. `BACKLOG.md` joins the layout.
- Fix the docs theme's prose spacing: `white-space: pre-wrap` on every article section rendered
  each source newline as a blank line, so cards opened with an empty band, lists and toctrees
  spread out. Only inline code keeps pre-wrap now, and wrapping uses `break-word`, so a narrow
  table column no longer splits a word (`ruf`/`f`). Two theme tests hold both.
- Add the bilingual `inference-mle` profile and `make cv-inference-mle` target for a remote
  Senior ML Engineer, Inference brief. A new `\cvshowservingdetail` flag, off by default, adds
  the vLLM deployment's TP2×PP3 layout and worst-case latency figure to the coding-agent bullet.
- Add the bilingual `skillcorner-cv` profile and `make cv-skillcorner-cv` target for the
  Computer Vision Scientist application. Prioritize industrial detection, multi-camera
  inference, PyTorch model ownership, detector evaluation and production tooling using the
  existing shared CV sections.

## 2026-10-25

- Add a separate English Scaleway Backend Software Engineer (Python / DevOps) CV and cover letter, emphasizing Python repository maintenance, GitLab CI/CD, GPU operations and hardware deployment.

- Strengthen the SkillCorner letter with owner-confirmed American football experience and detection, tracking, re-identification and recognition model work during the first six months at Fraunhofer IPA; preserve both facts for reuse.

- Add the English SkillCorner Computer Vision Scientist cover letter, emphasizing industrial video/detection, robustness research and reproducible ML engineering.

- Refine the Chipiron cover letter with owner-confirmed advanced AI/computer-graphics coursework and practical MRI image rendering; preserve the fact for future applications.

- Record medical-imaging coursework in electrical engineering during both degrees as a shared education fact, include it in the Chipiron CV and add a matching English cover letter.

- Add the English Chipiron AI Engineer CV target, selecting shared vision, dataset, diffusion-evaluation, GPU-performance and repository-maintenance evidence.

- Record owner-confirmed maintenance of several institute GitLab repositories in Python, Rust and C++ as a shared bilingual fact; show it in the Scaleway CV and the all-sections profile.

- Add the bilingual `scaleway-software` CV profile and `make cv-scaleway-software`, emphasizing documented gateway, infrastructure, operations and documentation work for Scaleway's Software Engineer role.

## 0.1.0

- Release the theme as `sphinx-kataglyphis-theme` 0.1.0: every push to `main` runs the Linux lane,
  builds the sdist and the wheel from it in the family image, and publishes both as `v<version>`
  through ANTfrastructure's `release-publish.yml`. `sphinx-kataglyphis-theme/VERSION.txt` is the one
  version, read by the package and the release. The wheel now carries `dartdoc.css`, and
  `python -m sphinx_kataglyphis path {brand-css,dartdoc-css}` prints where an installed sheet lives,
  so a project needs only the wheel, not this repository as a submodule.
- Clear every quality ratchet without allowlist entries, and run the lint gates on every push and
  pull request instead of only by hand. `build_reference` and `patch_content_layout` split into
  named steps (the reference deck stays byte-identical); the Dart docs' layout CSS moves out of
  `generate_style.py` into the hand-written `style/dartdoc-layout.css` (every generated file
  unchanged); the title background is re-encoded at 1350×3000 (392 KiB instead of 1.5 MB, same
  aspect, so the pptx crop holds) without its camera EXIF, which carried GPS coordinates. A test
  now fails any tracked JPEG or PNG that carries EXIF.
- Pin smile at ae4926c and awesome-beamer at 4c5fc05, which drop their ANTfrastructure submodules and
  call the hub's workflows with `hub-checkout: true`; a recursive clone of ANTfrastructure or
  DocumANTation now ends.
- Move `setup-uv` to v10.3.2 and refresh `uv.lock` (sphinx 9.2.0, pytest 9.2.0, ty 0.0.92,
  coverage 7.17.0, sphinxcontrib-jsmath 2.0.0) through the hub's local Renovate run; ruff stays at
  the hub's `RUFF_VERSION` until the hub moves it.
- Ship the MIT LICENSE inside the sphinx-kataglyphis-theme wheel and sdist; the theme now declares
  `license = "MIT"` with `license-files`, and a test holds its copy equal to the root LICENSE.
- Search local submodules and the separate ANTfrastructure checkout before adding Bash or
  PowerShell behavior; extend the shared owner for functionality used by other consumers.
- Scope the Linux Ruff lint, format and ty gates to tracked project Python through
  ANTfrastructure's shared helpers, so recursive theme submodules cannot break the gates.
- Add a local Renovate command that uses a separate ANTfrastructure checkout and documents
  the currently branchless theme submodules.
- Add shared size, complexity, duplication and Ruff/ty reports in CI, plus a manual Python
  refactor preview. The workflows check out ANTfrastructure separately to avoid a submodule
  cycle; generated local reports stay in ignored `logs/`.
