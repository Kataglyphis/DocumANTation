"""Tests for the brand-style generator (style/brand.json -> derived files)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from md2pdfLib.presentation.pptx.tones import SLOT_COLORS
from style import generate_style
from style.generate_style import (
    BRAND_CSS,
    BRAND_JSON,
    CSS_END,
    CSS_START,
    CSS_TARGETS,
    PARTS_CSS,
    PYGMENTS_TOKENS,
    REPO_ROOT,
    SYNTAX_TOKENS,
    _css_var,
    _resolve_group,
    _resolve_roles,
    apply_css_block,
    apply_yaml_block,
    desired_outputs,
    load_brand,
    profile_identity,
    pull_profile,
    render_api_docs_css,
    render_css_block,
    render_latex,
    render_latex_fonts,
    render_latex_tones,
    render_pygments_module,
    render_syntax_theme,
    render_tokens_json,
    render_yaml_block,
    resolve_brand,
    with_profile,
)

RAW_BRAND = {
    "name": "Test",
    # render_yaml_block emits identity too, so a test brand needs one.
    "identity": {
        "name": "Test Author",
        "first_name": "Test",
        "last_name": "Author",
        "email": "test@example.com",
        "contact_email": "contact@example.com",
        "url": "https://example.com",
        "url_display": "example.com",
        "github": "testhandle",
        "github_url": "https://github.com/testhandle",
        "institute": "Test Institute",
        "copyright_year": "2025",
    },
    "colors": {
        "white": "#ffffff",
        "accent": "#6af0ad",
        "accent_strong": "#2ad488",
        "accent_soft": "#e9fbf2",
        "accent_deep": "#145a3c",
        "link": "#1ca06a",
        "text_main": "#1f2a24",
        "text_on_accent": "@white",
    },
    "roles": {"text": ["@text_main", "#e7efe9"], "accent_text": ["@accent_deep", "@accent"]},
    "syntax": {
        "fg": "#111111",
        "bg": "#f6f8fa",
        "line_number": "@comment",
        "line_number_bg": "#ffffff",
        "comment": "#6a737d",
        "keyword": "#d73a49",
        "error": "#b31d28",
        "error_bg": "#ffebee",
        "string": "#032f62",
        "constant": "#005cc5",
        "float": "@constant",
        "function": "#6f42c1",
        "type": "@function",
        "preprocessor": "#e36209",
        "warning": "@preprocessor",
        "attribute": "#22863a",
    },
    "syntax_dark": {
        "fg": "#c9d1d9",
        "bg": "#0d1117",
        "line_number": "@comment",
        "line_number_bg": "#161b22",
        "comment": "#8b949e",
        "keyword": "#ff7b72",
        "error": "@keyword",
        "error_bg": "#2d0b0f",
        "string": "#a5d6ff",
        "constant": "#79c0ff",
        "float": "#ae81ff",
        "function": "#d2a8ff",
        "type": "#ffa657",
        "preprocessor": "@type",
        "warning": "@type",
        "attribute": "#7ee787",
    },
    "fonts": {
        "main": "Roboto",
        "mono": "Latin Modern Mono",
        "mono_options": ["Scale=1", "BoldFont=lmmonolt10-bold.otf"],
        "mono_fallback": ["FreeMono:mode=node;"],
    },
}

# The render_* functions require resolved input, exactly as load_brand() supplies it.
BRAND = resolve_brand(RAW_BRAND)


# Alias resolution: never write a literal twice


def test_alias_resolves_within_a_group():
    out = _resolve_group({"white": "#ffffff", "text_on_accent": "@white"})
    assert out["text_on_accent"] == "#ffffff"


def test_a_role_resolves_its_light_and_dark_side_against_the_palette():
    assert BRAND["roles"] == {
        "text": ["#1f2a24", "#e7efe9"],
        "accent_text": ["#145a3c", "#6af0ad"],
    }


@pytest.mark.parametrize("pair", [["@nope", "#ffffff"], ["#ffffff", "@nope"], ["#ffffff"]])
def test_a_role_needs_two_colours_the_palette_knows(pair):
    with pytest.raises(SystemExit):
        _resolve_roles({"text": pair}, BRAND["colors"])


def test_alias_chain_resolves():
    out = _resolve_group({"a": "#123456", "b": "@a", "c": "@b"})
    assert out["c"] == "#123456"


def test_alias_cycle_is_reported_not_hung_on():
    with pytest.raises(SystemExit):
        _resolve_group({"a": "@b", "b": "@a"})


def test_unknown_alias_is_an_error():
    with pytest.raises(SystemExit):
        _resolve_group({"a": "@nope"})


# LaTeX


def test_latex_uses_uppercase_hex_without_hash():
    out = render_latex(BRAND)
    assert "\\definecolor{brandAccent}{HTML}{6AF0AD}" in out
    assert "#" not in out


def test_latex_defines_the_aliases_documents_rely_on():
    out = render_latex(BRAND)
    for alias in ("greenAccent", "myGreenAccent", "basecolor"):
        assert f"\\colorlet{{{alias}}}{{brandAccent}}" in out


def test_latex_defines_the_shared_link_colour():
    out = render_latex(BRAND)
    assert "\\definecolor{brandLink}{HTML}{1CA06A}" in out
    # The book, the CV and the slides all resolve `linkcolor` from here.
    assert "\\colorlet{linkcolor}{brandLink}" in out


def test_latex_defines_the_deep_accent():
    # The admonitions of the book read it.
    out = render_latex(BRAND)
    assert "\\definecolor{brandAccentDeep}{HTML}{145A3C}" in out


def test_latex_names_every_part_of_every_slide_tone():
    """The beamer theme builds these names, so a missing one is an undefined colour there."""
    out = render_latex_tones(load_brand())
    tones = re.search(r"\\slidetones\}\{(.+)\}", out)
    parts = re.search(r"\\slidetoneparts\}\{(.+)\}", out)
    assert tones and parts
    assert "#" not in out
    for tone in tones[1].split(", "):
        assert f"\\csname slidetone@{tone}\\endcsname" in out
        for part in parts[1].split(","):
            assert f"\\definecolor{{{tone}{part}}}{{HTML}}" in out


def test_check_finds_a_slide_tone_changed_by_hand(tmp_path, monkeypatch, capsys):
    """PowerPoint and LaTeX share one table; a hand edit on the LaTeX side splits them."""
    copy = tmp_path / "brand-tones.tex"
    monkeypatch.setattr(generate_style, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(
        generate_style, "desired_outputs", lambda: {copy: render_latex_tones(load_brand())}
    )
    monkeypatch.setattr("sys.argv", ["generate_style.py", "--check"])
    copy.write_text(render_latex_tones(load_brand()), encoding="utf-8")
    assert generate_style.main() == 0
    copy.write_text(copy.read_text("utf-8").replace("0D1410", "000000", 1), encoding="utf-8")
    assert generate_style.main() == 1
    assert "brand-tones.tex" in "".join(capsys.readouterr())


def test_latex_fonts_are_safe_to_input_twice():
    out = render_latex_fonts(BRAND)
    # \newcommand would raise "already defined" on a second \input.
    assert "\\newcommand" not in out
    assert "\\providecommand{\\brandMainFont}{Roboto}" in out
    assert "\\providecommand{\\brandSetMainFont}{\\setmainfont{Roboto}}" in out


def test_latex_mono_carries_its_options():
    # Scale=1 defeats Pandoc's MatchLowercase, which widens the mono and breaks lines worse.
    out = render_latex_fonts(BRAND)
    assert "\\brandMonoFont}{Latin Modern Mono}" in out
    assert "\\setmonofont[Scale=1,BoldFont=lmmonolt10-bold.otf]{Latin Modern Mono}" in out


# CSS


def test_css_block_carries_the_font_and_every_token():
    out = render_css_block(BRAND)
    assert "--brand-font-main: 'Roboto', system-ui, sans-serif;" in out
    assert "--brand-accent: #6af0ad;" in out
    assert "--brand-text-on-accent: #ffffff;" in out  # alias resolved


def test_css_omits_the_tex_mono_font():
    # fonts.mono names a TeX font no browser has.
    assert "--brand-font-mono" not in render_css_block(BRAND)


def test_a_role_is_one_property_that_follows_the_color_scheme():
    out = render_css_block(BRAND)
    assert "--kg-text: light-dark(#1f2a24, #e7efe9);" in out
    assert "--kg-accent-text: light-dark(#145a3c, #6af0ad);" in out
    # One block: a rule per scheme is how the light and the dark sheet drifted apart.
    assert out.count("{") == 1


def test_css_bootstraps_from_an_unmarked_root_block():
    css = ":root {\n  --brand-accent: #old;\n}\n\nbody { color: red; }\n"
    out = apply_css_block(css, render_css_block(BRAND))
    assert "#old" not in out
    assert "--brand-accent: #6af0ad;" in out
    assert "body { color: red; }" in out  # unrelated rules survive


def test_css_update_is_idempotent():
    block = render_css_block(BRAND)
    once = apply_css_block(":root {\n  --brand-accent: #old;\n}\n", block)
    twice = apply_css_block(once, block)
    assert once == twice


# Pandoc YAML


def test_yaml_block_sets_font_and_link_colour_by_name():
    out = render_yaml_block(BRAND)
    assert "mainfont: Roboto" in out
    assert "monofont: Latin Modern Mono" in out
    assert "monofontoptions:\n  - Scale=1\n  - BoldFont=lmmonolt10-bold.otf" in out
    # Without a fallback, glyphs the mono lacks (λ, ∑) drop from the PDF silently.
    assert "monofontfallback:\n  - FreeMono:mode=node;" in out
    # Naming the LaTeX colour keeps the hex in brand-colors.tex only.
    for key in ("linkcolor", "urlcolor", "citecolor"):
        assert f"{key}: brandLink" in out


def test_yaml_bootstraps_from_a_plain_mainfont_line():
    yml = "theme:\n  - awesome\nmainfont: Georgia #DejaVuSerif\ntoc: true\n"
    out = apply_yaml_block(yml, render_yaml_block(BRAND))
    assert "mainfont: Roboto" in out
    assert "Georgia" not in out
    assert "toc: true" in out  # neighbouring keys untouched


def test_hand_written_managed_keys_are_removed():
    # A document must not be able to quietly re-specify the brand.
    yml = "mainfont: Georgia\nmonofont: Courier\nlinkcolor: blue\ntitle: keep me\n"
    out = apply_yaml_block(yml, render_yaml_block(BRAND))
    assert "Courier" not in out
    assert "linkcolor: blue" not in out
    assert "title: keep me" in out
    assert out.count("mainfont:") == 1


def test_yaml_update_is_idempotent():
    block = render_yaml_block(BRAND)
    once = apply_yaml_block("mainfont: Georgia\ntitle: x\n", block)
    twice = apply_yaml_block(once, block)
    assert once == twice
    assert "title: x" in twice


def test_yaml_without_mainfont_is_an_error_not_a_silent_noop():
    with pytest.raises(SystemExit):
        apply_yaml_block("title: x\n", render_yaml_block(BRAND))


# The real brand.json


def test_tokens_json_is_fully_resolved_for_other_applications():
    """No value may still be an ``@alias``; checked per value, since emails contain "@"."""
    payload = json.loads(render_tokens_json(load_brand()))

    def unresolved(value: object, path: str) -> list[str]:
        if isinstance(value, str):
            return [f"{path} = {value}"] if value.startswith("@") else []
        if isinstance(value, dict):
            return [f for k, v in value.items() for f in unresolved(v, f"{path}.{k}")]
        if isinstance(value, list):
            return [f for i, v in enumerate(value) for f in unresolved(v, f"{path}[{i}]")]
        return []

    assert not unresolved(payload, "brand")


def test_tokens_json_carries_every_brand_section():
    """It is documented as brand.json resolved, so it must not drop sections."""
    source = load_brand()
    payload = json.loads(render_tokens_json(source))
    expected = {k for k in source if not k.startswith("_")}
    assert expected <= set(payload)


def test_repo_brand_json_renders_every_target():
    brand = load_brand()
    assert brand["colors"]["accent"].startswith("#")
    assert brand["fonts"]["main"]
    targets = {p.name for p in desired_outputs()}
    assert {
        "brand-colors.tex",
        "brand-fonts.tex",
        "brand-tones.tex",
        "brand.tokens.json",
        "base.yml",
        "metadata.yml",
        "custom.css",
    } <= targets


def test_only_one_stylesheet_is_maintained_in_place():
    # A second hand-written stylesheet would be a fork, and forks here have drifted silently.
    assert len(CSS_TARGETS) == 1

    # brand.css is generated as a whole for non-Sphinx consumers, with no rules to drift.
    generated_css = [p for p in desired_outputs() if p.name == "brand.css"]
    assert len(generated_css) == 1
    assert "{" in desired_outputs()[generated_css[0]]  # it really is a stylesheet


PROFILE = {
    "firstName": "Test",
    "lastName": "Author",
    "businessEmail": "contact@example.com",
    "website": "https://example.com/",
    "links": {
        "GitHub": RAW_BRAND["identity"]["github_url"].replace("://", "://www.") + "/",
        "LinkedIn": "https://www.linkedin.com/in/test-author-1/",
    },
}


def test_the_profile_gives_the_forms_the_documents_print():
    known = profile_identity(PROFILE)
    expected = RAW_BRAND["identity"]
    assert {k: v for k, v in known.items() if k in expected} == {
        k: v for k, v in expected.items() if k in known
    }
    assert known["linkedin"] == "test-author-1"


def test_a_detail_of_the_profile_has_no_second_home():
    own = {**RAW_BRAND, "identity": {"institute": "Test Institute"}}
    assert with_profile(own, PROFILE)["identity"]["name"] == "Test Author"
    with pytest.raises(SystemExit, match="contact_email"):
        with_profile({**RAW_BRAND, "identity": {"contact_email": "x@example.com"}}, PROFILE)


def test_a_broken_profile_never_replaces_the_copy(monkeypatch, tmp_path):
    copy, source = tmp_path / "profile.json", tmp_path / "source.json"
    copy.write_text("kept", encoding="utf-8")
    monkeypatch.setattr(generate_style, "PROFILE_JSON", copy)
    monkeypatch.setattr(generate_style, "PROFILE_SOURCE", source.as_uri())
    source.write_text('{"firstName": "Test"}', encoding="utf-8")
    with pytest.raises(KeyError):
        pull_profile()
    assert copy.read_text("utf-8") == "kept"
    source.write_text(json.dumps(PROFILE), encoding="utf-8")
    pull_profile()
    assert json.loads(copy.read_text("utf-8")) == PROFILE


def test_resolve_brand_is_idempotent():
    once = resolve_brand(RAW_BRAND)
    assert resolve_brand(once) == once


def test_tokens_ship_inside_the_installable_package():
    # Otherwise a pip install gets the CSS but no way to read the brand from Python.
    targets = [p for p in desired_outputs() if p.name == "brand.tokens.json"]
    assert any("sphinx_kataglyphis" in p.parts for p in targets)


def test_tokens_are_reachable_from_the_build_container():
    # The document builds mount only md2pdfLib/ and data/.
    targets = [p for p in desired_outputs() if p.name == "brand.tokens.json"]
    assert any(p.parent.parent.name == "md2pdfLib" for p in targets)


def test_every_tokens_copy_is_byte_identical():
    """They are generated from one render, so they cannot diverge."""
    outputs = desired_outputs()
    targets = [p for p in outputs if p.name == "brand.tokens.json"]
    assert len(targets) > 1
    assert len({outputs[p] for p in targets}) == 1


# Code highlighting, shared between the PDFs and the website


def test_syntax_theme_is_a_valid_pandoc_theme():
    payload = json.loads(render_syntax_theme(BRAND["syntax"]))
    assert payload["background-color"] == "#f6f8fa"
    assert set(payload["text-styles"]) == set(SYNTAX_TOKENS)
    assert payload["text-styles"]["Keyword"] == {
        "text-color": "#d73a49",
        "background-color": None,
        "bold": True,
        "italic": False,
        "underline": False,
    }
    # Error is the only token with a background.
    assert payload["text-styles"]["Error"]["background-color"] == "#ffebee"
    assert payload["text-styles"]["Extension"]["text-color"] is None


def test_pygments_and_pandoc_draw_from_the_same_palette():
    # A code block must look the same in the book and on the website.
    pandoc_keys = {key for key, _, _ in SYNTAX_TOKENS.values() if key}
    pygments_keys = {key for _, key, _ in PYGMENTS_TOKENS}
    for palette in (BRAND["syntax"], BRAND["syntax_dark"]):
        assert pandoc_keys <= set(palette), pandoc_keys - set(palette)
        assert pygments_keys <= set(palette), pygments_keys - set(palette)


def test_pygments_module_defines_both_registered_styles():
    out = render_pygments_module(BRAND)
    assert 'name = "kataglyphis-light"' in out
    assert 'name = "kataglyphis-dark"' in out
    assert 'background_color = "#0d1117"' in out
    assert 'Keyword: "bold #ff7b72",' in out
    assert 'Keyword: "bold #d73a49",' in out


def test_pygments_module_is_importable_python():
    compile(render_pygments_module(BRAND), "highlight.py", "exec")


API_GENERATORS = ("Dartdoc", "Rustdoc")
API_LAYOUTS = [REPO_ROOT / "style" / f"{name.lower()}-layout.css" for name in API_GENERATORS]


def _hand_written(sheet: Path) -> str:
    """A sheet without its generated token block."""
    css = sheet.read_text(encoding="utf-8")
    if CSS_START not in css:
        return css
    return css[: css.index(CSS_START)] + css[css.index(CSS_END) + len(CSS_END) :]


def _reads(css: str) -> set[str]:
    return set(re.findall(r"var\((--(?:brand|kg)-[a-z0-9-]+)", css))


def _brand_hexes(brand: dict) -> set[str]:
    values = [v for group in ("colors", "syntax", "syntax_dark") for v in brand[group].values()]
    values += [v for pair in brand["roles"].values() for v in pair]
    return {v.lstrip("#").lower() for v in values}


def test_every_palette_colour_and_role_is_actually_used():
    """A token nobody reads is a claim the brand does not keep."""
    raw = json.loads(BRAND_JSON.read_text(encoding="utf-8"))
    used = _reads("".join(map(_hand_written, [*CSS_TARGETS, PARTS_CSS, *API_LAYOUTS])))
    in_roles = {v[1:] for pair in raw["roles"].values() for v in pair if v.startswith("@")}
    # The LaTeX renderer indexes the palette; PowerPoint fills its theme slots from it.
    code = (REPO_ROOT / "style" / "generate_style.py").read_text(encoding="utf-8")
    in_code = set(re.findall(r"""\b(?:c|colors)\[["'](\w+)["']\]""", code))
    in_code |= set(SLOT_COLORS.values())

    unused = [k for k in raw["colors"] if k not in in_roles | in_code and _css_var(k) not in used]
    unused += [k for k in raw["roles"] if _css_var(k, "--kg-") not in used]
    assert not unused, f"declared in brand.json but nothing reads them: {unused}"


def _defined(css: str) -> set[str]:
    return set(re.findall(r"^\s*(--(?:brand|kg)-[a-z0-9-]+):", css, re.M))


@pytest.mark.parametrize("sheet", ["custom.css", "brand.css", "dartdoc.css", "rustdoc.css"])
def test_every_token_a_sheet_reads_is_defined_in_it(sheet):
    """A misspelt var() is no error in a browser: the declaration just falls away."""
    css = next(text for path, text in desired_outputs().items() if path.name == sheet)
    assert _reads(css) <= _defined(css), sorted(_reads(css) - _defined(css))


def _luminance(colour: str) -> float:
    channels = [int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize(
    ("text", "surfaces"),
    [
        ("text", ("page", "panel", "tint")),
        ("text_muted", ("page", "panel", "tint")),
        ("accent", ("page", "panel", "tint")),
        ("link", ("page", "panel", "tint")),
        ("link_hover", ("page", "panel", "tint")),
        ("warning", ("page", "panel")),
        ("danger", ("page", "panel")),
        ("on_accent", ("accent", "accent_hover")),
    ],
)
def test_text_is_readable_on_every_surface_it_stands_on(text, surfaces, scheme):
    """WCAG AA: 4.5 to 1. White on the bright accent had 1.9."""
    roles = {k: pair[scheme == "dark"] for k, pair in load_brand()["roles"].items()}
    for surface in surfaces:
        low, high = sorted((_luminance(roles[text]), _luminance(roles[surface])))
        ratio = (high + 0.05) / (low + 0.05)
        assert ratio >= 4.5, f"{text} on {surface}, {scheme}: {ratio:.2f}"


def test_the_style_readme_quotes_only_real_brand_values():
    """Every hex style/README.md quotes must be a brand value, bar its deliberate near-miss."""
    readme = (REPO_ROOT / "style" / "README.md").read_text("utf-8")
    documented_wrong = {"69f0ae"}
    quoted = {h.lower() for h in re.findall(r"#([0-9a-fA-F]{6})\b", readme)} - documented_wrong
    assert quoted <= _brand_hexes(load_brand()), "style/README.md quotes a hex brand.json lacks"


# The sheets of the API generators


@pytest.mark.parametrize("generator", API_GENERATORS)
def test_an_api_sheet_carries_no_colour_the_brand_does_not_define(generator):
    brand = load_brand()
    sheet = render_api_docs_css(brand, generator)
    assert set(re.findall(r"#([0-9a-fA-F]{6})\b", sheet.lower())) <= _brand_hexes(brand)


@pytest.mark.parametrize("sheet", [*CSS_TARGETS, PARTS_CSS, *API_LAYOUTS], ids=lambda p: p.name)
def test_a_hand_written_sheet_types_no_colour(sheet):
    """Colours are var(); #000 is the one a shadow mixes from."""
    assert set(re.findall(r"#[0-9a-fA-F]{3,8}\b", _hand_written(sheet))) <= {"#000"}


@pytest.mark.parametrize("sheet", [*CSS_TARGETS, PARTS_CSS, *API_LAYOUTS], ids=lambda p: p.name)
def test_a_hand_written_sheet_rounds_no_corner(sheet):
    """The look is square; only the sky compass is a full circle."""
    radii = re.findall(r"radius[\w-]*:\s*([^;]+);", _hand_written(sheet))
    assert set(radii) <= {"0", "50%"}


def test_the_dartdoc_sheet_opens_and_closes_on_its_markers():
    """dartdoc-build.sh truncates at the START line, so it must come first or rebuilds stack."""
    lines = render_api_docs_css(load_brand(), "Dartdoc").splitlines()
    assert lines[0] == "/* Kataglyphis brand overrides for Dartdoc START */"
    assert lines[-1] == "/* Kataglyphis brand overrides for Dartdoc END */"


def test_the_sheet_for_other_web_pages_carries_the_shared_parts():
    """The app shells and the WebGPU demo link this one sheet, so it needs tokens and parts."""
    sheet = desired_outputs()[BRAND_CSS]
    assert PARTS_CSS.read_text(encoding="utf-8") in sheet
    assert ":root {" in sheet
