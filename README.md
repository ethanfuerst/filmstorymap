# Film StoryMap

A world map with a time slider: pick a year and see which movies are set in that time and place. Lives at [filmstorymap.com](https://filmstorymap.com).

Film data comes from [Wikidata](https://www.wikidata.org) — films with a narrative location (P840) and a set-in period (P2408). Each pin links to the film's Wikipedia, IMDb, and Letterboxd pages.

## Run locally

```sh
python3 -m http.server 8765
```

Then open http://localhost:8765.

## Refresh the data

```sh
python3 scripts/fetch_movies.py
```

Queries the Wikidata SPARQL endpoint and rewrites `data/movies.json` (~4,700 pins, ~2,000 films). No dependencies beyond the Python standard library.

## How it works

- `index.html` / `style.css` / `app.js` — static site, no build step. Leaflet + marker clustering from CDN.
- The slider is non-linear: most of the track covers 1900–2100 since that's where most films are set. Films set before 3000 BCE or after 2100 stay visible at the slider's extremes.
- Pins are filtered client-side: a film shows when the selected year falls inside its set-in period.
