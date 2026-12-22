# This module handles photo selection (including chunk size) and database updates for georef_index

import math
import sqlite3
from contextlib import closing
import numpy as np

from qgis.core import (
    QgsFeatureRequest,
    QgsExpression,
    NULL,
)

def select_photo_ids(cfg):
    """Select eligible photograph IDs using SQL."""

    # CHANGE THESE CONDITIONS TO ADD SCALE GUESSING!!
    conditions = [
        "duplicate_status IN ('unique', 'preferred')",
        "COALESCE(prep_status, '') <> 'ineligible'",
        "COALESCE(georef_status, '') <> 'success'",
        "doc_scale IS NOT NULL",
        "doc_scale > 0",
        "doc_scale = CAST(doc_scale AS INTEGER)",
    ]

    # Apply the user-defined selection expression.
    if cfg["subset_query"] is not None:
        conditions.append(f"({cfg['subset_query']})")

    where_clause = " AND ".join(conditions)

    query = f"""
        SELECT cty_year_id
        FROM photos
        WHERE {where_clause}
        ORDER BY
            CASE
                WHEN prep_status = 'failed'
                    OR georef_status IN ('failed', 'rejected')
                THEN 1
                ELSE 0
            END,
            source_row
    """

    parameters = []

    # Limit the number of photographs selected.
    if cfg["chunk_size"] is not None:
        query += " LIMIT ?"
        parameters.append(cfg["chunk_size"])

    # Open the database in read-only mode for selection.
    index_uri = cfg["paths"]["index"].as_uri() + "?mode=ro"

    with closing(sqlite3.connect(index_uri, uri=True)) as conn:
        rows = conn.execute(query, parameters).fetchall()

    return [row[0] for row in rows]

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