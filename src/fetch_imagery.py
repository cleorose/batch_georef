# This module handles retrieval of image tiles to be used as a reference for georeferencing.

from io import BytesIO
import math

import numpy as np
import requests
from PIL import Image, UnidentifiedImageError

from qgis.core import (
    QgsRectangle,
    QgsCoordinateReferenceSystem
)

def calculate_reference_extent(photo):
    """Calculate the estimated photograph extent in projected meters."""

    center_x = photo.geometry.x
    center_y = photo.geometry.y

    width = float(photo["ground_width"])
    height = float(photo["ground_height"])

    if not all(
        math.isfinite(v) and v > 0
        for v in (width, height)
    ):
        raise ValueError("Invalid reference extent dimensions")

    if not all(math.isfinite(v) for v in (center_x, center_y)):
        raise ValueError("Invalid photograph center coordinates")

    return QgsRectangle(
        center_x - width / 2,
        center_y - height / 2,
        center_x + width / 2,
        center_y + height / 2,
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

    if image.std(axis=(0, 1)).max() < 1:
        raise RuntimeError("WMS returned a nearly blank image")

    return image, extent


def get_reference_image(photo, matching_cfg):
    """Retrieve reference imagery from the configured source.

    Returns:
        image: RGB NumPy array
        extent: QgsRectangle
        crs: QgsCoordinateReferenceSystem
    """

    target_size = matching_cfg["reference_size"]
    wms_cfg = matching_cfg["wms"]

    extent = calculate_reference_extent(photo)

    image, actual_extent = fetch_wms_image(
        extent,
        wms_cfg,
        target_size,
    )

    return (
        image,
        actual_extent,
        QgsCoordinateReferenceSystem(wms_cfg["reference_crs"]),
    )