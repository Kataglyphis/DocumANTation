# The docs theme

What every Kataglyphis docs site gets from `sphinx-kataglyphis-theme`, and how to change it. How a
site is built and published is the hub's page:
[docs-sites.md](https://github.com/Kataglyphis/ANTfrastructure/blob/develop/docs/docs-sites.md).

## Using it

A site's `conf.py` calls `setup_theme()` once, and nothing else is needed for the brand or the family
menu:

```python
from sphinx_kataglyphis import setup_theme

setup_theme(
    globals(),
    project_name="OrchestrANT",
    repository_url="https://github.com/Kataglyphis/OrchestrANT",
)
```

`setup_theme()` assigns the theme, its options, the extensions and the static paths. It sets the
project metadata, the logo and the favicon only where `conf.py` left them empty. Extend a list with
`extensions_extra`, `theme_options_extra` or `html_css_files_extra`; any other keyword wins over
everything. `tests/test_theme.py` holds what it sets.

New site: `python -m sphinx_kataglyphis scaffold docs` writes a `conf.py`, a `Makefile` and an
overrides stylesheet.

## The family menu and footer

Every page carries a bar above the book theme's header. It links the family overview on the hub's
site and opens a menu of every family site, with the current one marked. Every footer gets one line
that links the hub's shared pages: contributing, licence and contact.

- The sites, their logos and the shared pages come from
  [`family.json`](../sphinx-kataglyphis-theme/sphinx_kataglyphis/family.json), the only list of them.
- The current site is the entry whose `repo` matches `repository_url`, else whose `name` matches the
  project. Set `kataglyphis_family_site = "<name>"` in `conf.py` when neither matches.
- The menu is a `<details>` element, so it works without JavaScript. `kataglyphis-family.js` closes it
  on Escape, on a click outside and when focus leaves it.
- A project that sets `footer_content_items` keeps its own footer; the family line joins only the
  default one.

`tests/test_family.py` builds a throwaway site and checks the menu and the footer on every page.

### Adding or renaming a site

1. Add the site to `family.json`: `name`, `url` (ending in `/`), `repo`, a one-line `summary`
   without a full stop, `logo`, and `pages`.
2. Draw its logo in `scripts/make_repo_logos.py` and run `python scripts/make_repo_logos.py`. It
   writes `images/logos/` and the theme's `_static/kataglyphis-family/` copies.
3. Run the tests. `tests/test_family.py` fails when a logo and an entry do not match.

`pages` tells the hub where a link into the repository lands. `null` means the site publishes no
Markdown pages, so the link goes to GitHub. `"docs/"` or `"docs/source/"` is the directory the site
builds its pages from; `""` is the repository root.

## A start page

The start page holds the title, one tagline and a card per guide. The logo shows once, in the
sidebar; do not repeat it in the page.

```rst
DocumANTation
=============

.. rst-class:: hero-section

One brand, one toolchain: Markdown becomes a book, slides, a CV and a docs site.

.. grid:: 1 1 2 2
   :gutter: 3

   .. grid-item-card:: Getting started
      :link: getting-started
      :link-type: doc

      Clone, build the image, then build a document.
```

Sites built by the hub's markdown builder get their start page from the README; see
[the structure of a docs site](https://github.com/Kataglyphis/ANTfrastructure/blob/develop/docs/docs-site-structure.md).

## Changing the look

- Colours and fonts are tokens in `style/brand.json`. Change them there and run
  `uv run python style/generate_style.py --write`; never type a colour into the CSS.
- The rules live in `sphinx-kataglyphis-theme/sphinx_kataglyphis/_static/css/custom.css`, below its generated token block.
- The font's files are in `sphinx-kataglyphis-theme/sphinx_kataglyphis/_static/fonts/`, its `@font-face` rules in `fonts.css`: a site never loads a font from
  another host. A new `fonts.main` needs its files there.
- Check a change in light and dark mode and at 400 px. The hub's sidebar check opens every sidebar
  toggle at four widths:
  [docs-sites.md § The sidebar toggle check](https://github.com/Kataglyphis/ANTfrastructure/blob/develop/docs/docs-sites.md#the-sidebar-toggle-check).
