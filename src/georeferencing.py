import math
import numpy as np
from PIL import Image

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsFeatureRequest,
    QgsExpression,
    NULL,
)

from magic_georeferencer.core.model_manager import ModelManager
from magic_georeferencer.core.matcher import Matcher

from src.fetch_imagery import get_reference_image

def meets_success_criteria(metrics, cfg):
    """Check whether the selected metric meets the success threshold."""

    field = cfg["success_field"]
    threshold = cfg["success_threshold"]

    value = metrics.get(field)

    return (
        value is not None
        and math.isfinite(float(value))
        and float(value) >= threshold
    )

def load_photo_image(image_path):
    """Load an existing historical JPEG as an RGB NumPy array."""

    if not image_path.is_file():
        raise FileNotFoundError(image_path)

    with Image.open(image_path) as img:
        image = np.array(img.convert("RGB"))

    return image

def initialize_matcher():
    """Load the matching model and return a ready-to-use Matcher."""

    model_manager = ModelManager()

    print("Model weights available:", model_manager.weights_exist())
    print("Device info:", model_manager.get_device_info())

    success, message = model_manager.load_model()
    print(message)

    if not success:
        raise RuntimeError(message)

    matcher = Matcher(model_manager)

    print("Matcher initialized successfully")
    print("Matching configuration:", matcher.config)

    return matcher

# WRAPPER FUNCTION
def georeference_photo(
    photo,
    jpeg_path,
    output_path,
    matcher,
    generator,
    georeferencer,
    cfg,
):
    """Georeference one prepared historical photograph.

    Returns processing metrics and status using georef_index field names.
    Does not update georef_index.
    """

    photo_id = photo["cty_year_id"]

    print(f"\nProcessing: {photo_id}")

    result = {
        "match_count": None,
        "inlier_count": None,
        "gcp_count": None,
        "confidence": None,
        "geometric_score": None,
        "distribution_quality": None,
        "match_seconds": None,
        "georef_status": None,
        "georef_error": None,
    }

    try:
        # 1. Load historical photograph.
        image_src = load_photo_image(jpeg_path)

        print(f"Historical image: {image_src.shape}")

        # 2. Retrieve reference imagery.
        image_ref, ref_extent, ref_crs = get_reference_image(
            photo,
            cfg["matching"],
        )

        print(f"Reference image: {image_ref.shape}")
        print(f"Reference extent: {ref_extent.toString()}")
        print(f"Reference CRS: {ref_crs.authid()}")

        target_crs = QgsCoordinateReferenceSystem(
            cfg["georeferencing"]["target_crs"]
        )

        if ref_crs != target_crs:
            raise ValueError(
                "Reference and target CRSs must match."
            )

        # 3. Match historical and reference imagery.
        match_result = matcher.match_single_scale(
            image_src,
            image_ref,
            size=cfg["matching"]["match_size"],
        )

        print("\nMATCHING RESULTS")
        print("Matches:", match_result.num_matches())
        print("Geometric score:", match_result.geometric_score)
        print("Distribution quality:", match_result.distribution_quality)
        print("Processing time:", match_result.processing_time)
        print(
            "Homography found:",
            match_result.transform_matrix is not None,
        )

        # Record available matching metrics.
        result.update({
            "match_count": int(match_result.num_matches()),
            "geometric_score": match_result.geometric_score,
            "distribution_quality": match_result.distribution_quality,
            "match_seconds": match_result.processing_time,
        })

        if result["match_count"] == 0:
            result["inlier_count"] = 0
            result["gcp_count"] = 0
            result["georef_status"] = "rejected"
            result["georef_error"] = "No matching points found."
            return result

        result["confidence"] = match_result.mean_confidence()
        print("Mean confidence:", result["confidence"])

        # 4. Filter matches.
        filtered_result = matcher.filter_matches(
            match_result,
            confidence_threshold=cfg["matching"]["confidence_threshold"],
        )

        result["inlier_count"] = int(filtered_result.num_matches())

        print("Filtered matches:", result["inlier_count"])

        min_gcps = cfg["matching"]["min_gcps"]

        if result["inlier_count"] < min_gcps:
            result["georef_status"] = "rejected"
            result["georef_error"] = "Insufficient filtered matches."
            return result

        # 5. Generate GCPs.
        gcps = generator.matches_to_gcps(
            match_result=filtered_result,
            ref_extent=ref_extent,
            ref_crs=ref_crs,        
            ref_image_size=(image_ref.shape[1], image_ref.shape[0]),
            src_image_size=(image_src.shape[1], image_src.shape[0]),
            downsample_factor=1.0,
        )

        result["gcp_count"] = len(gcps)

        print("Generated GCPs:", len(gcps))

        if result["gcp_count"] < min_gcps:
            result["georef_status"] = "rejected"
            result["georef_error"] = (
                f"Insufficient GCPs: {result['gcp_count']}"
            )
            return result

        print("First GCP:", gcps[0])

        # 6 Evaluate configurable success criteria.
        if not meets_success_criteria(result, cfg):
            field = cfg["success_field"]
            threshold = cfg["success_threshold"]

            result["georef_status"] = "rejected"
            result["georef_error"] = (
                f"{field} ({result[field]}) did not meet "
                f"the success threshold ({threshold})."
            )
            return result
        
        # 7. Georeference photograph.
        output_path.parent.mkdir(parents=True, exist_ok=True)

        success, message = georeferencer.georeference_image(
            source_image_path=jpeg_path,
            gcps=gcps,
            output_path=output_path,
            target_crs=target_crs,
            transform_type=cfg["georeferencing"]["transform"],
            resampling=cfg["georeferencing"]["resampling"],
            compression=cfg["georeferencing"]["compression"],
        )

        if not success:
            raise RuntimeError(
                f"Georeferencing failed for {photo_id}: {message}"
            )

        # Confirm that an output file was created.
        if not output_path.is_file() or output_path.stat().st_size == 0:
            raise RuntimeError("Georeferenced output is missing or empty.")

        result["georef_status"] = "success"
        print(message)

    except Exception as exc:
        result["georef_status"] = "failed"
        result["georef_error"] = f"{type(exc).__name__}: {exc}"

    finally:
        print("Outcome:", result['georef_status'])

        if result["georef_error"]:
            print(f"Reason: {result['georef_error']}")
    
    return result

def update_georef_index(layer, cty_year_id, values):
    """Update processing attributes for one photograph in georef_index.

    Parameters:
        layer: QgsVectorLayer representing georef_index.
        cty_year_id: Unique photograph identifier.
        values: Dictionary of field names and values to update.
    """

    if not layer.isValid():
        raise RuntimeError("Could not open georef_index.")

    if layer.isEditable():
        raise RuntimeError("georef_index is already being edited.")

    # Confirm that all requested fields exist.
    missing_fields = set(values) - set(layer.fields().names())

    if missing_fields:
        raise ValueError(f"Unknown index fields: {missing_fields}")

    # Retrieve the photograph by its unique identifier.
    expression = QgsExpression.createFieldEqualityExpression(
        "cty_year_id",
        str(cty_year_id),
    )

    request = QgsFeatureRequest().setFilterExpression(expression)

    matches = list(layer.getFeatures(request))

    if len(matches) != 1:
        raise ValueError(
            f"Expected one record for {cty_year_id}, "
            f"found {len(matches)}."
        )

    feature = matches[0]

    # Construct attribute updates.
    updates = {}

    for name, value in values.items():

        # Convert NumPy scalars to native Python values.
        if isinstance(value, np.generic):
            value = value.item()

        # Convert missing or non-finite values to database NULL.
        if value is None:
            value = NULL
        elif isinstance(value, float) and not math.isfinite(value):
            value = NULL

        field_index = layer.fields().indexFromName(name)
        updates[field_index] = value

    # Apply and save attribute changes.
    if not layer.startEditing():
        raise RuntimeError("Could not start editing georef_index.")

    try:
        if not layer.changeAttributeValues(feature.id(), updates):
            raise RuntimeError(f"Could not update {cty_year_id}.")

        if not layer.commitChanges():
            raise RuntimeError(
                f"Could not save changes: {layer.commitErrors()}"
            )

    except Exception:
        if layer.isEditable():
            layer.rollBack()

        raise

    print(f"Updated georef_index: {cty_year_id}")