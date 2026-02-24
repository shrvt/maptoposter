# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

MapToPoster is a Python CLI tool that generates stylized map posters from OpenStreetMap data. It geocodes a city, fetches street networks/water/parks via OSMnx, and renders layered matplotlib output as PNG/SVG/PDF.

## Commands

```bash
# Install dependencies (uv preferred)
uv sync --locked

# Run the tool
uv run ./create_map_poster.py --city "Paris" --country "France"

# Lint
flake8 . --count --max-line-length=120
pylint . --max-line-length=120
mypy . --ignore-missing-imports --no-strict-optional

# Validate syntax
python -m compileall . -q

# Test CLI
python create_map_poster.py --help
python create_map_poster.py --list-themes

# Full test suite (generates Bengaluru variations)
./test/all_variations.sh
```

## Architecture

**Data flow:** CLI args → Geocoding (Nominatim) → OSMnx data fetch → matplotlib rendering → file output

Two source files:
- `create_map_poster.py` — Main script (~1050 lines). Handles CLI parsing, geocoding, data fetching, and the full rendering pipeline.
- `font_management.py` — Google Fonts download/caching and local Roboto font fallback.

**Rendering pipeline** (z-order layers in `create_poster()`):
1. Background color (z=0)
2. Water polygons (z=0.5)
3. Parks polygons (z=0.8)
4. Roads with hierarchy-based colors and widths (z=2)
5. Gradient fades top & bottom (z=10)
6. Typography: city name, country, coordinates, attribution (z=11)

### How map data is downloaded

The tool works with any location worldwide thanks to two free OpenStreetMap services:

1. **Geocoding (city name → coordinates):** `get_coordinates()` uses **geopy's Nominatim** geocoder to resolve `--city` + `--country` into a `(lat, lon)` tuple. Nominatim is OSM's free geocoding API. This step is skipped if the user provides `--latitude`/`--longitude` directly.

2. **Map data download (coordinates → geographic data):** Three separate requests are made via **OSMnx**, which wraps OSM's **Overpass API**. Each request takes the center point + `--distance` radius:
   - `fetch_graph()` → `ox.graph_from_point()` — downloads the street network as a NetworkX `MultiDiGraph`. Each edge carries a `highway` attribute (motorway, residential, etc.) used for color/width styling.
   - `fetch_features()` for water → `ox.features_from_point(tags={"natural": ["water", "bay", "strait"], "waterway": "riverbank"})` — returns water polygons as a GeoDataFrame.
   - `fetch_features()` for parks → `ox.features_from_point(tags={"leisure": "park", "landuse": "grass"})` — returns green space polygons as a GeoDataFrame.

3. **Projection:** The graph is projected to a metric CRS via `ox.project_graph()` so distances and aspect ratios are accurate in meters. Water/parks are reprojected to match.

**Rate limiting:** 1s sleep after geocoding, 0.3–0.5s between OSM requests to respect free API usage policies.

**Caching:** Pickle-based in `cache/` directory (configurable via `CACHE_DIR` env var). Every API response is cached with a key like `graph_{lat}_{lon}_{dist}`. Subsequent runs for the same location skip all network requests.

**Theme system:** 17 JSON files in `themes/`. Schema includes: bg, text, gradient_color, water, parks, and road colors (road_primary through road_residential).

**Typography:** Latin scripts get letter-spaced uppercase ("P  A  R  I  S"), non-Latin scripts use natural spacing. Script detection via Unicode ranges in `is_latin_script()`.

**Road hierarchy:** motorway (thickest, 1.2) → primary/trunk (1.0) → secondary (0.8) → tertiary (0.6) → residential (thinnest, 0.4).

## Code Style

- Max line length: 120 (configured in `.flake8`)
- Python 3.11+ required
- CI runs flake8, pylint, mypy, and pip-audit on PRs (Ubuntu + Windows, Python 3.11–3.14)

## Output

Files saved to `posters/{city}_{theme}_{timestamp}.{format}` at 300 DPI by default. Dimensions default to 12×16 inches, max 20×20.
