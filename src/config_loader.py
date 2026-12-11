"""Load and save client profiles and configuration from config/clients.yaml."""

from pathlib import Path
from typing import Any
import yaml

ROOT_DIR = Path(__file__).resolve().parent.parent
CLIENTS_CONFIG_PATH = ROOT_DIR / "config" / "clients.yaml"
ASSETS_DIR = ROOT_DIR / "assets"
TEMPLATES_DIR = ROOT_DIR / "templates"
DATA_DIR = ROOT_DIR / "data"


def load_clients(config_path: Path = CLIENTS_CONFIG_PATH) -> dict[str, dict[str, Any]]:
    """Return all client profile configurations keyed by client_id."""
    if not config_path.exists():
        raise FileNotFoundError(f"Client configuration file not found: {config_path}")
    with config_path.open("r", encoding="utf-8") as fh:
        payload = yaml.safe_load(fh) or {}
    return payload.get("clients", {})


def save_clients(clients: dict[str, dict[str, Any]], config_path: Path = CLIENTS_CONFIG_PATH) -> bool:
    """Persist client profiles to config/clients.yaml when filesystem is writable."""
    try:
        with config_path.open("w", encoding="utf-8") as fh:
            yaml.safe_dump({"clients": clients}, fh, allow_unicode=True, sort_keys=False)
        return True
    except Exception:
        return False
