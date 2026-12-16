"""Reads what a Compose service publishes outside the deployment.

The facts for smell §3.2 of Ponce et al. (2022), *Publicly accessible
microservices*: one :data:`PUBLISHED_PORT` entry per port mapping, one
:data:`NODE_EXPOSURE` summary per node, and the node's :data:`NODE_ROLE`.
Read by key from the service's Compose mapping, so a port the process opens
without the file saying so is not seen, and ``network_mode: host`` - under
which every such port is published - reads as *unresolved* rather than as
either answer.

Nothing here decides whether a published port is a problem. A reverse proxy
on port 80 is the refactoring the paper prescribes, a backend on 8080 is the
smell, and the two look alike in this module; the role fact is what lets
LEMMA tell them apart (ADR-0009).
"""

import logging
import re
from dataclasses import dataclass, field

from mrf.plugins.common.common_plugin import Data
from mrf.utilities.exposure import (
    BIND_ADDRESS_KEY,
    COMPOSE_EXPOSE_KEY,
    COMPOSE_NETWORK_MODE_KEY,
    COMPOSE_NETWORKS_KEY,
    COMPOSE_PORTS_KEY,
    CONTAINER_PORT_KEY,
    EXPOSURE_INTERNAL,
    EXPOSURE_KEY,
    EXPOSURE_PUBLISHED,
    EXPOSURE_UNRESOLVED,
    LONG_HOST_IP_KEY,
    LONG_PROTOCOL_KEY,
    LONG_PUBLISHED_KEY,
    LONG_TARGET_KEY,
    NETWORK_MODE_HOST,
    NETWORK_MODE_KEY,
    NETWORKS_KEY,
    NODE_EXPOSURE,
    NODE_ROLE,
    NODE_ROLES,
    PROTOCOL_KEY,
    PUBLISHED_PORT,
    PUBLISHED_PORT_KEY,
    ROLE_KEY,
    ROLE_UNCLASSIFIED,
    VALUE_SOURCE,
)

logger = logging.getLogger(__name__)

PORT = r"\d+(?:-\d+)?"
"""A port or a port range, as Compose writes them."""

PORT_ONLY = re.compile(rf"^{PORT}$")

PROTOCOLS = ("tcp", "udp")

EXPOSE_ENTRY = re.compile(rf"^{PORT}(?:/(?:tcp|udp))?$")


@dataclass
class PortMapping:
    """One port mapping of a node, as the Compose file writes it."""

    container_port: str
    exposure: str
    published_port: str | None = None
    bind_address: str | None = None
    protocol: str | None = None


@dataclass
class NodeExposure:
    """What a node publishes, in sum."""

    exposure: str
    mappings: list[PortMapping] = field(default_factory=list)
    networks: list[str] = field(default_factory=list)
    network_mode: str | None = None


def read_exposure(service: dict) -> NodeExposure:
    """Read the port mappings and the networks of one Compose service.

    Args:
        service: The service's mapping from the Compose specification.

    Returns:
        The node's exposure. Its ``exposure`` is *published* where any
        mapping is, *unresolved* where the node runs in the host's network
        or every mapping is unreadable, and *internal* otherwise - also
        where the service maps no port at all.
    """
    mappings = [
        __published_mapping(entry) for entry in __entries(service, COMPOSE_PORTS_KEY)
    ]
    mappings += [
        __exposed_mapping(entry) for entry in __entries(service, COMPOSE_EXPOSE_KEY)
    ]
    network_mode = service.get(COMPOSE_NETWORK_MODE_KEY)
    network_mode = network_mode if isinstance(network_mode, str) else None

    if network_mode == NETWORK_MODE_HOST:
        exposure = EXPOSURE_UNRESOLVED
    elif any(m.exposure == EXPOSURE_PUBLISHED for m in mappings):
        exposure = EXPOSURE_PUBLISHED
    elif mappings and all(m.exposure == EXPOSURE_UNRESOLVED for m in mappings):
        exposure = EXPOSURE_UNRESOLVED
    else:
        exposure = EXPOSURE_INTERNAL

    return NodeExposure(exposure, mappings, __networks(service), network_mode)


def role_of(service_name: str, service: dict) -> str:
    """The role a node's name or image gives away, or *unclassified*."""
    names = [service_name.lower()]
    image = service.get("image")
    if isinstance(image, str):
        names.append(image.lower())
    for role, markers in NODE_ROLES:
        if any(marker in name for name in names for marker in markers):
            return role
    return ROLE_UNCLASSIFIED


def exposure_data(exposure: NodeExposure, role: str, value_source: str) -> list[Data]:
    """The facts of a node's exposure, as the node carries them.

    The order is the one a reader of the model sees: the summary, the role,
    then one entry per mapping in the order of the file.
    """
    summary = Data(NODE_EXPOSURE)
    summary.values = {EXPOSURE_KEY: exposure.exposure}
    if exposure.networks:
        summary.values[NETWORKS_KEY] = ",".join(exposure.networks)
    if exposure.network_mode is not None:
        summary.values[NETWORK_MODE_KEY] = exposure.network_mode
    summary.values[VALUE_SOURCE] = value_source

    node_role = Data(NODE_ROLE)
    node_role.values = {ROLE_KEY: role, VALUE_SOURCE: value_source}

    facts = [summary, node_role]
    for mapping in exposure.mappings:
        data = Data(PUBLISHED_PORT)
        values = {CONTAINER_PORT_KEY: mapping.container_port}
        if mapping.published_port is not None:
            values[PUBLISHED_PORT_KEY] = mapping.published_port
        if mapping.bind_address is not None:
            values[BIND_ADDRESS_KEY] = mapping.bind_address
        if mapping.protocol is not None:
            values[PROTOCOL_KEY] = mapping.protocol
        values[EXPOSURE_KEY] = mapping.exposure
        values[VALUE_SOURCE] = value_source
        data.values = values
        facts.append(data)
    return facts


def __entries(service: dict, key: str) -> list:
    entries = service.get(key)
    if entries is None:
        return []
    if isinstance(entries, list):
        return entries
    return [entries]


def __published_mapping(entry: object) -> PortMapping:
    """One ``ports:`` entry.

    The short syntax is ``[[address:]published:]target[/protocol]``, so the
    text is split from the right: ``"8080"``, ``"8080:80"``,
    ``"127.0.0.1:8080:80"``, ``"[::1]:8080:80"``, ``"8080:80/udp"`` and the
    range forms. A lone container port is published on an ephemeral host
    port, which is still published - there is no host port to report.
    """
    if isinstance(entry, dict):
        return __long_mapping(entry)
    text = str(entry).strip()
    body, _, protocol = text.partition("/")
    parts = body.rsplit(":", 2)
    target = parts[-1]
    published = parts[-2] if len(parts) > 1 else None
    address = parts[0] if len(parts) == 3 else None
    readable = (
        PORT_ONLY.match(target) is not None
        and (published is None or PORT_ONLY.match(published) is not None)
        and (not protocol or protocol in PROTOCOLS)
    )
    if not readable:
        logger.warning("Unreadable port mapping %r, reported as unresolved.", text)
        return PortMapping(text, EXPOSURE_UNRESOLVED)
    return PortMapping(
        target,
        EXPOSURE_PUBLISHED,
        published,
        address.strip("[]") if address is not None else None,
        protocol or None,
    )


def __long_mapping(entry: dict) -> PortMapping:
    target = entry.get(LONG_TARGET_KEY)
    if target is None:
        logger.warning("Port mapping %r names no target, unresolved.", entry)
        return PortMapping(str(entry), EXPOSURE_UNRESOLVED)
    published = entry.get(LONG_PUBLISHED_KEY)
    address = entry.get(LONG_HOST_IP_KEY)
    protocol = entry.get(LONG_PROTOCOL_KEY)
    return PortMapping(
        str(target),
        EXPOSURE_PUBLISHED,
        str(published) if published is not None else None,
        str(address) if address is not None else None,
        str(protocol) if protocol is not None else None,
    )


def __exposed_mapping(entry: object) -> PortMapping:
    text = str(entry).strip()
    if EXPOSE_ENTRY.match(text) is None:
        logger.warning("Unreadable expose entry %r, reported as unresolved.", text)
        return PortMapping(text, EXPOSURE_UNRESOLVED)
    port, _, protocol = text.partition("/")
    return PortMapping(port, EXPOSURE_INTERNAL, protocol=protocol or None)


def __networks(service: dict) -> list[str]:
    networks = service.get(COMPOSE_NETWORKS_KEY)
    if isinstance(networks, dict):
        return [str(name) for name in networks]
    if isinstance(networks, list):
        return [str(name) for name in networks]
    if isinstance(networks, str):
        return [networks]
    return []
