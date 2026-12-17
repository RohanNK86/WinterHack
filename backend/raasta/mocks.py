"""Serve contracts/mocks/*.json while USE_MOCKS=true, so the web can be built before the backend is real."""

import json
import os
from pathlib import Path

MOCK_DIR = Path(os.environ.get("RAASTA_MOCK_DIR", Path(__file__).resolve().parents[2] / "contracts" / "mocks"))


def use_mocks() -> bool:
    return os.environ.get("USE_MOCKS", "false").lower() == "true"


def load(name: str):
    return json.loads((MOCK_DIR / f"{name}.json").read_text())
