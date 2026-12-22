from pathlib import Path
import yaml
import math

PROJECT_ROOT = Path(__file__).resolve().parents[1]

def resolve_path(path):
    """Resolve absolute or project-relative paths."""
    path = Path(path).expanduser()

    if not path.is_absolute():
        path = PROJECT_ROOT / path

    return path.resolve()

# protect against typos
def validate_config(cfg):
    """Validate essential batch processing settings."""

    chunk_size = cfg["chunk_size"]

    if chunk_size is not None:
        if type(chunk_size) is not int or chunk_size < 1:
            raise ValueError("chunk_size must be a positive integer or null.")

    subset_query = cfg["subset_query"]

    if subset_query is not None:
        if not isinstance(subset_query, str) or not subset_query.strip():
            raise ValueError("subset_query must be a SQL expression or null.")

    valid_success_fields = {
        "match_count",
        "inlier_count",
        "gcp_count",
        "confidence",
        "geometric_score",
        "distribution_quality",
    }

    success_field = cfg["success_field"]

    if success_field not in valid_success_fields:
        raise ValueError(f"Invalid success_field: {success_field}")

    threshold = cfg["success_threshold"]

    if type(threshold) not in (int, float):
        raise ValueError("success_threshold must be numeric.")

    if not math.isfinite(threshold):
        raise ValueError("success_threshold must be finite.")

    reference_crs = cfg["matching"]["wms"]["reference_crs"]
    target_crs = cfg["georeferencing"]["target_crs"]

    if reference_crs != target_crs:
        raise ValueError(
            "Reference and target CRSs must match."
        )

def load_config(config_path=None):
    """Load settings from config.yml and resolve filesystem paths."""

    if config_path is None:
        config_path = PROJECT_ROOT / "config.yml"

    config_path = resolve_path(config_path)

    with open(config_path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    # validation
    validate_config(cfg)

    # Resolve data directory
    data_dir = resolve_path(cfg["data_dir"])

    # resolve Magic Georeferencer directory specified in config.yml
    mg_root = (
        resolve_path(cfg["mg_root"])
        if cfg["mg_root"] is not None
        else None
    )

    # construct project data paths.
    cfg["paths"] = {
        "data_dir": data_dir,
        "mg_root": mg_root,
        "index": data_dir / "index" / "georef_index.gpkg",
        "scale_lookup": data_dir / "index" / "airphoto_metadata.csv",
        "downloads": data_dir / "downloads",
        "outputs": data_dir / "georeferenced",
    }

    return cfg

def photo_paths(photo, cfg):
    """Construct file paths using each photo's own metadata."""

    photo_id = str(photo["cty_year_id"])
    county = str(photo["county"]).strip().lower().replace(" ", "_")
    year = str(int(photo["year"]))

    folder_path = Path(year) / county

    return {
        "jpeg": (
            cfg["paths"]["downloads"]
            / folder_path
            / f"{photo_id}.jpg"
        ),
        "geotiff": (
            cfg["paths"]["outputs"]
            / folder_path
            / f"{photo_id}.tif"
        ),
    }
