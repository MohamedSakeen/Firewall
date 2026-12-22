"""Cross-platform OS firewall enforcement adapters."""

from .base import FirewallRuleSpec, normalize_ip_or_cidr
from .factory import apply_os_rule, remove_os_rule

__all__ = ["FirewallRuleSpec", "apply_os_rule", "normalize_ip_or_cidr", "remove_os_rule"]
