# --- Imports and Configuration ---

import sys

from pathlib import Path
import geopandas as gpd

# for suppressing Magic Georeferencer's internal debugging statements
from contextlib import redirect_stdout
from io import StringIO

from qgis.core import (
    QgsVectorLayer,
    QgsCoordinateReferenceSystem,
    QgsUnitTypes,
)
from qgis.PyQt.QtCore import QDateTime
from qgis.utils import iface

# Locate repository root for execution in QGIS Python console.
PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Load config
from src.config import load_config, photo_paths
cfg = load_config()

# Make Magic Georeferencer importable
MG_ROOT = cfg["paths"]["mg_root"]

if str(MG_ROOT) not in sys.path:
    sys.path.insert(0, str(MG_ROOT))

if MG_ROOT is None or not MG_ROOT.is_dir():
    raise FileNotFoundError(
        f"Invalid Magic Georeferencer directory: {MG_ROOT}"
    )

# Import Magic Georeferencer modules
from magic_georeferencer.core.gcp_generator import GCPGenerator
from magic_georeferencer.core.georeferencer import Georeferencer

# Import other project functions
from src.prep import prepare_photo
from src.index import (
    select_photo_ids,
    update_georef_index,
)
from src.georeferencing import (
    initialize_matcher,
    georeference_photo,
)

# Path to georeferencing index
INDEX_PATH = cfg["paths"]["index"]

if not INDEX_PATH.is_file():
    raise FileNotFoundError(INDEX_PATH)

# --- Photograph selection ---

# select eligible photos (cty_year_id) using SQL expression 
# with where clause from config.yml
photo_ids = select_photo_ids(cfg)

print(f"Selected photographs: {len(photo_ids):,}")

if not photo_ids:
    raise ValueError("No eligible photographs found.")

# Load georef_index
index_gdf = gpd.read_file(INDEX_PATH, layer="photos")

# Confirm unique identifiers
if not index_gdf["cty_year_id"].is_unique:
    raise ValueError("Duplicate cty_year_id values in index.")

# Retrieve selected records in SQL selection order.
batch_gdf = (
    index_gdf
    .set_index("cty_year_id", drop=False)
    .loc[photo_ids]
    .copy()
)

print(f"Configured chunk size: {cfg['chunk_size']}")
print(f"Photos to be attempted this run: {len(batch_gdf):,}")
# possibly add count of total photos found by filter

# --- CRS validation ---

reference_crs = QgsCoordinateReferenceSystem(
    cfg["matching"]["wms"]["reference_crs"]
)

target_crs = QgsCoordinateReferenceSystem(
    cfg["georeferencing"]["target_crs"]
)

if not reference_crs.isValid() or not target_crs.isValid():
    raise ValueError("Invalid configured CRS.")

if reference_crs != target_crs:
    raise ValueError("Reference and target CRSs must match.")

if (
    reference_crs.isGeographic()
    or reference_crs.mapUnits() != QgsUnitTypes.DistanceMeters
):
    raise ValueError("Reference CRS must use projected meters.")

if batch_gdf.crs is None:
    raise ValueError("georef_index has no defined CRS.")

# Reproject selected photographs in memory if necessary.
batch_gdf = batch_gdf.to_crs(reference_crs.authid())

print("Processing CRS:", reference_crs.authid())

# --- Initialize georef_index layer (once) ---

index_layer = QgsVectorLayer(
    f"{INDEX_PATH}|layername=photos",
    "georef_index",
    "ogr",
)

if not index_layer.isValid():
    raise RuntimeError("Could not open georef_index.")

# --- Initialize processing objects (once) ---

# generator = GCPGenerator()
# georeferencer = Georeferencer(iface=iface)
# matcher = initialize_matcher()

# --- Initialize batch counters ---

attempted = 0
prep_failed = 0
rejected = 0
failed = 0
succeeded = 0
# will we still be able to report failures? 

# -----
# Batch processing loop
# -----

for _, photo in batch_gdf.iterrows():

    attempted += 1

    photo_id = photo["cty_year_id"]
    paths = photo_paths(photo, cfg) # get photo paths using function from config.py

    # Use documented scale for initial implementation.
    # TODO: Add candidate scale selection and retry logic.
    candidate_scale = int(photo["doc_scale"])

    print(f"\n{'=' * 60}")
    print(f"Photo {attempted} of {len(batch_gdf)}")
    print(f"Photograph: {photo_id}")
    print(f"Documented scale: 1:{candidate_scale:,}")

    # ---- Preparation ----

    # download photos and calculate extents
    prep_result = prepare_photo(
        url=photo["url"],
        jpeg_path=paths["jpeg"],
        scale=candidate_scale,
        timeout=cfg["download_timeout"],
    )

    # set prep date
    prep_date = QDateTime.currentDateTimeUtc()
    prep_result["prep_date"] = prep_date

    # record preparation results in georef_index
    update_georef_index(
        index_layer,
        photo_id,
        prep_result,
    )

    # Skip georeferencing if preparation failed.
    if prep_result["prep_status"] != "prepared":
        prep_failed += 1
        print(f"Preparation failed: {prep_result['prep_error']}")
        continue

    print("Preparation successful.")
    print(
        f"Estimated ground dimensions: "
        f"{prep_result['ground_width']:,.1f} x "
        f"{prep_result['ground_height']:,.1f} m"
    )

    # Update the in-memory photo record for georeferencing.
    photo = photo.copy()

    photo["ground_width"] = prep_result["ground_width"]
    photo["ground_height"] = prep_result["ground_height"]

    # --- georeferencing ---
    # Skip photographs that weren't successfully prepared OR have already been successfully georeferenced
    if photo["prep_status"] != "prepared":
        skipped += 1
        continue

    output_path = paths["geotiff"]
    if photo["georef_status"] == "success":
        if output_path.is_file():
            skipped += 1
            continue

# for _, photo in tracker.iterrows():
#     photo_id = str(photo["cty_year_id"])
#     paths = photo_paths(photo, cfg)

#     jpeg_path = paths["jpeg"]
#     output_path = paths["geotiff"]

#     # Skip photographs that weren't successfully prepared OR have already been successfully georeferenced
#     if photo["prep_status"] != "prepared":
#         skipped += 1
#         continue

#     if photo["georef_status"] == "success":
#         if output_path.is_file():
#             skipped += 1
#             continue

#     # Stop after attempting the configured number of photographs.
#     if chunk_size is not None and attempted >= chunk_size:
#         print(f"Reached processing limit: {chunk_size}")
#         break

#     attempted += 1

#     print(f"\n{'=' * 60}")
#     print(f"Processing {photo_id}")

#     try:
#         # suppresses excess debugging
#         # but save it to a variable for future use
#         debug_output = StringIO()

#         with redirect_stdout(StringIO()):
#             metrics = process_one_photo(
#                 photo=photo,
#                 jpeg_path=jpeg_path,
#                 output_path=output_path,
#                 matcher=matcher,
#                 fetcher=fetcher,
#                 generator=generator,
#                 georeferencer=georeferencer,
#                 cfg=cfg,
#             )

#         # print just the useful metrics
#         print(
#             f"Matches: {metrics['match_count']} | "
#             f"GCPs: {metrics['gcp_count']} | "
#             f"Confidence: {metrics['confidence']:.3f} | "
#             f"Matching time: {metrics['match_seconds']:.1f}s"
#         )        

#         # Update matching metrics.
#         tracker_metrics = metrics

#         update_match_metrics(
#             TRACKER_PATH,
#             photo_id,
#             tracker_metrics,
#         )

#         update_georef_status(
#             TRACKER_PATH,
#             photo_id,
#             status="success",
#         )

#         succeeded += 1
#         print(f"SUCCESS: {photo_id}")

#     except Exception as exc:
#         failed += 1
#         print(f"FAILED: {photo_id}: {exc}")

#         failures.append({
#             "photo_id": photo_id,
#             "error": str(exc),
#         })

#         try:
#             update_georef_status(
#                 TRACKER_PATH,
#                 photo_id,
#                 status="failed",
#                 error=str(exc),
#             )
#         except Exception as tracking_exc:
#             print(f"Could not record failure: {tracking_exc}")

# print(f"\n{'=' * 60}")
# print("BATCH COMPLETE")
# print(f"Batch:     {cfg['batch_name']}")
# print(f"Attempted: {attempted}")
# print(f"Succeeded: {succeeded}")
# print(f"Skipped:   {skipped}")
# print(f"Failed:    {failed}")

# if attempted > 0:
#     print(f"Success rate: {succeeded / attempted:.1%}")

# if failures:
#     print(f"\n{'-' * 60}")
#     print("FAILURE REPORT")

#     for failure in failures:
#         print(f"\nPhoto: {failure['photo_id']}")
#         print(f"Error: {failure['error']}")

# print(f"\n{'=' * 60}")