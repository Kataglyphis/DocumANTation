"""Render drop-in Dart and Flet themes from resolved Kataglyphis brand tokens."""

from __future__ import annotations

import json

DART_ROLES: tuple[tuple[str, str], ...] = (
    ("page", "page"),
    ("panel", "panel"),
    ("tint", "tint"),
    ("line", "line"),
    ("text", "text"),
    ("textMuted", "text_muted"),
    ("accent", "accent"),
    ("onAccent", "on_accent"),
    ("link", "link"),
    ("warning", "warning"),
    ("danger", "danger"),
)

FLET_ROLES: dict[str, str] = {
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

FLET_INVERSE_ROLES: dict[str, str] = {
    "inverse_primary": "accent",
    "inverse_surface": "page",
    "on_inverse_surface": "text",
}

FLET_CONTAINER_ROLES: dict[str, str] = {
    "primary_container": "accent",
    "tertiary_container": "link",
}


def render_dart_brand(tokens: dict) -> str:
    """Render ANThology's drop-in Dart color roles from resolved tokens."""
    lines = [
        "import 'package:material_ui/material_ui.dart';",
        "",
        "/// Every corner of the kataglyphis-theme: square, as on the slides.",
        "const BorderRadius kataglyphisCorners = BorderRadius.zero;",
        "",
        (
            "/// The brand's roles at one brightness, by the names DocumANTation's "
            "`style/brand.json` gives them."
        ),
        "@immutable",
        "class KataglyphisColors {",
        "  const KataglyphisColors._({",
        *[f"    required this.{field}," for field, _ in DART_ROLES],
        "  });",
        "",
        (
            "  /// The roles at [brightness]; `test/kataglyphis_theme_test.dart` "
            "holds them to the hub's `brand.css`."
        ),
        "  factory KataglyphisColors.of(Brightness brightness) =>",
        "      brightness == Brightness.dark ? dark : light;",
        "",
    ]
    for mode, index in (("light", 0), ("dark", 1)):
        lines += [
            f"  static const KataglyphisColors {mode} = KataglyphisColors._(",
            *[
                f"    {field}: Color(0xff{tokens['roles'][role][index].removeprefix('#')}),"
                for field, role in DART_ROLES
            ],
            "  );",
            "",
        ]
    lines += [*[f"  final Color {field};" for field, _ in DART_ROLES], "}"]
    return "\n".join(lines) + "\n"


def _channels(value: str) -> list[int]:
    """Split a #rrggbb color into its three channels."""
    return [int(value[index : index + 2], 16) for index in (1, 3, 5)]


def _container_tint(foreground: str, background: str) -> str:
    """Mix 14% foreground over background with nearest-channel rounding."""
    mixed = [
        (fore * 14 + back * 86 + 50) // 100
        for fore, back in zip(_channels(foreground), _channels(background), strict=True)
    ]
    return "#" + "".join(f"{channel:02x}" for channel in mixed)


def render_flet_theme(tokens: dict) -> str:
    """Render OrchestrANT Flet's drop-in light and dark color schemes."""
    payload: dict[str, dict[str, str]] = {}
    for mode, index in (("light", 0), ("dark", 1)):
        roles = tokens["roles"]
        colors = {slot: roles[role][index] for slot, role in FLET_ROLES.items()}
        colors.update({slot: roles[role][1 - index] for slot, role in FLET_INVERSE_ROLES.items()})
        colors.update(
            {
                slot: _container_tint(roles[role][index], roles["page"][index])
                for slot, role in FLET_CONTAINER_ROLES.items()
            }
        )
        payload[mode] = {slot: colors[slot] for slot in sorted(colors)}
    return json.dumps(payload, indent=2) + "\n"
