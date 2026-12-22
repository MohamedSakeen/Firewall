"""Verify dynamic CIDR/port/direction firewall policy and OS enforcer adapters."""

from types import SimpleNamespace

from engine.firewall.enforcers import FirewallRuleSpec, linux_iptables, windows_netsh
from engine.firewall.policy_service import FirewallPolicyService


def test_dynamic_policy_cidr_protocol_direction_and_hot_delete(tmp_path):
    svc = FirewallPolicyService(persist=False, rules_json_path=tmp_path / "rules.json")
    svc.add_rule(src="192.0.2.0/24", port=22, protocol="TCP", direction="IN", action="BLOCK", rule_id="R1")
    assert svc.evaluate(src_ip="192.0.2.42", dst_port=22, protocol="TCP", direction="IN") == "Blocked IP Address"
    assert svc.evaluate(src_ip="192.0.2.42", dst_port=443, protocol="TCP", direction="IN") == "ALLOWED"
    assert svc.evaluate(src_ip="192.0.2.42", dst_port=22, protocol="UDP", direction="IN") == "ALLOWED"
    assert svc.evaluate(src_ip="192.0.2.42", dst_port=22, protocol="TCP", direction="OUT") == "ALLOWED"

    assert svc.delete_rule(rule_id="R1") == 1
    assert svc.evaluate(src_ip="192.0.2.42", dst_port=22, protocol="TCP", direction="IN") == "ALLOWED"


def test_windows_netsh_supports_both_directions_port_and_protocol():
    calls = []

    def fake_run(args, **kwargs):
        calls.append(args)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    spec = FirewallRuleSpec(name="ValaiAran_T1", remote_ip="198.51.100.0/24", port=445, protocol="TCP", direction="BOTH", action="BLOCK")
    assert windows_netsh.apply_rule(spec, runner=fake_run)["ok"] is True
    assert len(calls) == 2
    assert "dir=in" in calls[0] and "localport=445" in calls[0] and "protocol=tcp" in calls[0]
    assert "dir=out" in calls[1]

    calls.clear()
    assert windows_netsh.remove_rule(spec, runner=fake_run)["ok"] is True
    assert len(calls) == 2


def test_linux_iptables_supports_outbound_and_ipv6():
    calls = []

    def fake_run(args, **kwargs):
        calls.append(args)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    fake_os = SimpleNamespace(geteuid=lambda: 0)
    fake_sh = SimpleNamespace(which=lambda b: f"/sbin/{b}")

    spec = FirewallRuleSpec(name="R-OUT", remote_ip="2001:db8::/32", port=8080, protocol="TCP", direction="OUT", action="BLOCK")
    assert linux_iptables.apply_rule(spec, runner=fake_run, os_mod=fake_os, shutil_mod=fake_sh)["ok"] is True
    assert calls[0] == ["ip6tables", "-I", "OUTPUT", "-d", "2001:db8::/32", "-p", "tcp", "--dport", "8080", "-j", "DROP"]
