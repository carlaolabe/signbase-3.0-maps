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

## Data

Place the following alongside `signbase_map.py`:

- **`Sb2Artifact-2026-06-19.csv`** — SignBase site export. 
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

Reads inputs from the script's own directory and writes the three PNGs.

## Acknowledgments
SignBase database: https://www.signbase.org/

Natural Earth: https://www.naturalearthdata.com/

DEM: Copernicus GLO‑90 (ESA, 2021), Europe mosaic, 10.5281/zenodo.17448950

## License
MIT