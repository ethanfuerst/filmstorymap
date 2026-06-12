# Film StoryMap

A static website: world map (Leaflet) + year slider showing movies set in that time and place. Display name is "Film StoryMap", slug is `filmstorymap`, domain is filmstorymap.com.

## Stack

- Pure static site: `index.html`, `style.css`, `app.js`. No build step, no framework. Leaflet 1.9.4 + Leaflet.markercluster 1.5.3 from unpkg CDN, CARTO dark basemap tiles.
- Data pipeline: `scripts/fetch_movies.py` (Python stdlib only, no deps) queries the Wikidata SPARQL endpoint and writes `data/movies.json` (~4,700 pins, ~700KB).

## Commands

- Serve: `python3 -m http.server 8765`, open http://localhost:8765
- Refresh data: `python3 scripts/fetch_movies.py`
- Syntax check JS: `node --check app.js`

## Architecture and quirks

- One pin per (film, location, period). Films come from Wikidata: P31=Q11424 (film), P840 narrative location (must have P625 coordinates), P2408 set-in period.
- Set-in years come from the period's P580/P582 start/end; when missing, inferred from the period label ("1942", "1920s", "19th century"). Rows with neither are dropped.
- Wikidata "unknown value" dates arrive as genid URIs; `parse_year` returns None for them.
- Pins and external links (Wikipedia sitelink, IMDb P345, Letterboxd P6127) are fetched in two separate SPARQL queries — one combined query exceeds the WDQS 60-second limit and gets truncated mid-response.
- The year slider is non-linear (piecewise mapping in `SLIDER_STOPS` in app.js) so 1900–2100 gets half the track. Pins set outside [-3000, 2100] are clamped so they stay visible at the slider extremes.
- Popup title links to Wikipedia (Wikidata fallback); Letterboxd falls back to the `letterboxd.com/imdb/<id>` redirect when P6127 is missing.
