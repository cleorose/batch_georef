# Batch Georeferencing Historic Airphotos

This repository integrates modules from the Magic Georeferencer QGIS plugin with additional code for preparing, processing, and tracking batches of historic airphotos stored in the Borchert Map Library's MHAPO collection. 

## Requirements

This workflow was developed and tested on Windows using QGIS 3.44.13
(Solothurn), with QGIS's bundled Python 3.12.13 environment.

The batch workflow requires:

- QGIS
- A local clone of the Magic Georeferencer repository
- Magic Georeferencer's Python dependencies and model weights
- The `georef_index.gpkg` file, which should be in data/index
- Internet access for downloading historical photographs and WMS imagery

The QGIS environment is the primary environment for this workflows.  

The uv environment and Jupyter notebooks are optional and are primarily provided for development, documentation, and reproducibility. They were used to create georef_index by cleaning the historic_airphoto_index feature class. See "Index Preparation" for more details. To use these notebooks, reproduce the uv environment using uv sync --locked.  

The schema of georef_index is documented below, as well as in the notebook 02_georef_index_prep.ipynb.

## Setup

1. Clone this repository. 
2. Clone the Magic Georeferencing repository: https://github.com/FungoBungaloid/georefio
3. Update config.yml with the local path to the cloned Magic Georeferencer repository root.  
4. Install QGIS: https://qgis.org/download/ This workflow was developed with LTR 3.44 (Solothurn).
5. Install Magic Georeferencer's dependencies in the QGIS environment:  
        a. Open OSGeo4W Shell, which should have been installed alongside QGIS.  
        b. Run these commands one at a time:  
                `python -m pip install --user “opencv-python>=4.8.0”`     
                `python -m pip install --user “transformers>=4.30.0”`   
                `python -m pip install --user “huggingface-hub>=0.16.0”`   
                `python -m pip install --user “scipy>=1.9.0”`  
                `python -m pip install --user “torch>=2.0.0"`  
                `python -m pip install --user "torchvision>=0.15.0”`   
        c. Wait for these to complete. PyTorch may take over 5 minutes.  
        d. Restart QGIS.  
6. Download the MatchAnything model weights from Hugging Face. These are cached locally for all future use.  
        a. **Optional**: Set a custom Hugging Face cache location. By default, weights are cached in a %USERPROFILE%\.cache\huggingface directory. To store them elsewhere, open windows cmd prompt and set the HF_HOME environment variable by running `setx HF_HOME "F:\huggingface"` (replace the path with your preferred location). **Restart QGIS**. To check the cache location, run:  
        `from huggingface_hub.constants import HF_HUB_CACHE`  
        `print(HF_HUB_CACHE)`  
        b. Open the QGIS Python console and run the `model_setup.py` script found in the **scripts** folder. (QGIS Plugins menu > Python Console > Show Editor button > Open Script button > browse to script)  
        c. Confirm that the console reports `Model setup completed successfully` and prints the expected model cache location.    
        d. The model only needs to be downloaded once per cache location. The setup script can be rerun to verify the installation.  

## Workflow
1. Open a QGIS project. 
2. Modify **config.yml** in the repository root to configure the current batch. Use subset_query and chunk_size to define which photos to process and how many to attempt each run.
3. Save config.yml. 
4. In QGIS, go to the **Plugins** menu and select **Python Console**.
5. In the console's menu bar, click the **Show Editor** button (looks like a piece of paper and pencil)
6. In this editor's menu bar, click the **Open Script...** button (looks like a yellow folder being opened)
7. Browse to this repository and open **georef_batch.py** from the **scripts** folder. 
8. Click the **Run Script** button (green triangle). QGIS will be unresponsive while the batch is processing, so it's recommended to start with a small chunk size (e.g. less than 5) to test configuration before committing to a larger batch. 
9. GeoTIFFs will be added to the QGIS project as they are produced for examination. The georef_index attribute table contains metrics and logs of workflow outcomes. For help interpreting this table, see the "Schema" section below.   
  
### Viewing reference imagery    
**Optional**: To view the 1991 FSA imagery that this workflow uses as a reference by default, add the MnGeo WMS server:  
a. With QGIS open, press Crtl + Shift + W to open the "Add WMS Layer" dialogue (also found at the Layer > Add Layer menu)
b. Click the **New** button. Enter "MnGeo WMS" as the name and the URL from [MnGeo's documentation](https://mn.gov/mngeo/gis-data-and-maps/web-map-services/mngeo-image-service/technical.jsp), probably https://imageserver.gisdata.mn.gov/cgi-bin/wms?. Click Ok.  
c. With this new connection selected in the top dropdown, click **Connect**.  
d. Browse to the **Statewide** folder and find "doq - 1991 bw USGS". Click **Add**.  
e. This WMS connection can now be fond in the Browser panel on the left of the QGIS interface. 

### For development:
To reload QGIS's cache after making any changes to the modules in src, run the reload_modules.py script in the QGIS console. 

## Data folder structure

- The data directory is specificed in the data_dir field in config.yml. By default, it is a subfolder named 'data' within the project root. 
- This folder is used to store inputs, outputs, and index tables. 
- The repository comes with this data folder (batch_georef/data). It contains an 'index' folder containing the workflow tracking tables. All other contents of this folder are gitignored. 
- All input and output paths are resolved relative to the data directory. This happens in the cfg["paths"] dictionary in the load_config function in config.py, which includes **"index": data_dir / "index" / "georef_index.gpkg"**, **"downloads": data_dir / "downloads"**, and **"outputs": data_dir / "georeferenced"**.
- Photo subfolders and output paths are managed by the photo_paths function in config.py. Currently, georeferenced folders are stored in year /county subfolders. 
- Files are named using their unique cty_year_id value. 


## Schema of georef_index and status field values

| Source | Field | Definition | Type |
| :--- | :--- | :--- | :--- |
| **Unique identifiers** | `source_row` | Stable source identifier that can be used as a join key with the original feature class | INTEGER |
| | `cty_year_id` | Human-readable, filename-safe unique identifier for each photo, based on county, year, and photo_id | TEXT |
| **From source table** | `photo_id` | Original photograph identifier | TEXT |
| | `county` | County name (normalized) | TEXT |
| | `year` | Acquisition year | INTEGER |
| | `flight_code` | Flight or project identifier | TEXT |
| | `url` | Source image URL, hosted by the Borchert Map Library at UMN | TEXT |
| | `geometry` | Estimated original photograph center point, reprojected to NAD83 / UTM zone 15N (EPSG:26915) | POINT |
| **From cleaning** | `county_method` | Method used to populate the county value | TEXT |
| | `duplicate_status` | Duplicate resolution status: unique, preferred, redundant, or unresolved | TEXT |
| **Preparation** | `dpi_x` | Horizontal scanning resolution, retrieved from JPEG metadata | REAL |
| | `dpi_y` | Vertical scanning resolution, retrieved from JPEG metadata | REAL |
| | `width_px` | Image width in pixels, retrieved from JPEG metadata | INTEGER |
| | `height_px` | Image height in pixels, retrieved from JPEG metadata | INTEGER |
| | `doc_scale` | Best initial estimate of photographic scale denominator based on historical documentation | INTEGER |
| | `scale` | Photographic scale denominator used for successful georeferencing | INTEGER |
| | `ground_width` | Estimated ground coverage width in meters, calculated based on the successful or most recently attempted scale | REAL |
| | `ground_height` | Estimated ground coverage height in meters, calculated based on the successful or most recently attempted scale | REAL |
| | `worldfile_json` | Approximate spatial placement derived from an existing world file, if available | TEXT |
| | `prep_status` | Preparation outcome: null, ineligible, processing, prepared, or failed. Only prepared photos will proceed to georeferencing | TEXT |
| | `prep_error` | Most recent preparation error or failure reason | TEXT |
| | `prep_date` | Date and time of most recent preparation attempt | DATETIME |
| **Georeferencing** | `georef_status` | Georeferencing outcome: null, processing, success, rejected, or failed | TEXT |
| | `georef_error` | Most recent georeferencing error or rejection reason | TEXT |
| | `georef_date` | Date and time of most recent georeferencing attempt | DATETIME |
| | `match_count` | Total number of matching points found | INTEGER |
| | `inlier_count` | Number of matching points retained after geometric filtering | INTEGER |
| | `gcp_count` | Number of ground control points generated and placed | INTEGER |
| | `confidence` | Mean match confidence | REAL |
| | `geometric_score` | Geometric consistency between the historical photograph and reference imagery | REAL |
| | `distribution_quality` | Quality of the spatial distribution of matching points throughout the image | REAL |
| | `match_seconds` | Time required to find matching points, in seconds | REAL |
| | `quality_score` | Composite metric representing the overall quality of the georeferencing outcome | REAL |
| | `output_path` | Relative path to the successfully georeferenced output | TEXT |

#### Status field values 
| georef_status value |	Meaning |
| :--- | :--- |
| success | Meets quality criteria and produces an output |
| rejected | Matching completed, but quality or GCP requirements were not met |
| failed | A technical error prevented completion |

## Index preparation

Most users do not need to run the index preparation notebooks.

The repository already includes `georef_index.gpkg`, which serves as the persistent database for selecting photographs and recording preparation and georeferencing results.

Notebooks 01 and 02 document how the source index was cleaned and how the georeferencing index was initialized.

Documented photographic scales (`doc_scale`) were populated through a separate join with historical flight metadata from airphoto_metadata.csv, consolidated from PDFs found on the [MHAPO website](https://www.lib.umn.edu/collections/borchert/aerial-photography-and-remote-sensed-imagery). Reproduction of this join is not yet documented.

### Handling ground scale for successful georeferencing

Knowing the ground scale of a photo is essential for this workflow. This is related to the flight altitude and sensor of the airphoto's acquisition. A known ground scale can be combined with an image's DPI and pixel dimensions to calculate a geographic extent in meters, which can then be combined with known center point coordinates to produce an approximate bounding box. This is used to compare the historic airphoto with the correct area of reference imagery; Magic Geoferencer's matcher then finds candidate matching points, evaluates them, and places GCPs.

Potential future improvement - 
  
We can use the scale_guesses field in config.yml to give a list of candidate scales when no documented scale was populated.  
Scales should be tried in the following order:
1. The photo's doc_scale value, if available. This was joined to georef_index from airphoto_metadata.csv.
2. Scales that have successfully worked for georeferencing other photographs from the same flight code and/or year (ordered by frequency of success?)
3. The scales specified in scale_guesses in config.yml

The current candidate scale is kept in a Python variable. The scale field is populated when georeferencing succeeds. 

## Missing image resolution metadata

Ground extent calculations require image dimensions, scanning resolution (DPI), and aerial photograph scale. Some historical aerial photographs lack embedded DPI metadata and therefore cannot be automatically prepared for georeferencing.

For example, in the Carver County 1951 collection, 158 of 273 photographs lack embedded DPI metadata. Of these, 91 have potentially corresponding photographs from an alternative digitization with valid DPI metadata, based on normalized photo identifiers. These potential duplicates have not been verified.

Windows File Explorer may display a default resolution of 96 DPI for images without embedded resolution metadata. This value should not be used to calculate ground extents.

Photographs without sufficient metadata are assigned a failed_prep status and excluded from batch georeferencing. Future improvements may include recovering scanning specifications, reconciling duplicate photographs, or supporting manually supplied DPI values.
