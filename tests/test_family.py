"""family.json and the family menu: one list of the sites, proven on a real `sphinx-build -W`."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest
from sphinx.cmd.build import build_main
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
    for key in ("name", "url", "repo", "logo"):
        values = [s[key] for s in sites]
        assert len(values) == len(set(values)), key


def test_the_home_site_and_its_shared_pages():
    data = family()
    assert data["home"] in {s["name"] for s in data["sites"]}
    for page in (data["overview"], *(s["page"] for s in data["shared"])):
        assert re.fullmatch(r"[a-z0-9-]+\.html(#[a-z0-9-]+)?", page), page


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


def _build(tmp_path: Path, conf_extra: str = "") -> Path:
    docs = tmp_path / "docs"
    docs.mkdir()
    # The conf.py every family site has: setup_theme() and nothing for the menu.
    (docs / "conf.py").write_text(
        "from sphinx_kataglyphis import setup_theme\n"
        "setup_theme(globals(), project_name='OrchestrANT',\n"
        f"    repository_url='{GITHUB}/OrchestrANT')\n" + conf_extra,
        encoding="utf-8",
    )
    (docs / "index.md").write_text("# Start\n\n```{toctree}\nsub/page\n```\n", encoding="utf-8")
    (docs / "sub").mkdir()
    (docs / "sub" / "page.md").write_text("# Page\n", encoding="utf-8")
    out = tmp_path / "html"
    assert build_main(["-W", "-N", "-q", "-b", "html", str(docs), str(out)]) == 0
    return out


def test_every_page_gets_the_menu_and_the_footer_line(tmp_path):
    out = _build(tmp_path)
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
            assert f'href="{home}{link["page"]}"' in html, (page, link)
        assert "kataglyphis-family.js" in html
    # Relative paths from a nested page, so a site served under a sub-path finds its assets.
    nested = (out / "sub" / "page.html").read_text(encoding="utf-8")
    assert 'src="../_static/kataglyphis-family/orchestrant.svg"' in nested
    assert (out / "_static" / "kataglyphis-family" / "orchestrant.svg").is_file()
    assert (out / "_static" / "js" / "kataglyphis-family.js").is_file()


def test_a_project_footer_keeps_its_own_items(tmp_path):
    """footer_content_items set in conf.py wins; the family line only joins the default."""
    out = _build(tmp_path, "html_theme_options['footer_content_items'] = ['copyright.html']\n")
    assert "kg-family-footer" not in (out / "index.html").read_text(encoding="utf-8")
