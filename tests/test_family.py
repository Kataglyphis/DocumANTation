"""family.json and the family menu: one list of the sites, proven on a real `sphinx-build -W`."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest
from sphinx_kataglyphis import brand, family_json_path
from sphinx_kataglyphis.family import family, menu

REPO_ROOT = Path(__file__).resolve().parents[1]
PACKAGED_LOGOS = family_json_path().parent / "_static" / "kataglyphis-family"
GITHUB = brand()["identity"]["github_url"]


def _logo_script_names() -> set[str]:
    script = REPO_ROOT / "scripts" / "make_repo_logos.py"
    spec = importlib.util.spec_from_file_location("make_repo_logos", script)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return set(module.LOGOS)


def test_every_logo_is_a_family_entry_and_back():
    """A repository without a menu entry, or an entry without a logo, breaks the menu."""
    data = family()
    used = {data["logo"], *(s["logo"] for s in data["sites"])}
    assert used == _logo_script_names()
    assert used == {p.stem for p in PACKAGED_LOGOS.glob("*.svg")}


def test_every_packaged_logo_is_the_drawn_one():
    """The menu's copies come from make_repo_logos.py; a hand edit drifts from images/logos/."""
    for packaged in PACKAGED_LOGOS.glob("*.svg"):
        assert (
            packaged.read_bytes() == (REPO_ROOT / "images" / "logos" / packaged.name).read_bytes()
        )


def test_every_site_is_complete_and_unique():
    sites = family()["sites"]
    for site in sites:
        assert re.fullmatch(r"https://[^/]+/([^/]+/)?", site["url"]), site["url"]
        assert site["repo"] == f"Kataglyphis/{site['name']}", site
        assert site["summary"] and not site["summary"].endswith("."), site
        # null: the site publishes no Markdown pages; "" or "<dir>/": where its pages come from.
        assert site["pages"] is None or site["pages"] in ("", "docs/", "docs/source/"), site
        if "demo" in site:
            assert site["demo"]["title"], site
            assert re.fullmatch(r"[a-z-]+/(\?[\w=]+)?", site["demo"]["path"]), site
    for key in ("name", "url", "repo", "logo"):
        values = [s[key] for s in sites]
        assert len(values) == len(set(values)), key


def test_the_home_site_and_its_shared_pages():
    data = family()
    assert data["home"] in {s["name"] for s in data["sites"]}
    for page in (data["overview"], *(s["page"] for s in data["shared"] if "page" in s)):
        assert re.fullmatch(r"[a-z0-9-]+\.html(#[a-z0-9-]+)?", page), page


def test_every_site_links_the_privacy_policy():
    """One policy covers every site, so its address is whole and not a page of the hub's site."""
    links = {s["title"]: s["url"] for s in menu("", "")["shared"]}
    assert links["privacy"] == f"{brand()['identity']['url']}/#/privacyPolicy"


@pytest.mark.parametrize(
    ("repository_url", "project", "override", "expected"),
    [
        (f"{GITHUB}/OxidANT", "anything", "", "OxidANT"),
        (f"{GITHUB.lower()}/oxidant.git", "", "", "OxidANT"),
        ("", "WebDavClient", "", "WebDavClient"),
        (f"{GITHUB}/OxidANT", "OxidANT", "ModelANT", "ModelANT"),
        ("https://github.com/someone/else", "Unknown", "", None),
    ],
)
def test_menu_marks_exactly_the_current_site(repository_url, project, override, expected):
    data = menu(repository_url, project, override)
    marked = [s["name"] for s in data["sites"] if s["current"]]
    assert marked == ([expected] if expected else [])
    assert (data["current"] or {}).get("name") == expected


def test_menu_hands_out_copies():
    """A page's context must not change what the next page renders."""
    menu("", "OxidANT")["sites"][0]["name"] = "changed"
    assert family()["sites"][0]["name"] != "changed"


# The conf.py every family site has: setup_theme() and nothing for the menu.
SITE = {"project_name": "OrchestrANT", "repository_url": f"{GITHUB}/OrchestrANT"}
PAGES = {"index.md": "# Start\n\n```{toctree}\nsub/page\n```\n", "sub/page.md": "# Page\n"}


def test_every_page_gets_the_menu_and_the_footer_line(build_site):
    out = build_site(PAGES, **SITE)
    data = family()
    home = next(s["url"] for s in data["sites"] if s["name"] == data["home"])
    for page in ("index.html", "sub/page.html"):
        html = (out / page).read_text(encoding="utf-8")
        assert html.count('class="kg-family d-print-none"') == 1, page
        assert html.count('aria-current="true"') == 1, page
        for site in data["sites"]:
            if site["name"] != "OrchestrANT":
                assert f'href="{site["url"]}"' in html, (page, site["name"])
        for link in data["shared"]:
            address = link.get("url") or home + link["page"]
            assert f'href="{address}"' in html, (page, link)
        # A demo is one click away: in the bar itself, and in the panel for a narrow screen.
        for demo in (s["demo"] for s in menu("", "")["sites"] if "demo" in s):
            assert html.count(f'href="{demo["url"]}"') == 2, (page, demo)
        assert "kataglyphis-family.js" in html
    # Relative paths from a nested page, so a site served under a sub-path finds its assets.
    nested = (out / "sub" / "page.html").read_text(encoding="utf-8")
    assert 'src="../_static/kataglyphis-family/orchestrant.svg"' in nested
    assert (out / "_static" / "kataglyphis-family" / "orchestrant.svg").is_file()
    assert (out / "_static" / "js" / "kataglyphis-family.js").is_file()


def test_a_project_footer_keeps_its_own_items(build_site):
    """footer_content_items set in conf.py wins; the family line only joins the default."""
    own = "html_theme_options['footer_content_items'] = ['copyright.html']\n"
    out = build_site(PAGES, own, **SITE)
    assert "kg-family-footer" not in (out / "index.html").read_text(encoding="utf-8")
