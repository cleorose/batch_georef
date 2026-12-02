# Batch Georeferencing Historic Airphotos

This repository integrates modules from the Magic Georeferencer QGIS plugin with additional code for preparing, processing, and tracking batches of historic airphotos stored in the Borchert Map Library's MHAPO collection. 

## Project structure
Notebooks for preparing tracker tables, caculating photo extents, and staging for batch processing are located in the notebooks folder. 
The scripts in the scripts folder are meant to be run from within the QGIS editor console. One georeferences a single photo (for testing), while the other georeferences batches of photos. 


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