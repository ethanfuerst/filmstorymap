"""Fetch films with narrative locations and time periods from Wikidata for Film StoryMap.

Queries the Wikidata SPARQL endpoint for films that have both a narrative
location (P840, with coordinates) and a set-in period (P2408), then writes
one pin per (film, location, period) to data/movies.json.

Usage: python3 scripts/fetch_movies.py
"""

import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

ENDPOINT = "https://query.wikidata.org/sparql"
USER_AGENT = "FilmStoryMap/0.1 (https://filmstorymap.com)"
OUTPUT_PATH = Path(__file__).resolve().parent.parent / "data" / "movies.json"

# Pins and external links are fetched separately: one combined query is too
# heavy for the WDQS 60-second limit and gets truncated mid-response.
PINS_QUERY = """
SELECT ?film ?filmLabel ?released ?locLabel ?coord ?periodLabel ?start ?end WHERE {
  ?film wdt:P31 wd:Q11424 .
  ?film wdt:P840 ?loc .
  ?loc wdt:P625 ?coord .
  ?film wdt:P2408 ?period .
  OPTIONAL { ?period wdt:P580 ?start . }
  OPTIONAL { ?period wdt:P582 ?end . }
  OPTIONAL { ?film wdt:P577 ?released . }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
}
"""

LINKS_QUERY = """
SELECT ?film ?article ?imdb ?letterboxd WHERE {
  ?film wdt:P31 wd:Q11424 .
  ?film wdt:P840 [] .
  ?film wdt:P2408 [] .
  OPTIONAL {
    ?article schema:about ?film ;
             schema:isPartOf <https://en.wikipedia.org/> .
  }
  OPTIONAL { ?film wdt:P345 ?imdb . }
  OPTIONAL { ?film wdt:P6127 ?letterboxd . }
}
"""

WIKIPEDIA_PREFIX = "https://en.wikipedia.org/wiki/"

POINT_RE = re.compile(r"Point\(([-0-9.eE]+) ([-0-9.eE]+)\)")
YEAR_LABEL_RE = re.compile(r"^(\d{1,4})$")
DECADE_LABEL_RE = re.compile(r"^(\d{2,4})0s$")
CENTURY_LABEL_RE = re.compile(r"^(\d{1,2})(?:st|nd|rd|th) century( BC[E]?)?$")


def run_query(query: str) -> list[dict]:
    """Run a SPARQL query and return the result bindings."""
    url = f"{ENDPOINT}?{urllib.parse.urlencode({'query': query})}"
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/sparql-results+json",
            "User-Agent": USER_AGENT,
        },
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.load(response)["results"]["bindings"]


def parse_year(value: str | None) -> int | None:
    """Extract the year from an xsd:dateTime, handling negative (BCE) years.

    Returns None for missing or non-date values (Wikidata "unknown value"
    placeholders come through as genid URIs).
    """
    if value is None:
        return None
    match = re.match(r"(-?\d+)-", value)
    if match is None:
        return None
    return int(match.group(1))


def years_from_label(label: str) -> tuple[int, int] | None:
    """Infer a (start, end) year range from a period label like '1942' or '1920s'."""
    match = YEAR_LABEL_RE.match(label)
    if match is not None:
        year = int(match.group(1))
        return year, year
    match = DECADE_LABEL_RE.match(label)
    if match is not None:
        decade = int(match.group(1)) * 10
        return decade, decade + 9
    match = CENTURY_LABEL_RE.match(label)
    if match is not None:
        century = int(match.group(1))
        if match.group(2) is not None:
            return -century * 100, -(century - 1) * 100 - 1
        return (century - 1) * 100 + 1, century * 100
    return None


def binding_value(binding: dict, key: str) -> str | None:
    """Return the value for a key in a SPARQL binding, or None if absent."""
    if key in binding:
        return binding[key]["value"]
    return None


def build_pins(bindings: list[dict], links: dict[str, dict]) -> list[dict]:
    """Convert SPARQL bindings into deduplicated map pins with year ranges."""
    pins = {}
    for binding in bindings:
        coord_match = POINT_RE.match(binding["coord"]["value"])
        if coord_match is None:
            continue

        period_label = binding_value(binding, "periodLabel") or ""
        start_year = parse_year(binding_value(binding, "start"))
        end_year = parse_year(binding_value(binding, "end"))
        if start_year is not None or end_year is not None:
            from_year = start_year if start_year is not None else end_year
            to_year = end_year if end_year is not None else start_year
        else:
            inferred = years_from_label(period_label)
            if inferred is None:
                continue
            from_year, to_year = inferred

        film_id = binding["film"]["value"].rsplit("/", 1)[-1]
        released_year = parse_year(binding_value(binding, "released"))
        film_links = links.get(film_id, {})

        key = (film_id, binding["coord"]["value"], period_label)
        existing = pins.get(key)
        if existing is not None:
            if released_year is not None:
                if existing["released"] is None or released_year < existing["released"]:
                    existing["released"] = released_year
            continue

        pins[key] = {
            "id": film_id,
            "title": binding_value(binding, "filmLabel") or film_id,
            "released": released_year,
            "loc": binding_value(binding, "locLabel") or "",
            "lat": float(coord_match.group(2)),
            "lon": float(coord_match.group(1)),
            "period": period_label,
            "from": min(from_year, to_year),
            "to": max(from_year, to_year),
            "wiki": film_links.get("wiki"),
            "imdb": film_links.get("imdb"),
            "lboxd": film_links.get("lboxd"),
        }
    return list(pins.values())


def build_links(bindings: list[dict]) -> dict[str, dict]:
    """Map film id to its Wikipedia title, IMDb id, and Letterboxd id."""
    links = {}
    for binding in bindings:
        film_id = binding["film"]["value"].rsplit("/", 1)[-1]
        film_links = links.setdefault(film_id, {})
        article = binding_value(binding, "article")
        if article is not None and "wiki" not in film_links:
            film_links["wiki"] = article.removeprefix(WIKIPEDIA_PREFIX)
        imdb_id = binding_value(binding, "imdb")
        if imdb_id is not None and "imdb" not in film_links:
            film_links["imdb"] = imdb_id
        letterboxd_id = binding_value(binding, "letterboxd")
        if letterboxd_id is not None and "lboxd" not in film_links:
            film_links["lboxd"] = letterboxd_id
    return links


def main() -> None:
    links = build_links(run_query(LINKS_QUERY))
    pins = build_pins(run_query(PINS_QUERY), links)
    pins.sort(key=lambda pin: (pin["title"], pin["from"]))
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(pins, ensure_ascii=False, separators=(",", ":")))
    print(f"wrote {len(pins)} pins to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
