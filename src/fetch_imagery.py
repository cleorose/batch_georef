from io import BytesIO
import math

import numpy as np
import requests
from PIL import Image, UnidentifiedImageError

from qgis.core import (
    QgsRectangle,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsPointXY,
    QgsProject,
)


def calculate_reference_extent(photo, reference_crs):
    """Calculate approx geographic extent of the target photo in the reference CRS."""

    crs = QgsCoordinateReferenceSystem(reference_crs)

    center = QgsPointXY(
        photo.geometry.x,
        photo.geometry.y,
    )

    if reference_crs == "EPSG:3857":
        width = float(photo["wm_width"])
        height = float(photo["wm_height"])

    elif reference_crs == "EPSG:26915":
        transform = QgsCoordinateTransform(
            QgsCoordinateReferenceSystem("EPSG:3857"),
            crs,
            QgsProject.instance(),
        )

        center = transform.transform(center)

        width = float(photo["ground_width"])
        height = float(photo["ground_height"])

    else:
        raise ValueError(
            f"Unsupported reference CRS: {reference_crs}"
        )

    if not all(
        math.isfinite(v) and v > 0
        for v in (width, height)
    ):
        raise ValueError("Invalid reference extent dimensions")

    return QgsRectangle(
        center.x() - width / 2,
        center.y() - height / 2,
        center.x() + width / 2,
        center.y() + height / 2,
    )

def calculate_reference_size(extent, target_size):
    """Calculate image dimensions (pixels) preserving extent aspect ratio.
    These will be used in the HTTP request to the WMS server."""

    width = extent.width()
    height = extent.height()

    scale = target_size / max(width, height)

    return (
        max(1, round(width * scale)),
        max(1, round(height * scale)),
    )

def fetch_wms_image(extent, wms_cfg, target_size):
    """Retrieve an RGB reference image using a WMS GetMap request."""

    width, height = calculate_reference_size(
        extent,
        target_size,
    )

    bbox = (
        extent.xMinimum(),
        extent.yMinimum(),
        extent.xMaximum(),
        extent.yMaximum(),
    )

    version = wms_cfg.get("version", "1.1.1")

    if version not in ("1.1.1", "1.3.0"):
        raise ValueError(f"Unsupported WMS version: {version}")

    crs_parameter = (
        "SRS" if version == "1.1.1" else "CRS"
    )

    params = {
        "SERVICE": "WMS",
        "VERSION": version,
        "REQUEST": "GetMap",
        "LAYERS": wms_cfg["layer"],
        "STYLES": "",
        crs_parameter: wms_cfg["reference_crs"],
        "BBOX": ",".join(str(v) for v in bbox),
        "WIDTH": width,
        "HEIGHT": height,
        "FORMAT": wms_cfg.get("format", "image/jpeg"),
        "TRANSPARENT": "FALSE",
    }

    response = requests.get(
        wms_cfg["url"],
        params=params,
        timeout=wms_cfg.get("timeout", 60),
    )

    response.raise_for_status()

    print(f"WMS request: {response.url}")

    try:
        with Image.open(BytesIO(response.content)) as img:

            if img.size != (width, height):
                raise RuntimeError(
                    f"Unexpected WMS image size: {img.size}"
                )

            image = np.array(img.convert("RGB"))

    except UnidentifiedImageError as exc:
        raise RuntimeError(
            f"WMS returned an invalid image: "
            f"{response.text[:500]}"
        ) from exc

    if image.std() < 1:
        raise RuntimeError("WMS returned a nearly blank image")

    return image, extent


def get_reference_image(photo, fetcher, matching_cfg):
    """Retrieve reference imagery from the configured source.

    Returns:
        image: RGB NumPy array
        extent: QgsRectangle
        crs: QgsCoordinateReferenceSystem
    """

    source = matching_cfg["reference_source"]
    target_size = matching_cfg["reference_size"]

    if source == "esri_world_imagery":

        reference_crs = "EPSG:3857"

        extent = calculate_reference_extent(
            photo,
            reference_crs,
        )

        image, actual_extent = fetcher.render_tiles_with_qgis(
            extent=extent,
            crs=QgsCoordinateReferenceSystem(reference_crs),
            source_name=source,
            target_size=target_size,
        )

    elif source == "mngeo_wms":

        wms_cfg = matching_cfg["wms"]
        reference_crs = wms_cfg["reference_crs"]

        extent = calculate_reference_extent(
            photo,
            reference_crs,
        )

        image, actual_extent = fetch_wms_image(
            extent,
            wms_cfg,
            target_size,
        )

    else:
        raise ValueError(
            f"Unknown reference source: {source}"
        )

    return (
        image,
        actual_extent,
        QgsCoordinateReferenceSystem(reference_crs),
    )