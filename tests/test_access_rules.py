"""Tests for the reconstruction of a service's access control.

Smell §3.1 of Ponce et al. (2022), *Insufficient access control*. The golden
fixture ``access-control`` states the expected facts; what is tested here is
what the fixture cannot say as clearly:

**That the chain is read where the annotation is not there.** The sources are
the shapes of Lakeside Mutual's four configuration classes, which guard almost
nothing with ``@PreAuthorize`` and nearly everything through the chain.

**Precision.** A CORS registration, a filter, a session policy and an
exception handler sit in the same statement as the rules and are not rules.

**That the reader says so where it cannot read.** A matcher fed from a
method, a terminal the vocabulary does not name, a chain opened and not
readable: ``unresolved``, never open and never guarded.

Nothing here touches MongoDB.
"""

import pytest
from mrf.plugins.service.spring.security import (
    AccessRule,
    is_security_configuration,
    method_security_data,
    read_security_configuration,
    security_data,
)
from mrf.utilities.java_utils import get_class_from_tree, parse_java_file
from mrf.utilities.security import (
    ACCESS_AUTHENTICATED,
    ACCESS_HAS_AUTHORITY,
    ACCESS_HAS_ROLE,
    ACCESS_PERMIT_ALL,
    ACCESS_RULE,
    ACCESS_UNRESOLVED,
    ANY_REQUEST,
    AUTHORIZATION_CONFIGURED,
    AUTHORIZATION_NONE,
    AUTHORIZATION_UNRESOLVED,
    SECURITY_FILTER_CHAIN,
)

PATH = "service/src/main/java/com/example/service/WebSecurityConfiguration.java"

PREAMBLE = """package com.example.service;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
"""

CUSTOMER_CORE = (
    PREAMBLE
    + """
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
public class WebSecurityConfiguration {
    private static final String[] AUTH_WHITELIST = {
            // -- swagger ui
            "/swagger-ui.html",
            "/swagger-ui/**",
            "/v3/api-docs/**",
            "/webjars/**",
            // spring-boot-starter-actuator health checks and other info
            "/actuator/**",
            "/actuator",
            // H2 Console
            "/console/**",
            // Spring Web Services
            "/ws/**",
            "/ws",
            // Thymeleaf demo FE
            "/customercorefe",
    };

    @Bean
    public SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        final APIKeyAuthFilter filter = new APIKeyAuthFilter(apiKeyHeader);
        http
                .headers(headers -> headers
                        .frameOptions(HeadersConfigurer.FrameOptionsConfig::disable)
                )
                .csrf(AbstractHttpConfigurer::disable)
                .exceptionHandling(exceptionHandling -> exceptionHandling
                        .authenticationEntryPoint((req, res, e) -> res.sendError(401))
                )
                .sessionManagement(sessionManagement -> sessionManagement
                        .sessionCreationPolicy(STATELESS)
                )
                .addFilter(filter)
                .authorizeHttpRequests(authorizeHttpRequests -> authorizeHttpRequests
                        .requestMatchers(AUTH_WHITELIST).permitAll()
                        .anyRequest().authenticated()
                );
        return http.build();
    }
}
"""
)

SELF_SERVICE = (
    PREAMBLE
    + """
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
public class WebSecurityConfiguration {
    private static final String[] AUTH_WHITELIST = {
            "/actuator/**",
            "/cities",
            "/cities/**",
    };

    @Bean
    public SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http
                .csrf(AbstractHttpConfigurer::disable)
                .authorizeHttpRequests(authorizationManagerRequestMatcherRegistry ->
                        authorizationManagerRequestMatcherRegistry
                                .requestMatchers(HttpMethod.OPTIONS, "/**").permitAll()
                                .requestMatchers(AUTH_WHITELIST).permitAll()
                                .anyRequest().authenticated()
                )
                .addFilterBefore(tokenFilter(http), TokenFilter.class);
        return http.build();
    }

    @Bean
    UrlBasedCorsConfigurationSource corsConfigurationSource() {
        UrlBasedCorsConfigurationSource source = new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/**", configuration);
        return source;
    }
}
"""
)

POLICY_MANAGEMENT = (
    PREAMBLE
    + """
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
public class WebSecurityConfiguration {
    @Bean
    public SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http
                .csrf(AbstractHttpConfigurer::disable)
                .sessionManagement(sessionManagement -> sessionManagement
                        .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
                );
        return http.build();
    }

    @Bean
    public UrlBasedCorsConfigurationSource corsConfigurationSource() {
        UrlBasedCorsConfigurationSource source = new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/customers*", configuration);
        source.registerCorsConfiguration("/customers/*", configuration);
        return source;
    }
}
"""
)


def configuration_of(source: str):
    """The class and the facts the reader produces for it."""
    clazz = get_class_from_tree(parse_java_file(source))
    return clazz, read_security_configuration(clazz, source, PATH)


class TestTheChainIsRead:
    """The path rules of the chain, in the shapes Lakeside Mutual writes them."""

    def test_a_whitelist_constant_becomes_one_declared_open_rule_per_pattern(
        self,
    ) -> None:
        _, configuration = configuration_of(CUSTOMER_CORE)

        whitelisted = [r for r in configuration.rules if r.declared_open]
        assert [r.pattern for r in whitelisted] == [
            "/swagger-ui.html",
            "/swagger-ui/**",
            "/v3/api-docs/**",
            "/webjars/**",
            "/actuator/**",
            "/actuator",
            "/console/**",
            "/ws/**",
            "/ws",
            "/customercorefe",
        ]
        assert {r.access for r in whitelisted} == {ACCESS_PERMIT_ALL}

    def test_any_request_is_reported_by_its_own_name_and_last(self) -> None:
        _, configuration = configuration_of(CUSTOMER_CORE)

        last = configuration.rules[-1]
        assert last.pattern == ANY_REQUEST
        assert last.access == ACCESS_AUTHENTICATED
        assert last.declared_open is False

    def test_a_method_limited_matcher_carries_the_method(self) -> None:
        _, configuration = configuration_of(SELF_SERVICE)

        first = configuration.rules[0]
        assert first.pattern == "/**"
        assert first.method == "OPTIONS"
        assert first.access == ACCESS_PERMIT_ALL
        assert first.declared_open is False
        assert [r.method for r in configuration.rules[1:]] == [None] * 4

    def test_the_chain_fact_says_what_the_class_states(self) -> None:
        _, configuration = configuration_of(CUSTOMER_CORE)

        chain = configuration.chain
        assert chain.authorization == AUTHORIZATION_CONFIGURED
        assert chain.csrf_disabled is True
        assert chain.method_security is True
        assert chain.value_source == PATH

    def test_every_rule_names_the_file_it_was_read_from(self) -> None:
        _, configuration = configuration_of(SELF_SERVICE)

        assert {r.value_source for r in configuration.rules} == {PATH}


class TestAChainWithoutAuthorization:
    """Two of Lakeside Mutual's backends build a chain that authorizes nothing."""

    def test_is_reported_as_none_with_no_rule(self) -> None:
        _, configuration = configuration_of(POLICY_MANAGEMENT)

        assert configuration.chain.authorization == AUTHORIZATION_NONE
        assert configuration.rules == []

    def test_still_states_csrf_and_method_security(self) -> None:
        _, configuration = configuration_of(POLICY_MANAGEMENT)

        assert configuration.chain.csrf_disabled is True
        assert configuration.chain.method_security is True


class TestPrecision:
    """What sits beside the rules and is not one."""

    @pytest.mark.parametrize("source", [CUSTOMER_CORE, SELF_SERVICE, POLICY_MANAGEMENT])
    def test_cors_filters_headers_and_sessions_are_not_rules(self, source: str) -> None:
        _, configuration = configuration_of(source)

        patterns = [r.pattern for r in configuration.rules]
        assert "/customers*" not in patterns
        assert "/customers/*" not in patterns
        assert not any("Filter" in p for p in patterns)
        assert not any("sessionCreationPolicy" in p for p in patterns)
        assert not any("sendError" in p for p in patterns)

    def test_a_rule_is_counted_once_per_pattern_not_per_matcher(self) -> None:
        source = (
            PREAMBLE
            + """
public class WebSecurityConfiguration {
    @Bean
    public SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(a -> a
                .requestMatchers("/a/**", "/b/**").hasAnyRole("ADMIN", "OPS")
                .anyRequest().denyAll());
        return http.build();
    }
}
"""
        )
        _, configuration = configuration_of(source)

        assert configuration.rules == [
            AccessRule("/a/**", ACCESS_HAS_ROLE, "ADMIN,OPS", None, False, PATH),
            AccessRule("/b/**", ACCESS_HAS_ROLE, "ADMIN,OPS", None, False, PATH),
            AccessRule(ANY_REQUEST, "denyAll", None, None, False, PATH),
        ]


class TestWhatCannotBeRead:
    """Unresolved is the answer where the reader has no evidence, not open."""

    def test_a_matcher_fed_from_a_method_is_unresolved(self) -> None:
        source = (
            PREAMBLE
            + """
public class WebSecurityConfiguration {
    @Bean
    public SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(a -> a
                .requestMatchers(publicPaths()).permitAll()
                .anyRequest().authenticated());
        return http.build();
    }
}
"""
        )
        _, configuration = configuration_of(source)

        assert configuration.rules[0] == AccessRule(
            "publicPaths()", ACCESS_UNRESOLVED, None, None, False, PATH
        )
        assert configuration.rules[1].access == ACCESS_AUTHENTICATED

    def test_a_terminal_outside_the_vocabulary_is_unresolved(self) -> None:
        source = (
            PREAMBLE
            + """
public class WebSecurityConfiguration {
    @Bean
    public SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(a -> a
                .requestMatchers("/internal/**").hasIpAddress("10.0.0.0/8")
                .requestMatchers("/x/**").access(manager)
                .anyRequest().authenticated());
        return http.build();
    }
}
"""
        )
        _, configuration = configuration_of(source)

        assert [r.access for r in configuration.rules] == [
            ACCESS_UNRESOLVED,
            ACCESS_UNRESOLVED,
            ACCESS_AUTHENTICATED,
        ]
        assert [r.pattern for r in configuration.rules[:2]] == ["/internal/**", "/x/**"]

    def test_a_block_the_reader_cannot_open_makes_the_chain_unresolved(self) -> None:
        source = (
            PREAMBLE
            + """
public class WebSecurityConfiguration {
    @Bean
    public SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(this::rules);
        return http.build();
    }
}
"""
        )
        _, configuration = configuration_of(source)

        assert configuration.chain.authorization == AUTHORIZATION_UNRESOLVED
        assert configuration.rules == []

    def test_a_constant_initialised_from_elsewhere_is_unresolved(self) -> None:
        source = (
            PREAMBLE
            + """
public class WebSecurityConfiguration {
    private static final String[] OPEN = Paths.open();

    @Bean
    public SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(a -> a.requestMatchers(OPEN).permitAll());
        return http.build();
    }
}
"""
        )
        _, configuration = configuration_of(source)

        assert configuration.rules == [
            AccessRule("OPEN", ACCESS_UNRESOLVED, None, None, False, PATH)
        ]


class TestTheLegacyShape:
    """Before Spring Security 5.7: a subclass and a chain without a lambda."""

    SOURCE = (
        PREAMBLE
        + """
public class WebSecurityConfiguration extends WebSecurityConfigurerAdapter {
    private static final String HEALTH = "/health";

    @Override
    protected void configure(HttpSecurity http) throws Exception {
        http
            .authorizeRequests()
                .antMatchers(HEALTH).permitAll()
                .antMatchers(HttpMethod.POST, "/orders").hasAuthority("ORDER_WRITE")
                .anyRequest().authenticated()
                .and()
            .csrf().disable();
    }
}
"""
    )

    def test_is_recognised_by_its_base_class(self) -> None:
        clazz, _ = configuration_of(self.SOURCE)

        assert is_security_configuration(clazz) is True

    def test_its_rules_and_csrf_are_read_from_the_one_statement(self) -> None:
        _, configuration = configuration_of(self.SOURCE)

        assert configuration.rules == [
            AccessRule("/health", ACCESS_PERMIT_ALL, None, None, True, PATH),
            AccessRule(
                "/orders", ACCESS_HAS_AUTHORITY, "ORDER_WRITE", "POST", False, PATH
            ),
            AccessRule(ANY_REQUEST, ACCESS_AUTHENTICATED, None, None, False, PATH),
        ]
        assert configuration.chain.csrf_disabled is True
        assert configuration.chain.method_security is False


class TestWhatIsAConfiguration:
    """The three shapes a security configuration comes in, and one that is none."""

    @pytest.mark.parametrize(
        ("label", "body"),
        [
            ("the annotation", "@EnableWebSecurity\npublic class C {}"),
            (
                "a bean returning the chain",
                "public class C {\n  @Bean\n"
                "  public SecurityFilterChain f(HttpSecurity h) { return null; }\n}",
            ),
            (
                "the legacy base class",
                "public class C extends WebSecurityConfigurerAdapter {}",
            ),
        ],
    )
    def test_is_recognised(self, label: str, body: str) -> None:
        clazz = get_class_from_tree(parse_java_file("package a;\n" + body + "\n"))

        assert is_security_configuration(clazz) is True, label

    def test_a_configuration_class_without_security_is_none(self) -> None:
        clazz = get_class_from_tree(
            parse_java_file(
                "package a;\n@Configuration\npublic class C {\n"
                "  @Bean\n  public UrlBasedCorsConfigurationSource cors() "
                "{ return null; }\n}\n"
            )
        )

        assert is_security_configuration(clazz) is False


class TestMethodSecurity:
    """The three annotations under one aspect, each naming its mechanism."""

    @pytest.mark.parametrize(
        ("annotation", "expected"),
        [
            (
                "@PreAuthorize(\"hasRole('ADMIN')\")",
                {"value": "hasRole('ADMIN')", "mechanism": "preAuthorize"},
            ),
            ('@Secured("ROLE_ADMIN")', {"value": "ROLE_ADMIN", "mechanism": "secured"}),
            (
                '@Secured({"ROLE_ADMIN", "ROLE_OPS"})',
                {"value": "ROLE_ADMIN,ROLE_OPS", "mechanism": "secured"},
            ),
            ('@RolesAllowed("ADMIN")', {"value": "ADMIN", "mechanism": "rolesAllowed"}),
            (
                '@RolesAllowed(value = {"ADMIN"})',
                {"value": "ADMIN", "mechanism": "rolesAllowed"},
            ),
        ],
    )
    def test_is_reported_with_its_mechanism(
        self, annotation: str, expected: dict[str, str]
    ) -> None:
        source = (
            f"package a;\npublic class C {{\n  {annotation}\n"
            "  public void m() {}\n}\n"
        )
        clazz = get_class_from_tree(parse_java_file(source))

        data = method_security_data(clazz.methods[0].annotations[0])

        assert data is not None
        assert data.name == "PreAuthorize"
        assert data.values == expected

    def test_another_annotation_is_not_method_security(self) -> None:
        source = (
            'package a;\npublic class C {\n  @GetMapping("/x")\n'
            "  public void m() {}\n}\n"
        )
        clazz = get_class_from_tree(parse_java_file(source))

        assert method_security_data(clazz.methods[0].annotations[0]) is None


class TestTheFacts:
    """How a configuration becomes meta-data on the microservice."""

    def test_the_chain_comes_first_then_one_entry_per_rule(self) -> None:
        _, configuration = configuration_of(SELF_SERVICE)

        data = security_data(configuration)

        assert [d.name for d in data] == [SECURITY_FILTER_CHAIN] + [ACCESS_RULE] * 5
        assert data[0].values == {
            "authorization": AUTHORIZATION_CONFIGURED,
            "csrfDisabled": "true",
            "methodSecurity": "true",
            "valueSource": PATH,
        }
        assert data[1].values == {
            "pattern": "/**",
            "access": ACCESS_PERMIT_ALL,
            "method": "OPTIONS",
            "valueSource": PATH,
        }
        assert data[2].values == {
            "pattern": "/actuator/**",
            "access": ACCESS_PERMIT_ALL,
            "declaredOpen": "true",
            "valueSource": PATH,
        }

    def test_a_key_is_absent_rather_than_empty(self) -> None:
        _, configuration = configuration_of(CUSTOMER_CORE)

        last = security_data(configuration)[-1]

        assert "role" not in last.values
        assert "method" not in last.values
        assert "declaredOpen" not in last.values
