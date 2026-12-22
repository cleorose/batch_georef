# Batch Georeferencing Historic Airphotos

This repository integrates modules from the Magic Georeferencer QGIS plugin with additional code for preparing, processing, and tracking batches of historic airphotos stored in the Borchert Map Library's MHAPO collection. 

## Project Structure
- Notebooks for preparing tracker tables, caculating photo extents, and staging for batch processing are located in the notebooks folder. 
- The scripts in the scripts folder are meant to be run from within the QGIS editor console. One georeferences a single photo (for testing), while the other georeferences batches of photos. 
- Source functions used by both notebooks and scripts are found ing the /src folder. 
- Tables and photos are stored by default in an ignored /data folder within the repo. 

### Data folder file paths

- The data directory is specificed in the data_dir field in config.yml. By default, it is a subfolder named 'data' within the project root. 
- The repository comes with this data folder (batch_georef/data). It contains an 'index' folder containing the workflow tracking tables. All other contents of this folder are gitignored. 
- All input and output paths are resolved relative to the data directory. This happens in the cfg["paths"] dictionary in the load_config function in config.py, which includes **"index": data_dir / "index" / "georef_index.gpkg"**, **"downloads": data_dir / "downloads"**, and **"outputs": data_dir / "georeferenced"**.
- Photo subfolders and output paths are managed by the photo_paths function in config.py.

## Walkthrough
### Getting started

- clone this repo
- install uv 
- use uv sync to recreate the environment
- clone the Magic Georeferencer repo, and specify its project root path (the georefio folder) in the mg_root field in config.yml
- manually download the models (instructions coming soon)
- the tracker table, 

## How it works
### Notebooks for preparation

#### Notebook 01
- Notebook 01_source_index_cleaning is used to clean the original historic airphotos index used to populate MHAPO. This is retrieved as a shapefile from the University of Minnesota's AGOL: https://www.arcgis.com/home/item.html?id=f260e4065a384e7ebee05b23362f380f#overview. 
- It saves a copy of the original with the the row order explicitly preserved in the unique column source_row, airphoto_index_original.gpkg.
- It produces a cleaned table, airphoto_index_cleaned.gpkg, which includes the source_row unique id to be used as a join key, as well as the human-readable id field cty_year_id and some fields documenting cleaning methods. 
- Theoretically, this notebook should only need to be run once per machine. Its outputs are used as inputs for notebook 02 but not beyond that.
- The cleaned version of the table may be provided to the UMN at some point, but until then, this notebook exists to document and reproduce the cleaning process. 

#### Notebook 02
- Notebook 02_georef_index_prep uses the airphoto_index_cleaned table from the previous step and creates primary tracker table, georef_index_blank. 
- This table has all the fields we'll need to use to track our workflow, initialized but empty. Some of the irrelevant fields from the source index are dropped. 
- This table defines the schema for all other tables used in the georeferencing workflow. 

#### Notebook 03

- A batch is selected, using the exploratory cells at the beginning of 02_batch_prep.ipynb if necessary, and the year, county, and scale are specified in config.yml. From this, a batch tracker table is created, and preparation fields are populated. 
- A main tracker table with all photo records, georef_index_main, will incorporate processing results from individual batch trackers to serve as an ongoing master log. 

### Handling ground scale to determine extent

Scales are tried in the following order:
1. The photo's doc_scale value, if available. This was joined to georef_index from airphoto_metadata.csv. If that's Null, then - 
2. Scales that have successfully worked for georeferencing other photographs from the same flight code and/or year, ordered by frequency of success
3. The scales specified in scale_guesses in config.yml

The current candidate scale is kept in a Python variable. The scale field is populated when georeferencing succeeds. 

## Index tracking fields
Fields in the tracker table report the outcome of each photo's matching and georeferencing process, as follows: 
- Field | Meaning
- match_count | Number of feature correspondences the matching model initially identified between the historical photo and reference imagery.
- inlier_count | The number of matches remaining after applying the confidence threshold of 0.20.
- geometric_score | A measure reported by the matcher of how geometrically consistent the matches are.
- distribution_quality | A measure of how well the matches are distributed spatially across the imagery.
- match_seconds | Time spent performing the matching operation.
- gcp_count | Number of ground control points generated from the filtered matches.

## Other stuff 

To clear module cache in QGIS:
import importlib
import src.config
import src.georeferencing

importlib.reload(src.config)
importlib.reload(src.georeferencing)

## Missing image resolution metadata

Ground extent calculations require image dimensions, scanning resolution (DPI), and aerial photograph scale. Some historical aerial photographs lack embedded DPI metadata and therefore cannot be automatically prepared for georeferencing.

For example, in the Carver County 1951 collection, 158 of 273 photographs lack embedded DPI metadata. Of these, 91 have potentially corresponding photographs from an alternative digitization with valid DPI metadata, based on normalized photo identifiers. These potential duplicates have not been verified.

Windows File Explorer may display a default resolution of 96 DPI for images without embedded resolution metadata. This value should not be used to calculate ground extents.

Photographs without sufficient metadata are assigned a failed_prep status and excluded from batch georeferencing. Future improvements may include recovering scanning specifications, reconciling duplicate photographs, or supporting manually supplied DPI values.

## next steps

talk to UMN map library: 
- what folder structure would it be most helpful to have georeferenced photos in? ( county / year, year / county, or year / flight code, etc)
- UTM 15? 

## Future improvements
- add scale guessing 


Remember for our upcoming refactor
When we update georeferencing.py and georef_batch.py, we'll need to:
- Remove all references to reference_source.
- Remove the fetcher argument from process_one_photo().
- Remove the TileFetcher import and initialization.
- Update calls to get_reference_image().
Just remember that the main batch script must ensure the photo geometries are in the configured reference CRS.


georef_status	Meaning
success	Meets quality criteria and produces an output
rejected	Matching completed, but quality or GCP requirements were not met
failed	A technical error prevented completion