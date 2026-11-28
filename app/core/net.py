from __future__ import annotations

from ipaddress import ip_address, ip_network


def _trusted(value: str, cidrs: list[str]) -> bool:
    try:
        address = ip_address(value)
        return any(address in ip_network(cidr, strict=False) for cidr in cidrs)
    except ValueError:
        return False


def resolve_source_ip(peer: str, xff: str | None, trusted_cidrs: list[str]) -> tuple[str, str]:
    """Return (client/source IP, socket peer), ignoring spoofed XFF."""
    if not xff or not _trusted(peer, trusted_cidrs):
        return peer, peer
    hops = [item.strip() for item in xff.split(",") if item.strip()]
    for hop in reversed(hops):
        try:
            ip_address(hop)
        except ValueError:
            continue
        if not _trusted(hop, trusted_cidrs):
            return hop, peer
    return peer, peer
