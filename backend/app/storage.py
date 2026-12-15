import os
from pathlib import Path


def get_data_dir() -> Path:
    raw = os.environ.get("DATA_DIR")
    if raw:
        return Path(raw)
    db_path = Path(os.environ.get("DATABASE_PATH", "./data/system_intent.db"))
    return db_path.parent


def get_text_artifacts_dir() -> Path:
    path = get_data_dir() / "artifacts" / "text"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_image_artifacts_dir() -> Path:
    path = get_data_dir() / "artifacts" / "images"
    path.mkdir(parents=True, exist_ok=True)
    return path
