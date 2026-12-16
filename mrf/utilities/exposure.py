"""Names of the deployment-exposure facts the operation phase reconstructs.

The facts for smell **§3.2 Publicly accessible microservices** of Ponce et al.
(2022): which ports of a node a Compose deployment publishes outside itself,
which it only exposes to the other containers, and what the node is for. Read
from the Compose specification by key, never from a running deployment, and
reported as written (ADR-0009): whether a published port is a problem is
decided in LEMMA, where the node's role and the system's gateway are known.
"""

from mrf.utilities.communication import VALUE_SOURCE

__all__ = ["VALUE_SOURCE"]

PUBLISHED_PORT = "PublishedPort"
"""Meta-data name of one port mapping of a node.

One entry per item of ``ports:`` and per item of ``expose:``, in that order
and in the order of the file. Not single-valued: a node maps several ports.
"""

NODE_EXPOSURE = "NodeExposure"
"""Meta-data name of a node's exposure as a whole, one per node.

Carried even where the node maps no port at all, so that a node the reader
has looked at is told apart from one it never saw: a Compose service without
``ports:`` is reachable from the other containers only, and that is a fact of
the file, not an absence.
"""

NODE_ROLE = "NodeRole"
"""Meta-data name of what a node is for, one per node, read from its name."""

PUBLISHED_PORT_KEY = "publishedPort"
"""The host port of a mapping, where the mapping names one."""

CONTAINER_PORT_KEY = "containerPort"
"""The container port of a mapping, as written - a single port or a range."""

BIND_ADDRESS_KEY = "bindAddress"
"""The host interface a mapping binds to, where the mapping names one.

``"127.0.0.1:8110:8110"`` publishes to the host alone; ``"8110:8110"``
publishes to every interface. Absent where no interface is written, because
the default is Docker's and not the file's.
"""

PROTOCOL_KEY = "protocol"
"""``tcp`` or ``udp``, where the mapping names one."""

EXPOSURE_KEY = "exposure"
"""Whether a mapping, or the node, leaves the deployment."""

NETWORKS_KEY = "networks"
"""The Compose networks a node joins, comma-separated, where it names any."""

NETWORK_MODE_KEY = "networkMode"
"""The ``network_mode`` of a node, where it sets one."""

ROLE_KEY = "role"

EXPOSURE_PUBLISHED = "published"
"""Bound on the host: a ``ports:`` entry, or ``network_mode: host``."""

EXPOSURE_INTERNAL = "internal"
"""Reachable from the other containers only: an ``expose:`` entry, or a node
with neither key."""

EXPOSURE_UNRESOLVED = "unresolved"
"""A mapping the reader could not read, or a node whose ports it cannot
enumerate (``network_mode: host`` publishes every port the process opens)."""

COMPOSE_PORTS_KEY = "ports"
COMPOSE_EXPOSE_KEY = "expose"
COMPOSE_NETWORKS_KEY = "networks"
COMPOSE_NETWORK_MODE_KEY = "network_mode"

# Keys of the long syntax of a ``ports:`` entry.
LONG_TARGET_KEY = "target"
LONG_PUBLISHED_KEY = "published"
LONG_HOST_IP_KEY = "host_ip"
LONG_PROTOCOL_KEY = "protocol"

NETWORK_MODE_HOST = "host"

ROLE_GATEWAY = "gateway"
ROLE_REVERSE_PROXY = "reverseProxy"
ROLE_MONITORING = "monitoring"
ROLE_REGISTRY = "registry"
ROLE_CONFIGURATION = "configuration"
ROLE_BROKER = "broker"
ROLE_FRONTEND = "frontend"
ROLE_UNCLASSIFIED = "unclassified"

NODE_ROLES: list[tuple[str, list[str]]] = [
    (ROLE_GATEWAY, ["zuul", "gateway"]),
    (ROLE_REVERSE_PROXY, ["nginx", "proxy", "traefik", "haproxy", "envoy"]),
    (
        ROLE_MONITORING,
        ["spring-boot-admin", "prometheus", "grafana", "zipkin", "jaeger"],
    ),
    (ROLE_REGISTRY, ["eureka", "service-registry", "consul"]),
    (ROLE_CONFIGURATION, ["config-server"]),
    (ROLE_BROKER, ["activemq", "artemis", "rabbitmq", "kafka", "mosquitto"]),
    (ROLE_FRONTEND, ["frontend"]),
]
"""The role a node is given by its Compose service name or image name.

The first role whose names match wins, so a service called ``gateway-frontend``
is a gateway. Recognition by name is the same decision ADR-0008 records for
``INFRASTRUCTURE_NODE_NAMES`` in :mod:`mrf.utilities.docker`; this table makes
it a fact the models carry rather than a side effect of the node type, and it
is the reason a reverse proxy with a published port is not reported as an
exposed microservice.
"""
