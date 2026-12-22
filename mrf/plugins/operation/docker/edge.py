"""What a gateway or reverse proxy enforces on the requests it forwards.

The security smell *Centralized authorization* - §3.10 of Ponce et al. (2022)
- is an application that handles authorization only at the edge, typically
the API gateway, while its microservices enforce nothing themselves: they
trust the gateway on its identity alone. The service half of that fact is
§3.8's ``RequestAuthentication``; this module reads the edge half, from the
configuration a Compose service with the role ``gateway`` or ``reverseProxy``
ships or mounts.

Read by **name**, from the files the Compose service reaches: an nginx
configuration under the build context or mounted through ``volumes:``, a
Spring Cloud Gateway's properties. A directive that makes the edge decide
before it forwards - ``auth_request``, ``auth_basic``, ``auth_jwt`` - is the
evidence; a configuration read with none of them states that the edge
forwards everything, which is a fact; a gateway with no configuration in
the repository - an image alone - is ``unresolved``, because the file that
would say is not there to read.

Facts only, as ADR-0009 requires. Whether an edge that checks and services
that do not is the smell, or defence in depth with services that check too,
is the LEMMA rule's judgement over this fact and §3.8's.
"""

import logging
import os
from dataclasses import dataclass, field
from pathlib import PurePath

from mrf.plugins.common.common_plugin import Data
from mrf.utilities.command_line import SourceFile
from mrf.utilities.exposure import (
    AUTHORIZATION_KEY,
    EDGE_AUTHORIZATION,
    EDGE_AUTHORIZATION_ENFORCED,
    EDGE_AUTHORIZATION_NONE,
    EDGE_AUTHORIZATION_UNRESOLVED,
    EDGE_CONFIGURATION_SUFFIXES,
    EDGE_MECHANISM_KEY,
    EDGE_ROLES,
    NGINX_AUTH_DIRECTIVES,
    SPRING_GATEWAY_AUTH_MARKERS,
    SPRING_GATEWAY_MARKER,
    VALUE_SOURCE,
)

logger = logging.getLogger(__name__)

VOLUMES_KEY = "volumes"
VOLUME_SOURCE_KEY = "source"


@dataclass
class EdgeAuthorization:
    """What one edge node enforces on the requests it forwards.

    Attributes:
        authorization: ``enforced``, ``none`` or ``unresolved``
        mechanisms: What it checks with, in the order found, each once
        value_source: The configuration file the fact was read from, or the
            Compose file where none was found
    """

    authorization: str
    mechanisms: list[str] = field(default_factory=list)
    value_source: str | None = None


def is_edge(role: str) -> bool:
    """Whether a node of this role stands between the clients and the services."""
    return role in EDGE_ROLES


def read_edge_authorization(
    service: dict,
    compose_directory: str,
    build_directory: str | None,
    source_files: list[SourceFile],
    compose_path: str,
) -> EdgeAuthorization:
    """Read what an edge's configuration states it checks.

    Args:
        service: The Compose service, as the file maps it
        compose_directory: Directory of the Compose file, for the volumes
        build_directory: The service's build context, or ``None``
        source_files: Source files of the analysed system
        compose_path: Path of the Compose file, the origin when nothing
            else is

    Returns:
        EdgeAuthorization: The fact, as read
    """
    candidates = __configuration_files(
        service, compose_directory, build_directory, source_files
    )
    if not candidates:
        return EdgeAuthorization(EDGE_AUTHORIZATION_UNRESOLVED, [], compose_path)

    mechanisms: list[str] = []
    origin: str | None = None
    for candidate in candidates:
        found = __mechanisms_of(candidate.file or "")
        for mechanism in found:
            if mechanism not in mechanisms:
                mechanisms.append(mechanism)
        if found and origin is None:
            origin = candidate.path
    if mechanisms:
        return EdgeAuthorization(EDGE_AUTHORIZATION_ENFORCED, mechanisms, origin)
    return EdgeAuthorization(EDGE_AUTHORIZATION_NONE, [], candidates[0].path)


def edge_authorization_data(edge: EdgeAuthorization) -> Data:
    """The fact as meta-data on the node, keys absent rather than empty."""
    data = Data(EDGE_AUTHORIZATION)
    values = {AUTHORIZATION_KEY: edge.authorization}
    if edge.mechanisms:
        values[EDGE_MECHANISM_KEY] = ",".join(edge.mechanisms)
    if edge.value_source is not None:
        values[VALUE_SOURCE] = edge.value_source
    data.values = values
    return data


def __configuration_files(
    service: dict,
    compose_directory: str,
    build_directory: str | None,
    source_files: list[SourceFile],
) -> list[SourceFile]:
    """The files that configure the edge.

    Mounted volumes first, then the build context, each once, in a fixed
    order.
    """
    wanted: list[str] = []
    for host_path in __volume_sources(service):
        wanted.append(os.path.normpath(str(PurePath(compose_directory) / host_path)))
    by_path = {f.path: f for f in source_files if f.file is not None}
    found: list[SourceFile] = []
    for path in wanted:
        if path in by_path and __is_configuration(path):
            found.append(by_path[path])
        else:
            # A mounted directory: every configuration file below it.
            found.extend(
                by_path[p]
                for p in sorted(by_path)
                if __lies_below(p, path) and __is_configuration(p)
            )
    if build_directory is not None:
        found.extend(
            by_path[p]
            for p in sorted(by_path)
            if __lies_below(p, build_directory) and __is_configuration(p)
        )
    unique: list[SourceFile] = []
    for f in found:
        if f not in unique:
            unique.append(f)
    return unique


def __volume_sources(service: dict) -> list[str]:
    """The host side of every ``volumes:`` entry, relative to the Compose file."""
    sources: list[str] = []
    for entry in service.get(VOLUMES_KEY) or []:
        if isinstance(entry, str):
            host = entry.split(":", 1)[0]
            if host.startswith(".") or host.startswith("/"):
                sources.append(host)
        elif isinstance(entry, dict):
            source = entry.get(VOLUME_SOURCE_KEY)
            if isinstance(source, str) and (
                source.startswith(".") or source.startswith("/")
            ):
                sources.append(source)
    return sources


def __is_configuration(path: str) -> bool:
    return PurePath(path).suffix in EDGE_CONFIGURATION_SUFFIXES


def __lies_below(path: str, directory: str) -> bool:
    try:
        PurePath(os.path.normpath(path)).relative_to(os.path.normpath(directory))
    except ValueError:
        return False
    return True


def __mechanisms_of(text: str) -> list[str]:
    """The mechanisms one configuration file names, by name."""
    mechanisms: list[str] = []
    for directive, mechanism in NGINX_AUTH_DIRECTIVES:
        if directive in text and mechanism not in mechanisms:
            mechanisms.append(mechanism)
    if SPRING_GATEWAY_MARKER in text:
        for marker, mechanism in SPRING_GATEWAY_AUTH_MARKERS:
            if marker in text and mechanism not in mechanisms:
                mechanisms.append(mechanism)
    return mechanisms
