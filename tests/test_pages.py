"""The start page's hero, demo pictures and copy buttons, proven on a real `sphinx-build -W`."""

from __future__ import annotations

import re

import pytest
from sphinx_kataglyphis import brand
from sphinx_kataglyphis.family import menu

GITHUB = brand()["identity"]["github_url"]
TAGLINE = "```{rst-class} hero-section\nOne line that says *what* it is.\n```\n"
TREE = "\n```{toctree}\n:hidden:\n\ndocs/getting-started\n```\n"
DEMO = next(s for s in menu("", "BeschleunigerBallett")["sites"] if s["current"])["demo"]["url"]


def _site(name: str) -> dict[str, str]:
    return {"project_name": name, "repository_url": f"{GITHUB}/{name}"}


def _hero(html: str) -> str:
    found = re.findall(r'<header class="kg-hero".*?</header>', html, flags=re.S)
    assert len(found) == 1, html
    return found[0]


def _buttons(hero: str) -> list[tuple[str, str, bool]]:
    """Each button's text, address and whether it is the main one."""
    found = re.findall(r'<a class="(kg-button[^"]*)" href="([^"]*)">([^<]*)</a>', hero)
    return [(text, url, "--primary" in classes) for classes, url, text in found]


def test_the_start_page_opens_with_name_tagline_and_first_steps(build_site):
    pages = {
        "index.md": f"# OxidANT\n\n{TAGLINE}\nMore text.\n{TREE}",
        "docs/getting-started.md": "# Getting started\n",
    }
    out = build_site(pages, **_site("OxidANT"))
    html = (out / "index.html").read_text(encoding="utf-8")
    hero = _hero(html)
    assert "<h1>OxidANT" in hero
    assert "One line that says <em>what</em> it is." in hero
    assert _buttons(hero) == [
        ("Get started", "docs/getting-started.html", True),
        ("View on GitHub", f"{GITHUB}/OxidANT", False),
    ]
    assert "<kg-sky " in hero and "js/sky-compass.js" in html
    # Any other page has neither the hero nor its script.
    other = (out / "docs" / "getting-started.html").read_text(encoding="utf-8")
    assert "kg-hero" not in other and "sky-compass.js" not in other
    assert "js/copy-code.js" in other


def test_a_quick_start_on_the_page_is_the_first_step_without_a_guide(build_site):
    pages = {"index.md": f"# ModelANT\n\n{TAGLINE}\n## Quick start\n\nText.\n"}
    html = (build_site(pages, **_site("ModelANT")) / "index.html").read_text(encoding="utf-8")
    assert _buttons(_hero(html))[0] == ("Get started", "#quick-start", True)


def test_a_demo_opens_from_its_button_and_its_picture(build_site):
    """The README links the demo by a line and a picture; the hero takes both over."""
    page, _, query = DEMO.partition("?")
    assert query, "this demo opens on its best scene"
    picture = f"[![The demo](https://example.org/shot.png)]({DEMO})\n"
    line = f"[**Try it**]({page}index.html)\n"
    pages = {
        "index.md": f"# BeschleunigerBallett\n\n{TAGLINE}\n{line}\n{picture}{TREE}",
        "docs/getting-started.md": f"# Getting started\n\n{picture}\nIn text: [demo]({DEMO}).\n",
    }
    out = build_site(
        pages, "suppress_warnings = ['image.nonlocal_uri']\n", **_site("BeschleunigerBallett")
    )
    html = (out / "index.html").read_text(encoding="utf-8")
    hero = _hero(html)
    assert _buttons(hero) == [
        ("Open the live demo", DEMO, True),
        ("Get started", "docs/getting-started.html", False),
    ]
    assert re.search(
        rf'<a class="kg-hero__shot[^"]*" href="{re.escape(DEMO)}"><img alt="The demo"', hero
    )
    assert "<kg-sky" not in html
    assert "Try it" not in html
    # On any other page the picture says what a click does; a link in a sentence stays a link.
    other = (out / "docs" / "getting-started.html").read_text(encoding="utf-8")
    assert re.search(
        r'<a class="kg-demo[^>]*><img alt="The demo"[^>]*/?>\s*<span class="[^"]*kg-demo__open',
        other,
    )
    assert f'<a class="reference external" href="{DEMO}">demo</a>' in other


@pytest.mark.parametrize("lead", ["Just text.\n", ""])
def test_a_page_without_a_tagline_stays_as_it_is(build_site, lead):
    html = (build_site({"index.md": f"# Repo\n\n{lead}"}) / "index.html").read_text(
        encoding="utf-8"
    )
    assert "kg-hero" not in html
    assert "<h1>Repo" in html


def test_every_site_shows_its_own_hour_of_the_sky(build_site):
    skies = set()
    names = ("OxidANT", "WebDavClient")
    for name in names:
        out = build_site({"index.md": f"# {name}\n\n{TAGLINE}"}, **_site(name))
        html = (out / "index.html").read_text(encoding="utf-8")
        skies.add(re.search(r'<kg-sky azimuth="(-?\d+)" elevation="(\d+)">', html).groups())
    assert len(skies) == len(names)
