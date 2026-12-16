"""What a service's Spring Security configuration states about access control.

The security smell *Insufficient access control* - §3.1 of Ponce et al. (2022)
- is a microservice that does not restrict who may invoke which of its
operations. Spring states the restriction at two levels: per operation, as an
annotation on the method, and per path, as a rule of the ``SecurityFilterChain``
the service builds. The Spring plugin already carried the annotation; this
module reads the chain, because a system that authorizes through the chain
alone - Lakeside Mutual does - would otherwise read as a system that does
not authorize at all.

Read by **name**, as :mod:`mrf.plugins.service.node.javascript` reads a gRPC
credential: the block ``authorizeHttpRequests(...)`` is found in the source
text, and inside it every matcher followed by its terminal call is one rule.
A whitelist constant of the class is expanded into one rule per pattern and
marked as declared open. No dataflow: a matcher fed from a method call, a
terminal the vocabulary does not name, a chain built somewhere this does not
look, each yield ``unresolved`` - never open, never guarded.

Facts only, as ADR-0009 requires. Whether ``/customers/{id}`` falls under
``/customers/**`` is a judgement about which operations a rule covers, and
the LEMMA side makes it over the patterns as written here.
"""

import logging
import re
from dataclasses import dataclass

from javalang.tree import (
    Annotation,
    ClassDeclaration,
    ElementArrayValue,
    Literal,
    TypeDeclaration,
)

from mrf.plugins.common.common_plugin import Data
from mrf.utilities.java_utils import get_annotation_values, has_annotation
from mrf.utilities.security import (
    ACCESS,
    ACCESS_RULE,
    ACCESS_UNRESOLVED,
    ANY_REQUEST,
    AUTHORIZATION,
    AUTHORIZATION_CONFIGURED,
    AUTHORIZATION_NONE,
    AUTHORIZATION_UNRESOLVED,
    AUTHORIZE_CALL,
    CSRF_DISABLED,
    CSRF_DISABLED_CALL,
    DECLARED_OPEN,
    FILTER_CHAIN_TYPE,
    HTTP_METHOD,
    IDENTIFIER,
    LEGACY_CONFIGURER,
    MATCHER,
    MECHANISM,
    METHOD,
    METHOD_SECURITY,
    METHOD_SECURITY_ANNOTATIONS,
    METHOD_SECURITY_MECHANISMS,
    PATTERN,
    PRE_AUTHORIZE,
    ROLE,
    SECURITY_CONFIGURATION_ANNOTATIONS,
    SECURITY_FILTER_CHAIN,
    STRING_LITERAL,
    TERMINAL,
    TERMINAL_ACCESS,
    TRUE,
    VALUE_SOURCE,
)
from mrf.utilities.source_text import call_arguments, call_end, statement_end

logger = logging.getLogger(__name__)

ANNOTATION_VALUE_ELEMENT = "value"


@dataclass
class AccessRule:
    """One path rule of a service's filter chain.

    Attributes:
        pattern: The path pattern as the matcher states it, or ``anyRequest``
        access: ``permitAll``, ``authenticated``, ``denyAll``, ``hasRole``,
            ``hasAuthority`` or ``unresolved``
        role: The roles or authorities the rule names, comma-separated, or
            ``None``
        method: The HTTP method the matcher is limited to, or ``None``
        declared_open: Whether the pattern comes from a named constant of the
            configuration class rather than an inline literal
        value_source: File the rule was read from
    """

    pattern: str
    access: str
    role: str | None = None
    method: str | None = None
    declared_open: bool = False
    value_source: str | None = None


@dataclass
class SecurityFilterChain:
    """What one security configuration class states about its chain.

    Attributes:
        authorization: ``configured`` where the chain declares path rules,
            ``none`` where it declares no authorization at all, and
            ``unresolved`` where it opens a block the reader could not read
        csrf_disabled: Whether the chain switches CSRF protection off
        method_security: Whether the class enables the method-security
            annotations, without which ``@PreAuthorize`` has no effect
        value_source: The file
    """

    authorization: str
    csrf_disabled: bool
    method_security: bool
    value_source: str | None = None


@dataclass
class SecurityConfiguration:
    """A security configuration class, read.

    Attributes:
        chain: The chain fact
        rules: The path rules of the chain, in source order
    """

    chain: SecurityFilterChain
    rules: list[AccessRule]


def is_security_configuration(clazz: TypeDeclaration) -> bool:
    """Decide whether a class configures Spring Security.

    Three shapes: the ``@EnableWebSecurity`` annotation, a bean method
    returning a ``SecurityFilterChain``, and the legacy base class.

    Args:
        clazz: Parsed class

    Returns:
        bool: Whether the class states a chain
    """
    if has_annotation(clazz, SECURITY_CONFIGURATION_ANNOTATIONS):
        return True
    for method in getattr(clazz, "methods", []):
        return_type = getattr(method, "return_type", None)
        if return_type is not None and getattr(return_type, "name", "") == (
            FILTER_CHAIN_TYPE
        ):
            return True
    if isinstance(clazz, ClassDeclaration) and clazz.extends is not None:
        return getattr(clazz.extends, "name", "") == LEGACY_CONFIGURER
    return False


def read_security_configuration(
    clazz: TypeDeclaration, source: str, path: str
) -> SecurityConfiguration:
    """Read the chain and its rules from one configuration class.

    Args:
        clazz: Parsed class, for its annotations
        source: Content of the file, for the chain
        path: Path of the file, reported as the origin of every fact

    Returns:
        SecurityConfiguration: What the class states
    """
    rules: list[AccessRule] = []
    blocks = list(AUTHORIZE_CALL.finditer(source))
    for block in blocks:
        rules.extend(__rules_of(source, block.end(), path))

    if not blocks:
        authorization = AUTHORIZATION_NONE
    elif rules:
        authorization = AUTHORIZATION_CONFIGURED
    else:
        authorization = AUTHORIZATION_UNRESOLVED

    chain = SecurityFilterChain(
        authorization=authorization,
        csrf_disabled=CSRF_DISABLED_CALL.search(source) is not None,
        method_security=has_annotation(clazz, METHOD_SECURITY_ANNOTATIONS),
        value_source=path,
    )
    logger.debug(
        "%s configures a filter chain: authorization %s, %d rule(s).",
        path,
        authorization,
        len(rules),
    )
    return SecurityConfiguration(chain, rules)


def security_data(configuration: SecurityConfiguration) -> list[Data]:
    """The chain and its rules as meta-data on the microservice.

    Args:
        configuration: The configuration, as read

    Returns:
        [Data]: The chain first, then one entry per rule in source order
    """
    chain = Data(SECURITY_FILTER_CHAIN)
    values = {
        AUTHORIZATION: configuration.chain.authorization,
        CSRF_DISABLED: str(configuration.chain.csrf_disabled).lower(),
        METHOD_SECURITY: str(configuration.chain.method_security).lower(),
    }
    if configuration.chain.value_source is not None:
        values[VALUE_SOURCE] = configuration.chain.value_source
    chain.values = values

    data = [chain]
    for rule in configuration.rules:
        entry = Data(ACCESS_RULE)
        rule_values = {PATTERN: rule.pattern, ACCESS: rule.access}
        if rule.role is not None:
            rule_values[ROLE] = rule.role
        if rule.method is not None:
            rule_values[METHOD] = rule.method
        if rule.declared_open:
            rule_values[DECLARED_OPEN] = TRUE
        if rule.value_source is not None:
            rule_values[VALUE_SOURCE] = rule.value_source
        entry.values = rule_values
        data.append(entry)
    return data


def method_security_data(annotation: Annotation) -> Data | None:
    """One method-security annotation of an operation as meta-data.

    The three annotations Spring honours are reported under one name, with
    ``mechanism`` saying which stated it, so a technology model declares one
    aspect. ``@Secured({"ROLE_A", "ROLE_B"})`` writes its roles as an array,
    which the literal reader of the other annotations does not open; here the
    array is joined, because the roles are the value.

    Args:
        annotation: The annotation

    Returns:
        Data | None: The fact, or ``None`` for any other annotation
    """
    mechanism = METHOD_SECURITY_MECHANISMS.get(annotation.name)
    if mechanism is None:
        return None
    data = Data(PRE_AUTHORIZE)
    values = get_annotation_values(annotation)
    if ANNOTATION_VALUE_ELEMENT not in values:
        joined = __array_literals(annotation)
        if joined is not None:
            values[ANNOTATION_VALUE_ELEMENT] = joined
    values[MECHANISM] = mechanism
    data.values = values
    return data


def __array_literals(annotation: Annotation) -> str | None:
    """The string literals of an array-valued ``value`` element, joined."""
    element = annotation.element
    candidates = []
    if isinstance(element, ElementArrayValue):
        candidates = element.values
    elif isinstance(element, list):
        for pair in element:
            if getattr(pair, "name", None) == ANNOTATION_VALUE_ELEMENT and isinstance(
                getattr(pair, "value", None), ElementArrayValue
            ):
                candidates = pair.value.values
    literals = [
        literal.value[1:-1]
        for literal in candidates
        if isinstance(literal, Literal)
        and isinstance(literal.value, str)
        and literal.value.startswith('"')
    ]
    return ",".join(literals) if literals else None


def __rules_of(source: str, start: int, path: str) -> list[AccessRule]:
    """Every rule of one authorize block.

    The block is the statement the call belongs to: a lambda keeps the rules
    inside the call's brackets, the legacy chain continues behind them, and
    the statement's end covers both.
    """
    end = statement_end(source, start)
    block = source[start:end]
    rules: list[AccessRule] = []
    position = 0
    while (matcher := MATCHER.search(block, position)) is not None:
        arguments_end = call_end(block, matcher.end())
        arguments = [a.strip() for a in call_arguments(block, matcher.end())]
        terminal = TERMINAL.match(block, arguments_end + 1)
        if terminal is None:
            # ``.requestMatchers(...)`` with nothing granted behind it, or
            # something the vocabulary does not name: the rule is there and
            # what it grants is not readable.
            access, role = ACCESS_UNRESOLVED, None
            position = arguments_end + 1
        else:
            access = TERMINAL_ACCESS.get(terminal.group(1), ACCESS_UNRESOLVED)
            role = (
                __roles(block, terminal.end())
                if access in TERMINAL_ACCESS.values()
                and terminal.group(1).startswith("has")
                else None
            )
            position = call_end(block, terminal.end()) + 1

        if matcher.group(1) == ANY_REQUEST:
            rules.append(AccessRule(ANY_REQUEST, access, role, None, False, path))
            continue
        rules.extend(__matcher_rules(source, arguments, access, role, path))
    return rules


def __matcher_rules(
    source: str, arguments: list[str], access: str, role: str | None, path: str
) -> list[AccessRule]:
    """The rules one matcher states: one per pattern, under one access."""
    method: str | None = None
    rules: list[AccessRule] = []
    for argument in arguments:
        if not argument:
            continue
        http_method = HTTP_METHOD.match(argument)
        if http_method is not None:
            method = http_method.group(1)
            continue
        literal = STRING_LITERAL.fullmatch(argument)
        if literal is not None:
            rules.append(
                AccessRule(literal.group(1), access, role, method, False, path)
            )
            continue
        if IDENTIFIER.match(argument) is not None:
            patterns = __constant_patterns(source, argument)
            if patterns:
                rules.extend(
                    AccessRule(pattern, access, role, method, True, path)
                    for pattern in patterns
                )
                continue
        # A method call, an unknown name, an expression: the rule exists and
        # its pattern is not readable here. Reported under the text as
        # written, with the access unresolved, so the LEMMA side counts the
        # service as not decidable rather than as guarded or open.
        rules.append(AccessRule(argument, ACCESS_UNRESOLVED, None, method, False, path))
    return rules


def __constant_patterns(source: str, name: str) -> list[str]:
    """The string literals a constant of the class is initialised with.

    ``String[] AUTH_WHITELIST = { "/a", "/b" }`` and ``String PUBLIC = "/a"``
    are the two shapes. A constant initialised from anything else - a method
    call, another constant - yields nothing, and the caller reports the
    reference as unresolved.
    """
    array = re.search(
        r"String\s*\[\s*\]\s+" + re.escape(name) + r"\s*=\s*\{([^}]*)\}",
        source,
    )
    if array is not None:
        return [match.group(1) for match in STRING_LITERAL.finditer(array.group(1))]
    single = re.search(
        r"String\s+" + re.escape(name) + r"\s*=\s*" + STRING_LITERAL.pattern + r"\s*;",
        source,
    )
    if single is not None:
        return [single.group(1)]
    return []


def __roles(block: str, start: int) -> str | None:
    """The roles or authorities a terminal call names, comma-separated."""
    literals = [
        match.group(1)
        for match in STRING_LITERAL.finditer(block[start : call_end(block, start)])
    ]
    return ",".join(literals) if literals else None
