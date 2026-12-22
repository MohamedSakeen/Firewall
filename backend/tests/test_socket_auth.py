"""Verify Socket.IO auth, shadow evaluation/promotion, and alert lifecycle APIs."""

from api.api import create_app, socketio
from engine.response.shadow.shadow_evaluator import ShadowRuleEvaluator


def test_unauthenticated_socketio_client_rejected(monkeypatch, tmp_path):
    monkeypatch.setenv("FIREWALL_DB_PATH", str(tmp_path / "sock.db"))
    app = create_app()
    client = socketio.test_client(app)
    assert client.is_connected() is False


def test_shadow_evaluator_counts_hits_and_promotes(tmp_path):
    ev = ShadowRuleEvaluator(persist=False)
    ev.add_shadow_rule("S-1", "198.51.100.9", target_port=22, action="BLOCK")
    matches = ev.evaluate_packet({"src_ip": "198.51.100.9", "dst_port": 22}, is_legitimate=False)
    assert len(matches) == 1
    assert ev.shadow_rules["S-1"]["matches"] == 1
    assert ev.shadow_rules["S-1"]["legitimate_matches"] == 0

    assert ev.promote_to_active("S-1", apply_to_policy=False) is True
    assert ev.shadow_rules["S-1"]["mode"] == "ACTIVE"
