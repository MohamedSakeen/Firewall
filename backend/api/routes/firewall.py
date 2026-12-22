"""Dynamic firewall policy API supporting CIDR, port, protocol, direction, and OS sync."""

from __future__ import annotations

import ipaddress
import logging

from pathlib import Path

from flask import Blueprint, jsonify, request

from engine.firewall.policy_service import global_firewall_policy

firewall_bp = Blueprint("firewall", __name__, url_prefix="/api")
BASE = Path(__file__).resolve().parent.parent.parent / "engine" / "rules" / "firewall"
logger = logging.getLogger(__name__)

ALLOWED_FIELDS = {"src", "port", "protocol", "direction", "action", "enabled", "enforce_os", "description", "rule_id"}


def _validate_src(value):
    if isinstance(value, bool) or not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    if text.upper() == "ANY":
        return "ANY"
    try:
        return str(ipaddress.ip_address(text))
    except ValueError:
        try:
            return str(ipaddress.ip_network(text, strict=False))
        except ValueError:
            return None


def _validate_port(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        port = value
    elif isinstance(value, str):
        text = value.strip()
        if text.upper() == "ANY":
            return "ANY"
        if not text.isdigit():
            return None
        port = int(text)
    else:
        return None
    return port if 1 <= port <= 65535 else None


@firewall_bp.route("/firewall/rules", methods=["GET"])
def get_firewall_rules():
    global_firewall_policy._rules_json_path = BASE / "rules.json"
    return jsonify(global_firewall_policy.legacy_view())


@firewall_bp.route("/firewall/rules", methods=["POST"])
def add_firewall_rule():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data or (set(data) - ALLOWED_FIELDS):
        return jsonify({"error": "invalid rule"}), 400

    src = _validate_src(data["src"]) if "src" in data else "ANY"
    if "src" in data and src is None:
        return jsonify({"error": "invalid src"}), 400

    port = None
    if "port" in data:
        port = _validate_port(data["port"])
        if port is None:
            return jsonify({"error": "invalid port"}), 400
        if port == "ANY":
            port = None

    if src == "ANY" and port is None:
        return jsonify({"error": "specify src or port (cannot both be ANY)"}), 400

    try:
        global_firewall_policy._rules_json_path = BASE / "rules.json"
        result = global_firewall_policy.add_rule(
            src=src,
            port=port,
            protocol=data.get("protocol", "ANY"),
            direction=data.get("direction", "IN"),
            action=data.get("action", "BLOCK"),
            enabled=bool(data.get("enabled", True)),
            enforce_os=bool(data.get("enforce_os", False)),
            description=data.get("description", ""),
            rule_id=data.get("rule_id"),
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        logger.exception("could not add firewall rule")
        return jsonify({"error": "unable to save rules"}), 500

    response = {
        "status": "saved",
        "rule": result["rule"],
        "rules": global_firewall_policy.legacy_view(),
    }
    if result.get("os_enforcement") is not None:
        response["os_enforcement"] = result["os_enforcement"]
    return jsonify(response)


@firewall_bp.route("/firewall/rules/delete", methods=["POST"])
def delete_firewall_rule():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data or (set(data) - {"rule_id", "src", "port"}):
        return jsonify({"error": "invalid rule"}), 400

    rule_id = data.get("rule_id")
    src = _validate_src(data["src"]) if "src" in data else None
    if "src" in data and src is None:
        return jsonify({"error": "invalid src"}), 400
    port = _validate_port(data["port"]) if "port" in data else None
    if "port" in data and port is None:
        return jsonify({"error": "invalid port"}), 400
    if src == "ANY":
        src = None
    if port == "ANY":
        port = None

    global_firewall_policy._rules_json_path = BASE / "rules.json"
    removed = global_firewall_policy.delete_rule(rule_id=rule_id, src=src, port=port)
    return jsonify({
        "status": "deleted",
        "removed": removed,
        "rules": global_firewall_policy.legacy_view(),
    })
