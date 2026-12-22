"""Verify IDS rule edits keep manifest.json SHA-256 valid so restart never crashes."""

import json
import shutil
from pathlib import Path

from engine.rules.ids_pack import DEFAULT_IDS_DIR, load_ids_rules
from engine.rules.manifest_manager import save_and_reload_ids_file


def test_save_and_reload_ids_file_updates_manifest_checksum(tmp_path):
    rules_dir = tmp_path / "IDS"
    shutil.copytree(DEFAULT_IDS_DIR, rules_dir)

    recon_path = rules_dir / "recon_rules.json"
    recon = json.loads(recon_path.read_text(encoding="utf-8"))
    recon[0]["threshold"] = 12

    result = save_and_reload_ids_file("recon_rules.json", recon, directory=rules_dir)
    assert result["status"] == "saved"
    assert len(result["sha256"]) == 64

    # Reloading from disk (simulating restart) must pass checksum verification.
    pack = load_ids_rules(directory=rules_dir)
    rule = next(r for r in pack.rules if r["id"] == recon[0]["id"])
    assert rule["threshold"] == 12
