"""Verify live adaptive ML pipeline: baseline, trust gate, retrain, persistence, and feedback."""

from engine.learning.pipeline import AdaptiveLearningPipeline


def _normal_flow(i):
    return {
        "flow_id": f"FL-{i}",
        "src_ip": "10.1.0.5",
        "dst_ip": "10.1.0.10",
        "src_port": 50000 + i,
        "dst_port": 443,
        "protocol": "TCP",
        "packet_count": 10,
        "duration": 1.0,
        "bytes_sent": 1000,
        "bytes_received": 1200,
        "syn_count": 1,
        "rst_count": 0,
        "ack_count": 9,
    }


def test_online_learning_retrains_persists_and_reloads(monkeypatch, tmp_path):
    monkeypatch.setenv("FIREWALL_DB_PATH", str(tmp_path / "ml_test.db"))
    events = []
    pipe = AdaptiveLearningPipeline(
        models_dir=tmp_path,
        min_retrain_samples=12,
        anomaly_threshold=0.75,
        persist=True,
        event_callback=lambda topic, payload: events.append((topic, payload)),
    )

    for i in range(12):
        res = pipe.process_flow(_normal_flow(i))
        assert res["learned"] is True

    assert pipe.accepted_count == 12
    assert pipe.isolation_forest.fitted is True
    assert (tmp_path / "isolation_forest.joblib").is_file()
    assert (tmp_path / "learning_state.json").is_file()
    assert any(topic == "baseline.updated" for topic, _ in events)

    # Poisoning / malicious samples must be rejected by TrustGate.
    blocked = pipe.process_flow(_normal_flow(99), is_known_malicious=True)
    assert blocked["learned"] is False
    assert pipe.rejected_count == 1
    assert any(topic == "learning.rejected" for topic, _ in events)

    # Fresh instance reloads persisted model and baselines seamlessly.
    reloaded = AdaptiveLearningPipeline(models_dir=tmp_path, persist=True)
    assert reloaded.isolation_forest.fitted is True
    assert reloaded.get_baseline_for("10.1.0.5") is not None
    # Processing a flow for a reloaded IP must not raise KeyError on drift_detectors.
    post_reload = reloaded.process_flow(_normal_flow(100))
    assert post_reload is not None and post_reload["asset_ip"] == "10.1.0.5"


def test_warmup_and_cooldown_prevent_anomaly_alert_storm(tmp_path):
    emitted = []
    pipe = AdaptiveLearningPipeline(
        models_dir=tmp_path,
        min_warmup_samples=20,
        min_retrain_samples=100,
        alert_cooldown_seconds=60.0,
        persist=False,
        event_callback=lambda topic, payload: emitted.append(topic),
    )

    # Burst during warmup must NOT trigger false-positive CRITICAL alerts.
    for i in range(15):
        flow = _normal_flow(i)
        flow["duration"] = 0.002
        flow["packet_count"] = 20
        res = pipe.process_flow(flow)
        assert res["anomaly_event"] is None

    assert emitted.count("anomaly.detected") == 0

    # Even after warmup, extreme spikes on same (src, dst, port) emit at most once per cooldown window.
    for i in range(20, 30):
        flow = _normal_flow(i)
        pipe.process_flow(flow)

    for i in range(5):
        spike = {
            "flow_id": f"SPK-{i}",
            "src_ip": "10.1.0.5",
            "dst_ip": "10.1.0.10",
            "src_port": 55000 + i,
            "dst_port": 443,
            "protocol": "TCP",
            "packet_count": 5000,
            "duration": 2.0,
            "bytes_sent": 5_000_000,
            "bytes_received": 500,
            "syn_count": 4000,
            "rst_count": 500,
            "ack_count": 100,
        }
        pipe.process_flow(spike)

    assert emitted.count("anomaly.detected") <= 1
