#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Filename: signbase_map.py

Description:
Maps of SignBase archaeological sites, developed using a reduced subset of
Swabian Jura (Germany) and Austrian Upper Palaeolithic sites.

European overview: density heatmap + all sites as plain markers
Swabian Jura zoomed: sites colored by archaeological unit
Austria zoomed: sites colored by archaeological unit

Each map includes a scale bar (km) and lat/lon gridlines.
Site labels in zoomed panels are placed with adjustText to avoid overlap.

References:
- SignBase database: https://www.signbase.org/
- Natural Earth: https://www.naturalearthdata.com/
- DEM: Copernicus GLO‑90 (ESA, 2021), Europe mosaic, Zenodo doi:10.5281/zenodo.17448950 (CC BY 4.0)
"""

import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.patheffects as pe
from adjustText import adjust_text
import cartopy.crs as ccrs
from cartopy.mpl.geoaxes import GeoAxes
from pathlib import Path
import rasterio
import rasterio.windows
from typing import cast
from matplotlib.colors import LightSource

#Configuration
base_dir   = Path(__file__).resolve().parent
swabian_csv_path = base_dir / "Sb2Artifact-2026-06-19.csv" # Swabian Jura sites (+ AUSTRIA_EXTRA_SITES)
austria_csv_path = base_dir / "Data_AUT_for_Carla_MAP.csv" # Austrian sites
world_path = base_dir / "ne_110m_admin_0_countries.geojson"
world_url  = ("https://raw.githubusercontent.com/nvkelso/natural-earth-vector/"
              "master/geojson/ne_110m_admin_0_countries.geojson")
dem_path = base_dir / "dem.tif"

# Site subsets
SWABIAN_SITES = [
    "Vogelherd", "Hohle Fels", "Geissenklösterle",
    "Hohlenstein-Stadel", "Bockstein-Törle",
    "Sirgenstein Cave", "Göpfelsteinhöhle",
]

# Austrian sites missing from the corrected Austria file, taken from the original export
AUSTRIA_EXTRA_SITES = ["Stratzing-Galgenberg"]

# Map extents  (lon_min, lon_max, lat_min, lat_max)
EUROPE_EXTENT  = (0, 25, 43, 53)  # central Europe, zoomed on the two regions
SWABIAN_EXTENT = (8.9,  10.5, 47.9, 48.9)
AUSTRIA_EXTENT = (15.0, 17.2, 48.1, 48.7)

# Colors by archaeological unit
UNIT_COLORS = {
    "Aurignacian": "#e07b39",
    "Gravettian": "#8e44ad",
    "Gravettian/Pavlovian": "#c0392b",
    "Epigravettian/LGM": "#1abc9c",
    "Magdalenian": "#2471a3",
}

UNIT_ORDER = ["Aurignacian", "Gravettian", "Gravettian/Pavlovian",
              "Epigravettian/LGM", "Magdalenian"]

proj = ccrs.PlateCarree()

# Data loading
def clean_sites(df):
    """Drop rows without coordinates, keep one row per site, add a 'unit' column."""
    sites = (
        df.dropna(subset=["latitude", "longitude"])
          .drop_duplicates(subset=["site_id"])
          .copy()
    )
    sites["unit"] = sites["archaeological_unit"].fillna("Unknown")
    return sites

def load_data(swabian_csv_path, austria_csv_path):
    """Load both CSVs and return Europe / Swabian Jura / Austria site DataFrames."""
    # Swabian Jura: original SignBase export
    original = clean_sites(pd.read_csv(swabian_csv_path))
    swabian = original[original["site_name"].isin(SWABIAN_SITES)].copy()

    #Austria: corrected file
    austria = clean_sites(pd.read_csv(austria_csv_path, sep=";", decimal=",", skiprows=1))
    # Add Austrian sites that are only in the original export (e.g. Stratzing figurine)
    extra = original[(original["country"] == "Austria") &
                     (original["site_name"].isin(AUSTRIA_EXTRA_SITES))]
    austria = pd.concat([austria, extra], ignore_index=True)
    # Exclude sites with no archaeological_unit
    austria = austria[austria["archaeological_unit"].notna()].copy()

    #Overview shows both regions together
    europe = pd.concat([swabian, austria], ignore_index=True)

    print(f"European sites (overview): {len(europe)}")
    print(f"Swabian Jura sites: {len(swabian)}")
    print(f"Austrian sites: {len(austria)}")
    return europe, swabian, austria

#Basemap
def make_ticks(start_val: float, end_val: float, span: float) -> list[float]:
    # pick a tidy step so gridlines land on round degrees (~5 ticks across the span)
    candidates = [0.1, 0.2, 0.5, 1.0, 2.0, 5.0, 10.0]
    step = min(candidates, key=lambda s: abs(span / s - 5))
    first = np.ceil(start_val / step) * step
    return list(np.round(np.arange(first, end_val + step * 0.01, step), 6))

def fmt_deg(v, span, pos_suffix, neg_suffix):
    dec = 1 if span < 5 else 0
    return f"{abs(v):.{dec}f}\N{DEGREE SIGN}{pos_suffix if v >= 0 else neg_suffix}"

def load_world(path: Path, url: str) -> gpd.GeoDataFrame:
    if path.exists():
        return gpd.read_file(path)
    print("Downloading Natural Earth basemap...")
    return gpd.read_file(url)

def xy(df: pd.DataFrame):
    # lon/lat as float arrays, since scatter/hexbin choke on pandas' nullable dtypes
    return np.asarray(df["longitude"], dtype=float), np.asarray(df["latitude"], dtype=float)

def add_terrain(ax: GeoAxes, dem_path: Path, extent: tuple, alpha: float = 0.25):
    """Add subtle hillshade terrain from a DEM, padded to fill the full extent."""
    with rasterio.open(dem_path) as src:
        window = rasterio.windows.from_bounds(extent[0], extent[2], extent[1], extent[3],
            transform=src.transform
        )
        window = window.round_lengths().round_offsets()

        elevation = src.read(
            1, window=window,
            boundless=True,
            fill_value=src.nodata if src.nodata is not None else np.nan,
        )
        transform = src.window_transform(window)
        nodata_val = src.nodata

    if nodata_val is not None:
        elevation = np.where(elevation == nodata_val, np.nan, elevation)

    #GLO-90 tile edges sometimes come back all-nodata for a window that's mostly ocean
    # bail out quietly rather than crash on nanmedian of an empty part (?)
    valid = np.isfinite(elevation)
    if not np.any(valid):
        return

    fill_value = np.nanmedian(elevation)
    elevation_filled = np.where(valid, elevation, fill_value)

    ls = LightSource(azdeg=315, altdeg=45)
    hillshade = ls.hillshade(elevation_filled, vert_exag=1)

    hillshade[~valid] = np.nan

    left = transform.c
    top = transform.f
    right = left + transform.a * elevation.shape[1]
    bottom = top + transform.e * elevation.shape[0]

    ax.imshow(
        hillshade,
        extent=[left, right, bottom, top],
        origin="upper",
        transform=proj,
        cmap="Greys",
        alpha=alpha,
        zorder=1.5,
        interpolation="bilinear",
    )

def add_basemap(ax: GeoAxes, world: gpd.GeoDataFrame, extent: tuple,
                label_left: bool = True, label_bottom: bool = True):
    """Land polygons from local GeoJSON + lat/lon gridlines with degree labels."""
    ax.set_facecolor("#d6eaf8") #ocean

    ax.add_geometries(
        [g for g in world.geometry if g is not None], crs=proj,
        facecolor="#eae7df",
        edgecolor="#b0a898",
        linewidth=0.35,
        zorder=1,
    )

    ax.set_extent(extent, crs=proj)

    ax.gridlines(
        crs=proj,
        draw_labels=False,
        linewidth=0.4,
        color="grey",
        alpha=0.5,
        linestyle="--",
    )

    lon0, lon1, lat0, lat1 = extent
    lon_span = lon1 - lon0
    lat_span = lat1 - lat0

    lon_vals = make_ticks(lon0, lon1, lon_span)
    lat_vals = make_ticks(lat0, lat1, lat_span)

    if label_bottom:
        ax.set_xticks(lon_vals, crs=proj)
        ax.set_xticklabels([fmt_deg(v, lon_span, "E", "W") for v in lon_vals], fontsize=7)
    else:
        ax.set_xticks([], crs=proj)

    if label_left:
        ax.set_yticks(lat_vals, crs=proj)
        ax.set_yticklabels([fmt_deg(v, lat_span, "N", "S") for v in lat_vals], fontsize=7)
    else:
        ax.set_yticks([], crs=proj)


# Scale bar
def add_scale_bar(ax, extent, target_km = None):
    """
    Draws a simple scale bar in the lower-right corner.
    Picks a round km value that fits roughly 15-20% of the panel width.
    """
    lon0, lon1, lat0, lat1 = extent
    mid_lat = (lat0 + lat1) / 2

    # Degrees of longitude per km at mid_lat
    km_per_deg_lon = 111.32 * np.cos(np.radians(mid_lat))
    panel_width_km = (lon1 - lon0) * km_per_deg_lon

    #round scale target (~15% of panel width)
    if target_km is None:
        raw = panel_width_km * 0.15
        #Round to nearest tidy value
        magnitude = 10 ** np.floor(np.log10(raw))
        target_km = round(raw / magnitude) * magnitude

    bar_deg = target_km / km_per_deg_lon

    # Position: lower-right, with a small inset
    x_right = lon1 - (lon1 - lon0) * 0.04
    x_left = x_right - bar_deg
    y_bar = lat0 + (lat1 - lat0) * 0.05

    # Bar line
    ax.plot(
        [x_left, x_right], [y_bar, y_bar],
        transform=proj,
        color="black", linewidth=2.0, zorder=6,
        solid_capstyle="butt",
    )
    # End ticks
    tick_h = (lat1 - lat0) * 0.012
    for x in [x_left, x_right]:
        ax.plot(
            [x, x], [y_bar, y_bar + tick_h],
            transform=proj,
            color="black", linewidth=1.5, zorder=6,
        )
    #Label
    label = f"{int(target_km)} km"
    ax.text(
        (x_left + x_right) / 2, y_bar + tick_h * 1.6,
        label,
        transform=proj,
        fontsize=7, ha="center", va="bottom",
        zorder=6,
        path_effects=[pe.withStroke(linewidth=2, foreground="white")],
    )

# Overview panel
def draw_overview(ax: GeoAxes, europe: pd.DataFrame, world: gpd.GeoDataFrame):
    """
    European overview: density heatmap + plain grey site markers.
    Kept simple — no color-coding by period, no labels.
    Boxes mark the two zoomed regions.
    """
    add_basemap(ax, world, EUROPE_EXTENT)
    add_terrain(ax, dem_path, EUROPE_EXTENT, alpha=0.18)

    # Density heatmap
    ax.hexbin(
        *xy(europe),
        gridsize=30, cmap="YlOrRd", alpha=0.65,
        mincnt=1, vmin=0,  # vmin=0 so single-site hexagons aren't near-white
        extent=EUROPE_EXTENT, #hexagon grid spans the whole map, not just the data
        transform=proj, zorder=2,
    )

    # All sites as small plain markers on top
    ax.scatter(
        *xy(europe),
        transform=proj,
        marker="^", s=8,
        color="#333333", alpha=0.65,
        edgecolors="none",
        zorder=3,
    )

    # Boxes + labels for zoomed regions
    for extent, label in [
        (SWABIAN_EXTENT, "Swabian Jura"),
        (AUSTRIA_EXTENT, "Austria"),
    ]:
        lon0, lon1, lat0, lat1 = extent
        rect = mpatches.Rectangle(
            (lon0, lat0), lon1 - lon0, lat1 - lat0,
            transform=proj,
            facecolor="none", edgecolor="#111111",
            linewidth=1.3, zorder=4,
        )
        ax.add_patch(rect)
        ax.text(
            lon0 + (lon1 - lon0) / 2, lat1 + 0.5,
            label, transform=proj,
            fontsize=9, ha="center", va="bottom",
            fontweight="bold", zorder=5,
            path_effects=[pe.withStroke(linewidth=2, foreground="white")],
        )

    add_scale_bar(ax, EUROPE_EXTENT, target_km=200)
    ax.set_title("European overview", fontsize=10, pad=6)


# Zoomed panels
def draw_zoomed(ax: GeoAxes, sites: pd.DataFrame, extent: tuple,
                title: str, world: gpd.GeoDataFrame,
                label_left: bool = True, show_legend: bool = False,
                legend_anchor: tuple = (0.0, 1.0)):
    """
    Zoomed panel: triangle markers colored by archaeological unit.
    No density layer. Site labels placed with adjustText to prevent overlap.
    """
    add_basemap(ax, world, extent, label_left=label_left)
    add_terrain(ax, dem_path, extent, alpha=0.28)

    units_present = [u for u in UNIT_ORDER if u in sites["unit"].values]
    units_present += [
        u for u in sites["unit"].unique()
        if u not in units_present and u != "Unknown"
    ]

    for unit in units_present:
        sub = sites[sites["unit"] == unit]
        ax.scatter(
            *xy(sub),
            transform=proj,
            marker="^", s=65,
            color=UNIT_COLORS.get(unit, "#aaaaaa"),
            edgecolors="#222222", linewidths=0.4,
            alpha=0.92, zorder=3, label=unit,
        )

    # Site labels with adjustText -> automatically repositions to avoid overlap
    lons, lats = xy(sites)
    names: list[str] = [str(n) for n in sites["site_name"]]

    texts = [
        ax.text(
            lons[i], lats[i], names[i],
            transform=proj,
            fontsize=8, color="#111111",
            zorder=5,
        )
        for i in range(len(names))
    ]

    # adjust_text nudges labels apart and draws thin connector lines
    adjust_text(
        texts,
        x=lons, y=lats,
        ax=ax,
        arrowprops=dict(arrowstyle="-", color="#555555", lw=0.5),
        expand=(1.4, 1.6),
        force_text=(0.4, 0.6),
    )

    add_scale_bar(ax, extent)
    ax.set_title(title, fontsize=10, pad=6)

    if show_legend:
        handles = [
            mpatches.Patch(color=UNIT_COLORS.get(u, "#aaaaaa"), label=u)
            for u in units_present
        ]
        ax.legend(
            handles=handles,
            title="Archaeological unit",
            fontsize=6.5, title_fontsize=7,
            loc="upper left", bbox_to_anchor=legend_anchor, framealpha=0.9,
        )

def main():
    print("Loading data...")
    europe, swabian, austria = load_data(swabian_csv_path, austria_csv_path)
    world = load_world(world_path, world_url)
    if not dem_path.exists():
        raise FileNotFoundError(
            f"DEM not found: {dem_path}\n"
            "Download a DEM GeoTIFF and save it as dem.tif."
        )

    panels = [
        ("overview", lambda a: draw_overview(a, europe, world),
         (14.0, 8.0), "signbase_map_europe.png"),
        ("Swabian Jura", lambda a: draw_zoomed(a, swabian, SWABIAN_EXTENT,
            "Swabian Jura (Germany)", world, label_left=True, show_legend=True),
         (8.0, 7.0), "signbase_map_swabian.png"),
        ("Austria", lambda a: draw_zoomed(a, austria, AUSTRIA_EXTENT,
            "Austria", world, label_left=True, show_legend=True,
            legend_anchor=(0.62, 0.98)),
         (8.0, 7.0), "signbase_map_austria.png"),
    ]

    for name, draw_fn, figsize, outfile in panels:
        print(f"Drawing {name} panel...")
        fig, ax = plt.subplots(figsize=figsize, subplot_kw={"projection": proj})
        draw_fn(ax)
        fig.savefig(outfile, dpi=300, bbox_inches="tight", facecolor="white")
        plt.close(fig)
        print(f"Saved: {outfile}")

    # Combined figure for the paper: Europe + Swabian Jura on top, Austria full width below
    # (same drawing functions as above; ratios give the top maps equal height)
    print("Drawing combined figure...")
    fig = plt.figure(figsize=(14, 8.2))
    gs = fig.add_gridspec(2, 2, width_ratios=[1.56, 1], height_ratios=[0.625, 0.70],
                          hspace=0.18, wspace=0.12)
    draw_overview(cast(GeoAxes, fig.add_subplot(gs[0, 0], projection=proj)), europe, world)
    draw_zoomed(cast(GeoAxes, fig.add_subplot(gs[0, 1], projection=proj)), swabian, SWABIAN_EXTENT,
                "Swabian Jura (Germany)", world, label_left=True, show_legend=True)
    draw_zoomed(cast(GeoAxes, fig.add_subplot(gs[1, :], projection=proj)), austria, AUSTRIA_EXTENT,
                "Austria", world, label_left=True, show_legend=True,
                legend_anchor=(0.62, 0.98))
    for ext in ("pdf", "png"):
        fig.savefig(f"signbase_map_combined.{ext}", dpi=300, bbox_inches="tight", facecolor="white")
        print(f"Saved: signbase_map_combined.{ext}")
    plt.close(fig)

if __name__ == "__main__":
    main()