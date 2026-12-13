# Mapping shrubland in the Woolsey Fire area

How well can a U-Net identify shrubland in the Woolsey Fire area of Southern California using Sentinel-2 RGB imagery?

The model predictions are compared with ESA WorldCover 2021. The analysis uses a single image from 10 October 2021, so it cannot show how vegetation changed after the fire.

## Download the data and trained model

The input data and trained U-Net model are available through GitHub Releases.

**[Download Woolsey_inputs.zip (131 MB)](https://github.com/itsyayunliu/SDS320-Woolsey-Shrubland-Mapping/releases/download/v1.0.0/Woolsey_inputs.zip)**

1. Download and extract the repository using Code → Download ZIP.
2. Download and extract `Woolsey_inputs.zip` using the link above.
3. Copy the contents of the extracted `inputs` folder into the existing `inputs` folder in the repository.
4. Check that `inputs/best_model.pth` and `inputs/tiles/` are present before running the notebooks.

Data sources and processing details are available in [inputs/README.md](inputs/README.md).

## Setup

Open a terminal in the project folder containing `environment.yml`. An existing SDS320 environment with GeoAI 0.43.0 may also work. To create a new Conda environment, run the following commands.

```bash
conda env create -f environment.yml
conda activate woolsey
python -m ipykernel install --user --name woolsey --display-name "Python (Woolsey)"
jupyter lab
```

Alternatively, activate a clean Python 3.12 virtual environment, run `python -m pip install -r requirements.txt` and start JupyterLab with `jupyter lab`. Installation requires internet access. The original experiments ran on macOS. The revised notebooks were also checked on a Linux CPU. Package versions may vary by platform.

## Running the notebooks

Open the files in `notebooks/` in the order below. Select **Python (Woolsey)** for the Conda setup or the kernel for the chosen environment. Restart the kernel and run all cells in each notebook. Leave the optional settings at `False` for the first run.

| Notebook | Main task | Main files written to `outputs/` |
|---|---|---|
| [01 Data preparation](notebooks/01_data_preparation.ipynb) | Check 63 image–mask pairs and test for overlap between the three groups. | `inventory.csv`, `01_split.png` |
| [02 Model training](notebooks/02_model_training.ipynb) | Check the saved model and plot the training history. | `history.csv`, `02_history.png` |
| [03 Model selection](notebooks/03_model_selection.ipynb) | Compare six models, two window sizes and 91 thresholds using saved validation scores. | `thresholds.csv`, `ranking.csv`, `selection.json`, `03_selection.png` |
| [04 Evaluation and mapping](notebooks/04_evaluation_and_mapping.ipynb) | Predict shrubland on the validation and test tiles, then compare the full map with WorldCover. | `spatial_metrics.csv`, `test_tiles.csv`, `boundary.csv`, `coverage.csv`, `shrubland.tif`, `04_test.png`, `05_mapping.png` |

**Run 03 before 04.** Notebook 04 reads `outputs/selection.json`. Repeating a run replaces files with the same names in `outputs/` and leaves `inputs/` unchanged. See [Data sources and files](inputs/README.md) for details.

## Expected results

- **Training.** The saved model reached its highest internal validation IoU at epoch 8. The default run uses the saved weights and does not repeat training.
- **Model selection.** Notebook 03 checks all 1,092 combinations against the original counts. M1 (original run ID `2`) achieved the highest shrubland IoU of 0.3304 on five validation tiles, using a 64 × 64 pixel window and a threshold of 0.45.
- **Testing.** Notebook 04 generates new predictions for five validation tiles and seven test tiles. A value of zero in `changed` means the new and saved predictions agree at every pixel. The expected test IoU is 0.2367. The test tiles form a narrow strip examined in an earlier experiment, which limits the independence and geographic scope of the test.
- **Full map.** Applying the selected threshold to the saved probability map gives 23.39% shrubland cover, compared with 20.01% in WorldCover. The full area includes training tiles. These percentages describe the two maps. WorldCover may also contain classification errors.

## Optional steps

| Notebook | Setting | Effect |
|---|---|---|
| 01 | `REBUILD = True` | Runs [rebuild_tiles.py](scripts/rebuild_tiles.py) using Microsoft Planetary Computer and CAL FIRE. The script writes tiles to `outputs/rebuilt/` and checks them against `inputs/tiles/`. Keep the original tiles for this check. The full-area rasters are supplied separately. |
| 02 | `RETRAIN = True` | Trains a new model in a separate folder and may download ImageNet weights. Later notebooks still use the original results. A new model requires a separate validation and threshold check. Only the selected model weights are included. |
| 04 | `RUN_FULL_INFERENCE = True` | Runs GeoAI on the full image and compares the resulting classes with the saved map. This can take several minutes on a CPU. The full map and the test tiles use different prediction windows. |

## Code sources and AI use

[Code sources](SOURCES.md) lists the SDS320 lessons and project-specific changes. ChatGPT(OpenAI) assisted with planning, debugging, writing and result checks. Drafting, structuring and formatting README and SOURCES and the data documentation. Supporting result interpretation and report writing.
