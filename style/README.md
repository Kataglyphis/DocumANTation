# Kataglyphis brand style

The style is called kataglyphis-theme. Slides, documents, docs sites, web apps,
Dart and Flet share it.

`brand.json` is the **single source of truth** for every colour and font in every output. Nothing
else defines a brand value; everything below is generated from it.

Every colour and role declared here has a reader. A test fails when one is added that nothing
reads, so `brand.json` cannot fill up with values that only look central.

## Changing the brand

```bash
$EDITOR style/brand.json
python style/generate_style.py --write
```

CI runs `python style/generate_style.py --check` and fails when a generated file drifted, so a
hand-edit to a derived file cannot survive review.

A value of the form `"@other_key"` is an alias, so no literal is written twice. A role aliases into
`colors`: `"page": ["@surface_soft", "#0d1410"]`.

## Sections

| Section | Drives |
| --- | --- |
| `colors` | The palette: accent, links, surfaces (LaTeX, PowerPoint, CSS) |
| `roles` | What a colour is for on a web page, as `[light, dark]`: page, panel, line, text, link, the sky compass |
| `syntax` / `syntax_dark` | Code highlighting, shared by the PDFs (Pandoc) and the website (Pygments) |
| `fonts` | Main + mono font, for LaTeX, Pandoc and the web |
| `identity` | What only documents need: the YouTube handle and the copyright year. The rest comes from [the profile](#personal-details) — into `brand-identity.tex`, the Pandoc `author` key and `brand()["identity"]` |

A web rule reads roles, never the palette, so nothing is written twice for dark mode. Each role is
one `light-dark()` property, and the element's `color-scheme` picks the side. A part of a page turns
dark with `color-scheme: dark` alone; code blocks do. A test holds every text role at 4.5 to 1 on
each surface it stands on.

`syntax` is the light palette, `syntax_dark` the dark one. Every code block uses the **dark** one, in
the PDFs and on the sites. Only a declaration on a Rust API page follows the page's own mode. Which
token is bold or italic is structure, set in
`SYNTAX_TOKENS` / `PYGMENTS_TOKENS` in `generate_style.py`; `brand.json` holds colour, font and
identity values, never structure.

Three sheets are hand-written, with every colour a `var()`: `dartdoc-layout.css` and
`rustdoc-layout.css` here, and the theme's `parts.css`. The generator puts each behind the tokens in
the sheets below. Edit one, then run `--write`.

## Personal details

Name, e-mail, website and the GitHub and LinkedIn accounts live in the
[Kataglyphis profile](https://github.com/Kataglyphis/Kataglyphis/blob/develop/profile/README.md), the one source for
every repository. `profile.json` here is a verbatim copy. Change a detail there, then fetch it:

```bash
python style/generate_style.py --pull-profile
```

`SECURITY.md` and both `pyproject.toml` files name the e-mail by hand; a test fails until they follow.

It is a copy and no submodule: the profile's repository includes the hub, and the hub includes this one.

No document has an institute by default. A PDF deck that sets `institute:` shows it on its contact slide; a PowerPoint
deck shows none.

## Generated files — do not edit by hand

| File | Consumer |
| --- | --- |
| `md2pdfLib/style/brand-colors.tex` | LaTeX: `brandAccent`, `brandLink`, plus `greenAccent`/`myGreenAccent`/`basecolor`/`linkcolor` aliases |
| `md2pdfLib/style/brand-fonts.tex` | LaTeX: `\brandSetMainFont`, `\brandSetMonoFont` |
| `md2pdfLib/style/brand-tones.tex` | The Beamer theme: each part of a slide on each of the five tones, `nightTitle` for example, from the table that the PowerPoint slides read (`md2pdfLib/presentation/tone_table.py`) |
| `md2pdfLib/style/brand-identity.tex` | LaTeX: `\brandName`, `\brandEmail`, `\brandGithub`, `\brandUrl`, plus the `\myname` / `\myurl` / `\githubBase` aliases the book class and beamer header already used |
| `md2pdfLib/pandoc/base.yml`, `md2pdfLib/presentation/pandoc/metadata.yml`, `md2pdfLib/example/pandoc/metadata.yml` | Pandoc: `author`, `mainfont`, `monofont`, `monofontoptions`, `linkcolor`, `urlcolor`, `citecolor` (between `# generated:brand:` markers) |
| `sphinx-kataglyphis-theme/.../_static/css/custom.css` | Web: the palette as `--brand-*`, the roles as `--kg-*` (between `/* generated:brand-tokens: */` markers) |
| `md2pdfLib/themes/pygments.theme` | Pandoc code highlighting, dark — used by **all** documents (book, slides, pptx) |
| `sphinx-kataglyphis-theme/sphinx_kataglyphis/highlight.py` | Pygments styles `kataglyphis-light` / `kataglyphis-dark` — the **website**'s code highlighting |
| `style/brand.css` | Any web page outside the Sphinx theme, such as the app shells and the WebGPU demo: the tokens and the shared parts |
| `style/dartdoc.css` | Dart API docs: appended to `dart doc`'s own `styles.css` by ANTfrastructure's `linux/scripts/lib/dartdoc-build.sh` |
| `sphinx-kataglyphis-theme/sphinx_kataglyphis/dartdoc.css` | Same, shipped inside the wheel |
| `sphinx-kataglyphis-theme/sphinx_kataglyphis/rustdoc.css` | Rust API docs: rustdoc's `--extend-css`, passed by ANTfrastructure's `cargo_build_doc.sh` |
| `style/brand.tokens.json` | Anything: `brand.json` with aliases resolved |
| `sphinx-kataglyphis-theme/sphinx_kataglyphis/brand.tokens.json` | Same, shipped inside the pip package |
| `md2pdfLib/style/brand.tokens.json` | Same, reachable from the build container (it mounts only `md2pdfLib/` and `data/`) |
| `style/consumers/anthology/kataglyphis_brand.dart` | ANThology: drop-in `KataglyphisColors` roles for both brightnesses and square corners |
| `style/consumers/orchestrant/kataglyphis-theme.json` | OrchestrANT Flet: drop-in light and dark `ColorScheme` slots |

## Reusing the brand in another project

### Python

Install the released wheel, pinned with its hash (uv: `sphinx-kataglyphis-theme = { url = "..." }`
under `[tool.uv.sources]`):

```bash
pip install https://github.com/Kataglyphis/DocumANTation/releases/download/v0.3.0/sphinx_kataglyphis_theme-0.3.0-py3-none-any.whl
```

A shell script asks the installed package for a sheet instead of knowing its layout:

```bash
python -m sphinx_kataglyphis path dartdoc-css   # or rustdoc-css, brand-css
```

```python
from sphinx_kataglyphis import brand

brand()["colors"]["accent"]  # the brand accent
brand()["roles"]["link"]  # link colour: [light, dark]
brand()["fonts"]["main"]  # 'Roboto'
```

### Sphinx docs

`setup_theme()` already puts the brand stylesheet on `html_static_path` and `html_css_files`;
nothing to copy:

```python
from sphinx_kataglyphis import setup_theme

setup_theme(globals(), repository_url="https://github.com/org/repo")
```

Style your own rules with the roles, not literals; they need no second rule for dark mode:

```css
.my-thing { color: var(--kg-accent); border: 1px solid var(--kg-line); }
```

`setup_theme()` also points `pygments_light_style` and `pygments_dark_style` at the shared
`kataglyphis-dark` style, so the site's code blocks match the book.
Installing the theme registers them with Pygments, so any Pygments consumer can use them, not
just Sphinx:

```python
from pygments.styles import get_style_by_name

get_style_by_name("kataglyphis-dark")
```

### LaTeX

Put the style directory on the LaTeX search path and `\input` by bare name; a document never
hardcodes a path to this repo:

```bash
TEXINPUTS="/path/to/DocumANTation/md2pdfLib/style:" lualatex mydoc.tex
```

```latex
\input{brand-colors.tex}   % brandAccent, brandLink, linkcolor, basecolor, ...
\input{brand-fonts.tex}    % \brandSetMainFont, \brandSetMonoFont
```

Both files are safe to `\input` more than once. `brand-colors.tex` needs `xcolor` loaded;
`brand-fonts.tex` needs `fontspec`.

### PowerPoint

A pptx takes its colours and fonts only from a `--reference-doc`, a binary deck. Committing one
would put brand values in a file nothing can diff or drift-check, so
`md2pdfLib/presentation/pptx/make_reference.py` builds it from these tokens at build time, by
patching the Office theme inside pandoc's own default reference deck. It is a build artifact,
never committed:

```bash
python md2pdfLib/presentation/pptx/make_reference.py data/out/reference.pptx
```

The twelve Office colour slots are where the brand meets PowerPoint's vocabulary: `accent1` is the
brand accent, `hlink` the brand link. If pandoc changes its default deck's layout, the build fails
loudly instead of emitting a half-branded deck.

### A website that is not Sphinx

Link `brand.css` and use its roles and parts. Never copy a hex value into the site; that is how the
site ended up one digit off the brand (`#69f0ae` instead of `#6af0ad`):

```html
<link rel="stylesheet" href="brand.css">
<script src="sky-compass.js" defer></script>

<a class="kg-button kg-button--primary" href="...">Open the app</a>
<kg-sky azimuth="-60" elevation="25"></kg-sky>
```

| Part | What it is |
| --- | --- |
| `.kg-button`, `.kg-button--primary` | A link or button, 44 px high |
| `<kg-sky>` | The sky compass: the polarised sky a desert ant steers by. `azimuth` and `elevation` place the sun; inside a `[data-sky-area]` it follows the mouse |
| `.kg-boot` | The start screen of an app, around a `<kg-sky>` and a line of text |

`sky-compass.js` is in the theme's `_static/js/`. A page without the family's mode switch follows the
browser with `:root { color-scheme: light dark; }`. The hub hands both files to the apps; how is in its
[shared web shell](https://github.com/Kataglyphis/ANTfrastructure/blob/develop/shared/web/README.md).

### Any other language

Read `style/brand.tokens.json` (or the copy inside the installed Python package): plain JSON with
every alias resolved, so no alias support is needed. It carries **every** section of
`brand.json`, the syntax palettes included, so a non-LaTeX, non-Sphinx consumer can match the
book's code colours too:

```json
{
  "colors":      { "accent": "#6af0ad", ... },
  "roles":       { "link": ["#0e7490", "#22d3ee"], ... },
  "syntax":      { "keyword": "#d73a49", ... },
  "syntax_dark": { "keyword": "#ff7b72", ... },
  "fonts":       { "main": "Roboto", ... }
}
```

### Dart and Flet artifacts

`style/consumer_themes.py` renders both from the resolved payload emitted as `brand.tokens.json`.
The generator writes only these DocumANTation copies, and the existing `--write` and `--check` modes
cover them. Never edit or hand-copy a generated file:

- ANThology declares `brand-dart` at `lib/Theme/kataglyphis_brand.dart`.
- OrchestrANT declares `brand-flet-json` at `orchestrant/pipeline/ui/kataglyphis-theme.json`.

ANTfrastructure republishes both artifacts under those IDs. Consumers declare them in
`.antfrastructure-shared.manifest` and refresh them with `sync-shared-config.sh --write`; the
[shared-asset contract](https://github.com/Kataglyphis/ANTfrastructure/blob/develop/shared/config/README.md#dart-and-flet-brand-artifacts)
owns the two-stage copy and its checks.

Flet inverse roles use the opposite brightness. Primary and tertiary containers mix 14% of the accent
or link over the current page, rounded to the nearest channel. Keep their derived literals out of
`brand.json`.

## Deliberately not brand-wide

These values live with their document, not in `brand.json`:

- Neutral greys and blacks for CV body text and headings.
- `fonts.mono` names a TeX font (Latin Modern Mono) and is **not** emitted to CSS, because no
  browser has it; the web keeps the generic monospace stack.
- `md2pdfLib/third_party/awesome-beamer` and `smile` are vendored upstream themes (submodules), left
  alone. No target loads them.

`shadecolor` is no longer per-document: `brand-colors.tex` defines it as `brandSyntaxBg` (the dark
syntax palette bg, `#0d1117`), so every document shares one code-block background.

The upstream CV template's `green`/`red`/`indigo`/`orange`/`monochrome` class options each
hardcoded a `basecolor` that would have overridden the brand accent; they are removed from
`myCV_METADATA.cls`, because the accent is not a per-document choice.
