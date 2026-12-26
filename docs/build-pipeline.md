# Build Pipeline

Each document type has its own flow; every flow builds inside `data/out/`.

## Book

1. `pandoc` reads the Markdown chapters and writes `data/out/*.tex`.
2. `lualatex` runs once, producing `.aux`, `.bcf`, `.glo` and `.nlo`.
3. `biber` resolves the bibliography.
4. `makeglossaries` builds the glossary.
5. `makeindex` builds the nomenclature.
6. `lualatex` runs twice more to resolve cross-references and produce the final PDF.

Every auxiliary tool runs inside `data/out/`, so nothing is written next to the sources.

## Presentation

`beamer` uses Pandoc's own PDF flow. Pandoc runs two Lua filters and our Beamer template. It calls
LuaLaTeX until the PDF is stable ([Beamer slides](#beamer-slides)).

`pptx` renders the same markdown as a PowerPoint deck:

1. `make_reference.py` builds a brand-themed `reference.pptx` from `style/brand.json`: the Office
   colour scheme and fonts, bold left titles, and layouts whose placeholders sit where the
   build draws the slides. A slide you add in PowerPoint so has the deck's look too.
2. Pandoc renders the deck against that reference document.
3. `finalize_deck.py` finishes what Pandoc leaves undone: it unwraps Microsoft-only
   `mc:AlternateContent` so every viewer renders the content, and (via `style_code.py`) lifts each
   code block into the beamer code box — dark fill, accent frame, sized to fit instead of running
   off the slide.
4. `slides.py` draws every slide, with its [components](deck-components.md) and
   [figures](deck-figures.md).
5. In strict mode, `verify_brand.py` fails the build if the deck's colours or theme fonts are not
   brand values. A part without a content type fails too. Nothing checks the OOXML schema.

`deck` runs the same steps on `DECK_DIR`. The default is `data/deck/`. Its `deck.yml` names the deck.
A directory elsewhere is mounted as `/data/deck`. Its `out/` becomes `/data/out`.

The deck must look right in viewers that never re-lay it out:

- Code and title sizes are computed, not left to `normAutofit`: LibreOffice honours a stored
  `fontScale` only when it agrees with its own measurement.
- The slide number is a field in a plain text shape: LibreOffice ignores slide-level `sldNum`
  placeholders.
- Pandoc drops the attributes of a heading. `components.lua` hides them in the title as an XML
  comment, which `deck_info.py` reads and removes.
- On a dark slide a colour map swaps the text and background slots, so text without a colour of its
  own turns light. On the accent it only darkens the links. Text that a component draws always names
  its colour.
- Renderers disagree about the width of a line by about one percent. `settled()` in `typeset.py`
  gives a text box the width at which all of them break the same lines.
- A line that starts with a link starts after a real break. LibreOffice splits the word otherwise.
- Inline code is bold and in the theme's font, as few computers have the brand's code font. A code box
  asks for any font of fixed width instead.
- Two table cells both describe the line between them. An empty edge in one hides the other's line.
- Unwrapping `mc:AlternateContent` re-declares the Choice's namespace prefixes on `<p:sld>`, or
  PowerPoint demands a repair.
- Pandoc's repeated `cNvPr` ids within a slide are renumbered, because ECMA-376 requires them
  unique.

### Beamer slides

`beamer` and `demo` have the look of the PowerPoint slides: the same five tones, cover, contents,
sections, closing slide and code box. `data/presentation/demo/` shows every tone and block.

A heading takes the attributes of [a deck's heading](deck-components.md#slides), and the cover the
same keys as `deck.yml`, here in `md2pdfLib/presentation/pandoc/metadata.yml`. The `pptx` target
reads them there too. A mistake stops the build with the name of the slide.

- A full slide shrinks: first its code from 14 pt to 8 pt, then its pictures, then its text from
  18 pt to 11 pt. What still does not fit stops the build with the slide's title and page.
- A `###` heading is a bold line.
- Every section has a slide and a number, one with `{.unnumbered}` too.
- `::: notes` under a section heading belong to the section slide.
- Name a picture from its Markdown file or from the root of the repository.

These points differ from PowerPoint:

- `source` is the only component. `points`, `cards`, `chart` and the others are PowerPoint only, and
  so is `figure` on a section.
- `note`, `warning`, `tip` and `important` become a quiet panel with a coloured head, as do
  `block`, `alertblock`, `examples` and the theorem classes.
- `::: {.column width="58%"}` sets a column's width. Without it the columns are equally wide. Widths
  that leave less than 4% of the slide between two columns shrink together.
- ` ```python {.listing title="greet.py" linenos=true} ` names a code box and counts its lines.
- `## Sources {.allowframebreaks}` continues a long list on more slides at full size. Other options
  of Beamer go into one attribute: `{frameoptions="shrink=10"}`.
- The last slide, "Keep in contact", lists the `\contact{label}{text}{address}` lines of the
  preset's header, `data/presentation/latex/main.tex`. Without such a line the slide is left out.

The theme `brand` is in `md2pdfLib/presentation/latex/`, which the build script puts on `TEXINPUTS`:

| File | Holds |
| --- | --- |
| `slides.lua` | The attributes, the cover, the notes of a section, headings, `source` and tables |
| `slide-fit.lua` | How large the code, pictures and text of a slide may be |
| `beamerthemebrand.sty` | The slides without a text block: cover, contents, sections, contact |
| `beamercolorthemebrand.sty` | `\slidetone{night}`, which turns every colour of a slide |
| `beamerfontthemebrand.sty` | The font sizes, and text that shrinks to its room |
| `beamerouterthemebrand.sty` | The title, the source line and the page number |
| `beamerinnerthemebrand.sty` | Lists, panels, tables, figures and the code box |

- Give every measure in `\slidept`, a 720th of the slide's width. That is one point of a PowerPoint
  slide, so both formats take the same number.
- The tones come from `md2pdfLib/presentation/tone_table.py`. `style/generate_style.py --write` puts
  them into `brand-tones.tex`, and `--check` finds a drift.
- `slide-fit.lua` estimates how high each block gets, with the widths of Roboto from the pptx
  package. Change a size or a gap in the theme and in this file together;
  `tests/test_beamer_build.py` builds full slides and finds a wrong estimate.
- The template belongs to this theme: its cover, contents and last slides are the theme's commands.
  So the metadata key `theme` has no effect.
- Pandoc runs LuaLaTeX up to four times while a `.toc` exists. The contents slide does not read it,
  so the theme deletes it and two runs are enough. A deck with `\tableofcontents` keeps its `.toc`.

### The pptx package

Every module in `md2pdfLib/presentation/pptx/` rewrites a `.pptx` archive. Use the shared
mechanics in `pptx_common.py`; never write the archive loop again.

| Need | Use |
| --- | --- |
| Change some slides and write the deck back | `edit_slides(deck, transform)` |
| A slide's layout, master or layout name | the `DeckParts` passed to the transform |
| Name the archive parts | `SLIDE_RE`, `MASTER_RE`, `THEME_RE`, `LAYOUT_RE`, `LAYOUT_RELS_RE`, `CHART_RE` |
| Add a part beside a slide | `parts.added[name] = data`, with `relate()` and `declare_default()` or `declare_part()` from `package.py` |
| Take a slide out of the deck | `drop_slide(parts, slide)` from `package.py` |
| Pin unsized runs to a font size | `sized_runs(fragment, size)` |
| Add shapes to a slide or layout | `append_shapes(xml, shapes)`: literal, never `re.sub` |
| Read the brand | `brand_tokens()`, from `md2pdfLib/style/`, the only copy the container mounts |
| A `<deck.pptx>` entry point | `run_cli(action, errors=(...))` |

The build runs these modules by path, for example
`uv run python /md2pdfLib/presentation/pptx/finalize_deck.py <deck>`. So each one puts the md2pdf
root on `sys.path` and imports its siblings as `md2pdfLib.presentation.pptx.*`. Never add a bare
`import pptx_common` fallback: it loads a second copy of every module with its own constants, and
`ty` cannot resolve it.

## CV

`cv` is a direct LuaLaTeX build:

1. LuaLaTeX runs once to create the auxiliary files.
2. LuaLaTeX runs a second time to stabilize the output.

Both runs write to `data/out/` with `-jobname=CV_Jonas_Heinle_<language>`, the filename the CV is
published under, so the deliverable is a build output, not a committed binary. A tailored profile
(`CV_PROFILE`, one file per application in `data/cv/profiles/`) swaps the language for its
`CV_JOB_SUFFIX`.

`letter` is the same two-pass build over the same class and profile, with the cover letter
`data/cv/letters/<CV_PROFILE>.tex` as its body; it writes
`Cover_Letter_Jonas_Heinle_<suffix>.pdf`.

The CV is bilingual from one set of sources: every section file carries an English and a German
variant behind `\IfLanguageName`, and `CV_LANG` passes a class option through to `myCV_METADATA`
that picks one. It also selects the `datetime2` style, so a German CV does not print US dates.

```bash
CV_LANG=german ./scripts/build_in_container.sh cv
make cv-all   # both published variants
```

`CV_DIR` names a CV folder outside this repository, for `cv` and `letter`. Its `out/` receives the PDFs, so nothing of a
private CV lands here.

## Portfolio

`portfolio` runs LuaLaTeX twice on `<PORTFOLIO_DIR>/<PORTFOLIO_DOC>.tex`. The default is
`data/portfolio/portfolio.tex`. The look is in `md2pdfLib/portfolio/latex/brand-portfolio.sty`. It loads the theme of
the [Beamer slides](#beamer-slides). A frame takes the same tones: `\begin{frame}[tone=night]`. A page that is too full
stops the build. The text is smaller than on slides.

| Command | Draws |
| --- | --- |
| `\portfoliocover[line]{subtitle}{role}{more}` | The first page; `\cover{file=...}` before it adds a picture |
| `\kicker{text}` | The client and the year under the titles, until the next `\kicker` |
| `\stat{width}{number}{label}` | A key figure; `\stat*` is the one that matters most |
| `\portfoliobar{row}{value}{label}{unit}` | A bar; `\portfoliobar*` is the result |
| `\head[context]{text}`, `\sub{text}` | A heading inside a page, and a quiet line |
| `\tablehead{text}` | The quiet head of a table column |
| `\more{url}{text}`, `\gh{repository}{text}` | A link to a page, and to one of the brand's repositories |
| `box`, `flow`, `layer 1` to `layer 5` | TikZ styles for steps, arrows and a stack; draw the stack on a white page |
| `\portfoliocontact{title}{sentence}` | The last page, with the contacts from the brand |

Never put `\\` in a title: it then overlaps the text. Join words with `~` instead.

The colours, fonts and contact details come from the generated brand files.

`PORTFOLIO_DIR` may lie outside this repository. The container then mounts it as `/data/portfolio`.
Its `out/` becomes `/data/out`. Nothing of a private deck lands here.

## Strict Warning Checks

`STRICT_WARNINGS=1` turns on strict mode in the container wrapper; `--strict-warnings` does the same
in `compile_with_glossaries.sh`. `md2pdfLib/check_build_log.py` then reads the final log and fails
the build on:

- LaTeX, package and class warnings;
- overfull boxes and underfull `\vbox`es;
- missing glyphs;
- Pandoc's own warnings.

`compile_with_glossaries.sh` passes two diagnostics as `--advisory-regex`: they are printed and
counted, not fatal.

- An underfull `\hbox`: a loose line loses nothing, and whether it appears depends on where the
  prose wraps.
- tcolorbox's "Using nobreak failed" page-break hint.

Prefer `--advisory-regex`, which keeps a diagnostic visible. Use `--ignore-regex` only for output
nobody needs to see.

Nothing in CI compiles LaTeX, so build every target strict before a release that touches a
template, a preset or the brand:

```bash
STRICT_WARNINGS=1 ./scripts/build_in_container.sh {book|beamer|demo|example|pptx|deck|cv|letter|portfolio}
```

## Adding a document type

1. Create the input directory `data/<type>/chapters/`.
2. Create the LaTeX header `data/<type>/latex/main.tex`, or reuse one.
3. Create `md2pdfLib/<type>/pandoc/metadata.yml`, or extend `md2pdfLib/pandoc/base.yml` when the
   type shares the `book` base. Add a new metadata file to `YAML_TARGETS` in
   `style/generate_style.py` with a seed `mainfont:` line. Without it the document builds in
   Pandoc's default font with no brand link colours, and no check notices.
4. Add a factory function to `md2pdfLib/presets.py`, set `highlight_style` there if needed, and
   register it in `PRESETS`.
5. Add the type to `DOC_TARGETS` in the `Makefile`. For live rebuilds, also add it to
   `WATCH_TARGETS` with a `WATCH_DIR_<type>` and `WATCH_EXT_<type>` pair.
6. Add a case to `scripts/build_in_container.sh`; the `beamer|demo` case shows two targets sharing
   one pipeline.
7. Optionally, add a `--type` mapping to `md2pdfLib/scripts/compile_with_glossaries.sh`.

`tests/test_presets_reach_every_source.py` checks steps 1 to 4. It fails when a preset names a
missing path, and when no preset collects a Markdown file under `data/`.
`get_sorted_markdown_files()` lists one level only, so a subdirectory of an `input_dir` needs its
own preset, as `demo` has.

## Related Commands

```bash
./scripts/build_in_container.sh book
./scripts/build_in_container.sh beamer
./scripts/build_in_container.sh demo
./scripts/build_in_container.sh example
./scripts/build_in_container.sh pptx
./scripts/build_in_container.sh deck
./scripts/build_in_container.sh cv
CV_PROFILE=parallel-ai ./scripts/build_in_container.sh letter
./md2pdfLib/scripts/compile_with_glossaries.sh --type book
```
