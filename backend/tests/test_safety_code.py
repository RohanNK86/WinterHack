"""Code-level half of the closure rule: only the geofence handler may claim GPS proof."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "raasta"
ALLOWED = {ROOT / "authz.py", ROOT / "handlers" / "geofence_event.py"}


def test_only_geofence_handler_uses_home_enter_proof():
    offenders = [
        str(p.relative_to(ROOT.parent))
        for p in ROOT.rglob("*.py")
        if p not in ALLOWED and ("HOME_ENTER_CONFIRMED" in p.read_text(encoding="utf-8") or "LOCATION_HOME_ENTER_CONFIRMED" in p.read_text(encoding="utf-8"))
    ]
    assert offenders == [], f"Only the geofence handler may set GPS proof: {offenders}"
