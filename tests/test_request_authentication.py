"""The request-authentication facts of smell §3.8, *Unauthenticated traffic*.

What ``mrf/plugins/service/spring/authentication.py`` reads from a service's
security configuration - the filter its chain registers, the mechanism the
chain enables, the properties that name the header and hold the accepted
keys - and from the interceptors of its HTTP clients. The reader never says
whether a check is sufficient and never reads a credential's value; the
tests here check that every fact is reported as the sources write it, and
that a shape the reader cannot read is *unresolved* rather than either
answer.

The fixture ``tests/fixtures/request-authentication`` runs the same shapes
through the pipeline; see its README.
"""

import pathlib

import pytest
from mrf.plugins.service.spring.authentication import (
    call_credential_data,
    is_credential_interceptor,
    read_call_credentials,
    read_request_authentication,
    request_authentication_data,
)
from mrf.utilities.authentication import (
    AUTHORITY_PROPERTY,
    CALL_CREDENTIAL,
    CREDENTIAL_KIND,
    CREDENTIAL_PROPERTY,
    ENFORCEMENT,
    ENFORCEMENT_DELEGATED,
    ENFORCEMENT_LOCAL,
    ENFORCEMENT_UNRESOLVED,
    FILTER,
    HEADER,
    HEADER_PROPERTY,
    KEY_SET_PROPERTY,
    MECHANISM,
    MECHANISM_API_KEY,
    MECHANISM_BASIC,
    MECHANISM_BEARER_TOKEN,
    MECHANISM_MUTUAL_TLS,
    MECHANISM_NONE,
    MECHANISM_OIDC,
    MECHANISM_SESSION,
    MECHANISM_UNRESOLVED,
    PATTERN,
    REQUEST_AUTHENTICATION,
    SCOPE,
    SCOPE_ALL_REQUESTS,
    SCOPE_PATH_PATTERN,
    SCOPE_UNRESOLVED,
    VALUE_SOURCE,
)
from mrf.utilities.java_utils import get_class_from_tree, parse_java_file

from tests.test_golden import reconstruct_pipeline, reset_handler

FIXTURE = pathlib.Path(__file__).parent / "fixtures" / "request-authentication"
PATH = "service/src/main/java/com/example/WebSecurityConfiguration.java"

PREAMBLE = """
package com.example;

import org.springframework.context.annotation.Bean;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
"""

NO_OTHER_CLASS = {}.get
"""A lookup that knows no other class's source."""


def chain(body: str) -> str:
    """A configuration class whose chain is the given builder expression."""
    return (
        PREAMBLE
        + """
public class WebSecurityConfiguration {
    @Value("${apikey.header}")
    private String apiKeyHeader;

    @Value("${apikey.validkeys}")
    private String validKeys;

    @Bean
    public TokenFilter tokenFilter(HttpSecurity http) { return new TokenFilter(); }

    @Bean
    public SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        final ApiKeyAuthFilter filter = new ApiKeyAuthFilter(apiKeyHeader);
        http
"""
        + body
        + """;
        return http.build();
    }
}
"""
    )


def checks(body: str, lookup=NO_OTHER_CLASS):
    return read_request_authentication(chain(body), PATH, lookup)


class TestTheFilterIsResolved:
    def test_a_filter_held_in_a_local_is_resolved_to_its_class(self) -> None:
        (check,) = checks(".addFilter(filter)")
        assert check.filter == "ApiKeyAuthFilter"
        assert check.mechanism == MECHANISM_API_KEY

    def test_a_filter_constructed_inline(self) -> None:
        (check,) = checks(
            '.addFilterBefore(new ApiKeyAuthFilter("X-Api-Key"), Other.class)'
        )
        assert check.filter == "ApiKeyAuthFilter"
        assert check.mechanism == MECHANISM_API_KEY

    def test_a_filter_taken_from_a_bean_method(self) -> None:
        (check,) = checks(".addFilterBefore(tokenFilter(http), Other.class)")
        assert check.filter == "TokenFilter"
        assert check.mechanism == MECHANISM_BEARER_TOKEN

    def test_a_filter_from_a_helper_is_unresolved(self) -> None:
        (check,) = checks(".addFilterAfter(filters.build(), Other.class)")
        assert check.filter == "filters.build()"
        assert check.mechanism == MECHANISM_UNRESOLVED

    def test_a_class_the_vocabulary_does_not_name_is_unresolved(self) -> None:
        (check,) = checks(".addFilter(new AuditFilter())")
        assert check.filter == "AuditFilter"
        assert check.mechanism == MECHANISM_UNRESOLVED

    @pytest.mark.parametrize(
        ("name", "mechanism"),
        [
            ("ApiTokenFilter", MECHANISM_API_KEY),
            ("JwtAuthenticationFilter", MECHANISM_BEARER_TOKEN),
            ("BearerFilter", MECHANISM_BEARER_TOKEN),
            ("X509Filter", MECHANISM_MUTUAL_TLS),
            ("OidcLoginFilter", MECHANISM_OIDC),
        ],
    )
    def test_the_class_name_says_the_mechanism(self, name: str, mechanism: str) -> None:
        (check,) = checks(f".addFilter(new {name}())")
        assert check.mechanism == mechanism


class TestTheProperties:
    def test_the_configuration_class_properties_are_read(self) -> None:
        (check,) = checks(".addFilter(filter)")
        assert check.header_property == "apikey.header"
        assert check.key_set_property == "apikey.validkeys"

    def test_the_filter_class_properties_are_read_first(self) -> None:
        filter_source = """
        public class TokenFilter {
            @Value("${token.header}") private String header;
            @Value("${token.expiration}") private long expiration;
        }
        """
        (check,) = checks(
            ".addFilterBefore(tokenFilter(http), Other.class)",
            {"TokenFilter": filter_source}.get,
        )
        assert check.header_property == "token.header"
        # ``token.expiration`` is not a credential and the configuration's
        # ``apikey.validkeys`` belongs to the other filter's vocabulary; the
        # reader still names it, because it cannot tell which filter reads it.
        assert check.key_set_property == "apikey.validkeys"

    def test_the_header_property_decides_where_the_class_name_does_not(self) -> None:
        source = (
            PREAMBLE
            + """
        public class WebSecurityConfiguration {
            @Value("${apikey.header}") private String header;
            @Bean
            public SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
                http.addFilter(new PrincipalFilter(header));
                return http.build();
            }
        }
        """
        )
        (check,) = read_request_authentication(source, PATH, NO_OTHER_CLASS)
        assert check.mechanism == MECHANISM_API_KEY
        assert check.header_property == "apikey.header"

    def test_no_value_is_ever_read(self) -> None:
        data = request_authentication_data(checks(".addFilter(filter)"))
        assert "validKeys" not in str(data[0].values)
        assert set(data[0].values) == {
            MECHANISM,
            FILTER,
            HEADER_PROPERTY,
            KEY_SET_PROPERTY,
            SCOPE,
            ENFORCEMENT,
            VALUE_SOURCE,
        }


class TestTheChainMechanisms:
    def test_http_basic(self) -> None:
        (check,) = checks(".httpBasic(basic -> {})")
        assert check.mechanism == MECHANISM_BASIC
        assert check.filter is None

    def test_a_resource_server_is_openid_connect(self) -> None:
        (check,) = checks(".oauth2ResourceServer(oauth2 -> oauth2.jwt(jwt -> {}))")
        assert check.mechanism == MECHANISM_OIDC

    def test_x509_is_mutual_tls(self) -> None:
        (check,) = checks('.x509(x -> x.subjectPrincipalRegex("CN=(.*?),"))')
        assert check.mechanism == MECHANISM_MUTUAL_TLS

    def test_a_form_login_is_a_session(self) -> None:
        (check,) = checks('.formLogin(form -> form.loginPage("/login"))')
        assert check.mechanism == MECHANISM_SESSION

    @pytest.mark.parametrize(
        "body",
        [
            ".httpBasic(AbstractHttpConfigurer::disable)",
            ".httpBasic(basic -> basic.disable())",
            ".httpBasic().disable()",
        ],
    )
    def test_a_mechanism_switched_off_is_not_a_check(self, body: str) -> None:
        (check,) = checks(body)
        assert check.mechanism == MECHANISM_NONE

    def test_a_filter_and_a_mechanism_are_two_checks(self) -> None:
        found = checks(".addFilter(filter).httpBasic(basic -> {})")
        assert [c.mechanism for c in found] == [MECHANISM_API_KEY, MECHANISM_BASIC]


class TestNothingIsAFact:
    def test_a_chain_with_no_check_says_none(self) -> None:
        (check,) = checks(".csrf(AbstractHttpConfigurer::disable)")
        assert check.mechanism == MECHANISM_NONE
        assert check.filter is None
        assert check.header_property is None
        assert check.scope == SCOPE_ALL_REQUESTS
        assert check.value_source == PATH

    def test_none_is_written_with_its_scope_and_source_only(self) -> None:
        # A chain that decides nothing has no enforcement either.
        (data,) = request_authentication_data(checks(".csrf(c -> c.disable())"))
        assert data.name == REQUEST_AUTHENTICATION
        assert data.values == {
            MECHANISM: MECHANISM_NONE,
            SCOPE: SCOPE_ALL_REQUESTS,
            VALUE_SOURCE: PATH,
        }


class TestTheScope:
    def test_an_unrestricted_chain_covers_all_requests(self) -> None:
        (check,) = checks(".addFilter(filter)")
        assert check.scope == SCOPE_ALL_REQUESTS
        assert check.pattern is None

    def test_a_restricted_chain_carries_its_patterns(self) -> None:
        (check,) = checks(
            '.securityMatcher("/api/**", "/internal/**").addFilter(filter)'
        )
        assert check.scope == SCOPE_PATH_PATTERN
        assert check.pattern == "/api/**,/internal/**"

    def test_a_restriction_the_reader_cannot_read_is_unresolved(self) -> None:
        (check,) = checks(".securityMatcher(apiPaths()).addFilter(filter)")
        assert check.scope == SCOPE_UNRESOLVED
        assert check.pattern is None

    def test_the_pattern_is_written_only_where_there_is_one(self) -> None:
        (data,) = request_authentication_data(
            checks('.securityMatcher("/api/**").addFilter(filter)')
        )
        assert data.values[SCOPE] == SCOPE_PATH_PATTERN
        assert data.values[PATTERN] == "/api/**"
        (data,) = request_authentication_data(checks(".addFilter(filter)"))
        assert PATTERN not in data.values


REMOTE_FILTER = """
public class RemoteTokenFilter {
    @Value("${token.header}") private String header;
    @Value("${authorization.introspection-url}") private String introspectionUrl;
    private final RestTemplate restTemplate = new RestTemplate();
}
"""

OPAQUE_PROPERTIES = {
    "server.port",
    "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
    "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
}
JWT_PROPERTIES = {"spring.security.oauth2.resourceserver.jwt.issuer-uri"}


class TestWhereTheDecisionIsTaken:
    """Smell §3.10: ``enforcement`` and ``authorityProperty`` on each check."""

    def test_an_api_key_against_the_own_set_is_local(self) -> None:
        (check,) = checks(".addFilter(filter)")
        assert check.enforcement == ENFORCEMENT_LOCAL
        assert check.authority_property is None

    def test_a_filter_holding_an_http_client_is_delegated(self) -> None:
        (check,) = checks(
            ".addFilterBefore(tokenFilter(http), Other.class)",
            {"TokenFilter": REMOTE_FILTER}.get,
        )
        assert check.enforcement == ENFORCEMENT_DELEGATED
        assert check.authority_property == "authorization.introspection-url"

    def test_an_unnamed_filter_is_unresolved(self) -> None:
        (check,) = checks(".addFilter(new AuditFilter())")
        assert check.enforcement == ENFORCEMENT_UNRESOLVED

    def test_a_chain_that_checks_nothing_decides_nothing(self) -> None:
        (check,) = checks(".csrf(AbstractHttpConfigurer::disable)")
        assert check.enforcement is None
        (data,) = request_authentication_data([check])
        assert ENFORCEMENT not in data.values

    def test_an_opaque_token_is_introspected_at_the_configured_uri(self) -> None:
        (check,) = read_request_authentication(
            chain(".oauth2ResourceServer(oauth2 -> oauth2.opaqueToken(opaque -> {}))"),
            PATH,
            NO_OTHER_CLASS,
            OPAQUE_PROPERTIES,
        )
        assert check.mechanism == MECHANISM_OIDC
        assert check.enforcement == ENFORCEMENT_DELEGATED
        assert check.authority_property == (
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri"
        )

    def test_a_jwt_is_verified_locally_against_the_issuer(self) -> None:
        (check,) = read_request_authentication(
            chain(".oauth2ResourceServer(oauth2 -> oauth2.jwt(jwt -> {}))"),
            PATH,
            NO_OTHER_CLASS,
            JWT_PROPERTIES,
        )
        assert check.enforcement == ENFORCEMENT_LOCAL
        assert (
            check.authority_property
            == "spring.security.oauth2.resourceserver.jwt.issuer-uri"
        )

    def test_an_authority_named_inline_wins_over_the_properties(self) -> None:
        (check,) = read_request_authentication(
            chain(
                ".oauth2ResourceServer(oauth2 -> oauth2.opaqueToken("
                'opaque -> opaque.introspectionUri("${auth.introspect}")))'
            ),
            PATH,
            NO_OTHER_CLASS,
            JWT_PROPERTIES,
        )
        assert check.enforcement == ENFORCEMENT_DELEGATED
        assert check.authority_property == "auth.introspect"

    def test_an_opaque_token_with_no_named_authority_is_still_delegated(self) -> None:
        (check,) = checks(
            ".oauth2ResourceServer(oauth2 -> oauth2.opaqueToken(o -> {}))"
        )
        assert check.enforcement == ENFORCEMENT_DELEGATED
        assert check.authority_property is None

    def test_basic_and_a_client_certificate_are_local(self) -> None:
        (check,) = checks(".httpBasic(basic -> {})")
        assert check.enforcement == ENFORCEMENT_LOCAL
        (check,) = checks(".x509(x -> {})")
        assert check.enforcement == ENFORCEMENT_LOCAL

    def test_the_facts_carry_the_two_keys_by_name_only(self) -> None:
        (data,) = request_authentication_data(
            read_request_authentication(
                chain(".oauth2ResourceServer(oauth2 -> oauth2.opaqueToken(o -> {}))"),
                PATH,
                NO_OTHER_CLASS,
                OPAQUE_PROPERTIES,
            )
        )
        assert data.values[ENFORCEMENT] == ENFORCEMENT_DELEGATED
        assert data.values[AUTHORITY_PROPERTY].endswith("introspection-uri")
        assert "auth-server" not in str(data.values)


AUTHORIZATION_FIXTURE = (
    pathlib.Path(__file__).parent / "fixtures" / "centralized-authorization"
)


@pytest.fixture(scope="module")
def authorization_services() -> dict[str, dict]:
    """The §3.10 fixture's microservices by name, through the Spring plugin."""
    reset_handler()
    return {
        m["name"]: m
        for m in reconstruct_pipeline(AUTHORIZATION_FIXTURE)["microservices"]
    }


class TestTheAuthorizationFixture:
    def test_the_introspecting_service_delegates(self, authorization_services) -> None:
        (check,) = facts(
            authorization_services["Introspecting"], REQUEST_AUTHENTICATION
        )
        assert check[ENFORCEMENT] == ENFORCEMENT_DELEGATED
        assert check[AUTHORITY_PROPERTY] == (
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri"
        )

    def test_the_issued_service_decides_locally(self, authorization_services) -> None:
        (check,) = facts(authorization_services["Issued"], REQUEST_AUTHENTICATION)
        assert check[ENFORCEMENT] == ENFORCEMENT_LOCAL
        assert (
            check[AUTHORITY_PROPERTY]
            == "spring.security.oauth2.resourceserver.jwt.issuer-uri"
        )

    def test_the_remote_filter_delegates(self, authorization_services) -> None:
        (check,) = facts(authorization_services["Remote"], REQUEST_AUTHENTICATION)
        assert check[FILTER] == "RemoteTokenFilter"
        assert check[ENFORCEMENT] == ENFORCEMENT_DELEGATED
        assert check[AUTHORITY_PROPERTY] == "authorization.introspection-url"


INTERCEPTOR_PATH = "service/src/main/java/com/example/HeaderRequestInterceptor.java"


def interceptor(interfaces: str, fields: str, body: str) -> str:
    return f"""
package com.example;

public class HeaderRequestInterceptor implements {interfaces} {{
    {fields}
    public void apply(RequestTemplate template) {{
        {body}
    }}
}}
"""


def credentials(interfaces: str, fields: str, body: str):
    source = interceptor(interfaces, fields, body)
    clazz = get_class_from_tree(parse_java_file(source))
    assert is_credential_interceptor(clazz)
    return read_call_credentials(clazz, source, INTERCEPTOR_PATH)


API_KEY_FIELDS = """
    @Value("${apikey.header}") private String apiKeyHeader;
    @Value("${apikey.value}") private String apiKeyValue;
"""


class TestTheCallerHalf:
    def test_a_class_that_is_no_interceptor_is_not_read(self) -> None:
        source = "package com.example; public class Plain { }"
        clazz = get_class_from_tree(parse_java_file(source))
        assert not is_credential_interceptor(clazz)

    def test_header_and_key_from_properties(self) -> None:
        (credential,) = credentials(
            "ClientHttpRequestInterceptor",
            API_KEY_FIELDS,
            'headers.set(apiKeyHeader, "Bearer " + apiKeyValue);',
        )
        assert credential.credential_kind == MECHANISM_API_KEY
        assert credential.header_property == "apikey.header"
        assert credential.header is None
        assert credential.credential_property == "apikey.value"

    def test_a_literal_header_through_feign(self) -> None:
        (credential,) = credentials(
            "RequestInterceptor",
            API_KEY_FIELDS,
            'template.header("Authorization", "Bearer " + apiKeyValue);'
            ' template.header("Accept", "application/json");',
        )
        assert credential.header == "Authorization"
        assert credential.header_property is None
        assert credential.credential_kind == MECHANISM_API_KEY

    def test_the_accept_header_is_not_a_credential(self) -> None:
        assert (
            credentials(
                "RequestInterceptor",
                API_KEY_FIELDS,
                'template.header("Accept", "application/json");',
            )
            == []
        )

    def test_a_constant_of_http_headers_is_the_header(self) -> None:
        (credential,) = credentials(
            "ClientHttpRequestInterceptor",
            '@Value("${token.value}") private String token;',
            'headers.add(HttpHeaders.AUTHORIZATION, "Bearer " + token);',
        )
        assert credential.header == "Authorization"
        assert credential.credential_kind == MECHANISM_BEARER_TOKEN
        assert credential.credential_property == "token.value"

    def test_basic_auth_through_the_helper(self) -> None:
        (credential,) = credentials(
            "ClientHttpRequestInterceptor",
            '@Value("${reporting.user}") private String user;'
            ' @Value("${reporting.password}") private String password;',
            "headers.setBasicAuth(user, password);",
        )
        assert credential.credential_kind == MECHANISM_BASIC
        assert credential.header == "Authorization"
        assert credential.credential_property == "reporting.user"

    def test_bearer_auth_through_the_helper(self) -> None:
        (credential,) = credentials(
            "ExchangeFilterFunction",
            '@Value("${service.token}") private String token;',
            "headers.setBearerAuth(token);",
        )
        assert credential.credential_kind == MECHANISM_BEARER_TOKEN
        assert credential.credential_property == "service.token"

    def test_a_scheme_decides_where_the_property_name_does_not(self) -> None:
        (credential,) = credentials(
            "ClientHttpRequestInterceptor",
            '@Value("${upstream.secret}") private String secret;',
            'headers.set("Authorization", "Basic " + secret);',
        )
        assert credential.credential_kind == MECHANISM_BASIC
        assert credential.credential_property == "upstream.secret"

    def test_a_literal_credential_is_never_carried(self) -> None:
        (credential,) = credentials(
            "ClientHttpRequestInterceptor",
            "",
            'headers.set("Authorization", "Bearer 0123456789abcdef");',
        )
        assert credential.credential_kind == MECHANISM_BEARER_TOKEN
        assert credential.credential_property is None
        (data,) = call_credential_data([credential])
        assert "0123456789abcdef" not in str(data.values)

    def test_the_facts_as_written(self) -> None:
        (data,) = call_credential_data(
            credentials(
                "ClientHttpRequestInterceptor",
                API_KEY_FIELDS,
                'headers.set(apiKeyHeader, "Bearer " + apiKeyValue);',
            )
        )
        assert data.name == CALL_CREDENTIAL
        assert data.values == {
            CREDENTIAL_KIND: MECHANISM_API_KEY,
            HEADER_PROPERTY: "apikey.header",
            CREDENTIAL_PROPERTY: "apikey.value",
            VALUE_SOURCE: INTERCEPTOR_PATH,
        }
        assert HEADER not in data.values


@pytest.fixture(scope="module")
def services() -> dict[str, dict]:
    """The fixture's microservices by name, through the Spring plugin."""
    reset_handler()
    return {m["name"]: m for m in reconstruct_pipeline(FIXTURE)["microservices"]}


def facts(service: dict, name: str) -> list[dict]:
    return [d["values"] for d in service["data"] if d["name"] == name]


class TestThroughThePipeline:
    """The fixture, through the Spring plugin: the facts land on the service."""

    def test_every_configured_service_carries_a_check(self, services: dict) -> None:
        for name in ("Keyed", "Tokened", "Open", "Basic", "Odd"):
            assert facts(services[name], REQUEST_AUTHENTICATION), name

    def test_the_keyed_service(self, services: dict) -> None:
        (check,) = facts(services["Keyed"], REQUEST_AUTHENTICATION)
        assert check[MECHANISM] == MECHANISM_API_KEY
        assert check[FILTER] == "ApiKeyAuthFilter"
        assert check[HEADER_PROPERTY] == "apikey.header"
        assert check[KEY_SET_PROPERTY] == "apikey.validkeys"

    def test_the_tokened_service_reads_its_filter_class(self, services: dict) -> None:
        (check,) = facts(services["Tokened"], REQUEST_AUTHENTICATION)
        assert check[MECHANISM] == MECHANISM_BEARER_TOKEN
        assert check[HEADER_PROPERTY] == "token.header"
        assert KEY_SET_PROPERTY not in check
        assert check[SCOPE] == SCOPE_PATH_PATTERN
        assert check[PATTERN] == "/api/**,/internal/**"

    def test_the_open_service_says_none(self, services: dict) -> None:
        (check,) = facts(services["Open"], REQUEST_AUTHENTICATION)
        assert check[MECHANISM] == MECHANISM_NONE

    def test_the_caller_carries_three_credentials(self, services: dict) -> None:
        found = facts(services["Caller"], CALL_CREDENTIAL)
        assert sorted(c[CREDENTIAL_KIND] for c in found) == [
            MECHANISM_API_KEY,
            MECHANISM_API_KEY,
            MECHANISM_BASIC,
        ]
        assert not facts(services["Caller"], REQUEST_AUTHENTICATION)
