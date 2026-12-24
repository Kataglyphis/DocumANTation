"""Nine seconds over a chip city, without a speaker; see docs/film-city.md § What you need."""

from __future__ import annotations

from pathlib import Path

from md2pdfLib.film.city import City, District, Flight

OUT = Path(__file__).parent / "out"
SECONDS = 9.0
CITY = City(
    [
        District("source", "MARKDOWN", "lines"),
        District("look", "ONE BRAND", "bars"),
        District("tools", "TOOLS", "chips"),
        District("pages", "PAGES", "words"),
        District("find", "PICTURES", "cat"),
        District("steps", "BUILD", "graph"),
    ]
)


def flight() -> Flight:
    """From the street to three districts, then everything lit from above."""
    way = Flight(CITY, SECONDS)
    way.street(0.4)
    way.visit("source", 2.2, 1.4)
    way.visit("find", 4.0)
    way.visit("steps", 5.8)
    way.light_all(7.0)
    way.wide(7.8)
    return way


def main() -> None:
    """Write the film and a still of its end."""
    OUT.mkdir(parents=True, exist_ok=True)
    way = flight()
    way.still(8.0, OUT / "city.jpg")
    print(way.film(OUT / "city.mp4"))


if __name__ == "__main__":
    main()
