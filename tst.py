import rasterio

DEM_PATH = "dem.tif"
EUROPE_EXTENT = (-12, 42, 33, 58)

with rasterio.open(DEM_PATH) as src:
    print("DEM bounds :", src.bounds)
    print("Extent req :", EUROPE_EXTENT)
    print("dtype:", src.dtypes)
    print("nodata:", src.nodata)
    print("CRS:", src.crs)