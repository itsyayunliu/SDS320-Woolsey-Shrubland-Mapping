# Where the code comes from

The lessons below are from Hendrik Wulf's SDS320 course. The numbers in the last column refer to the nine original Woolsey notebooks. The four new files use shorter paths and simple English notes.

| New file | Course example | What changed in this project |
|---|---|---|
| 01 | [L02 Remote sensing data](https://hendrikwulf.github.io/sds320-jb/book/lessons/l02/remote-sensing-data) | Original 02 used geoai.pc_stac_search to find the image. The lesson used a STAC client. The script checks the scene IDs and saves the tiles in one folder. |
| 01 | [L04 Quality and splits](https://hendrikwulf.github.io/sds320-jb/book/lessons/l04/quality-control-and-splits) and [Tiling](https://hendrikwulf.github.io/sds320-jb/book/lessons/l04/tiling-and-image-chips) | WorldCover is already a raster. Original 02 cut the image and label into matching tiles. Original 09 checked the pairs and their locations. |
| 02 | [L07 Binary segmentation](https://hendrikwulf.github.io/sds320-jb/book/lessons/l07/binary-segmentation-workflow) | Original 04 used geoai.train_segmentation_model and geoai.plot_performance_metrics. We changed the batch size, epochs and class weights for this data. |
| 03 | [L07 Architectures and encoders](https://hendrikwulf.github.io/sds320-jb/book/lessons/l07/segmentation-architectures-and-encoders) gives background on the model. | The threshold search and ranking are project work from original 08. The new file reads the same probability bands from one NumPy file. |
| 04 | [L07 Binary segmentation](https://hendrikwulf.github.io/sds320-jb/book/lessons/l07/binary-segmentation-workflow) | Original 09 used geoai.semantic_segmentation with probability_path. The new file uses one function for both tiles and the full map. It keeps the 64-pixel window and 32-pixel overlap. |
| 04 | Project analysis | The pixel counts and boundary rule come from original 09. The tile check compares predictions with the saved maps. |

AI helped write the folder setup, file checks, code that reads saved scores, table exports and map layouts. Some original project code was also written with AI help. These additions are separate from the course examples.

Software links include [GeoAI](https://github.com/opengeos/geoai), [Rasterio](https://rasterio.readthedocs.io/), [PyTorch](https://pytorch.org/) and [Segmentation Models PyTorch](https://github.com/qubvel-org/segmentation_models.pytorch).
