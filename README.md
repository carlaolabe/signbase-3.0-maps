# Code for 3.0 SignBase Maps

Reproducible maps of SignBase Upper Palaeolithic sites, produced for the
SignBase 3.0 publication. European overview (site density + all sites)
and 2 zoomed panels (Swabian Jura, Austria) with sites colored by
archaeological unit.

## Output

| Panel                                 | File                       |
|---------------------------------------|----------------------------|
| European overview (heatmap + markers) | `signbase_map_europe.png`  |
| Swabian Jura, colored by unit         | `signbase_map_swabian.png` |
| Austria, colored by unit              | `signbase_map_austria.png` |
| All three combined (for the paper)    | `signbase_map_combined.pdf` / `.png` |

## Data

Place the following alongside `signbase_map.py`:

- **`Sb2Artifact-2026-06-19.csv`** — original SignBase site export
  (comma-separated). Used for the Swabian Jura sites, plus the Austrian
  sites listed in `AUSTRIA_EXTRA_SITES` (currently the Stratzing-Galgenberg
  figurine), which are missing from the last Austrian file.
- **`Data_AUT_for_Carla_MAP.csv`** — corrected Austrian site data
  (semicolon-separated, decimal commas, with a "Table 1" line on top).
  Used for the Austrian sites except for Stratzing.
- **`dem.tif`** — Copernicus GLO-90 DEM, Europe mosaic.
  [Zenodo, doi:10.5281/zenodo.17448950](https://doi.org/10.5281/zenodo.17448950)
  (CC BY 4.0).
- **`ne_110m_admin_0_countries.geojson`** — Natural Earth countries layer.
  Downloaded automatically on first run if absent.

## Installation

```bash
pip install -r requirements.txt
```
 
`cartopy`, `geopandas`, and `rasterio` bundle their own GDAL/PROJ binaries
in their PyPI wheels, so plain pip works on Linux/macOS/Windows in almost
all cases. If it fails on your platform, use conda/mamba instead:
 
```bash
conda env create -f environment.yml
conda activate signbase-map
```

## Usage

```bash
python signbase_map.py
```

Reads inputs from the script's own directory and writes the three PNGs,
plus a combined figure (Europe and Swabian Jura on top, Austria full
width below) as PDF and PNG.

## How it works
 
### 1. Loading and filtering the data (`load_data`, `clean_sites`)

Each CSV is read with the settings for its format and then cleaned by
`clean_sites`:

- Rows with no coordinates are dropped, since they can't be plotted.
- Duplicate `site_id` values are collapsed to one row per site.
- A working `unit` column is added, filling in `"Unknown"` wherever
  `archaeological_unit` is blank.

Three subsets come out of this:

- **`swabian`** — sites from `Sb2Artifact-2026-06-19.csv` whose
  `site_name` matches the hardcoded `SWABIAN_SITES` list.
- **`austria`** — sites from `Data_AUT_for_Carla_MAP.csv`, plus the
  sites in `AUSTRIA_EXTRA_SITES` taken from `Sb2Artifact-2026-06-19.csv`,
  *that also have* a known `archaeological_unit`.
- **`europe`** — the Swabian Jura and Austrian sites together. This feeds
  the overview panel.

### 2. Basemap and terrain (`load_world`, `add_basemap`, `add_terrain`)
 
- `load_world` reads the Natural Earth country polygons from the local
  GeoJSON file, or downloads them once if missing. Using a local file
  keeps the map reproducible without depending on a live tile server.
- `add_basemap` draws those polygons as land, colors the background as
  ocean, sets the map extent, and draws the lat/lon gridlines. Gridline
  *labels* are added manually with `set_xticks`/`set_yticks`.
- `add_terrain` overlays a light hillshade computed from the DEM
  (`dem.tif`). It reads only the small raster window that covers the
  current panel's extent, converts elevation to a shaded relief image
  with `matplotlib`'s `LightSource`, and draws it semi-transparently
  underneath the sites and gridlines.
- `make_ticks` and `fmt_deg` are small helpers that choose a
   gridline spacing (aiming for roughly five gridlines across the
  panel) and format the tick labels as degrees N/S/E/W.

### 3. Overview panel (`draw_overview`)
 
The Europe-wide panel is deliberately simple:
 
- A `hexbin` density layer shows where sites cluster, shaded yellow to
  red. The hexagon grid spans the whole map (`extent=EUROPE_EXTENT`) and
  the color scale starts at 0 (`vmin=0`), so the hexagons stay visible
  even with only a few sites.
- The Swabian Jura and Austrian sites are plotted as small, plain dark
  triangles on top.
  No color-coding, no name labels, to keep the overview uncluttered.
- Two black rectangles mark the Swabian Jura and Austria regions, each
  with a bold text label above it.
- The map is zoomed to central Europe (`EUROPE_EXTENT`) so both regions
  are easy to see, and a scale bar (fixed at 200 km) is added.

### 4. Zoomed panels (`draw_zoomed`)
 
Both the Swabian Jura and Austria panels are drawn by the same function,
with different site subsets and extents:
 
- Sites are grouped by `unit` and plotted one group at a time, so each
  archaeological unit (Aurignacian, Gravettian, Gravettian/Pavlovian, Epigravettian/LGM,
  Magdalenian) gets its own color from `UNIT_COLORS`. Units are drawn in
  a fixed order (`UNIT_ORDER`) –> legend and layering stay consistent 
  between runs.
- Every site gets a text label with its name.`adjust_text` is used to nudge
  labels apart automatically and draw thin connector lines back to the
  corresponding marker.
- A scale bar is computed (rather than being fixed like
  in the overview): picks a round number of kilometers that's roughly
  15% of the panel's width –> looks proportionate 
- Optional legend (`show_legend=True`) lists which color corresponds
  to which archaeological unit. Its position can be set with
  `legend_anchor` (the Austria panel uses this to keep it clear of the
  site labels).

### 5. Putting it together (`main`)
 
`main` loads both CSVs and the basemap once, then loops over a list of three
panel definitions (name, drawing function, figure size, output filename).
For each, it creates a fresh figure with a `PlateCarree` projection,
runs the corresponding `draw_*` function, and saves it as a 300 dpi PNG.

## Acknowledgments
SignBase database: https://www.signbase.org/

Natural Earth: https://www.naturalearthdata.com/

DEM: Copernicus GLO‑90 (ESA, 2021), Europe mosaic, 10.5281/zenodo.17448950

## License
MIT