"""Rebuild the Woolsey image and label tiles from online data.
"""

from pathlib import Path

import geoai
import geopandas as gpd
import numpy as np
import planetary_computer as pc
import rasterio
import requests
from rasterio.enums import Resampling
from rasterio.features import geometry_mask
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
from rasterio.windows import Window
from shapely.geometry import box

# Define the study area and the 10 m grid
project_root = Path(__file__).resolve().parents[1] / "outputs" / "rebuilt"

# Start with the original search area in longitude and latitude.
original_bbox = [-118.77, 34.105, -118.735, 34.13]

# Convert to UTM Zone 11N
original_area = gpd.GeoSeries([box(*original_bbox)], crs="EPSG:4326").to_crs(
    "EPSG:32611"
)

# Centre a 5 km square on the search area.
centre = original_area.iloc[0].centroid

x = centre.x
y = centre.y - 1000

study_area = box(x - 2500, y - 2500, x + 2500, y + 2500)

# Define the final 10 m raster grid
final_crs = "EPSG:32611"
resolution = 10

xmin, ymin, xmax, ymax = study_area.bounds

width = int((xmax - xmin) / resolution)
height = int((ymax - ymin) / resolution)

final_transform = from_origin(xmin, ymax, resolution, resolution)

# Geographic bounding box for data search
bbox_5km = list(
    gpd.GeoSeries([study_area], crs=final_crs).to_crs("EPSG:4326").total_bounds
)

print("CRS:", final_crs)
print("Resolution:", resolution, "m")
print("Grid size:", height, "x", width)
print("Bounding box:", bbox_5km)

# Find the input data
# Search for Sentinel-2 imagery from 10 October 2021.
s2_items = geoai.pc_stac_search(
    collection="sentinel-2-l2a",
    bbox=bbox_5km,
    time_range="2021-10-10/2021-10-11",
    query={"eo:cloud_cover": {"lt": 20}},
    max_items=20,
)

print("Sentinel-2 items found:", len(s2_items))

# Select the scene with the lowest cloud cover
if not s2_items:
    raise ValueError("No Sentinel-2 imagery found.")

selected_item = min(s2_items, key=lambda item: item.properties["eo:cloud_cover"])

print("Selected date:", selected_item.datetime.date())
print("Cloud cover:", selected_item.properties["eo:cloud_cover"])

# Search for ESA WorldCover 2021
wc_items = geoai.pc_stac_search(
    collection="esa-worldcover",
    bbox=bbox_5km,
    time_range="2021-01-01/2021-12-31",
    max_items=10,
)

print("\nWorldCover items found:", len(wc_items))

if not wc_items:
    raise ValueError("No WorldCover data found.")

# Use the same WorldCover tile and Sentinel-2 scene as in the original run.
wc_item = next(i for i in wc_items if i.id == "ESA_WorldCover_10m_2021_v200_N33W120")
assert selected_item.id == "S2A_MSIL2A_20211010T183311_R027_T11SLT_20211011T052735"

print("WorldCover ID:", wc_item.id)
print("Available assets:", list(wc_item.assets.keys()))

# Align both rasters to the 10 m grid
# Nearest-neighbour resampling keeps the original class codes.
wc_url = pc.sign(wc_item.assets["map"].href)

with rasterio.open(wc_url) as src:
    with WarpedVRT(
        src,
        crs=final_crs,
        transform=final_transform,
        width=width,
        height=height,
        resampling=Resampling.nearest,
    ) as vrt:
        wc_10m = vrt.read(1)
        wc_coverage = vrt.read_masks(1) > 0

# Use bilinear resampling for the three RGB bands.
rgb_bands = []
rgb_masks = []

for band in ["B04", "B03", "B02"]:

    url = pc.sign(selected_item.assets[band].href)

    with rasterio.open(url) as src:
        with WarpedVRT(
            src,
            crs=final_crs,
            transform=final_transform,
            width=width,
            height=height,
            resampling=Resampling.bilinear,
        ) as vrt:
            rgb_bands.append(vrt.read(1))
            rgb_masks.append(vrt.read_masks(1) > 0)

rgb_10m = np.stack(rgb_bands, axis=-1)

# Check data coverage
rgb_coverage = np.logical_and.reduce(rgb_masks)
rgb_coverage &= np.all(np.isfinite(rgb_10m), axis=2)

# Check the results
print("Sentinel-2 shape:", rgb_10m.shape)
print("WorldCover shape:", wc_10m.shape)
print("WorldCover classes:", np.unique(wc_10m))
print("Shrubland pixels:", np.count_nonzero(wc_10m == 20))
print("RGB covered pixels:", np.count_nonzero(rgb_coverage))

# Prepare the fire boundary and the valid pixel mask
# Load Woolsey Fire boundary
url = (
    "https://services3.arcgis.com/CSK2qijkklTsqQyF/"
    "ArcGIS/rest/services/CaliforniaFirePerimeters2018/"
    "FeatureServer/6/query"
)

params = {
    "where": "FIRE_NAME = 'WOOLSEY' AND YEAR_ = 2018",
    "outFields": "FIRE_NAME,YEAR_",
    "returnGeometry": "true",
    "outSR": 4326,
    "f": "geojson",
}

response = requests.get(url, params=params, timeout=30)
response.raise_for_status()

features = response.json().get("features", [])

if not features:
    raise ValueError("Woolsey Fire boundary not found.")

fire = gpd.GeoDataFrame.from_features(features, crs="EPSG:4326").to_crs(final_crs)

inside_fire = geometry_mask(
    fire.geometry, out_shape=(height, width), transform=final_transform, invert=True
)

# Read Sentinel-2 scene classification
scl_url = pc.sign(selected_item.assets["SCL"].href)

with rasterio.open(scl_url) as src:
    with WarpedVRT(
        src,
        crs=final_crs,
        transform=final_transform,
        width=width,
        height=height,
        resampling=Resampling.nearest,
    ) as vrt:
        scl_10m = vrt.read(1)
        scl_coverage = vrt.read_masks(1) > 0

bad_scl = np.isin(scl_10m, [0, 1, 3, 8, 9, 10, 11])

# Create binary labels and valid-pixel mask
binary_labels = (wc_10m == 20).astype("uint8")

training_valid = (
    inside_fire & wc_coverage & (wc_10m != 0) & rgb_coverage & scl_coverage & ~bad_scl
)

shrub_pixels = np.count_nonzero((binary_labels == 1) & training_valid)

other_pixels = np.count_nonzero((binary_labels == 0) & training_valid)

print("Grid shape:", binary_labels.shape)
print("Valid training pixels:", training_valid.sum())
print("Shrubland pixels:", shrub_pixels)
print("Non-shrubland pixels:", other_pixels)

print("Shrubland percentage:", round(shrub_pixels / training_valid.sum() * 100, 2), "%")

# Split the tiles by location
tile_size = 64

split_tiles = {"train": [], "val": [], "test": []}

for row in range(0, height - tile_size + 1, tile_size):
    for col in range(0, width - tile_size + 1, tile_size):

        # Only use tiles with 100% valid pixels
        valid_tile = training_valid[row : row + tile_size, col : col + tile_size]

        if not np.all(valid_tile):
            continue

        # Leave gaps between the training, validation and test columns.
        # Assign tiles according to spatial column
        tile_col = col // tile_size

        if tile_col <= 2:
            split = "train"
        elif tile_col == 4:
            split = "val"
        elif tile_col == 6:
            split = "test"
        else:
            continue

        # Calculate shrubland percentage
        label_tile = binary_labels[row : row + tile_size, col : col + tile_size]

        shrub_pct = np.mean(label_tile == 1) * 100

        split_tiles[split].append({"row": row, "col": col, "shrub_pct": shrub_pct})

# Report the results
for split, tiles in split_tiles.items():
    print(f"\n{split.upper()}")
    print("Number of tiles:", len(tiles))

    if tiles:
        percentages = [t["shrub_pct"] for t in tiles]
        print("Mean shrubland percentage:", round(np.mean(percentages), 2), "%")

# Check the number of tiles in each group.
print("Train:", len(split_tiles["train"]))
print("Validation:", len(split_tiles["val"]))
print("Test:", len(split_tiles["test"]))

# Save the image and label pairs
tile_size = 64
output_root = project_root / "data" / "training" / "woolsey"

# Set the colour range using only the first 14 training tiles.
train_pixels = []

for tile in split_tiles["train"]:
    r, c = tile["row"], tile["col"]
    image = rgb_10m[r : r + tile_size, c : c + tile_size]
    train_pixels.append(image.reshape(-1, 3))

train_pixels = np.concatenate(train_pixels)

low = np.percentile(train_pixels, 2, axis=0)
high = np.percentile(train_pixels, 98, axis=0)

rgb_uint8 = np.clip(
    (rgb_10m.astype("float32") - low) / (high - low + 1e-6) * 255, 0, 255
).astype("uint8")

# Save the spatially separated tiles
for split, tiles in split_tiles.items():

    images_dir = output_root / split / "images"
    labels_dir = output_root / split / "labels"

    images_dir.mkdir(parents=True, exist_ok=True)
    labels_dir.mkdir(parents=True, exist_ok=True)

    for tile in tiles:
        r, c = tile["row"], tile["col"]

        image = rgb_uint8[r : r + 64, c : c + 64]
        label = binary_labels[r : r + 64, c : c + 64]

        name = f"tile_r{r:03d}_c{c:03d}.tif"

        tile_transform = rasterio.windows.transform(
            Window(c, r, 64, 64), final_transform
        )

        profile = {
            "driver": "GTiff",
            "height": 64,
            "width": 64,
            "count": 3,
            "dtype": "uint8",
            "crs": final_crs,
            "transform": tile_transform,
        }

        with rasterio.open(images_dir / name, "w", **profile) as dst:
            dst.write(np.moveaxis(image, -1, 0))

        profile["count"] = 1

        with rasterio.open(labels_dir / name, "w", **profile) as dst:
            dst.write(label, 1)

    print(f"{split}: {len(tiles)} image-mask pairs exported")

print("Output folder:", output_root)

# Add the 5 km square directly west of the first area.
candidate_areas = {"West": box(xmin - 5000, ymin, xmin, ymax)}

# Find valid tiles in the western area
west_area = candidate_areas["West"]

west_xmin, west_ymin, west_xmax, west_ymax = west_area.bounds

west_width = int((west_xmax - west_xmin) / resolution)
west_height = int((west_ymax - west_ymin) / resolution)

west_transform = from_origin(west_xmin, west_ymax, resolution, resolution)

# WorldCover
with rasterio.open(pc.sign(wc_item.assets["map"].href)) as src:
    with WarpedVRT(
        src,
        crs=final_crs,
        transform=west_transform,
        width=west_width,
        height=west_height,
        resampling=Resampling.nearest,
    ) as vrt:
        west_wc = vrt.read(1)
        west_wc_coverage = vrt.read_masks(1) > 0

# Sentinel-2 RGB coverage
west_rgb_coverage = np.ones((west_height, west_width), dtype=bool)

for band in ["B04", "B03", "B02"]:
    with rasterio.open(pc.sign(selected_item.assets[band].href)) as src:
        with WarpedVRT(
            src,
            crs=final_crs,
            transform=west_transform,
            width=west_width,
            height=west_height,
            resampling=Resampling.bilinear,
        ) as vrt:
            values = vrt.read(1)
            west_rgb_coverage &= (vrt.read_masks(1) > 0) & np.isfinite(values)

# Sentinel-2 scene classification
with rasterio.open(pc.sign(selected_item.assets["SCL"].href)) as src:
    with WarpedVRT(
        src,
        crs=final_crs,
        transform=west_transform,
        width=west_width,
        height=west_height,
        resampling=Resampling.nearest,
    ) as vrt:
        west_scl = vrt.read(1)
        west_scl_coverage = vrt.read_masks(1) > 0

# Fire boundary
west_inside_fire = geometry_mask(
    fire.geometry,
    out_shape=(west_height, west_width),
    transform=west_transform,
    invert=True,
)

# Apply the original validity rules
west_valid = (
    west_inside_fire
    & west_wc_coverage
    & (west_wc != 0)
    & west_rgb_coverage
    & west_scl_coverage
    & ~np.isin(west_scl, [0, 1, 3, 8, 9, 10, 11])
)

# Count complete 64 x 64 tiles
west_tiles = []

for row in range(0, west_height - 63, 64):
    for col in range(0, west_width - 63, 64):

        valid_tile = west_valid[row : row + 64, col : col + 64]

        if np.all(valid_tile):
            shrub_pct = np.mean(west_wc[row : row + 64, col : col + 64] == 20) * 100

            west_tiles.append({"row": row, "col": col, "shrub_pct": shrub_pct})

print("West grid:", west_height, "x", west_width)
print("Valid pixels:", round(np.mean(west_valid) * 100, 2), "%")
print("Valid 64x64 tiles:", len(west_tiles))
print("Original training tiles:", len(split_tiles["train"]))

if west_tiles:
    print(
        "Mean shrubland percentage:",
        round(np.mean([t["shrub_pct"] for t in west_tiles]), 2),
        "%",
    )

# Save the western tiles with the same colour limits.
west_rgb_bands = []

for band in ["B04", "B03", "B02"]:
    url = pc.sign(selected_item.assets[band].href)

    with rasterio.open(url) as src:
        with WarpedVRT(
            src,
            crs=final_crs,
            transform=west_transform,
            width=west_width,
            height=west_height,
            resampling=Resampling.bilinear,
        ) as vrt:
            west_rgb_bands.append(vrt.read(1))

west_rgb = np.stack(west_rgb_bands, axis=-1)
west_labels = (west_wc == 20).astype("uint8")

west_output_root = output_root

west_images_dir = west_output_root / "train" / "images"
west_labels_dir = west_output_root / "train" / "labels"

west_images_dir.mkdir(parents=True, exist_ok=True)
west_labels_dir.mkdir(parents=True, exist_ok=True)

for tile in west_tiles:

    r, c = tile["row"], tile["col"]

    image = west_rgb[r : r + 64, c : c + 64]
    label = west_labels[r : r + 64, c : c + 64]

    assert np.all(np.isfinite(image))
    assert np.all(west_valid[r : r + 64, c : c + 64])

    image = np.clip(
        (image.astype("float32") - low) / (high - low + 1e-6) * 255, 0, 255
    ).astype("uint8")

    name = f"west_r{r:03d}_c{c:03d}.tif"

    tile_transform = rasterio.windows.transform(Window(c, r, 64, 64), west_transform)

    profile = {
        "driver": "GTiff",
        "height": 64,
        "width": 64,
        "count": 3,
        "dtype": "uint8",
        "crs": final_crs,
        "transform": tile_transform,
    }

    with rasterio.open(west_images_dir / name, "w", **profile) as dst:
        dst.write(np.moveaxis(image, -1, 0))

    profile["count"] = 1

    with rasterio.open(west_labels_dir / name, "w", **profile) as dst:
        dst.write(label, 1)

print("West images:", len(list(west_images_dir.glob("*.tif"))))
print("West labels:", len(list(west_labels_dir.glob("*.tif"))))
print("Output folder:", west_output_root)

# Compare file names, grids and pixel values with the supplied tiles.
for part in ("train", "val", "test"):
    for kind in ("images", "labels"):
        original = Path(__file__).resolve().parents[1] / "inputs/tiles" / part / kind
        files = sorted((output_root / part / kind).glob("*.tif"))
        assert [p.name for p in files] == sorted(p.name for p in original.glob("*.tif"))
        for p in files:
            with rasterio.open(p) as a, rasterio.open(original / p.name) as b:
                assert a.transform.almost_equals(b.transform) and a.crs == b.crs
                assert np.array_equal(a.read(), b.read()), p
print("Rebuilt tiles match the supplied snapshot.")
