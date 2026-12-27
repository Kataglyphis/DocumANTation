#!/usr/bin/env python3
"""Render every brand consumer from brand.json and profile.json; --check fails on drift."""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from dataclasses import fields
from pathlib import Path
from urllib.parse import urlsplit

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from md2pdfLib.presentation.tone_table import Tone, palette, tones_of  # noqa: E402
from style.consumer_themes import render_dart_brand, render_flet_theme  # noqa: E402

BRAND_JSON = REPO_ROOT / "style" / "brand.json"
# A copy: as a submodule its repository would bring the hub, which brings this one.
PROFILE_JSON = REPO_ROOT / "style" / "profile.json"
PROFILE_SOURCE = (
    "https://raw.githubusercontent.com/Kataglyphis/Kataglyphis/develop/profile/profile.json"
)
# Resolved tokens at a stable repo path for non-Python readers and inside the package for pip.
TOKENS_TARGETS = [
    REPO_ROOT / "style" / "brand.tokens.json",
    REPO_ROOT / "sphinx-kataglyphis-theme/sphinx_kataglyphis/brand.tokens.json",
    # The build container mounts only md2pdfLib/ and data/, so the pptx builder needs a copy.
    REPO_ROOT / "md2pdfLib" / "style" / "brand.tokens.json",
]
CONSUMER_ROOT = REPO_ROOT / "style" / "consumers"
ANTHOLOGY_BRAND_DART = CONSUMER_ROOT / "anthology" / "kataglyphis_brand.dart"
ORCHESTRANT_THEME_JSON = CONSUMER_ROOT / "orchestrant" / "kataglyphis-theme.json"

STY_PATH = REPO_ROOT / "md2pdfLib" / "style" / "brand-colors.tex"
FONTS_PATH = REPO_ROOT / "md2pdfLib" / "style" / "brand-fonts.tex"
# On TEXINPUTS, so any document or class can \input{brand-identity.tex} by name.
IDENTITY_PATH = REPO_ROOT / "md2pdfLib" / "style" / "brand-identity.tex"
# The beamer theme's side of presentation/tone_table.py.
TONES_PATH = REPO_ROOT / "md2pdfLib" / "style" / "brand-tones.tex"
# The dark palette drives every code block: book, slides, pptx and web.
SYNTAX_THEME_DARK = REPO_ROOT / "md2pdfLib/themes/pygments.theme"
PYGMENTS_MODULE = REPO_ROOT / "sphinx-kataglyphis-theme/sphinx_kataglyphis/highlight.py"
PACKAGE = REPO_ROOT / "sphinx-kataglyphis-theme" / "sphinx_kataglyphis"
# The hand-written parts every web page shares: buttons, the sky compass, the start screen.
PARTS_CSS = PACKAGE / "_static/css/parts.css"
# Tokens and parts in one sheet, for web pages outside the Sphinx theme, such as the app shells.
BRAND_CSS = REPO_ROOT / "style" / "brand.css"
# Appended to `dart doc`'s styles.css by ANTfrastructure's linux/scripts/lib/dartdoc-build.sh.
DARTDOC_CSS = REPO_ROOT / "style" / "dartdoc.css"
# The packaged copy, so a project with only the released wheel reaches the same sheet.
DARTDOC_CSS_PACKAGED = PACKAGE / "dartdoc.css"
# rustdoc's --extend-css.
RUSTDOC_CSS = PACKAGE / "rustdoc.css"
# The one web sheet with a generated block, shipped by the theme package; add no second target.
CSS_TARGETS = [
    PACKAGE / "_static/css/custom.css",
]

YAML_TARGETS = [
    REPO_ROOT / "md2pdfLib/pandoc/base.yml",
    REPO_ROOT / "md2pdfLib/presentation/pandoc/metadata.yml",
    REPO_ROOT / "md2pdfLib/example/pandoc/metadata.yml",
]

CSS_START = "/* generated:brand-tokens:start */"
CSS_END = "/* generated:brand-tokens:end */"
YAML_START = "# generated:brand:start"
YAML_END = "# generated:brand:end"
# Keys brand.json owns; hand-written copies outside the generated block are removed.
MANAGED_YAML_KEYS = (
    "author",
    "mainfont",
    "monofont",
    "monofontoptions",
    "monofontfallback",
    "linkcolor",
    "urlcolor",
    "citecolor",
)
NOTE = "GENERATED from style/brand.json by style/generate_style.py -- do not edit by hand."


def _resolve_group(group: dict[str, str]) -> dict[str, str]:
    """Resolve ``@alias`` values against the group itself."""
    resolved: dict[str, str] = {}
    for key, value in group.items():
        seen = [key]
        while isinstance(value, str) and value.startswith("@"):
            target = value[1:]
            if target in seen:
                raise SystemExit(f"Alias cycle in brand.json: {' -> '.join(seen)} -> {target}")
            if target not in group:
                raise SystemExit(f"brand.json: '{key}' aliases unknown token '@{target}'")
            seen.append(target)
            value = group[target]
        resolved[key] = value
    return resolved


def _resolve_roles(roles: dict[str, list[str]], colors: dict[str, str]) -> dict[str, list[str]]:
    """Resolve each role's [light, dark] pair against the resolved palette."""
    resolved: dict[str, list[str]] = {}
    for role, pair in roles.items():
        if len(pair) != 2:
            raise SystemExit(f"brand.json: role '{role}' needs [light, dark], not {pair}")
        for value in pair:
            if value.startswith("@") and value[1:] not in colors:
                raise SystemExit(f"brand.json: role '{role}' aliases unknown colour '{value}'")
        resolved[role] = [colors[v[1:]] if v.startswith("@") else v for v in pair]
    return resolved


def resolve_brand(raw: dict) -> dict:
    """Return *raw* with every ``@alias`` resolved, as render_* needs; idempotent."""
    colors = _resolve_group(raw["colors"])
    return {
        **raw,
        "colors": colors,
        "roles": _resolve_roles(raw["roles"], colors),
        "syntax": _resolve_group(raw["syntax"]),
        "syntax_dark": _resolve_group(raw["syntax_dark"]),
    }


def _handle(url: str) -> str:
    """The account in a profile URL: its last path segment."""
    return url.rstrip("/").rsplit("/", 1)[-1]


def profile_identity(profile: dict) -> dict[str, str]:
    """The identity values the profile holds, in the forms the documents print."""
    url = profile["website"].rstrip("/")
    github_url = profile["links"]["GitHub"].rstrip("/").replace("://www.", "://")
    return {
        "name": f"{profile['firstName']} {profile['lastName']}",
        "first_name": profile["firstName"],
        "last_name": profile["lastName"],
        "email": profile["businessEmail"],
        "url": url,
        "url_display": url.removeprefix("https://"),
        "github": _handle(github_url),
        "github_url": github_url,
        "github_host": urlsplit(github_url).netloc,
        "linkedin": _handle(profile["links"]["LinkedIn"]),
    }


def with_profile(raw: dict, profile: dict) -> dict:
    """Add the profile's values to *raw*'s identity; a value in both would have two homes."""
    known = profile_identity(profile)
    if twice := sorted(known.keys() & raw["identity"].keys()):
        raise SystemExit(f"brand.json: the profile already holds identity {twice}; remove it there")
    return {**raw, "identity": {**known, **raw["identity"]}}


def load_brand() -> dict:
    """Load brand.json and the profile, with every ``@alias`` resolved to its literal value."""
    raw = json.loads(BRAND_JSON.read_text(encoding="utf-8"))
    return resolve_brand(with_profile(raw, json.loads(PROFILE_JSON.read_text(encoding="utf-8"))))


def pull_profile() -> None:
    """Replace the copy of the profile; a file the documents cannot use never lands."""
    with urllib.request.urlopen(PROFILE_SOURCE, timeout=30) as answer:
        text = answer.read().decode("utf-8")
    profile_identity(json.loads(text))
    PROFILE_JSON.write_text(text, encoding="utf-8", newline="\n")


def _hex(value: str) -> str:
    return value.lstrip("#").upper()


def render_latex(brand: dict) -> str:
    c = brand["colors"]
    sd = brand["syntax_dark"]
    return (
        "\n".join(
            [
                f"% {NOTE}",
                "% Assumes xcolor is already loaded by the document/class.",
                f"\\definecolor{{brandAccent}}{{HTML}}{{{_hex(c['accent'])}}}",
                f"\\definecolor{{brandAccentStrong}}{{HTML}}{{{_hex(c['accent_strong'])}}}",
                f"\\definecolor{{brandAccentSoft}}{{HTML}}{{{_hex(c['accent_soft'])}}}",
                f"\\definecolor{{brandAccentDeep}}{{HTML}}{{{_hex(c['accent_deep'])}}}",
                f"\\definecolor{{brandTextMain}}{{HTML}}{{{_hex(c['text_main'])}}}",
                f"\\definecolor{{brandLink}}{{HTML}}{{{_hex(c['link'])}}}",
                "% Dark syntax background -- the brand code-block bg for all documents.",
                f"\\definecolor{{brandSyntaxBg}}{{HTML}}{{{_hex(sd['bg'])}}}",
                "% Backwards-compatible aliases used across the documents:",
                "\\colorlet{greenAccent}{brandAccent}",
                "\\colorlet{myGreenAccent}{brandAccent}",
                "\\colorlet{basecolor}{brandAccent}",
                "\\colorlet{linkcolor}{brandLink}",
                "\\colorlet{shadecolor}{brandSyntaxBg}",
            ]
        )
        + "\n"
    )


def render_latex_identity(brand: dict) -> str:
    r"""Render the identity as \providecommand macros, which a document may define first."""
    identity = brand["identity"]
    # (macro name, identity key) -- one \providecommand each, in this order.
    macros = (
        ("brandName", "name"),
        ("brandFirstName", "first_name"),
        ("brandLastName", "last_name"),
        ("brandEmail", "email"),
        ("brandUrl", "url"),
        ("brandUrlDisplay", "url_display"),
        ("brandGithub", "github"),
        ("brandGithubUrl", "github_url"),
        ("brandGithubHost", "github_host"),
        # LinkedIn's handle hyphenates the name, a spelling whole-string scans miss.
        ("brandLinkedin", "linkedin"),
        ("brandYoutube", "youtube"),
    )
    # Names bookclass.cls and the beamer header already use, kept as aliases.
    aliases = (
        ("myname", "brandName"),
        ("myauthor", "brandName"),
        ("myurl", "brandUrlDisplay"),
        ("githubBase", "brandGithubUrl"),
    )
    lines = [
        f"% {NOTE}",
        r"% \providecommand throughout: safe to \input twice, and a document that",
        "% needs a different value can still define it first and win.",
        *[rf"\providecommand{{\{macro}}}{{{identity[key]}}}" for macro, key in macros],
        "% Names the book class and the beamer header already used:",
        *[rf"\providecommand{{\{alias}}}{{\{target}}}" for alias, target in aliases],
    ]
    return "\n".join(lines) + "\n"


def render_latex_fonts(brand: dict) -> str:
    font = brand["fonts"]["main"]
    mono = brand["fonts"]["mono"]
    mono_opts = ",".join(brand["fonts"]["mono_options"])
    return (
        "\n".join(
            [
                f"% {NOTE}",
                "% Assumes fontspec is already loaded by the document/class.",
                "% \\providecommand keeps this file safe to \\input more than once.",
                f"\\providecommand{{\\brandMainFont}}{{{font}}}",
                f"\\providecommand{{\\brandMonoFont}}{{{mono}}}",
                f"\\providecommand{{\\brandSetMainFont}}{{\\setmainfont{{{font}}}}}",
                f"\\providecommand{{\\brandSetMonoFont}}{{\\setmonofont[{mono_opts}]{{{mono}}}}}",
            ]
        )
        + "\n"
    )


def render_latex_tones(brand: dict) -> str:
    """The slide tones as xcolor names, ``nightTitle`` for the title colour of ``night``."""
    tones = tones_of(brand)
    parts = [f.name for f in fields(Tone) if f.name not in ("name", "dark")]
    lines = [
        f"% {NOTE}",
        "% Assumes xcolor is already loaded by the class.",
        f"\\providecommand{{\\slidetones}}{{{', '.join(tones)}}}",
        f"\\providecommand{{\\slidetoneparts}}{{{','.join(part.capitalize() for part in parts)}}}",
    ]
    for name, tone in tones.items():
        lines.append(f"\\expandafter\\providecommand\\csname slidetone@{name}\\endcsname{{}}")
        lines += [
            f"\\definecolor{{{name}{part.capitalize()}}}{{HTML}}{{{getattr(tone, part)}}}"
            for part in parts
        ]
    lines.append(f"\\definecolor{{nightPale}}{{HTML}}{{{palette(brand)['pale']}}}")
    return "\n".join(lines) + "\n"


def _css_var(name: str, prefix: str = "--brand-") -> str:
    """`accent_strong` -> `--brand-accent-strong`."""
    return prefix + name.replace("_", "-")


def _role_lines(pairs: dict[str, list[str]], prefix: str) -> list[str]:
    """One light-dark() property per [light, dark] pair."""
    return [
        f"  {_css_var(name, prefix)}: light-dark({light}, {dark});"
        for name, (light, dark) in pairs.items()
    ]


def render_css_block(brand: dict) -> str:
    """Render the palette as --brand-* and each role as --kg-*; color-scheme picks its side."""
    fonts = brand["fonts"]
    lines = [
        CSS_START,
        f"/* {NOTE} */",
        ":root {",
        f"  --brand-font-main: '{fonts['main']}', system-ui, sans-serif;",
        # No fonts.mono: it names a TeX font no browser has, so the web keeps generic monospace.
        "",
    ]
    lines += [f"  {_css_var(k)}: {v};" for k, v in brand["colors"].items()]
    lines += ["", "  /* What a colour is for: light-dark() follows the element's color-scheme. */"]
    lines += _role_lines(brand["roles"], "--kg-")
    lines += ["}", CSS_END]
    return "\n".join(lines)


# Pandoc/KDE token -> (palette key, bold, italic); structural emphasis stays out of brand.json.
SYNTAX_TOKENS: dict[str, tuple[str | None, bool, bool]] = {
    "Alert": ("error", True, False),
    "Annotation": ("comment", False, True),
    "Attribute": ("attribute", False, False),
    "BaseN": ("constant", False, False),
    "BuiltIn": ("constant", False, False),
    "Char": ("string", False, False),
    "Comment": ("comment", False, True),
    "CommentVar": ("comment", True, True),
    "Constant": ("constant", False, False),
    "ControlFlow": ("keyword", True, False),
    "DataType": ("type", False, False),
    "DecVal": ("constant", False, False),
    "Documentation": ("comment", False, True),
    "Error": ("error", True, False),
    "Extension": (None, False, False),
    "Float": ("float", False, False),
    "Function": ("function", False, False),
    "Import": ("keyword", False, False),
    "Information": ("comment", True, True),
    "Keyword": ("keyword", True, False),
    "Operator": ("keyword", False, False),
    "Other": ("fg", False, False),
    "Preprocessor": ("preprocessor", False, False),
    "SpecialChar": ("constant", False, False),
    "SpecialString": ("string", False, False),
    "String": ("string", False, False),
    "Variable": ("fg", False, False),
    "VerbatimString": ("string", False, False),
    "Warning": ("warning", True, True),
}

# Pygments token -> palette key, the palette SYNTAX_TOKENS uses, so web and book code agree.
PYGMENTS_TOKENS: list[tuple[str, str, str]] = [
    # (Pygments token, palette key, extra emphasis)
    ("Text", "fg", ""),
    ("Comment", "comment", "italic "),
    ("Comment.Preproc", "preprocessor", ""),
    ("Comment.Special", "comment", "bold italic "),
    ("Keyword", "keyword", "bold "),
    ("Keyword.Constant", "constant", ""),
    ("Keyword.Type", "type", ""),
    ("Operator", "keyword", ""),
    ("Operator.Word", "keyword", "bold "),
    ("Name.Builtin", "constant", ""),
    ("Name.Function", "function", ""),
    ("Name.Class", "type", ""),
    ("Name.Decorator", "preprocessor", ""),
    ("Name.Exception", "error", ""),
    ("Name.Attribute", "attribute", ""),
    ("Name.Tag", "keyword", ""),
    ("Name.Variable", "fg", ""),
    ("Name.Constant", "constant", ""),
    ("String", "string", ""),
    ("String.Escape", "constant", ""),
    ("Number", "constant", ""),
    ("Number.Float", "float", ""),
    ("Generic.Deleted", "error", ""),
    ("Generic.Inserted", "attribute", ""),
    ("Generic.Emph", "fg", "italic "),
    ("Generic.Strong", "fg", "bold "),
    ("Generic.Heading", "function", "bold "),
    ("Error", "error", "bold "),
]


def render_syntax_theme(palette: dict) -> str:
    """Render a Pandoc (KDE) highlight theme from a syntax palette."""
    styles: dict[str, dict] = {}
    for token, (key, bold, italic) in sorted(SYNTAX_TOKENS.items()):
        styles[token] = {
            "text-color": palette[key] if key else None,
            "background-color": palette["error_bg"] if token == "Error" else None,
            "bold": bold,
            "italic": italic,
            "underline": False,
        }
    payload = {
        "text-color": palette["fg"],
        "background-color": palette["bg"],
        "line-number-color": palette["line_number"],
        "line-number-background-color": palette["line_number_bg"],
        "text-styles": styles,
    }
    return json.dumps(payload, indent=4) + "\n"


def _pygments_style_class(class_name: str, style_name: str, palette: dict) -> list[str]:
    lines = [
        f"class {class_name}(Style):",
        f'    """Kataglyphis {style_name} code highlighting."""',
        "",
        f'    name = "{style_name}"',
        f'    background_color = "{palette["bg"]}"',
        f'    highlight_color = "{palette["error_bg"]}"',
        f'    line_number_color = "{palette["line_number"]}"',
        f'    line_number_background_color = "{palette["line_number_bg"]}"',
        "",
        "    styles = {",
    ]
    for token, key, emphasis in PYGMENTS_TOKENS:
        lines.append(f'        {token}: "{emphasis}{palette[key]}",')
    lines += ["    }", ""]
    return lines


def render_pygments_module(brand: dict) -> str:
    """Render the Pygments styles that give the website the book's code colours."""
    tokens = sorted({t.split(".")[0] for t, _, _ in PYGMENTS_TOKENS})
    lines = [
        f'"""{NOTE}',
        "",
        "Pygments styles carrying the Kataglyphis code palette, so code blocks on",
        "the docs website match the book and the slides. Registered as the",
        '"kataglyphis-light" / "kataglyphis-dark" Pygments styles via entry points.',
        '"""',
        "",
        "from pygments.style import Style",
        "from pygments.token import (",
        *[f"    {t}," for t in tokens],
        ")",
        "",
        "",
    ]
    lines += _pygments_style_class("KataglyphisLightStyle", "kataglyphis-light", brand["syntax"])
    lines += [
        "",
    ]
    lines += _pygments_style_class("KataglyphisDarkStyle", "kataglyphis-dark", brand["syntax_dark"])
    return "\n".join(lines)


def _tokens_only(brand: dict) -> str:
    """The token block without its markers, for a sheet that is generated as a whole."""
    return render_css_block(brand).replace(CSS_START + "\n", "").replace("\n" + CSS_END, "")


def render_brand_css(brand: dict) -> str:
    """Tokens and shared parts in one sheet, for web pages outside the Sphinx theme."""
    return "\n".join(
        [
            "/* The Kataglyphis brand for a web page outside the Sphinx theme: tokens and parts.",
            '     <link rel="stylesheet" href="brand.css">',
            "     .thing { color: var(--kg-text); background: var(--kg-panel); }",
            "   How to use it: style/README.md in Kataglyphis/DocumANTation. */",
            _tokens_only(brand),
            "",
            PARTS_CSS.read_text(encoding="utf-8"),
        ]
    )


# dartdoc-build.sh truncates a re-run at the START line, so it must come first or rebuilds stack.
def _api_docs_markers(generator: str) -> tuple[str, str]:
    mark = f"/* Kataglyphis brand overrides for {generator}"
    return f"{mark} START */", f"{mark} END */"


def render_api_docs_css(brand: dict, generator: str) -> str:
    """An API generator's theme: tokens, the code palettes as --kg-code-* roles, its own rules."""
    start, end = _api_docs_markers(generator)
    code = {key: [brand["syntax"][key], brand["syntax_dark"][key]] for key in brand["syntax"]}
    rules = REPO_ROOT / "style" / f"{generator.lower()}-layout.css"
    return (
        "\n".join(
            [
                start,
                _tokens_only(brand),
                "",
                ":root {",
                *_role_lines(code, "--kg-code-"),
                "}",
                "",
                rules.read_text(encoding="utf-8").rstrip("\n"),
                end,
            ]
        )
        + "\n"
    )


def render_tokens_json(brand: dict) -> str:
    """brand.json with aliases resolved and every section included, readable from anywhere."""
    payload = {
        "_comment": NOTE + " Read this file (not brand.json) from other applications.",
        "name": brand["name"],
        "colors": brand["colors"],
        "roles": brand["roles"],
        "syntax": brand["syntax"],
        "syntax_dark": brand["syntax_dark"],
        "fonts": brand["fonts"],
        # So any consumer reads the author and URLs instead of retyping them.
        "identity": brand["identity"],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def render_yaml_block(brand: dict) -> str:
    """Render the Pandoc keys the brand owns."""
    identity = brand["identity"]
    return "\n".join(
        [
            YAML_START,
            f"# {NOTE}",
            f"author: {identity['name']}",
            f"mainfont: {brand['fonts']['main']}",
            f"monofont: {brand['fonts']['mono']}",
            "monofontoptions:",
            *[f"  - {opt}" for opt in brand["fonts"]["mono_options"]],
            "monofontfallback:",
            *[f"  - {fb}" for fb in brand["fonts"]["mono_fallback"]],
            "linkcolor: brandLink",
            "urlcolor: brandLink",
            "citecolor: brandLink",
            YAML_END,
        ]
    )


def _strip_managed_keys_outside_block(text: str) -> str:
    """Drop hand-written copies of the keys the generated block owns."""
    start = text.index(YAML_START)
    end = text.index(YAML_END) + len(YAML_END)
    stray = re.compile(r"^(?:" + "|".join(MANAGED_YAML_KEYS) + r"):.*\n?", re.MULTILINE)
    return stray.sub("", text[:start]) + text[start:end] + stray.sub("", text[end:])


def apply_yaml_block(text: str, block: str) -> str:
    """Return *text* with the generated brand block inserted/updated."""
    marker = re.compile(re.escape(YAML_START) + r".*?" + re.escape(YAML_END), re.DOTALL)
    if marker.search(text):
        text = marker.sub(block, text)
    else:
        # First run: put the block where the hand-written `mainfont:` line was.
        mainfont = re.compile(r"^mainfont:.*$", re.MULTILINE)
        if not mainfont.search(text):
            raise SystemExit(f"No `mainfont:` key or generated marker to update in {text[:40]!r}")
        text = mainfont.sub(block.replace("\\", "\\\\"), text, count=1)
    return _strip_managed_keys_outside_block(text)


def apply_css_block(text: str, block: str) -> str:
    """Return *text* with the brand-token block inserted/updated."""
    marker = re.compile(re.escape(CSS_START) + r".*?" + re.escape(CSS_END), re.DOTALL)
    if marker.search(text):
        return marker.sub(block, text)
    # First run: replace the leading unmarked `:root { ... }` brand block.
    root = re.compile(r":root\s*\{[^}]*\}")
    if root.search(text):
        return root.sub(block, text, count=1)
    return block + "\n\n" + text


def desired_outputs() -> dict[Path, str]:
    brand = load_brand()
    tokens = render_tokens_json(brand)
    token_payload = json.loads(tokens)
    outputs: dict[Path, str] = {
        STY_PATH: render_latex(brand),
        FONTS_PATH: render_latex_fonts(brand),
        IDENTITY_PATH: render_latex_identity(brand),
        TONES_PATH: render_latex_tones(brand),
        SYNTAX_THEME_DARK: render_syntax_theme(brand["syntax_dark"]),
        PYGMENTS_MODULE: render_pygments_module(brand),
        BRAND_CSS: render_brand_css(brand),
        DARTDOC_CSS: render_api_docs_css(brand, "Dartdoc"),
        DARTDOC_CSS_PACKAGED: render_api_docs_css(brand, "Dartdoc"),
        RUSTDOC_CSS: render_api_docs_css(brand, "Rustdoc"),
        ANTHOLOGY_BRAND_DART: render_dart_brand(token_payload),
        ORCHESTRANT_THEME_JSON: render_flet_theme(token_payload),
    }
    for target in TOKENS_TARGETS:
        outputs[target] = tokens
    css_block = render_css_block(brand)
    for css in CSS_TARGETS:
        current = css.read_text(encoding="utf-8") if css.exists() else ""
        outputs[css] = apply_css_block(current, css_block)
    yaml_block = render_yaml_block(brand)
    for yml in YAML_TARGETS:
        outputs[yml] = apply_yaml_block(yml.read_text(encoding="utf-8"), yaml_block)
    return outputs


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate brand-style files from style/brand.json."
    )
    parser.add_argument("--check", action="store_true", help="Fail if derived files are stale.")
    parser.add_argument("--write", action="store_true", help="Regenerate derived files in place.")
    parser.add_argument(
        "--pull-profile", action="store_true", help="Fetch the owner's profile, then --write."
    )
    args = parser.parse_args()
    if args.pull_profile:
        pull_profile()
        args.write = True

    outputs = desired_outputs()

    if args.check or not args.write:
        stale = [
            p for p, content in outputs.items() if not p.exists() or p.read_text("utf-8") != content
        ]
        if stale:
            print("Brand style files are out of date:", file=sys.stderr)
            for p in stale:
                print(f"- {p.relative_to(REPO_ROOT)}", file=sys.stderr)
            print("Run: python style/generate_style.py --write", file=sys.stderr)
            return 1
        print("Brand style files are up to date.")
        return 0

    changed = []
    for p, content in outputs.items():
        if not p.exists() or p.read_text("utf-8") != content:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content, encoding="utf-8")
            changed.append(p)
    if changed:
        print("Updated brand style files:")
        for p in changed:
            print(f"- {p.relative_to(REPO_ROOT)}")
    else:
        print("Brand style files already up to date.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
