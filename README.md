# Batch Georeferencing Historic Airphotos

This repository integrates modules from the Magic Georeferencer QGIS plugin with additional code for preparing, processing, and tracking batches of historic airphotos stored in the Borchert Map Library's MHAPO collection. 

## Project Structure
- Notebooks for preparing tracker tables, caculating photo extents, and staging for batch processing are located in the notebooks folder. 
- The scripts in the scripts folder are meant to be run from within the QGIS editor console. One georeferences a single photo (for testing), while the other georeferences batches of photos. 
- Source functions used by both notebooks and scripts are found ing the /src folder. 
- Tables and photos are stored by default in an ignored /data folder within the repo. 

## Getting Started

- clone the repo
- install uv 
- use uv sync to recreate the environment
- the empty folder historic_airphoto_index should exist in the data folder. Get a copy of either the original historic airphoto index from the University of Minnesota's ArcGIS Online

## Workflow Overview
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

## Tracker fields
Fields in the tracker table report the outcome of each photo's matching and georeferencing process, as follows: 
- Field | Meaning
- match_count | Number of feature correspondences the matching model initially identified between the historical photo and reference imagery.
- inlier_count | The number of matches remaining after applying the confidence threshold of 0.20.
- geometric_score | A measure reported by the matcher of how geometrically consistent the matches are.
- distribution_quality | A measure of how well the matches are distributed spatially across the imagery.
- match_seconds | Time spent performing the matching operation.
- gcp_count | Number of ground control points generated from the filtered matches.

## Usage guide

More instructions coming soon.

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
- 