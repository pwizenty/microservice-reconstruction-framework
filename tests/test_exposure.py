"""The exposure facts of smell §3.2, *Publicly accessible microservices*.

What ``mrf/plugins/operation/docker/exposure.py`` reads from a Compose
service - its port mappings, its networks, its role - and what it refuses to
guess. The reader never says whether a published port is a problem; the
tests here check that every fact is reported as the file writes it, and that
a shape the reader cannot read is *unresolved* rather than either answer.

The fixture ``tests/fixtures/exposure`` runs the same shapes through the
pipeline; see its README.
"""

import pathlib

import pytest
from mrf.plugins.operation.docker.exposure import (
    exposure_data,
    read_exposure,
    role_of,
)
from mrf.utilities.exposure import (
    BIND_ADDRESS_KEY,
    CONTAINER_PORT_KEY,
    EXPOSURE_INTERNAL,
    EXPOSURE_KEY,
    EXPOSURE_PUBLISHED,
    EXPOSURE_UNRESOLVED,
    NETWORK_MODE_KEY,
    NETWORKS_KEY,
    NODE_EXPOSURE,
    NODE_ROLE,
    PROTOCOL_KEY,
    PUBLISHED_PORT,
    PUBLISHED_PORT_KEY,
    ROLE_BROKER,
    ROLE_FRONTEND,
    ROLE_GATEWAY,
    ROLE_KEY,
    ROLE_MONITORING,
    ROLE_REGISTRY,
    ROLE_REVERSE_PROXY,
    ROLE_UNCLASSIFIED,
    VALUE_SOURCE,
)

from tests.test_golden import reconstruct_pipeline, reset_handler

FIXTURE = pathlib.Path(__file__).parent / "fixtures" / "exposure"


def mapping(entry: object):
    """The one mapping a service with a single ``ports:`` entry yields."""
    exposure = read_exposure({"ports": [entry]})
    assert len(exposure.mappings) == 1
    return exposure.mappings[0]


class TestTheShortSyntax:
    def test_host_and_container_port(self) -> None:
        m = mapping("8110:8110")
        assert (m.published_port, m.container_port) == ("8110", "8110")
        assert m.bind_address is None
        assert m.protocol is None
        assert m.exposure == EXPOSURE_PUBLISHED

    def test_differing_ports_keep_their_sides(self) -> None:
        m = mapping("3000:80")
        assert (m.published_port, m.container_port) == ("3000", "80")

    def test_a_lone_container_port_is_published_on_an_ephemeral_port(self) -> None:
        m = mapping("8080")
        assert m.container_port == "8080"
        assert m.published_port is None
        assert m.exposure == EXPOSURE_PUBLISHED

    def test_an_interface_becomes_the_bind_address(self) -> None:
        m = mapping("127.0.0.1:8090:8090")
        assert m.bind_address == "127.0.0.1"
        assert (m.published_port, m.container_port) == ("8090", "8090")

    def test_a_bracketed_ipv6_interface_loses_its_brackets(self) -> None:
        assert mapping("[::1]:8080:80").bind_address == "::1"

    def test_a_protocol_is_kept(self) -> None:
        m = mapping("8080:80/udp")
        assert m.protocol == "udp"
        assert m.container_port == "80"

    def test_a_range_is_reported_as_written(self) -> None:
        m = mapping("9000-9010:9000-9010")
        assert (m.published_port, m.container_port) == ("9000-9010", "9000-9010")

    def test_a_number_is_read_like_a_string(self) -> None:
        assert mapping(8080).container_port == "8080"


class TestTheLongSyntax:
    def test_every_key_is_carried(self) -> None:
        m = mapping(
            {"target": 80, "published": 8080, "host_ip": "0.0.0.0", "protocol": "tcp"}
        )
        assert (m.published_port, m.container_port) == ("8080", "80")
        assert m.bind_address == "0.0.0.0"
        assert m.protocol == "tcp"
        assert m.exposure == EXPOSURE_PUBLISHED

    def test_a_target_alone_is_published(self) -> None:
        m = mapping({"target": 80})
        assert m.published_port is None
        assert m.exposure == EXPOSURE_PUBLISHED

    def test_no_target_is_unresolved(self) -> None:
        assert mapping({"published": 8080}).exposure == EXPOSURE_UNRESOLVED


class TestExpose:
    def test_an_exposed_port_is_internal(self) -> None:
        exposure = read_exposure({"expose": ["8110"]})
        assert exposure.exposure == EXPOSURE_INTERNAL
        m = exposure.mappings[0]
        assert m.container_port == "8110"
        assert m.published_port is None
        assert m.exposure == EXPOSURE_INTERNAL

    def test_an_exposed_port_keeps_its_protocol(self) -> None:
        assert read_exposure({"expose": ["53/udp"]}).mappings[0].protocol == "udp"

    def test_ports_come_before_expose(self) -> None:
        exposure = read_exposure({"ports": ["8080:8080"], "expose": ["8081"]})
        assert [m.exposure for m in exposure.mappings] == [
            EXPOSURE_PUBLISHED,
            EXPOSURE_INTERNAL,
        ]
        assert exposure.exposure == EXPOSURE_PUBLISHED


class TestTheNodeAsAWhole:
    def test_no_mapping_at_all_is_internal(self) -> None:
        exposure = read_exposure({"image": "example/plain"})
        assert exposure.exposure == EXPOSURE_INTERNAL
        assert exposure.mappings == []

    def test_a_loopback_mapping_is_still_published(self) -> None:
        # Bound to the host alone, but bound: LEMMA decides what that means.
        assert (
            read_exposure({"ports": ["127.0.0.1:8090:8090"]}).exposure
            == EXPOSURE_PUBLISHED
        )

    def test_host_network_mode_is_unresolved_whatever_the_ports_say(self) -> None:
        exposure = read_exposure({"network_mode": "host", "ports": ["80:80"]})
        assert exposure.exposure == EXPOSURE_UNRESOLVED
        assert exposure.network_mode == "host"

    def test_a_bridge_network_mode_is_carried_and_decides_nothing(self) -> None:
        exposure = read_exposure({"network_mode": "bridge"})
        assert exposure.network_mode == "bridge"
        assert exposure.exposure == EXPOSURE_INTERNAL

    def test_networks_as_a_list(self) -> None:
        assert read_exposure({"networks": ["back", "front"]}).networks == [
            "back",
            "front",
        ]

    def test_networks_as_a_mapping_keep_their_order(self) -> None:
        networks = {"front": {"aliases": ["web"]}, "back": None}
        assert read_exposure({"networks": networks}).networks == ["front", "back"]


class TestWhatCannotBeRead:
    def test_an_unreadable_mapping_is_unresolved(self) -> None:
        m = mapping("eighty")
        assert m.exposure == EXPOSURE_UNRESOLVED
        assert m.container_port == "eighty"

    def test_a_node_whose_every_mapping_is_unreadable_is_unresolved(self) -> None:
        assert read_exposure({"ports": ["eighty"]}).exposure == EXPOSURE_UNRESOLVED

    def test_one_readable_mapping_makes_the_node_published(self) -> None:
        exposure = read_exposure({"ports": ["eighty", "8080:8080"]})
        assert exposure.exposure == EXPOSURE_PUBLISHED

    def test_an_unknown_protocol_is_unresolved(self) -> None:
        assert mapping("8080:80/sctp").exposure == EXPOSURE_UNRESOLVED

    def test_nothing_is_ever_judged(self) -> None:
        facts = exposure_data(
            read_exposure({"ports": ["8080:8080"]}), ROLE_UNCLASSIFIED, "f"
        )
        for fact in facts:
            assert "insecure" not in str(fact.values).lower()
            assert "severity" not in fact.values


class TestTheRole:
    @pytest.mark.parametrize(
        ("service_name", "service", "role"),
        [
            ("api-gateway", {}, ROLE_GATEWAY),
            ("zuul", {}, ROLE_GATEWAY),
            ("proxy", {"image": "nginx"}, ROLE_REVERSE_PROXY),
            ("edge", {"image": "traefik:v2"}, ROLE_REVERSE_PROXY),
            ("spring-boot-admin", {}, ROLE_MONITORING),
            ("eureka", {}, ROLE_REGISTRY),
            ("messaging", {"image": "rabbitmq:3"}, ROLE_BROKER),
            ("activemq", {}, ROLE_BROKER),
            ("customer-self-service-frontend", {}, ROLE_FRONTEND),
            (
                "customer-core",
                {"image": "lakesidemutual/customer-core"},
                ROLE_UNCLASSIFIED,
            ),
        ],
    )
    def test_the_name_or_the_image_gives_the_role(
        self, service_name: str, service: dict, role: str
    ) -> None:
        assert role_of(service_name, service) == role

    def test_the_first_matching_role_wins(self) -> None:
        # A gateway that serves a frontend is a gateway.
        assert role_of("gateway-frontend", {}) == ROLE_GATEWAY


class TestTheFactsAsWritten:
    def test_the_summary_and_the_role_come_first_then_one_fact_per_mapping(
        self,
    ) -> None:
        exposure = read_exposure(
            {
                "ports": ["8080:8080", "127.0.0.1:9090:9090"],
                "expose": ["8081"],
                "networks": ["a", "b"],
            }
        )
        facts = exposure_data(exposure, ROLE_UNCLASSIFIED, "docker-compose.yml")
        assert [f.name for f in facts] == [NODE_EXPOSURE, NODE_ROLE] + [
            PUBLISHED_PORT
        ] * 3
        summary, role, first, second, third = facts
        assert summary.values == {
            EXPOSURE_KEY: EXPOSURE_PUBLISHED,
            NETWORKS_KEY: "a,b",
            VALUE_SOURCE: "docker-compose.yml",
        }
        assert role.values == {
            ROLE_KEY: ROLE_UNCLASSIFIED,
            VALUE_SOURCE: "docker-compose.yml",
        }
        assert first.values == {
            CONTAINER_PORT_KEY: "8080",
            PUBLISHED_PORT_KEY: "8080",
            EXPOSURE_KEY: EXPOSURE_PUBLISHED,
            VALUE_SOURCE: "docker-compose.yml",
        }
        assert second.values[BIND_ADDRESS_KEY] == "127.0.0.1"
        assert third.values == {
            CONTAINER_PORT_KEY: "8081",
            EXPOSURE_KEY: EXPOSURE_INTERNAL,
            VALUE_SOURCE: "docker-compose.yml",
        }

    def test_optional_keys_are_absent_rather_than_empty(self) -> None:
        facts = exposure_data(
            read_exposure({"ports": ["8080:8080"]}), ROLE_UNCLASSIFIED, "f"
        )
        assert NETWORKS_KEY not in facts[0].values
        assert NETWORK_MODE_KEY not in facts[0].values
        assert BIND_ADDRESS_KEY not in facts[2].values
        assert PROTOCOL_KEY not in facts[2].values


@pytest.fixture(scope="module")
def nodes() -> dict[str, dict]:
    """The fixture's operation nodes by name, through the Docker plugin."""
    reset_handler()
    return {n["name"]: n for n in reconstruct_pipeline(FIXTURE)["operation"]}


class TestThroughThePipeline:
    """The fixture, through the Docker plugin: the facts land on the node."""

    @staticmethod
    def facts(node: dict, name: str) -> list[dict]:
        return [d["values"] for d in node["data"] if d["name"] == name]

    def test_every_node_carries_one_summary_and_one_role(self, nodes: dict) -> None:
        for node in nodes.values():
            assert len(self.facts(node, NODE_EXPOSURE)) == 1, node["name"]
            assert len(self.facts(node, NODE_ROLE)) == 1, node["name"]

    def test_the_gateway_is_an_infrastructure_node_with_a_published_port(
        self, nodes: dict
    ) -> None:
        gateway = nodes["ApiGateway"]
        assert gateway["node_type"] == "INFRASTRUCTURE"
        assert self.facts(gateway, NODE_ROLE)[0][ROLE_KEY] == ROLE_GATEWAY
        assert self.facts(gateway, PUBLISHED_PORT)[0][PUBLISHED_PORT_KEY] == "80"

    def test_the_plain_node_is_internal_with_no_mapping(self, nodes: dict) -> None:
        plain = nodes["PlainContainer"]
        assert self.facts(plain, NODE_EXPOSURE)[0][EXPOSURE_KEY] == EXPOSURE_INTERNAL
        assert self.facts(plain, PUBLISHED_PORT) == []

    def test_the_host_network_node_is_unresolved(self, nodes: dict) -> None:
        summary = self.facts(nodes["HostNetContainer"], NODE_EXPOSURE)[0]
        assert summary[EXPOSURE_KEY] == EXPOSURE_UNRESOLVED
        assert summary[NETWORK_MODE_KEY] == "host"

    def test_the_value_source_is_the_compose_file(self, nodes: dict) -> None:
        for node in nodes.values():
            for name in (NODE_EXPOSURE, NODE_ROLE, PUBLISHED_PORT):
                for fact in self.facts(node, name):
                    assert fact[VALUE_SOURCE] == "src/docker-compose.yml"
