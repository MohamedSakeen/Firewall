"""Windows Defender Firewall (netsh advfirewall) adapter."""

from __future__ import annotations

from .base import FirewallRuleSpec, result_dict, run_command, succeeded


def _build_add_commands(spec: FirewallRuleSpec) -> list[list[str]]:
    directions = ("in", "out") if spec.direction.upper() == "BOTH" else (spec.direction.lower(),)
    action = "allow" if spec.action.upper() == "ALLOW" else "block"
    commands = []
    for direction in directions:
        rule_name = f"{spec.name}_{direction}" if spec.direction.upper() == "BOTH" else spec.name
        args = [
            "netsh", "advfirewall", "firewall", "add", "rule",
            f"name={rule_name}",
            f"dir={direction}",
            f"action={action}",
        ]
        if spec.remote_ip:
            args.append(f"remoteip={spec.remote_ip}")
        proto = spec.protocol.upper()
        if proto in {"TCP", "UDP", "ICMP"}:
            args.append(f"protocol={proto.lower() if proto != 'ICMP' else 'icmpv4'}")
        if spec.port is not None and proto in {"TCP", "UDP"}:
            args.append(f"localport={int(spec.port)}")
        commands.append(args)
    return commands


def _build_delete_commands(spec: FirewallRuleSpec) -> list[list[str]]:
    if spec.direction.upper() == "BOTH":
        names = (f"{spec.name}_in", f"{spec.name}_out")
    else:
        names = (spec.name,)
    return [
        ["netsh", "advfirewall", "firewall", "delete", "rule", f"name={name}"]
        for name in names
    ]


def apply_rule(spec: FirewallRuleSpec, runner=None) -> dict:
    commands = _build_add_commands(spec)
    for cmd in commands:
        if not succeeded(run_command(cmd, runner=runner)):
            return result_dict(False, "OS firewall rule could not be added", "win32", enforced=False)
    return result_dict(True, "blocked", "win32", enforced=True, rule=spec.name)


def remove_rule(spec: FirewallRuleSpec, runner=None) -> dict:
    commands = _build_delete_commands(spec)
    ok_all = True
    for cmd in commands:
        if not succeeded(run_command(cmd, runner=runner)):
            ok_all = False
    if not ok_all:
        return result_dict(False, "OS firewall rule could not be removed", "win32", state_removed=True)
    return result_dict(True, "unblocked", "win32", state_removed=True, rule=spec.name)
