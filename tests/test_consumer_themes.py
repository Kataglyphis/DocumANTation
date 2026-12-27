"""Tests for the drop-in consumer themes rendered from resolved brand tokens."""

from __future__ import annotations

import json
import re
from fractions import Fraction
from pathlib import Path

import pytest

from style import generate_style
from style.consumer_themes import _container_tint, render_dart_brand, render_flet_theme
from style.generate_style import (
    ANTHOLOGY_BRAND_DART,
    ORCHESTRANT_THEME_JSON,
    desired_outputs,
    load_brand,
    render_tokens_json,
)

DART_FIELDS = {
    "page": "page",
    "panel": "panel",
    "tint": "tint",
    "line": "line",
    "text": "text",
    "textMuted": "text_muted",
    "accent": "accent",
    "onAccent": "on_accent",
    "link": "link",
    "warning": "warning",
    "danger": "danger",
}

FLET_DIRECT_ROLES = {
    "error": "danger",
    "on_error": "on_accent",
    "on_primary": "on_accent",
    "on_primary_container": "text",
    "on_secondary": "on_accent",
    "on_secondary_container": "text",
    "on_surface": "text",
    "on_surface_variant": "text_muted",
    "on_tertiary": "on_accent",
    "on_tertiary_container": "text",
    "outline": "text_muted",
    "outline_variant": "line",
    "primary": "accent",
    "secondary": "warning",
    "secondary_container": "line",
    "surface": "page",
    "surface_bright": "panel",
    "surface_container": "panel",
    "surface_container_high": "tint",
    "surface_container_highest": "tint",
    "surface_container_low": "panel",
    "surface_container_lowest": "panel",
    "surface_dim": "page",
    "tertiary": "link",
}

FLET_INVERSE_ROLES = {
    "inverse_primary": "accent",
    "inverse_surface": "page",
    "on_inverse_surface": "text",
}

FLET_CONTAINER_ROLES = {
    "primary_container": "accent",
    "tertiary_container": "link",
}


def _synthetic_tokens() -> dict:
    """Give every role and brightness a distinct color to expose copied literals."""
    tokens = json.loads(render_tokens_json(load_brand()))
    for index, role in enumerate(tokens["roles"], start=1):
        tokens["roles"][role] = [f"#{index:06x}", f"#{index + 0x100:06x}"]
    return tokens


def _dart_modes(source: str) -> dict[str, dict[str, str]]:
    """Read the generated static color maps without requiring a Dart SDK."""
    blocks = re.findall(
        r"static const KataglyphisColors (light|dark) = KataglyphisColors\._\(\n"
        r"(.*?)\n  \);",
        source,
        re.DOTALL,
    )
    assert {mode for mode, _ in blocks} == {"light", "dark"}
    return {
        mode: {
            field: f"#{color}"
            for field, color in re.findall(
                r"^    (\w+): Color\(0xff([0-9a-f]{6})\),$", body, re.MULTILINE
            )
        }
        for mode, body in blocks
    }


def _expected_tint(foreground: str, background: str) -> str:
    """Calculate the container color independently with exact rational arithmetic."""
    channels = []
    for index in (1, 3, 5):
        fore = int(foreground[index : index + 2], 16)
        back = int(background[index : index + 2], 16)
        value = Fraction(fore * 14 + back * 86, 100) + Fraction(1, 2)
        channels.append(int(value))
    return "#" + "".join(f"{channel:02x}" for channel in channels)


def test_dart_artifact_preserves_every_anthology_role() -> None:
    tokens = _synthetic_tokens()
    rendered = render_dart_brand(tokens)
    actual = _dart_modes(rendered)

    for mode, index in (("light", 0), ("dark", 1)):
        expected = {field: tokens["roles"][role][index] for field, role in DART_FIELDS.items()}
        assert actual[mode] == expected

    required = set(re.findall(r"required this\.(\w+),", rendered))
    fields = set(re.findall(r"final Color (\w+);", rendered))
    assert required == fields == set(DART_FIELDS)
    assert "const BorderRadius kataglyphisCorners = BorderRadius.zero;" in rendered
    assert "brightness == Brightness.dark ? dark : light;" in rendered


def test_flet_artifact_preserves_every_orchestrant_slot() -> None:
    tokens = _synthetic_tokens()
    payload = json.loads(render_flet_theme(tokens))
    expected_slots = set(FLET_DIRECT_ROLES) | set(FLET_INVERSE_ROLES) | set(FLET_CONTAINER_ROLES)
    assert set(payload) == {"light", "dark"}

    for mode, index in (("light", 0), ("dark", 1)):
        roles = tokens["roles"]
        expected = {slot: roles[role][index] for slot, role in FLET_DIRECT_ROLES.items()}
        expected.update({slot: roles[role][1 - index] for slot, role in FLET_INVERSE_ROLES.items()})
        expected.update(
            {
                slot: _expected_tint(roles[role][index], roles["page"][index])
                for slot, role in FLET_CONTAINER_ROLES.items()
            }
        )
        assert set(payload[mode]) == expected_slots
        assert payload[mode] == expected


@pytest.mark.parametrize(
    ("foreground", "background", "expected"),
    [
        ("#145a3c", "#f7fbf9", "#d7e4df"),
        ("#0e7490", "#f7fbf9", "#d6e8ea"),
        ("#6af0ad", "#0d1410", "#1a3326"),
        ("#22d3ee", "#0d1410", "#102f2f"),
    ],
)
def test_container_tint_preserves_reference_rounding(
    foreground: str, background: str, expected: str
) -> None:
    assert _container_tint(foreground, background) == expected


def test_generator_writes_both_canonical_consumer_artifacts() -> None:
    tokens = json.loads(render_tokens_json(load_brand()))
    outputs = desired_outputs()
    expected = {
        ANTHOLOGY_BRAND_DART: render_dart_brand(tokens),
        ORCHESTRANT_THEME_JSON: render_flet_theme(tokens),
    }

    for path, content in expected.items():
        assert outputs[path] == content
        assert path.read_text(encoding="utf-8") == content


def test_check_and_write_cover_consumer_artifacts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    current = desired_outputs()
    outputs = {
        tmp_path / path.name: current[path]
        for path in (ANTHOLOGY_BRAND_DART, ORCHESTRANT_THEME_JSON)
    }
    monkeypatch.setattr(generate_style, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(generate_style, "desired_outputs", lambda: outputs)

    monkeypatch.setattr("sys.argv", ["generate_style.py", "--write"])
    assert generate_style.main() == 0
    assert all(path.is_file() for path in outputs)

    monkeypatch.setattr("sys.argv", ["generate_style.py", "--check"])
    assert generate_style.main() == 0

    flet = tmp_path / ORCHESTRANT_THEME_JSON.name
    flet.write_text("{}\n", encoding="utf-8")
    assert generate_style.main() == 1

    monkeypatch.setattr("sys.argv", ["generate_style.py", "--write"])
    assert generate_style.main() == 0
    monkeypatch.setattr("sys.argv", ["generate_style.py", "--check"])
    assert generate_style.main() == 0
