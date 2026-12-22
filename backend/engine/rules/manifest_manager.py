"""Atomic IDS rule-pack saver that keeps manifest.json SHA-256 checksums in sync."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path

from engine.IDS.detection_pipeline import reload_rule_pack, reload_suppression
from engine.IDS.suppression import parse_suppression_config
from engine.rules.ids_pack import (
    DEFAULT_IDS_DIR,
    MANIFEST_NAME,
    SUPPRESSION_NAME,
    _extract_rules,
    validate_manifest,
)
from engine.rules.validator import validate_rule_pack


def _atomic_write_json(path: Path, payload) -> None:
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


def save_and_reload_ids_file(filename: str, data, directory: Path | None = None) -> dict:
    """Validate an edited IDS rule file, update manifest SHA-256, and hot-reload.

    Supports rule files tracked by ``manifest.json`` and ``suppression.json``.
    Raises ValueError / RuleValidationError / SuppressionConfigError on invalid input
    without modifying any file on disk.
    """
    rules_dir = Path(directory) if directory is not None else DEFAULT_IDS_DIR
    target = (rules_dir / filename).resolve()
    if target.parent != rules_dir.resolve() or not target.is_file():
        raise ValueError("invalid IDS rule file")

    if filename == SUPPRESSION_NAME:
        parse_suppression_config(data, source=filename)
        _atomic_write_json(target, data)
        if directory is None:
            reload_suppression()
        return {"status": "saved", "file": filename, "reloaded": True}

    if filename == MANIFEST_NAME:
        validate_manifest(data, source=filename)
        _atomic_write_json(target, data)
        if directory is None:
            reload_rule_pack()
        return {"status": "saved", "file": filename, "reloaded": True}

    manifest_path = rules_dir / MANIFEST_NAME
    if not manifest_path.is_file():
        raise ValueError("IDS manifest.json is missing")

    manifest_raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    validate_manifest(manifest_raw, source=MANIFEST_NAME)

    tracked = next((entry for entry in manifest_raw["rules"] if entry["file"] == filename), None)
    if tracked is None:
        raise ValueError(f"{filename} is not listed in {MANIFEST_NAME}")

    # Validate rule schema strictly before writing anything.
    rules = _extract_rules(data, target)
    validate_rule_pack(rules, source=filename)

    _atomic_write_json(target, data)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    tracked["sha256"] = digest
    _atomic_write_json(manifest_path, manifest_raw)

    if directory is None:
        reload_rule_pack()

    return {
        "status": "saved",
        "file": filename,
        "sha256": digest,
        "reloaded": True,
    }
