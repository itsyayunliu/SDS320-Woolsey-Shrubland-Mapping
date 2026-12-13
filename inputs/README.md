# Data for the Woolsey Fire project

The project uses a 10 m grid in WGS 84 / UTM zone 11N (EPSG:32611). Each pixel covers 100 m². The original download date was not recorded. The online data used to build the tiles were checked again on 13 December 2026.

## Sources and preparation

### Sentinel-2 imagery

The [Sentinel-2 Level-2A image](https://planetarycomputer.microsoft.com/dataset/sentinel-2-l2a) was acquired on 10 October 2021 and accessed through Microsoft Planetary Computer.

- Scene ID: `S2A_MSIL2A_20211010T183311_R027_T11SLT_20211011T052735`
- RGB bands: B04 (red), B03 (green) and B02 (blue)
- Colour scaling: The 2nd and 98th percentiles from the first 14 training tiles set the lower and upper limits.

Contains modified Copernicus Sentinel data (2021).

### ESA WorldCover

[ESA WorldCover 2021 v200](https://esa-worldcover.org/en/data-access) supplied the reference labels through [Microsoft Planetary Computer](https://planetarycomputer.microsoft.com/dataset/esa-worldcover). The source tile was `ESA_WorldCover_10m_2021_v200_N33W120`. Class 20 was coded as shrubland (1) and all other valid classes as non-shrubland (0).

[Zanaga et al. (2022)](https://doi.org/10.5281/zenodo.7254221). © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

### Fire perimeter

The study boundary comes from the [CAL FIRE 2018 fire perimeters](https://services3.arcgis.com/CSK2qijkklTsqQyF/ArcGIS/rest/services/CaliforniaFirePerimeters2018/FeatureServer/6). The selected fire was `WOOLSEY` in 2018. The valid-data mask excludes 1,793 pixels inside the perimeter.

## Image and label tiles

Each folder contains matching `images/` and `labels/` subfolders.

| Folder | Tile pairs | Purpose |
|---|---:|---|
| `tiles/train/` | 51 | Training pool for M1, including the internal validation split |
| `tiles/val/` | 5 | Model and threshold selection |
| `tiles/test/` | 7 | Evaluation on the test strip |

File names containing `west` identify the additional western training area. A separate grid check in the original Notebook 09 found 53 label differences across 28,672 test pixels. The reported test scores use the original tile labels.

## Full-area rasters

| File | Contents |
|---|---|
| `woolsey_rgb_10m.tif` | Sentinel-2 RGB image |
| `woolsey_worldcover_binary.tif` | Binary WorldCover reference map |
| `woolsey_valid_mask.tif` | Pixels included in the area calculation |
| `woolsey_shrubland_probability.tif` | Saved shrubland scores for the full image |

The final map in `outputs/shrubland.tif` uses 0 for non-shrubland, 1 for shrubland and 255 for missing data.

## Saved model and experiment records

- `best_model.pth` and `training_history.pth` come from `woolsey_unet_expanded` (M1, original run ID `2`).
- `probabilities.npz` stores validation scores from band 2 in tile-name order. Each key identifies a training run and a prediction window size.
- `test_probabilities.npy` stores the test scores used to check new predictions.
- `all_threshold_results.csv`, `final_model_selection.json`, `prediction_config.json` and `original_environment.json` document the original experiments. Some records retain earlier folder names. The notebooks use the current project structure.

## Rebuilding the tiles

Notebook 01 reads the supplied tiles by default. Setting `REBUILD = True` runs [rebuild_tiles.py](../scripts/rebuild_tiles.py) and requires internet access. The script compares file names, grid alignment, coordinate systems and pixel values with the supplied tiles. Keep `tiles/` in place during this check.

Check the terms of each data source before sharing the input data or model online.
