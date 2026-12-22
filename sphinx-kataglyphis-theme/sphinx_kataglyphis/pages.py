"""Sphinx extension: the start page's hero, pictures that open a demo, copy buttons on code."""

from __future__ import annotations

import math
import re
from typing import TYPE_CHECKING, Any

from docutils import nodes

from sphinx_kataglyphis.family import site_menu

if TYPE_CHECKING:
    from sphinx.application import Sphinx
    from sphinx.writers.html5 import HTML5Translator

# The class a start page puts on its tagline, right under the title.
LEAD_CLASS = "hero-section"
OPEN_DEMO = "Open the live demo"
# Where "Get started" leads: a page of that name, else a section of the start page itself.
START_PAGE = re.compile(r"(^|/)getting[-_]started$")
START_SECTIONS = ("quick-start", "getting-started")
COPY_SCRIPT = "js/copy-code.js"
SKY_SCRIPT = "js/sky-compass.js"


# A TextElement, because docutils only writes a link inside one.
class HtmlElement(nodes.General, nodes.TextElement):
    """One HTML element: `tag`, its `attributes` as written, and its children."""


def _visit_html_element(self: HTML5Translator, node: HtmlElement) -> None:
    self.body.append(self.starttag(node, node["tag"], "", **node["attributes"]))


def _depart_html_element(self: HTML5Translator, node: HtmlElement) -> None:
    self.body.append(f"</{node['tag']}>\n")


def _element(
    tag: str, *children: nodes.Node, classes: tuple[str, ...] = (), **attributes: str
) -> HtmlElement:
    written = {name.replace("_", "-"): value for name, value in attributes.items()}
    return HtmlElement("", "", *children, tag=tag, attributes=written, classes=list(classes))


def _button(text: str, url: str) -> nodes.reference:
    return nodes.reference("", text, refuri=url, internal=True, classes=["kg-button"])


def _demo_url(app: Sphinx) -> str:
    """The address of this site's live demo, empty for a site without one."""
    site = site_menu(app.config)["current"]
    return site["demo"]["url"] if site and "demo" in site else ""


def _page_of(url: str) -> str:
    """The page an address opens, whatever its query asks that page to show."""
    return url.partition("?")[0].removesuffix("index.html")


def _demo_links(tree: nodes.Element, demo: str) -> list[nodes.reference]:
    """Every link to the demo."""
    links = tree.findall(nodes.reference)
    return [a for a in links if demo and _page_of(a.get("refuri", "")) == _page_of(demo)]


def _is_picture(link: nodes.reference) -> bool:
    """`[![...](picture)](address)`: a picture that is a link."""
    return len(link) == 1 and isinstance(link[0], nodes.image)


def _first_step(app: Sphinx, page: nodes.section) -> str:
    """The getting-started page, else the start page's own quick start."""
    found = sorted(name for name in app.env.found_docs if START_PAGE.search(name))
    if found:
        return app.builder.get_relative_uri(app.config.root_doc, found[0])
    ids = {name for section in page.findall(nodes.section) for name in section["ids"]}
    return next((f"#{name}" for name in START_SECTIONS if name in ids), "")


def _sky(app: Sphinx) -> HtmlElement:
    """The sky compass at this site's hour: the family's sites run through one day in menu order."""
    sites = site_menu(app.config)["sites"]
    place = next((i for i, site in enumerate(sites) if site["current"]), 0)
    day = (place + 0.5) / len(sites)
    azimuth, elevation = 240 * day - 120, 12 + 43 * math.sin(math.pi * day)
    return _element("kg-sky", azimuth=f"{azimuth:.0f}", elevation=f"{elevation:.0f}")


def _paragraph_of(link: nodes.reference) -> nodes.Element | None:
    """The paragraph that holds this link and nothing else."""
    parent = link.parent
    return parent if parent is not None and len(parent) == 1 else None


def _take(link: nodes.reference) -> nodes.reference:
    """The link out of the page, with a paragraph that held nothing else."""
    out = _paragraph_of(link) or link
    if out.parent is not None:
        out.parent.remove(out)
    return link


def _add_hero(app: Sphinx, page: nodes.section, demo: str) -> None:
    """Title and tagline become a <header> with the first steps, beside the demo or the sky."""
    title, lead = page[0], page[1]
    options = app.config.html_theme_options
    steps = [
        (OPEN_DEMO, demo),
        ("Get started", _first_step(app, page)),
        ("View on GitHub", options.get("repository_url", "")),
    ]
    # Two are a choice, three a list; the page's toolbar links the repository anyway.
    buttons = [_button(text, url) for text, url in steps if url][:2]
    if buttons:
        buttons[0]["classes"].append("kg-button--primary")
    picture: nodes.Element = _sky(app)
    for link in _demo_links(page, demo):
        if _is_picture(link):
            picture = _take(link)
            picture["classes"].append("kg-hero__shot")
        elif (alone := _paragraph_of(link)) is not None and alone.parent is page:
            # The button says it already.
            _take(link)
    lead["classes"] = ["kg-hero__lead"]
    page.remove(title)
    page.remove(lead)
    text = _element(
        "div",
        _element("h1", *title.children),
        lead,
        nodes.paragraph("", "", *buttons, classes=["kg-hero__actions"]),
    )
    page.insert(0, _element("header", text, picture, classes=("kg-hero",), data_sky_area=""))


def _on_doctree_resolved(app: Sphinx, doctree: nodes.document, docname: str) -> None:
    if app.builder.name not in ("html", "dirhtml"):
        return
    demo = _demo_url(app)
    page = next(doctree.findall(nodes.section), None)
    if (
        docname == app.config.root_doc
        and page is not None
        and len(page) > 1
        and LEAD_CLASS in page[1].get("classes", [])
    ):
        _add_hero(app, page, demo)
    for link in filter(_is_picture, _demo_links(doctree, demo)):
        if "kg-hero__shot" in link["classes"]:
            continue
        link["classes"].append("kg-demo")
        classes = ("kg-demo__open", "kg-button", "kg-button--primary")
        link.append(_element("span", nodes.Text(OPEN_DEMO), classes=classes))


def _on_page_context(
    app: Sphinx, pagename: str, templatename: str, context: dict[str, Any], doctree: Any
) -> None:
    if doctree is not None and any(
        node["tag"] == "kg-sky" for node in doctree.findall(HtmlElement)
    ):
        app.add_js_file(SKY_SCRIPT, loading_method="defer")


def setup(app: Sphinx) -> dict[str, Any]:
    app.add_node(HtmlElement, html=(_visit_html_element, _depart_html_element))
    app.connect("doctree-resolved", _on_doctree_resolved)
    app.connect("html-page-context", _on_page_context)
    app.add_js_file(COPY_SCRIPT, loading_method="defer")
    return {"parallel_read_safe": True, "parallel_write_safe": True}
