"""Sphinx extension: the family menu above every page and the family line in every footer."""

from __future__ import annotations

import copy
import json
from functools import lru_cache
from importlib.resources import files
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

# Typing only: brand() and family() load without Sphinx, for scripts that read the brand.
if TYPE_CHECKING:
    from sphinx.application import Sphinx
    from sphinx.config import Config

FAMILY_RESOURCE = "family.json"
TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
STATIC_DIR = Path(__file__).resolve().parent / "_static"
LOGO_DIR = "kataglyphis-family"
SCRIPT = "js/kataglyphis-family.js"
FOOTER_ITEM = "kataglyphis-family-footer.html"
# sphinx-book-theme's own footer items, which a footer_content_items value replaces.
BOOK_FOOTER = ["author.html", "copyright.html", "last-updated.html", "extra-footer.html"]
_PACKAGE = __name__.rpartition(".")[0]


@lru_cache(maxsize=1)
def _load() -> dict:
    return json.loads(files(_PACKAGE).joinpath(FAMILY_RESOURCE).read_text(encoding="utf-8"))


def family() -> dict:
    """A fresh copy of family.json: the sites in menu order, the home site, the shared pages."""
    return copy.deepcopy(_load())


def current_site(sites: list[dict], repository_url: str, project: str) -> dict | None:
    """The site a build belongs to: its GitHub repository first, its project name second."""
    repo = urlsplit(repository_url).path.strip("/").removesuffix(".git").lower()
    by_repo = next((s for s in sites if repo and s["repo"].lower() == repo), None)
    return by_repo or next(
        (s for s in sites if project and s["name"].lower() == project.lower()), None
    )


def menu(repository_url: str, project: str, override: str = "") -> dict:
    """What the templates render: the sites with the current one marked, and the shared links."""
    data = family()
    sites = data["sites"]
    here = (
        current_site(sites, "", override)
        if override
        else current_site(sites, repository_url, project)
    )
    home = next(s for s in sites if s["name"] == data["home"])
    for site in sites:
        site["current"] = site is here
        if "demo" in site:
            site["demo"]["url"] = site["url"] + site["demo"]["path"]
    return {
        "name": data["name"],
        "logo": data["logo"],
        "overview": home["url"] + data["overview"],
        "shared": [
            {"title": s["title"], "url": s.get("url") or home["url"] + s["page"]}
            for s in data["shared"]
        ],
        "sites": sites,
        "current": here,
    }


def site_menu(config: Config) -> dict:
    """The menu of the site this build belongs to."""
    options = config.html_theme_options or {}
    return menu(options.get("repository_url", ""), config.project, config.kataglyphis_family_site)


def _register_paths(app: Sphinx, config: Config) -> None:
    """The templates after the project's own; the package's static files if conf.py dropped them."""
    for entry, path in (("templates_path", TEMPLATES_DIR), ("html_static_path", STATIC_DIR)):
        paths = getattr(config, entry)
        if str(path) not in paths:
            paths.append(str(path))
    options = config.html_theme_options
    # A project that lists its own footer items keeps them; the family line joins the book theme's.
    options.setdefault("footer_content_items", [*BOOK_FOOTER, FOOTER_ITEM])


def _page_context(
    app: Sphinx, pagename: str, templatename: str, context: dict[str, Any], doctree: Any
) -> None:
    """Every page gets the menu, with the logo paths relative to that page."""
    data = site_menu(app.config)
    pathto = context["pathto"]
    for item in (data, *data["sites"]):
        item["logo_src"] = pathto(f"_static/{LOGO_DIR}/{item['logo']}.svg", 1)
    for site in data["sites"]:
        # The current site links to its own start page, so a local build stays local.
        site["href"] = pathto(app.config.root_doc) if site["current"] else site["url"]
    context["kataglyphis_family"] = data


def setup(app: Sphinx) -> dict[str, Any]:
    # Empty: found by repository_url, then by project; a family.json name overrides both.
    app.add_config_value("kataglyphis_family_site", "", "html", str)
    app.connect("config-inited", _register_paths)
    app.connect("html-page-context", _page_context)
    app.add_js_file(SCRIPT, loading_method="defer")
    return {"parallel_read_safe": True, "parallel_write_safe": True}
