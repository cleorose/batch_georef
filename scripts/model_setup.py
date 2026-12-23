"""Download MatchAnything model weights and validate model initialization.

Run from the QGIS Python console after installing dependencies
and configuring config.yml.
"""

import sys
from pathlib import Path

from huggingface_hub import snapshot_download
from huggingface_hub.constants import HF_HUB_CACHE

# Locate repository root.
PROJECT_ROOT = Path(__file__).resolve().parents[1]

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Load configuration.
from src.config import load_config

cfg = load_config()

# Locate and validate Magic Georeferencer repository.
MG_ROOT = cfg["paths"]["mg_root"]

if MG_ROOT is None or not MG_ROOT.is_dir():
    raise FileNotFoundError(
        f"Invalid Magic Georeferencer directory: {MG_ROOT}"
    )

if str(MG_ROOT) not in sys.path:
    sys.path.insert(0, str(MG_ROOT))

# Import model management and initialization functions.
from magic_georeferencer.core.model_manager import ModelManager
from src.georeferencing import initialize_matcher

# Download model files to Hugging Face cache.
print(f"Model repository: {ModelManager.MODEL_REPO}")
print(f"Model cache: {HF_HUB_CACHE}")
print("Downloading model files...")

snapshot_path = snapshot_download(
    repo_id=ModelManager.MODEL_REPO,
    cache_dir=HF_HUB_CACHE,
)

print(f"Model files available at: {snapshot_path}")

# Validate model initialization using the batch workflow.
print("\nTesting model initialization...")

matcher = initialize_matcher()

print("\nModel setup completed successfully.")

# Release the test model from memory.
del matcher