"""Atomic disk persistence for learned baselines, asset profiles, and ML models."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from engine.learning.baseline.asset_profile import AssetProfile
from engine.learning.baseline.statistical_baseline import StatisticalBaseline

BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_MODELS_DIR = BACKEND_DIR / "data" / "models"


def get_models_dir() -> Path:
    raw = os.getenv("FIREWALL_MODELS_DIR", "").strip()
    path = Path(raw).expanduser() if raw else DEFAULT_MODELS_DIR
    if not path.is_absolute():
        path = BACKEND_DIR / path
    path.mkdir(parents=True, exist_ok=True)
    return path


def _atomic_write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def save_learning_state(baselines: dict[str, StatisticalBaseline], profiles: dict[str, AssetProfile], models_dir: Path | None = None) -> Path:
    target_dir = Path(models_dir) if models_dir is not None else get_models_dir()
    payload = {
        "baselines": {
            ip: {"alpha": baseline.alpha, "metrics": baseline.metrics}
            for ip, baseline in baselines.items()
        },
        "profiles": {
            ip: {
                "ip": profile.ip,
                "role": profile.role,
                "criticality": profile.criticality,
                "normal_services": sorted(profile.normal_services),
                "normal_peers": sorted(profile.normal_peers),
                "normal_protocols": sorted(profile.normal_protocols),
                "sample_count": profile.sample_count,
                "first_seen": profile.first_seen,
                "last_updated": profile.last_updated,
                "stability_score": profile.stability_score,
            }
            for ip, profile in profiles.items()
        },
    }
    state_path = target_dir / "learning_state.json"
    _atomic_write_json(state_path, payload)
    return state_path


def load_learning_state(models_dir: Path | None = None) -> tuple[dict[str, StatisticalBaseline], dict[str, AssetProfile]]:
    target_dir = Path(models_dir) if models_dir is not None else get_models_dir()
    state_path = target_dir / "learning_state.json"
    if not state_path.is_file():
        return {}, {}
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}, {}

    baselines: dict[str, StatisticalBaseline] = {}
    for ip, raw in (data.get("baselines") or {}).items():
        if not isinstance(raw, dict):
            continue
        base = StatisticalBaseline(alpha=float(raw.get("alpha", 0.1)))
        if isinstance(raw.get("metrics"), dict):
            base.metrics = raw["metrics"]
        baselines[ip] = base

    profiles: dict[str, AssetProfile] = {}
    for ip, raw in (data.get("profiles") or {}).items():
        if not isinstance(raw, dict):
            continue
        profile = AssetProfile(
            ip=raw.get("ip", ip),
            role=raw.get("role", "Workstation"),
            criticality=raw.get("criticality", "MEDIUM"),
        )
        profile.normal_services = set(raw.get("normal_services") or [])
        profile.normal_peers = set(raw.get("normal_peers") or [])
        profile.normal_protocols = set(raw.get("normal_protocols") or [])
        profile.sample_count = int(raw.get("sample_count", 0))
        profile.first_seen = float(raw.get("first_seen", profile.first_seen))
        profile.last_updated = float(raw.get("last_updated", profile.last_updated))
        profile.stability_score = float(raw.get("stability_score", 1.0))
        profiles[ip] = profile

    return baselines, profiles
