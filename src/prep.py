from pathlib import Path
import requests
from PIL import Image
import math
from numbers import Real
import geopandas as gpd

def validate_jpeg(image_path):
    """Check that a file is a recognizable JPEG."""

    with Image.open(image_path) as img:
        if img.format != "JPEG":
            raise ValueError(f"File is not a JPEG: {image_path}")

        img.verify()

def download_photo(url, output_path, timeout=60):
    """Download a JPEG, skipping existing valid files."""

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Reuse an existing valid download.
    if output_path.is_file():
        try:
            validate_jpeg(output_path)
            return output_path
        except (OSError, ValueError):
            pass

    temp_path = output_path.with_suffix(".part")

    try:
        with requests.get(
            url, stream=True, timeout=timeout
        ) as response:
            response.raise_for_status()

            with open(temp_path, "wb") as f:
                for chunk in response.iter_content(
                    chunk_size=1024 * 1024
                ):
                    if chunk:
                        f.write(chunk)

        # Validate newly downloaded JPEG
        validate_jpeg(temp_path)
 
        temp_path.replace(output_path)

    finally:
        temp_path.unlink(missing_ok=True)

    return output_path


def get_image_metadata(image_path):
    """Read image dimensions and horizontal and vertical DPI."""

    with Image.open(image_path) as img:
        width_px, height_px = img.size
        dpi = img.info.get("dpi")

    return {
        "width_px": width_px,
        "height_px": height_px,
        "dpi_x": dpi[0] if dpi else None,
        "dpi_y": dpi[1] if dpi else None,
    }

def validate_image_metadata(metadata):
    """Ensure image dimensions and DPI are positive and finite."""

    for field in ["width_px", "height_px", "dpi_x", "dpi_y"]:
        value = metadata[field]

        if value is None:
            raise ValueError(f"Missing image metadata: {field}")

        try:
            value = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"Invalid image metadata: {field}")

        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"Invalid image metadata: {field}") 

def calculate_ground_extent(pixels, dpi, scale):
    """Calculate approximate ground width OR height in meters."""

    try:
        pixels = float(pixels)
        dpi = float(dpi)
        scale = float(scale)
    except (TypeError, ValueError):
        raise ValueError(
            "Width, DPI, and scale must be numeric."
        )

    if not all(
        math.isfinite(v) and v > 0
        for v in (pixels, dpi, scale)
    ):
        raise ValueError(
            "Width, DPI, and scale must be positive numbers."
        )
    
    # inches to meters 
    return (pixels / dpi) * 0.0254 * scale


def calculate_photo_extent(metadata, scale):
    """Calculate estimated photograph ground dimensions in meters."""

    return {
        "ground_width": calculate_ground_extent(
            pixels=metadata["width_px"],
            dpi=metadata["dpi_x"],
            scale=scale,
        ),
        "ground_height": calculate_ground_extent(
            pixels=metadata["height_px"],
            dpi=metadata["dpi_y"],
            scale=scale,
        ),
    }

# WRAPPER FUNCTION
def prepare_photo(url, jpeg_path, scale, timeout=60):
    """Download and prepare one photograph using a supplied scale.

    Returns preparation results using master index field names.
    Does not modify the master index.
    """

    result = {
        "width_px": None,
        "height_px": None,
        "dpi_x": None,
        "dpi_y": None,
        "ground_width": None,
        "ground_height": None,
        "prep_status": None,
        "prep_error": None,
    }

    try:
        # Download or retrieve cached photograph.
        download_photo(url, jpeg_path, timeout=timeout)

        # Extract and validate metadata.
        metadata = get_image_metadata(jpeg_path)
        result.update(metadata)
        validate_image_metadata(metadata)

        # Calculate estimated ground coverage.
        result.update(calculate_photo_extent(metadata, scale))

        result["prep_status"] = "prepared"

    except Exception as exc:
        result["prep_status"] = "failed"
        result["prep_error"] = f"{type(exc).__name__}: {exc}"

    return result


# ----------------------------
# RETIRED

def ground_to_mercator_extent(ground_extent_m, latitude):
    """Convert approximate ground extent to EPSG:3857 coordinate extent."""

    try:
        latitude = float(latitude)
    except (TypeError, ValueError):
        raise ValueError("Latitude must be numeric.")

    if not math.isfinite(latitude) or not -85 < latitude < 85:
        raise ValueError("Latitude is outside the supported range.")

    return ground_extent_m / math.cos(math.radians(latitude))


def update_tracker(tracker_path, results_df, layer="photos"):
    """Update successfully prepared photos in a tracker GeoPackage."""

    if results_df.empty:
        return 0

    tracker = gpd.read_file(tracker_path, layer=layer)

    # Verify that cty_year_id uniquely identifies each record
    if not tracker["cty_year_id"].is_unique:
        raise ValueError("Duplicate cty_year_id values in tracker")

    if not results_df["cty_year_id"].is_unique:
        raise ValueError("Duplicate cty_year_id values in results")

    # Use cty_year_id to match results to existing tracker records.
    updates = results_df.set_index("cty_year_id")
    matched = tracker["cty_year_id"].isin(updates.index)

    if matched.sum() != len(results_df):
        raise ValueError("Some results have no matching tracker record")

    # Copy preparation metadata from results into matching tracker rows.
    for column in [
        "width_px",
        "height_px",
        "dpi_x",
        "dpi_y",
        "ground_width",
        "ground_height",
        "wm_width",
        "wm_height",
        "date_prepared",
    ]:
        values = tracker["cty_year_id"].map(updates[column])
        tracker.loc[matched, column] = values.loc[matched]

    # Set status according to whether preparation succeeded or failed.
    errors = tracker["cty_year_id"].map(updates["error"])

    succeeded = matched & errors.isna()
    failed = matched & errors.notna()

    tracker.loc[succeeded, "status"] = "prepared"
    tracker.loc[failed, "status"] = "failed_prep"

    # Save error messages in the tracker for troubleshooting.
    tracker.loc[matched, "error"] = errors.loc[matched]

    # Save tracker
    tracker.to_file(
        tracker_path,
        layer=layer,
        driver="GPKG",
    )

    return int(matched.sum())