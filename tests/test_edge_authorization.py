"""The edge half of smell §3.10, *Centralized authorization*.

What ``mrf/plugins/operation/docker/edge.py`` reads from the configuration a
gateway or reverse proxy ships or mounts: whether it decides about a request
before it forwards it. The reader never says whether that is the smell - an
edge that checks beside services that check too is defence in depth - and
reports a gateway with no configuration in the repository as *unresolved*
rather than as either answer.

The fixture ``tests/fixtures/edge-authorization`` runs the same shapes
through the pipeline; see its README.
"""

import pathlib

import pytest
from mrf.plugins.operation.docker.edge import (
    edge_authorization_data,
    is_edge,
    read_edge_authorization,
)
from mrf.utilities.command_line import SourceFile
from mrf.utilities.exposure import (
    AUTHORIZATION_KEY,
    EDGE_AUTHORIZATION,
    EDGE_AUTHORIZATION_ENFORCED,
    EDGE_AUTHORIZATION_NONE,
    EDGE_AUTHORIZATION_UNRESOLVED,
    EDGE_MECHANISM_KEY,
    ROLE_FRONTEND,
    ROLE_GATEWAY,
    ROLE_REVERSE_PROXY,
    ROLE_UNCLASSIFIED,
    VALUE_SOURCE,
)

from tests.test_golden import reconstruct_pipeline, reset_handler

FIXTURE = pathlib.Path(__file__).parent / "fixtures" / "edge-authorization"
COMPOSE = "deploy/docker-compose.yml"


def files(*entries: tuple[str, str]) -> list[SourceFile]:
    return [
        SourceFile(path, text, pathlib.PurePath(path).suffix) for path, text in entries
    ]


def read(service: dict, build: str | None, *entries: tuple[str, str]):
    return read_edge_authorization(service, "deploy", build, files(*entries), COMPOSE)


class TestWhichNodesAreEdges:
    @pytest.mark.parametrize("role", [ROLE_GATEWAY, ROLE_REVERSE_PROXY])
    def test_a_gateway_or_proxy_is_an_edge(self, role: str) -> None:
        assert is_edge(role)

    @pytest.mark.parametrize("role", [ROLE_FRONTEND, ROLE_UNCLASSIFIED, "monitoring"])
    def test_anything_else_is_not(self, role: str) -> None:
        assert not is_edge(role)


class TestWhatTheEdgeChecks:
    def test_an_auth_request_in_the_build_context_is_enforced(self) -> None:
        edge = read(
            {"build": "./gateway"},
            "deploy/gateway",
            ("deploy/gateway/nginx.conf", "location /api/ { auth_request /auth; }"),
        )
        assert edge.authorization == EDGE_AUTHORIZATION_ENFORCED
        assert edge.mechanisms == ["authRequest"]
        assert edge.value_source == "deploy/gateway/nginx.conf"

    def test_a_mounted_configuration_without_a_check_is_none(self) -> None:
        edge = read(
            {
                "image": "nginx",
                "volumes": ["./proxy/nginx.conf:/etc/nginx/nginx.conf:ro"],
            },
            None,
            ("deploy/proxy/nginx.conf", "location / { proxy_pass http://backend/; }"),
        )
        assert edge.authorization == EDGE_AUTHORIZATION_NONE
        assert edge.mechanisms == []
        assert edge.value_source == "deploy/proxy/nginx.conf"

    def test_a_mounted_directory_is_read_too(self) -> None:
        edge = read(
            {
                "image": "nginx",
                "volumes": [
                    {
                        "type": "bind",
                        "source": "./conf.d",
                        "target": "/etc/nginx/conf.d",
                    }
                ],
            },
            None,
            ("deploy/conf.d/api.conf", 'auth_jwt "api"; auth_basic "admin";'),
            ("deploy/conf.d/readme.txt", "auth_request would not count here"),
        )
        assert edge.authorization == EDGE_AUTHORIZATION_ENFORCED
        assert edge.mechanisms == ["basic", "jwt"]

    def test_an_image_alone_is_unresolved(self) -> None:
        edge = read({"image": "traefik:v3"}, None)
        assert edge.authorization == EDGE_AUTHORIZATION_UNRESOLVED
        assert edge.value_source == COMPOSE

    def test_a_spring_cloud_gateway_with_a_security_chain_is_enforced(self) -> None:
        edge = read(
            {"build": "./gateway"},
            "deploy/gateway",
            (
                "deploy/gateway/src/main/resources/application.properties",
                "spring.cloud.gateway.routes[0].uri=http://backend\n"
                "spring.security.oauth2.resourceserver.jwt.issuer-uri=${ISSUER}\n",
            ),
        )
        assert edge.authorization == EDGE_AUTHORIZATION_ENFORCED
        assert edge.mechanisms == ["oauth2"]

    def test_a_spring_cloud_gateway_without_one_is_none(self) -> None:
        edge = read(
            {"build": "./gateway"},
            "deploy/gateway",
            (
                "deploy/gateway/src/main/resources/application.properties",
                "spring.cloud.gateway.routes[0].uri=http://backend\n",
            ),
        )
        assert edge.authorization == EDGE_AUTHORIZATION_NONE

    def test_the_fact_as_written(self) -> None:
        data = edge_authorization_data(
            read(
                {"build": "./gateway"},
                "deploy/gateway",
                ("deploy/gateway/nginx.conf", "auth_request /auth;"),
            )
        )
        assert data.name == EDGE_AUTHORIZATION
        assert data.values == {
            AUTHORIZATION_KEY: EDGE_AUTHORIZATION_ENFORCED,
            EDGE_MECHANISM_KEY: "authRequest",
            VALUE_SOURCE: "deploy/gateway/nginx.conf",
        }

    def test_none_carries_no_mechanism_key(self) -> None:
        data = edge_authorization_data(read({"image": "traefik:v3"}, None))
        assert EDGE_MECHANISM_KEY not in data.values


@pytest.fixture(scope="module")
def nodes() -> dict[str, dict]:
    """The fixture's operation nodes by name, through the Docker plugin."""
    reset_handler()
    return {n["name"]: n for n in reconstruct_pipeline(FIXTURE)["operation"]}


def facts(node: dict, name: str) -> list[dict]:
    return [d["values"] for d in node["data"] if d["name"] == name]


class TestThroughThePipeline:
    def test_the_gateway_enforces(self, nodes: dict) -> None:
        (edge,) = facts(nodes["Gateway"], EDGE_AUTHORIZATION)
        assert edge[AUTHORIZATION_KEY] == EDGE_AUTHORIZATION_ENFORCED
        assert edge[EDGE_MECHANISM_KEY] == "authRequest"
        assert edge[VALUE_SOURCE] == "src/gateway/nginx.conf"

    def test_the_proxy_forwards_everything(self, nodes: dict) -> None:
        (edge,) = facts(nodes["Proxy"], EDGE_AUTHORIZATION)
        assert edge[AUTHORIZATION_KEY] == EDGE_AUTHORIZATION_NONE
        assert edge[VALUE_SOURCE] == "src/proxy/nginx.conf"

    def test_the_image_only_gateway_is_unresolved(self, nodes: dict) -> None:
        (edge,) = facts(nodes["EdgeGateway"], EDGE_AUTHORIZATION)
        assert edge[AUTHORIZATION_KEY] == EDGE_AUTHORIZATION_UNRESOLVED

    def test_a_backend_carries_no_edge_fact(self, nodes: dict) -> None:
        assert not facts(nodes["BackendContainer"], EDGE_AUTHORIZATION)
