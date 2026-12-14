"""Tests for the reconstruction of credential-shaped configuration properties.

Smell §3.6 of Ponce et al. (2022), *Hardcoded secrets*. Two things are tested
here that the golden fixture cannot state as clearly:

**Precision.** The property names are Lakeside Mutual's own. Four of the ones
that are *not* credentials - ``apikey.header``, ``token.header``,
``token.expiration`` and ``spring.activemq.user`` - match a substring pattern
over ``key``, ``token`` or ``user``, and the system declares every one of them.
A classifier that reports them produces more false positives than findings on
the only system whose positive case is real.

**That no value is reconstructed.** Asserted over the whole serialised model,
as ``test_grpc_node_plugins.py`` asserts it for a broker's credential.

Nothing here touches MongoDB.
"""

import json
import pathlib

import pytest
from mrf.plugins.service.communication.configuration import ServiceConfiguration
from mrf.plugins.service.communication.credentials import (
    configured_credentials,
    has_default,
    is_credential,
    kind_of,
    value_form,
)
from mrf.utilities.secrets import (
    KIND_API_KEY,
    KIND_BROKER,
    KIND_DATABASE,
    KIND_KEY_STORE,
    KIND_TOKEN,
    KIND_UNCLASSIFIED,
    VALUE_FORM_EMPTY,
    VALUE_FORM_LITERAL,
    VALUE_FORM_PLACEHOLDER,
)

from tests.test_golden import reconstruct_pipeline

FIXTURE_ROOT = pathlib.Path(__file__).parent / "fixtures"


def configuration(**properties: str) -> ServiceConfiguration:
    """A service configured with these properties, all from one file."""
    return ServiceConfiguration(
        module="service",
        properties=dict(properties),
        origins={
            name: "service/src/main/resources/application.properties"
            for name in properties
        },
    )


class TestWhatCountsAsACredential:
    """Which property names say the property holds a credential."""

    @pytest.mark.parametrize(
        "name",
        [
            "spring.datasource.password",
            "spring.activemq.password",
            "spring.rabbitmq.password",
            "server.ssl.key-store-password",
            "server.ssl.key-password",
            "apikey.value",
            "apikey.validkeys",
            "github.token",
            "oauth.client-secret",
            "mail.credentials",
        ],
    )
    def test_a_credential_shaped_property_is_recognised(self, name: str) -> None:
        assert is_credential(name) is True

    @pytest.mark.parametrize(
        "name",
        [
            # Lakeside Mutual declares all four of these.
            "apikey.header",
            "token.header",
            "token.expiration",
            "spring.activemq.user",
            "spring.datasource.username",
            # And these are the shapes a wider table would start claiming.
            "spring.datasource.url",
            "spring.datasource.driver-class-name",
            "rate.limit.perMinute",
            "server.port",
            "jwt.algorithm",
            "server.ssl.key-store",
            "keycloak.realm.name",
        ],
    )
    def test_a_property_that_is_no_credential_is_not_recognised(
        self, name: str
    ) -> None:
        """The denial is the test: four of these are in the sample system.

        ``server.ssl.key-store`` is the subtle one - it names the file, and the
        password beside it is the credential.
        """
        assert is_credential(name) is False

    def test_an_owner_segment_is_needed_as_well_as_a_value_segment(self) -> None:
        """``apikey.value`` is a credential and ``response.value`` is not.

        The last segment says nothing on its own, so the segment before it has
        to name a credential. Keying on the last segment alone would miss the
        key Lakeside Mutual actually declares.
        """
        assert is_credential("apikey.value") is True
        assert is_credential("response.value") is False

    def test_a_single_segment_property_is_judged_on_its_own_name(self) -> None:
        assert is_credential("password") is True
        assert is_credential("port") is False

    def test_an_empty_name_is_no_credential(self) -> None:
        assert is_credential("") is False
        assert is_credential("   ") is False


class TestWhatKindOfCredential:
    """What the credential is for, which is what a report groups by."""

    @pytest.mark.parametrize(
        ("name", "kind"),
        [
            ("spring.datasource.password", KIND_DATABASE),
            ("spring.r2dbc.password", KIND_DATABASE),
            ("spring.activemq.password", KIND_BROKER),
            ("spring.kafka.ssl.key-password", KIND_BROKER),
            ("apikey.value", KIND_API_KEY),
            ("apikey.validkeys", KIND_API_KEY),
            ("token.value", KIND_TOKEN),
            ("github.token", KIND_TOKEN),
            ("server.ssl.key-store-password", KIND_KEY_STORE),
            ("management.server.ssl.key-store-password", KIND_KEY_STORE),
            ("unrecognised.service.credentials", KIND_UNCLASSIFIED),
        ],
    )
    def test_the_kind_is_read_from_the_name(self, name: str, kind: str) -> None:
        assert kind_of(name) == kind

    def test_the_prefix_decides_over_the_last_segment(self) -> None:
        """``password`` is the same segment under two stores.

        ``spring.kafka.ssl.key-password`` is the case that distinguishes the
        two tables: its last segment names a key store and its prefix names the
        broker it belongs to, and the broker is what a refactoring would move.
        """
        assert kind_of("spring.datasource.password") == KIND_DATABASE
        assert kind_of("spring.kafka.ssl.key-password") == KIND_BROKER

    def test_the_longest_prefix_wins(self) -> None:
        """``management.server.ssl.`` is not read as a plain ``server.``."""
        assert kind_of("management.server.ssl.key-store-password") == KIND_KEY_STORE

    def test_an_unnamed_kind_is_reported_rather_than_guessed(self) -> None:
        """A credential of unknown kind is still a credential."""
        assert kind_of("acme.widget.credentials") == KIND_UNCLASSIFIED


class TestTheFormOfTheValue:
    """The field the whole smell turns on."""

    def test_a_literal_is_a_literal(self) -> None:
        assert value_form("sa") == (VALUE_FORM_LITERAL, None)

    def test_a_placeholder_reports_the_name_it_references(self) -> None:
        assert value_form("${DB_PASSWORD}") == (
            VALUE_FORM_PLACEHOLDER,
            "DB_PASSWORD",
        )

    def test_a_placeholder_default_is_not_the_credential(self) -> None:
        """``${DB_PASSWORD:fallback}`` references a name and states a default.

        The form stays ``placeholder`` and the referenced name is reported.
        That a default exists is a fact of its own, below, because the
        detection's job is to judge it - and the default itself is a value, so
        it is never part of either.
        """
        form, placeholder = value_form("${DB_PASSWORD:fallback}")

        assert form == VALUE_FORM_PLACEHOLDER
        assert placeholder == "DB_PASSWORD"

    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ("${DB_PASSWORD:fallback}", True),
            ("${DB_PASSWORD}", False),
            ("${DB_PASSWORD:}", False),
            ("${DB_PASSWORD: }", False),
            ("sa", False),
            ("", False),
        ],
    )
    def test_a_default_is_reported_as_a_fact_and_never_as_a_value(
        self, value: str, expected: bool
    ) -> None:
        """A placeholder with a default is the credential in the repository.

        Whoever runs the system without setting the name gets the default, so
        the value is there after all. The fact says that, and only that.
        """
        assert has_default(value) is expected

    @pytest.mark.parametrize("value", ["", "   "])
    def test_no_value_at_all_is_neither_literal_nor_placeholder(
        self, value: str
    ) -> None:
        """An empty password is a real default on one store and injected on another."""
        assert value_form(value) == (VALUE_FORM_EMPTY, None)


class TestReadingAServiceConfiguration:
    """What a whole service yields, in the order it yields it."""

    def test_the_sample_systems_properties_yield_their_credentials(self) -> None:
        """Customer Core's own property set, trimmed to what matters.

        Three credential-shaped properties among six, and the three that are
        not are the ones a substring match would claim.
        """
        credentials = configured_credentials(
            configuration(
                **{
                    "spring.application.name": "customer-core",
                    "spring.datasource.username": "sa",
                    "spring.datasource.password": "sa",
                    "apikey.header": "Authorization",
                    "apikey.validkeys": "one;two;three",
                    "token.header": "X-Auth-Token",
                }
            )
        )

        assert [credential.property_name for credential in credentials] == [
            "apikey.validkeys",
            "spring.datasource.password",
        ]
        assert [credential.kind for credential in credentials] == [
            KIND_API_KEY,
            KIND_DATABASE,
        ]
        assert all(
            credential.value_form == VALUE_FORM_LITERAL for credential in credentials
        )
        assert all(credential.profile is None for credential in credentials)
        assert all(credential.value_source is not None for credential in credentials)

    def test_several_keys_in_one_property_are_one_fact(self) -> None:
        """``apikey.validkeys`` holds three keys of Lakeside Mutual.

        One property, one fact. Three facts would need the value split, which
        is closer to handling the value than this reconstruction goes - and the
        refactoring is the same piece of work either way.
        """
        credentials = configured_credentials(
            configuration(**{"apikey.validkeys": "one;two;three"})
        )

        assert len(credentials) == 1

    def test_a_profile_restating_a_credential_is_a_fact_of_its_own(self) -> None:
        """A credential in ``application-test.properties`` is in the repository.

        Whether it guards anything is the reader's judgement, so the profile is
        reported rather than the fact dropped.
        """
        credentials = configured_credentials(
            ServiceConfiguration(
                module="service",
                properties={"spring.datasource.password": "${DB_PASSWORD}"},
                profile_properties={"test": {"spring.datasource.password": "test"}},
                origins={
                    "spring.datasource.password": "service/application.properties",
                    "test:spring.datasource.password": (
                        "service/application-test.properties"
                    ),
                },
            )
        )

        assert len(credentials) == 2
        assert credentials[0].profile is None
        assert credentials[0].value_form == VALUE_FORM_PLACEHOLDER
        assert credentials[1].profile == "test"
        assert credentials[1].value_form == VALUE_FORM_LITERAL
        assert credentials[1].value_source is not None
        assert credentials[1].value_source.endswith("application-test.properties")

    def test_a_service_configuring_no_credential_yields_nothing(self) -> None:
        """Not an empty finding, and not Spring's defaults: nothing.

        A service may genuinely hold no credential. Lakeside Mutual's
        monitoring server is one.
        """
        assert (
            configured_credentials(
                configuration(
                    **{"spring.application.name": "admin", "server.port": "9000"}
                )
            )
            == []
        )


@pytest.mark.golden
class TestTheValueNeverLeavesTheSources:
    """The hard rule of this fact, asserted over the serialised facts.

    The facts sit on the operation nodes, so the whole pipeline runs and the
    operation phase's output is what is searched.
    """

    def test_no_credential_value_reaches_the_facts(self) -> None:
        """The fixture states four literal credentials. None of them is reported.

        A reconstruction that copies a password into MongoDB and from there
        into a generated model has published it into two more places and made
        the smell worse.
        """
        reported = json.dumps(
            reconstruct_pipeline(FIXTURE_ROOT / "s2s-credentials")["operation"]
        )

        assert "spring.datasource.password" in reported
        assert "literal" in reported
        for value in ["fixture-api-key", "changeit", '"sa"', '"secret"']:
            assert value not in reported

    def test_the_referenced_name_is_reported_and_the_default_is_not(self) -> None:
        """``${ACTIVEMQ_PASSWORD:fallback}`` of the fixture.

        The name a placeholder references is architecture information - it says
        where the credential is expected to come from. The default beside it is
        a value, so it stays out.
        """
        reported = json.dumps(
            reconstruct_pipeline(FIXTURE_ROOT / "s2s-credentials")["operation"]
        )

        assert "ACTIVEMQ_PASSWORD" in reported
        assert '"hasDefault": "true"' in reported
        assert "fallback" not in reported
