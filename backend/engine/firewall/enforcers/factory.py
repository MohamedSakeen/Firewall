"""Select the platform OS firewall adapter cleanly."""

from __future__ import annotations

import os
import shutil
import sys

from . import linux_iptables, windows_netsh
from .base import FirewallRuleSpec, result_dict


def apply_os_rule(spec: FirewallRuleSpec, runner=None, *, platform=None, os_mod=None, shutil_mod=None) -> dict:
    plat = sys.platform if platform is None else platform
    if plat == "win32":
        return windows_netsh.apply_rule(spec, runner=runner)
    if plat.startswith("linux"):
        return linux_iptables.apply_rule(
            spec,
            runner=runner,
            platform=plat,
            os_mod=os_mod or os,
            shutil_mod=shutil_mod or shutil,
        )
    return result_dict(
        False,
        f"automatic blocking is not supported on {plat}",
        plat,
        enforced=False,
    )


def remove_os_rule(spec: FirewallRuleSpec, runner=None, *, platform=None, os_mod=None, shutil_mod=None) -> dict:
    plat = sys.platform if platform is None else platform
    if plat == "win32":
        return windows_netsh.remove_rule(spec, runner=runner)
    if plat.startswith("linux"):
        return linux_iptables.remove_rule(
            spec,
            runner=runner,
            platform=plat,
            os_mod=os_mod or os,
            shutil_mod=shutil_mod or shutil,
        )
    return result_dict(
        False,
        f"automatic unblocking is not supported on {plat}",
        plat,
        state_removed=True,
    )
