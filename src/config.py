from pathlib import Path
import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[1]

def resolve_path(path):
    """Resolve absolute or project-relative paths."""
    path = Path(path).expanduser()

    if not path.is_absolute():
        path = PROJECT_ROOT / path

    return path.resolve()


def load_config(config_path=None):
    """Load settings from config.yml and resolve filesystem paths."""

    if config_path is None:
        config_path = PROJECT_ROOT / "config.yml"

    config_path = resolve_path(config_path)

    with open(config_path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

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

    folder_path = Path(county) / year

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
