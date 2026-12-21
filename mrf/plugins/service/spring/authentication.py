"""What a service's sources state about authenticating a request, both ends.

The security smell *Unauthenticated traffic* - §3.8 of Ponce et al. (2022) -
is a microservice that accepts a request without establishing who sent it.
Spring states the check above the transport in the security configuration:
a servlet filter the chain registers (``addFilter``, ``addFilterBefore``), or
a mechanism the chain enables itself (``httpBasic``, ``oauth2ResourceServer``,
``x509``). The caller states its half as an interceptor on its HTTP client
that writes a credential into a header of every request.

Read by **name**, as :mod:`mrf.plugins.service.spring.security` reads the
authorization rules of the same chain: the registering call is found in the
source text, its argument is resolved to a class within the configuration
class, and the class's name - or, failing that, the name of the property it
reads the header from - says what kind of check it is. No dataflow, and
nothing of what a filter does inside is read: a filter the vocabulary does
not name is ``unresolved``, never a check and never none.

Two things are deliberate. A configuration that registers no filter and
enables no mechanism yields one fact with ``mechanism = none``, so that a
service whose chain was read and states no check is told apart from a service
whose configuration was never seen (the lesson of §3.2's ``NodeExposure``).
And **no credential value is reconstructed**: the facts carry the names of
the properties that hold the header and the accepted set, never what is in
them, by the rule of :mod:`mrf.plugins.service.communication.credentials`.

Facts only, as ADR-0009 requires. Whether an API key over a plaintext channel
is authenticated traffic is the LEMMA rule's judgement over these facts and
over ``clientAuth`` of the channel.
"""

import logging
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from javalang.tree import ClassDeclaration, Literal, TypeDeclaration

from mrf.plugins.common.common_plugin import Data
from mrf.plugins.service.communication.credentials import is_credential
from mrf.utilities.authentication import (
    AUTHORITY_CALLS,
    AUTHORITY_PROPERTIES,
    AUTHORITY_PROPERTY,
    AUTHORITY_SEGMENTS,
    CALL_CREDENTIAL,
    CHAIN_MECHANISMS,
    CHAIN_RESTRICTION,
    CLIENT_INTERCEPTOR_TYPES,
    CREDENTIAL_KIND,
    CREDENTIAL_PREFIXES,
    CREDENTIAL_PROPERTY,
    DISABLED_ARGUMENT,
    ENFORCEMENT,
    ENFORCEMENT_DELEGATED,
    ENFORCEMENT_LOCAL,
    ENFORCEMENT_UNRESOLVED,
    FILTER,
    FILTER_ADD,
    HEADER,
    HEADER_PROPERTY,
    HEADER_WRITE,
    HTTP_HEADERS_CONSTANT,
    KEY_SET_PROPERTY,
    LEGACY_DISABLE,
    MECHANISM,
    MECHANISM_BASIC,
    MECHANISM_BEARER_TOKEN,
    MECHANISM_NAMES,
    MECHANISM_NONE,
    MECHANISM_OIDC,
    MECHANISM_UNRESOLVED,
    METHOD_CALL,
    NEW_INSTANCE,
    PATTERN,
    PLACEHOLDER,
    REMOTE_CLIENT_TYPES,
    REQUEST_AUTHENTICATION,
    RESOURCE_SERVER_OPAQUE,
    SCOPE,
    SCOPE_ALL_REQUESTS,
    SCOPE_PATH_PATTERN,
    SCOPE_UNRESOLVED,
    VALUE_SOURCE,
)
from mrf.utilities.java_utils import find_annotation, get_annotation_values
from mrf.utilities.security import IDENTIFIER, STRING_LITERAL
from mrf.utilities.source_text import call_arguments, call_end

logger = logging.getLogger(__name__)

VALUE_ANNOTATION = "Value"
HEADER_SEGMENT = "header"
ANNOTATION_VALUE_ELEMENT = "value"

ClassSource = Callable[[str], str | None]
"""Looks up the source text of a class of the same service by its simple name,
or returns ``None`` when the class is not among the sources."""


@dataclass
class RequestAuthentication:
    """One check a service applies to a request above the transport.

    Attributes:
        mechanism: ``apiKey``, ``bearerToken``, ``basic``, ``oidc``,
            ``mutualTls``, ``session``, ``none`` or ``unresolved``
        filter: The filter class as the chain names it, or ``None`` where the
            check is a mechanism of the chain itself or there is none
        header_property: The property that names the header the check reads,
            or ``None``
        key_set_property: The property that holds the accepted keys, by name,
            or ``None``
        scope: ``allRequests``, ``pathPattern`` or ``unresolved``
        pattern: The paths the chain is limited to, where ``scope`` says so
        enforcement: ``local``, ``delegated`` or ``unresolved`` - where the
            decision is taken (smell §3.10); ``None`` on a check of
            mechanism ``none``
        authority_property: The property naming the issuer, key set or
            introspection endpoint, or ``None``
        value_source: File the check was read from
    """

    mechanism: str
    filter: str | None = None
    header_property: str | None = None
    key_set_property: str | None = None
    scope: str = SCOPE_ALL_REQUESTS
    pattern: str | None = None
    enforcement: str | None = None
    authority_property: str | None = None
    value_source: str | None = None


@dataclass
class CallCredential:
    """What one interceptor of a service writes into its outgoing requests.

    Attributes:
        credential_kind: ``apiKey``, ``bearerToken``, ``basic`` or ``unresolved``
        header: The header as a literal, where the interceptor writes the name
        header_property: The property that names the header, where it reads it
        credential_property: The property the credential is taken from, by name
        value_source: File the interceptor was read from
    """

    credential_kind: str
    header: str | None = None
    header_property: str | None = None
    credential_property: str | None = None
    value_source: str | None = None


def read_request_authentication(
    source: str,
    path: str,
    class_source: ClassSource,
    properties: Iterable[str] = (),
) -> list[RequestAuthentication]:
    """Read the checks one security configuration class registers.

    Args:
        source: Content of the configuration class
        path: Path of the file, reported as the origin of every fact
        class_source: Lookup of another class's source by its simple name,
            for the filter's own ``@Value`` properties
        properties: The names of the properties the service's configuration
            files set, for the authority a resource server is configured with

    Returns:
        [RequestAuthentication]: One per filter registered and per mechanism
        enabled, in source order; one with ``mechanism = none`` where the
        chain states neither
    """
    scope, pattern = __scope_of(source)
    checks: list[RequestAuthentication] = []

    for add in FILTER_ADD.finditer(source):
        arguments = call_arguments(source, add.end())
        argument = arguments[0].strip() if arguments else ""
        filter_class = __filter_class(source, argument) if argument else None
        filter_source = class_source(filter_class) if filter_class else None
        own = __placeholders(filter_source or "") + __constructed_with(source, argument)
        properties = own + [p for p in __placeholders(source) if p not in own]
        header_property = next(
            (p for p in properties if HEADER_SEGMENT in p.lower()), None
        )
        key_set_property = next(
            (p for p in properties if p != header_property and is_credential(p)),
            None,
        )
        mechanism = __mechanism_of(filter_class, own)
        enforcement, authority = __filter_enforcement(mechanism, filter_source, own)
        checks.append(
            RequestAuthentication(
                mechanism,
                filter_class or argument or None,
                header_property,
                key_set_property,
                scope,
                pattern,
                enforcement,
                authority,
                path,
            )
        )

    for call, mechanism in CHAIN_MECHANISMS:
        for match in call.finditer(source):
            arguments = call_arguments(source, match.end())
            argument = arguments[0] if arguments else ""
            if DISABLED_ARGUMENT.match(argument) is not None:
                continue
            behind = source[call_end(source, match.end()) :]
            if LEGACY_DISABLE.match(behind) is not None:
                continue
            body = source[match.end() : call_end(source, match.end())]
            enforcement, authority = __chain_enforcement(mechanism, body, properties)
            checks.append(
                RequestAuthentication(
                    mechanism,
                    None,
                    None,
                    None,
                    scope,
                    pattern,
                    enforcement,
                    authority,
                    path,
                )
            )

    if not checks:
        checks.append(
            RequestAuthentication(
                MECHANISM_NONE, None, None, None, scope, pattern, None, None, path
            )
        )
    logger.debug(
        "%s registers %d request check(s): %s.",
        path,
        len(checks),
        ", ".join(check.mechanism for check in checks),
    )
    return checks


def is_credential_interceptor(clazz: TypeDeclaration) -> bool:
    """Decide whether a class touches every outgoing request of an HTTP client.

    Args:
        clazz: Parsed class

    Returns:
        bool: Whether it implements one of the interceptor interfaces
    """
    if not isinstance(clazz, ClassDeclaration) or not clazz.implements:
        return False
    return any(
        getattr(implemented, "name", "") in CLIENT_INTERCEPTOR_TYPES
        for implemented in clazz.implements
    )


def read_call_credentials(
    clazz: TypeDeclaration, source: str, path: str
) -> list[CallCredential]:
    """Read what an interceptor class writes into the requests it touches.

    Args:
        clazz: Parsed class, for its ``@Value`` fields
        source: Content of the file, for the header writes
        path: Path of the file, reported as the origin of every fact

    Returns:
        [CallCredential]: One per header write that carries a credential, in
        source order; empty where the interceptor sets no such header
    """
    fields = __value_fields(clazz)
    credentials: list[CallCredential] = []
    for write in HEADER_WRITE.finditer(source):
        arguments = [a.strip() for a in call_arguments(source, write.end())]
        credential = __credential_of(write.group(1), arguments, fields, path)
        if credential is not None:
            credentials.append(credential)
    return credentials


def request_authentication_data(checks: list[RequestAuthentication]) -> list[Data]:
    """The checks as meta-data on the microservice.

    Args:
        checks: The checks, as read

    Returns:
        [Data]: One entry per check, keys absent rather than empty
    """
    data = []
    for check in checks:
        entry = Data(REQUEST_AUTHENTICATION)
        values = {MECHANISM: check.mechanism}
        if check.filter is not None:
            values[FILTER] = check.filter
        if check.header_property is not None:
            values[HEADER_PROPERTY] = check.header_property
        if check.key_set_property is not None:
            values[KEY_SET_PROPERTY] = check.key_set_property
        values[SCOPE] = check.scope
        if check.pattern is not None:
            values[PATTERN] = check.pattern
        if check.enforcement is not None:
            values[ENFORCEMENT] = check.enforcement
        if check.authority_property is not None:
            values[AUTHORITY_PROPERTY] = check.authority_property
        if check.value_source is not None:
            values[VALUE_SOURCE] = check.value_source
        entry.values = values
        data.append(entry)
    return data


def call_credential_data(credentials: list[CallCredential]) -> list[Data]:
    """The caller's credentials as meta-data on the calling microservice.

    Args:
        credentials: The credentials, as read

    Returns:
        [Data]: One entry per credential, keys absent rather than empty
    """
    data = []
    for credential in credentials:
        entry = Data(CALL_CREDENTIAL)
        values = {CREDENTIAL_KIND: credential.credential_kind}
        if credential.header is not None:
            values[HEADER] = credential.header
        if credential.header_property is not None:
            values[HEADER_PROPERTY] = credential.header_property
        if credential.credential_property is not None:
            values[CREDENTIAL_PROPERTY] = credential.credential_property
        if credential.value_source is not None:
            values[VALUE_SOURCE] = credential.value_source
        entry.values = values
        data.append(entry)
    return data


def __filter_enforcement(
    mechanism: str, filter_source: str | None, own_properties: list[str]
) -> tuple[str | None, str | None]:
    """Where a filter's decision is taken, and the property naming whom it asks.

    A filter whose class holds an HTTP client asks another component on
    every request; one without compares against what it holds itself. A
    filter the reader could not name decides nothing the reader can place.
    """
    if mechanism == MECHANISM_UNRESOLVED:
        return ENFORCEMENT_UNRESOLVED, None
    if filter_source is not None and any(
        marker in filter_source for marker in REMOTE_CLIENT_TYPES
    ):
        authority = next(
            (
                p
                for p in own_properties
                if any(segment in p.lower() for segment in AUTHORITY_SEGMENTS)
            ),
            None,
        )
        return ENFORCEMENT_DELEGATED, authority
    return ENFORCEMENT_LOCAL, None


def __chain_enforcement(
    mechanism: str, body: str, properties: Iterable[str]
) -> tuple[str | None, str | None]:
    """Where a chain mechanism's decision is taken.

    A resource server with an opaque token asks the issuer's introspection
    endpoint on every request; one with a JWT verifies against the issuer's
    published keys itself. The authority is the builder call's placeholder
    where written inline, else Spring's own property where the module's
    configuration sets it. Basic, form login and a client certificate are
    decided against what the service holds.
    """
    if mechanism != MECHANISM_OIDC:
        return ENFORCEMENT_LOCAL, None
    for call, enforcement in AUTHORITY_CALLS:
        match = call.search(body)
        if match is not None:
            placeholder = PLACEHOLDER.search(body, match.end())
            return enforcement, placeholder.group(1) if placeholder else None
    names = set(properties)
    for name, enforcement in AUTHORITY_PROPERTIES:
        if name in names:
            return enforcement, name
    if RESOURCE_SERVER_OPAQUE.search(body) is not None:
        return ENFORCEMENT_DELEGATED, None
    return ENFORCEMENT_LOCAL, None


def __scope_of(source: str) -> tuple[str, str | None]:
    """What the chain applies to.

    Everything, the paths a restriction names, or something the reader cannot
    name.
    """
    restriction = CHAIN_RESTRICTION.search(source)
    if restriction is None:
        return SCOPE_ALL_REQUESTS, None
    arguments = source[restriction.end() : call_end(source, restriction.end())]
    patterns = [match.group(1) for match in STRING_LITERAL.finditer(arguments)]
    if patterns:
        return SCOPE_PATH_PATTERN, ",".join(patterns)
    return SCOPE_UNRESOLVED, None


def __filter_class(source: str, argument: str) -> str | None:
    """The class of a filter from how the chain names it.

    Three shapes: constructed inline, a local or field of the configuration
    class, and a bean method of the class. Anything else is not resolved.
    """
    new = NEW_INSTANCE.match(argument)
    if new is not None:
        return new.group(1)
    if IDENTIFIER.match(argument) is not None:
        declaration = re.search(
            r"\b([A-Z]\w*)\s+" + re.escape(argument) + r"\s*[=;]", source
        )
        return declaration.group(1) if declaration is not None else None
    call = METHOD_CALL.match(argument)
    if call is not None:
        method = re.search(
            r"\b([A-Z]\w*)\s+" + re.escape(call.group(1)) + r"\s*\(", source
        )
        return method.group(1) if method is not None else None
    return None


def __mechanism_of(filter_class: str | None, own_properties: list[str]) -> str:
    """What the names say the check is.

    The class first, then the properties the filter itself reads or is
    constructed with, else unresolved. The configuration class's other
    properties do not count: they may belong to another filter.
    """
    for name in [filter_class or "", *own_properties]:
        lowered = name.lower()
        for fragment, mechanism in MECHANISM_NAMES:
            if fragment in lowered:
                return mechanism
    return MECHANISM_UNRESOLVED


def __constructed_with(source: str, argument: str) -> list[str]:
    """The properties behind the fields a filter is constructed with.

    ``new ApiKeyAuthFilter(apiKeyHeader)``, inline or as the initialiser of
    the local the chain names; each field's ``@Value`` placeholder.
    """
    new = NEW_INSTANCE.match(argument)
    if new is None and IDENTIFIER.match(argument) is not None:
        initialiser = re.search(
            r"\b" + re.escape(argument) + r"\s*=\s*(new\s+[A-Z]\w*\s*\()", source
        )
        if initialiser is None:
            return []
        new = NEW_INSTANCE.match(source[initialiser.start(1) :])
        argument = source[initialiser.start(1) :]
    if new is None:
        return []
    constructor_arguments = argument[new.end() : call_end(argument, new.end())]
    properties: list[str] = []
    for name in re.findall(r"\b[A-Za-z_]\w*\b", constructor_arguments):
        field = re.search(
            r'@Value\s*\(\s*"'
            + PLACEHOLDER.pattern
            + r'"\s*\)[^;]*?\b'
            + re.escape(name)
            + r"\s*;",
            source,
        )
        if field is not None and field.group(1) not in properties:
            properties.append(field.group(1))
    return properties


def __placeholders(source: str) -> list[str]:
    """The property names a source references through ``${...}``, each once."""
    names: list[str] = []
    for match in PLACEHOLDER.finditer(source):
        if match.group(1) not in names:
            names.append(match.group(1))
    return names


def __value_fields(clazz: TypeDeclaration) -> dict[str, str]:
    """Field name to the property its ``@Value`` placeholder names."""
    fields: dict[str, str] = {}
    for field in getattr(clazz, "fields", []):
        annotations = getattr(field, "annotations", [])
        annotation = find_annotation(annotations, [VALUE_ANNOTATION])
        if annotation is None:
            continue
        value = get_annotation_values(annotation).get(ANNOTATION_VALUE_ELEMENT)
        if value is None and isinstance(annotation.element, Literal):
            value = str(annotation.element.value).strip('"')
        placeholder = PLACEHOLDER.search(value or "")
        if placeholder is None:
            continue
        for declarator in field.declarators:
            fields[declarator.name] = placeholder.group(1)
    return fields


def __credential_of(
    call: str, arguments: list[str], fields: dict[str, str], path: str
) -> CallCredential | None:
    """One header write as a credential, or ``None`` where it carries none."""
    if call == "setBasicAuth":
        properties = __referenced(arguments, fields)
        return CallCredential(MECHANISM_BASIC, "Authorization", None, properties, path)
    if call == "setBearerAuth":
        properties = __referenced(arguments, fields)
        kind = __kind_of(properties, "")
        if kind == MECHANISM_UNRESOLVED:
            kind = MECHANISM_BEARER_TOKEN
        return CallCredential(kind, "Authorization", None, properties, path)
    if len(arguments) < 2:
        return None
    header, header_property = __header_of(arguments[0], fields)
    if header is None and header_property is None:
        return None
    value = arguments[1]
    credential_property = __referenced([value], fields)
    kind = __kind_of(credential_property, value)
    if credential_property is None and kind == MECHANISM_UNRESOLVED:
        # A header set to something that is neither a known scheme nor a
        # configured property: content negotiation, tracing, not a credential.
        return None
    return CallCredential(kind, header, header_property, credential_property, path)


def __header_of(argument: str, fields: dict[str, str]) -> tuple[str | None, str | None]:
    """The header a write addresses.

    As a literal, or as the property a field reads it from. Anything else is
    not a header this reader knows.
    """
    literal = STRING_LITERAL.fullmatch(argument)
    if literal is not None:
        return literal.group(1), None
    constant = HTTP_HEADERS_CONSTANT.match(argument)
    if constant is not None:
        return constant.group(1).replace("_", "-").title(), None
    if argument in fields and HEADER_SEGMENT in fields[argument].lower():
        return None, fields[argument]
    return None, None


def __referenced(arguments: list[str], fields: dict[str, str]) -> str | None:
    """The first configured property an expression reads, by its field."""
    for argument in arguments:
        for name in re.findall(r"\b[A-Za-z_]\w*\b", argument):
            if name in fields and HEADER_SEGMENT not in fields[name].lower():
                return fields[name]
    return None


def __kind_of(credential_property: str | None, value: str) -> str:
    """The kind of credential.

    From the property's name, else from the scheme the value starts with, else
    unresolved.
    """
    if credential_property is not None:
        lowered = credential_property.lower()
        for fragment, mechanism in MECHANISM_NAMES:
            if fragment in lowered:
                return mechanism
    literal = STRING_LITERAL.match(value.strip())
    if literal is not None:
        for prefix, kind in CREDENTIAL_PREFIXES:
            if literal.group(1).startswith(prefix):
                return kind
    return MECHANISM_UNRESOLVED
