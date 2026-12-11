# Atmos – Real-Time Weather, Air Quality & Map Dashboard

A single-file weather dashboard built with **Python Flask + HTML + CSS + JavaScript**.
Search any city in the world (or click the map) and see live weather, air quality, a 7-day forecast and hour-by-hour trends.

Everything lives in one file: `weather_app.py`.

---

## Quick start

1. Install **Python 3.8 or newer** (https://www.python.org/downloads/ — tick "Add Python to PATH" on Windows).
2. Put `weather_app.py` in any folder.
3. Open Command Prompt (cmd) in that folder and run:

```
python weather_app.py
```

The first run installs `Flask` and `requests` automatically. Your browser opens at **http://127.0.0.1:5000**. Press `Ctrl + C` in cmd to stop.

> An internet connection is required (weather data, map tiles and chart libraries are loaded online).

**Different port?**
```
set PORT=5001          (Windows cmd)
export PORT=5001       (macOS / Linux)
python weather_app.py
```

---

## Features

**Search & location**
- Search any city worldwide; the correct city, region and country are shown.
- Search button, Enter key, "My location" button (browser geolocation), and recent-search chips.
- Clear errors for unknown cities, timeouts and API outages.

**Current conditions**
- Temperature, feels-like, today's min/max, weather condition
- Humidity, dew point, pressure, cloud cover, visibility
- Wind speed, direction and gusts
- UV index, precipitation, rain probability, sunrise and sunset, daylight length
- Local time and timezone (e.g. `IST (UTC+5:30)`), last-updated time

**Air quality**
- US AQI with the six levels: Good, Moderate, Unhealthy for Sensitive Groups, Unhealthy, Very Unhealthy, Hazardous
- PM2.5, PM10, CO, CO₂ (when provided), NO₂, SO₂, O₃
- Health recommendation and a colour scale bar
- Hourly AQI for each of the 7 days

**Forecast (7 days)**
- Day tabs and a 7-day overview table (rain, wind, humidity, air quality, UV) — click a day to select it
- Hourly table (3h / 1h switch) with ▲/▼ markers showing how each value rises or falls from the previous time slot
- "How conditions rise and fall" card: Night / Morning / Afternoon / Evening averages, peak and lowest value with times
- Hour-by-hour charts for the selected day: precipitation, wind and gusts, humidity, air quality
- 5-day meteogram: temperature, precipitation, wind and pressure

**Map**
- Interactive map (Leaflet + OpenStreetMap). Searching a place moves the map and drops a pin with the weather.
- Click anywhere on the map to load that spot's full weather and air quality.

**Design**
- Dark and light themes (remembered in your browser), responsive layout for phone, tablet and desktop
- Animated rain, storm and snow effects, smart insight chips (heat, rain, wind, UV, visibility, air quality)

---

## How it works

```
Browser  ──►  Flask (weather_app.py)  ──►  Open-Meteo APIs
 (UI)          /api/weather                 geocoding · forecast · air quality
```

| Route | Description |
|---|---|
| `GET /` | The dashboard page |
| `GET /api/weather?city=Bengaluru` | Weather for a city name |
| `GET /api/weather?lat=12.97&lon=77.59` | Weather for coordinates |

Responses are JSON. Errors return `{"error": "..."}` with status `400` (bad input), `404` (city not found), `502` (service unavailable) or `504` (timeout). If only air quality fails, the weather still loads. Missing values show "Not available" — no data is ever invented.

---

## Data sources

- **Open-Meteo** — weather, air quality and geocoding. No API key is needed for non-commercial use. Commercial use needs a paid plan: https://open-meteo.com/en/pricing
- **OpenStreetMap / Nominatim** — map tiles and naming of clicked locations (browser-side)
- **Leaflet** and **Chart.js** — loaded from cdnjs

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `'python' is not recognized` | Reinstall Python and tick "Add Python to PATH", or try `py weather_app.py` |
| Packages fail to install | Run `python -m pip install Flask requests`, then start the app again |
| Port already in use | Set a different port (see above) |
| Map or charts missing | Check your internet connection (they load from CDNs) |
| Location button does nothing | Allow location access in the browser; geolocation needs `localhost`/`127.0.0.1` |
| "Your location" shown instead of a city name | The naming service couldn't name that point (e.g. open ocean); the weather is still correct |

---

## Notes & limits

- Runs with Flask's built-in server — fine for personal use; put it behind a production server (gunicorn/waitress) if you deploy it publicly.
- CO₂ and some air-quality values may be unavailable for some regions.
- The page refreshes automatically every 10 minutes; use **Refresh** in the sidebar for an instant update.
