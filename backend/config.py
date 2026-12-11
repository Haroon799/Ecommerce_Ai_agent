"""Configuration loader for VeloraCart E-Commerce AI Voice Agent."""

from __future__ import annotations

import json
import os
from pathlib import Path
from threading import Lock
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
_RULES_LOCK = Lock()


def load_dotenv(env_path: Path | None = None) -> None:
    """Load key=value pairs from .env into os.environ without external deps."""
    path = env_path or (BASE_DIR / ".env")
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


load_dotenv()


def get_setting(key: str, default: str = "") -> str:
    return os.environ.get(key, default)


def get_db_path() -> Path:
    raw = get_setting("DB_PATH", "data/ecommerce_voice_agent.db")
    path = Path(raw)
    if not path.is_absolute():
        path = BASE_DIR / path
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def get_audio_dir() -> Path:
    raw = get_setting("AUDIO_DIR", "data/recordings")
    path = Path(raw)
    if not path.is_absolute():
        path = BASE_DIR / path
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_rules_path() -> Path:
    raw = get_setting("RULES_PATH", "config/qualification_rules.json")
    path = Path(raw)
    if not path.is_absolute():
        path = BASE_DIR / path
    return path


def load_rules() -> dict[str, Any]:
    with _RULES_LOCK:
        return json.loads(get_rules_path().read_text(encoding="utf-8"))


def save_rules(rules: dict[str, Any]) -> dict[str, Any]:
    with _RULES_LOCK:
        path = get_rules_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(rules, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return rules
