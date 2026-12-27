import 'package:material_ui/material_ui.dart';

/// Every corner of the kataglyphis-theme: square, as on the slides.
const BorderRadius kataglyphisCorners = BorderRadius.zero;

/// The brand's roles at one brightness, by the names DocumANTation's `style/brand.json` gives them.
@immutable
class KataglyphisColors {
  const KataglyphisColors._({
    required this.page,
    required this.panel,
    required this.tint,
    required this.line,
    required this.text,
    required this.textMuted,
    required this.accent,
    required this.onAccent,
    required this.link,
    required this.warning,
    required this.danger,
  });

  /// The roles at [brightness]; `test/kataglyphis_theme_test.dart` holds them to the hub's `brand.css`.
  factory KataglyphisColors.of(Brightness brightness) =>
      brightness == Brightness.dark ? dark : light;

  static const KataglyphisColors light = KataglyphisColors._(
    page: Color(0xfff7fbf9),
    panel: Color(0xffffffff),
    tint: Color(0xffe9fbf2),
    line: Color(0xffdcefe5),
    text: Color(0xff1f2a24),
    textMuted: Color(0xff4d5f56),
    accent: Color(0xff145a3c),
    onAccent: Color(0xffffffff),
    link: Color(0xff0e7490),
    warning: Color(0xffb45309),
    danger: Color(0xffb91c1c),
  );

  static const KataglyphisColors dark = KataglyphisColors._(
    page: Color(0xff0d1410),
    panel: Color(0xff151d18),
    tint: Color(0xff1d2d25),
    line: Color(0xff2b3b33),
    text: Color(0xffe7efe9),
    textMuted: Color(0xffb8cbc0),
    accent: Color(0xff6af0ad),
    onAccent: Color(0xff0d1410),
    link: Color(0xff22d3ee),
    warning: Color(0xfffbbf24),
    danger: Color(0xfff87171),
  );

  final Color page;
  final Color panel;
  final Color tint;
  final Color line;
  final Color text;
  final Color textMuted;
  final Color accent;
  final Color onAccent;
  final Color link;
  final Color warning;
  final Color danger;
}
