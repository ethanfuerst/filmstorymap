/* Film StoryMap: filter film pins by the year they are set in. */

const YEAR_MIN = -3000;
const YEAR_MAX = 2100;
const DEFAULT_YEAR = 1942;
const POPUP_FILM_LIMIT = 15;

/*
 * The slider is non-linear so recent, movie-dense centuries get most of the
 * track. Each stop maps a slider position (0-1000) to a year; positions in
 * between interpolate linearly.
 */
const SLIDER_STOPS = [
  { pos: 0, year: YEAR_MIN },
  { pos: 200, year: 1500 },
  { pos: 500, year: 1900 },
  { pos: 1000, year: YEAR_MAX },
];

function sliderToYear(pos) {
  for (let i = 1; i < SLIDER_STOPS.length; i++) {
    const a = SLIDER_STOPS[i - 1];
    const b = SLIDER_STOPS[i];
    if (pos <= b.pos) {
      const t = (pos - a.pos) / (b.pos - a.pos);
      return Math.round(a.year + t * (b.year - a.year));
    }
  }
  return YEAR_MAX;
}

function yearToSlider(year) {
  for (let i = 1; i < SLIDER_STOPS.length; i++) {
    const a = SLIDER_STOPS[i - 1];
    const b = SLIDER_STOPS[i];
    if (year <= b.year) {
      const t = (year - a.year) / (b.year - a.year);
      return Math.round(a.pos + t * (b.pos - a.pos));
    }
  }
  return SLIDER_STOPS[SLIDER_STOPS.length - 1].pos;
}

function formatYear(year) {
  return year < 0 ? `${-year} BCE` : String(year);
}

function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}

const map = L.map('map', { worldCopyJump: true, zoomControl: false }).setView([30, 10], 2);
L.control.zoom({ position: 'topright' }).addTo(map);
L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
  attribution:
    '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>' +
    ' &copy; <a href="https://carto.com/attributions">CARTO</a>' +
    ' &middot; film data from <a href="https://www.wikidata.org">Wikidata</a>',
  maxZoom: 18,
}).addTo(map);

const clusterGroup = L.markerClusterGroup({ showCoverageOnHover: false, maxClusterRadius: 40 });
map.addLayer(clusterGroup);

const slider = document.getElementById('year-slider');
const yearLabel = document.getElementById('year-label');
const countLabel = document.getElementById('count-label');

let pins = [];

function popupHtml(locName, films) {
  films.sort((a, b) => a.title.localeCompare(b.title));
  const items = films
    .slice(0, POPUP_FILM_LIMIT)
    .map((pin) => {
      const titleUrl = pin.wiki
        ? `https://en.wikipedia.org/wiki/${pin.wiki}`
        : `https://www.wikidata.org/wiki/${pin.id}`;
      const released = pin.released === null ? '' : ` (${pin.released})`;
      const period = pin.period ? ` <span class="meta">set in ${escapeHtml(pin.period)}</span>` : '';
      const extras = [];
      if (pin.imdb) extras.push(`<a href="https://www.imdb.com/title/${pin.imdb}/" target="_blank" rel="noopener">IMDb</a>`);
      const lboxdUrl = pin.lboxd
        ? `https://letterboxd.com/film/${pin.lboxd}/`
        : pin.imdb
          ? `https://letterboxd.com/imdb/${pin.imdb}/`
          : null;
      if (lboxdUrl) extras.push(`<a href="${lboxdUrl}" target="_blank" rel="noopener">Letterboxd</a>`);
      const links = extras.length ? ` <span class="links">${extras.join(' · ')}</span>` : '';
      return (
        `<li><a href="${titleUrl}" target="_blank" rel="noopener">` +
        `${escapeHtml(pin.title)}</a>${released}${period}${links}</li>`
      );
    })
    .join('');
  const more =
    films.length > POPUP_FILM_LIMIT
      ? `<p class="popup-more">+${films.length - POPUP_FILM_LIMIT} more</p>`
      : '';
  return `<div class="popup-loc">${escapeHtml(locName)}</div><ul class="popup-films">${items}</ul>${more}`;
}

function render(year) {
  yearLabel.textContent = formatYear(year);

  const byLocation = new Map();
  const filmIds = new Set();
  for (const pin of pins) {
    // Pins outside the slider's range stay visible at its extremes.
    const from = Math.min(pin.from, YEAR_MAX);
    const to = Math.max(pin.to, YEAR_MIN);
    if (year < from || year > to) continue;
    filmIds.add(pin.id);
    const key = `${pin.lat},${pin.lon}`;
    if (!byLocation.has(key)) byLocation.set(key, []);
    byLocation.get(key).push(pin);
  }
  countLabel.textContent = String(filmIds.size);

  const markers = [];
  for (const films of byLocation.values()) {
    const marker = L.marker([films[0].lat, films[0].lon]);
    marker.bindPopup(() => popupHtml(films[0].loc, films));
    markers.push(marker);
  }
  clusterGroup.clearLayers();
  clusterGroup.addLayers(markers);
}

function renderTicks() {
  const ticks = document.getElementById('ticks');
  for (const stop of SLIDER_STOPS) {
    const span = document.createElement('span');
    span.textContent = formatYear(stop.year);
    span.style.left = `${(stop.pos / 1000) * 100}%`;
    if (stop.pos === 0) span.style.transform = 'translateX(0)';
    if (stop.pos === 1000) span.style.transform = 'translateX(-100%)';
    ticks.appendChild(span);
  }
}

let pendingFrame = null;
slider.addEventListener('input', () => {
  if (pendingFrame !== null) return;
  pendingFrame = requestAnimationFrame(() => {
    pendingFrame = null;
    render(sliderToYear(Number(slider.value)));
  });
});

fetch('data/movies.json')
  .then((response) => response.json())
  .then((data) => {
    pins = data;
    renderTicks();
    slider.value = String(yearToSlider(DEFAULT_YEAR));
    render(DEFAULT_YEAR);
  });
