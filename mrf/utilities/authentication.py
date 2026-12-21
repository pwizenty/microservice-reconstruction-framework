"""Names by which request authentication is recognised in a service's sources.

The security smell *Unauthenticated traffic* - §3.8 of Ponce et al. (2022) -
is a microservice that accepts a request without establishing who sent it,
from outside the application or from another of its microservices. Spring
states the check above the transport as a servlet filter the security
configuration registers in its chain, or as one of the chain's own
mechanisms; the caller states its half as an interceptor that puts a
credential into a header of every outgoing request.

The names here are read from the source text the way :mod:`mrf.utilities.security`
reads the authorization rules: a call to one of them is the evidence, and
nothing needs a dataflow. The limit is the same - a filter registered
somewhere this does not look, or one whose class the vocabulary does not
name, is reported as ``unresolved``, never as a check and never as none.

Nothing here decides the smell. Whether a service that checks an API key over
a plaintext channel is authenticated traffic is the LEMMA rule's judgement,
over these facts and over ``clientAuth`` of the channel (ADR-0009). **No
credential value is reconstructed**: only the names of the properties that
hold the header and the accepted set, as :mod:`mrf.utilities.secrets` keeps
to.
"""

import re

from mrf.utilities.communication import VALUE_SOURCE
from mrf.utilities.security import MECHANISM, PATTERN

__all__ = ["MECHANISM", "PATTERN", "VALUE_SOURCE"]
"""Re-exported so the authentication reader keeps one place to import from."""

REQUEST_AUTHENTICATION = "RequestAuthentication"
"""Meta-data name of one check a service applies to a request above the transport.

Equal to the name of the service aspect a LEMMA technology model declares.
One entry per filter the chain registers or per mechanism the chain enables,
and one entry with ``mechanism = none`` for a chain that registers neither -
a service whose configuration was read and states no check is not the same
as a service whose configuration was never read.
"""

CALL_CREDENTIAL = "CallCredential"
"""Meta-data name of what a service attaches to its outgoing requests.

One entry per interceptor that sets a credential header, on the calling
microservice beside its ``ServiceCall`` facts. It pairs with the callee's
:data:`REQUEST_AUTHENTICATION` across a reconstructed call.
"""

# Keys of a RequestAuthentication entry. ``mechanism`` is the key PreAuthorize
# already uses, ``pattern`` the one AccessRule uses; both stay in
# mrf.utilities.security so there is one spelling of each.
FILTER = "filter"
"""The filter class as the chain names it, where the check is a filter."""
HEADER_PROPERTY = "headerProperty"
"""The property that names the header the check reads, by name only."""
KEY_SET_PROPERTY = "keySetProperty"
"""The property that holds the accepted keys, **by name only, never the value**."""
SCOPE = "scope"

# Keys of a RequestAuthentication entry added for smell §3.10 Centralized
# authorization: where the decision is taken, and which property names the
# authority it is taken by or asked of.
ENFORCEMENT = "enforcement"
"""``local`` where the service verifies by itself - an API key against its
own set, a signed token against a key or an issuer's published keys -
``delegated`` where it asks another component on every request - a token
introspection endpoint, an HTTP client inside the filter - and
``unresolved`` where the check itself could not be named. Absent on a check
of mechanism ``none``, which decides nothing."""
AUTHORITY_PROPERTY = "authorityProperty"
"""The property that names the authority: an issuer or JWK-set URI for a
local check against published keys, an introspection URI for a delegated
one. By name only."""

# Keys of a CallCredential entry. ``headerProperty`` and ``valueSource`` are
# shared with the entry above.
CREDENTIAL_KIND = "credentialKind"
CREDENTIAL_PROPERTY = "credentialProperty"
"""The property the caller takes the credential from, by name only."""
HEADER = "header"
"""The header as a literal, where the interceptor writes the name itself."""

# Values of ``mechanism`` and ``credentialKind``.
MECHANISM_API_KEY = "apiKey"
MECHANISM_BEARER_TOKEN = "bearerToken"
MECHANISM_BASIC = "basic"
MECHANISM_OIDC = "oidc"
MECHANISM_MUTUAL_TLS = "mutualTls"
MECHANISM_SESSION = "session"
MECHANISM_NONE = "none"
MECHANISM_UNRESOLVED = "unresolved"

# Values of ``credentialKind`` only.
CREDENTIAL_CLIENT_CERTIFICATE = "clientCertificate"

# Values of ``enforcement``.
ENFORCEMENT_LOCAL = "local"
ENFORCEMENT_DELEGATED = "delegated"
ENFORCEMENT_UNRESOLVED = "unresolved"

# Values of ``scope``.
SCOPE_ALL_REQUESTS = "allRequests"
SCOPE_PATH_PATTERN = "pathPattern"
SCOPE_UNRESOLVED = "unresolved"

FILTER_ADD = re.compile(r"\.addFilter(?:Before|After|At)?\s*\(")
"""The four calls that register a filter in the chain. The first argument is
the filter."""

CHAIN_MECHANISMS = [
    (re.compile(r"\.httpBasic\s*\("), MECHANISM_BASIC),
    (re.compile(r"\.oauth2ResourceServer\s*\("), MECHANISM_OIDC),
    (re.compile(r"\.x509\s*\("), MECHANISM_MUTUAL_TLS),
    (re.compile(r"\.formLogin\s*\("), MECHANISM_SESSION),
]
"""Checks the chain enables without a filter class of its own, and the value
of ``mechanism`` for each. A resource server validates a bearer token against
an issuer, which is the OpenID Connect shape the paper prescribes; a form
login authenticates a browser session, which is a user and not a service."""

DISABLED_ARGUMENT = re.compile(
    r"^\s*(?:AbstractHttpConfigurer::disable|\w+\s*->\s*\w+\s*\.\s*disable\s*\(\s*\))\s*$"
)
"""The argument that switches a chain mechanism off, method reference or lambda."""

LEGACY_DISABLE = re.compile(r"^\s*\)\s*\.\s*disable\s*\(")
"""The legacy chain's way of switching a mechanism off: ``.httpBasic().disable()``."""

NEW_INSTANCE = re.compile(r"^new\s+([A-Z]\w*)\s*\(")
"""A filter constructed inline: ``new ApiKeyFilter(header)``."""

METHOD_CALL = re.compile(r"^(\w+)\s*\(")
"""A filter taken from a bean method of the class: ``tokenFilter(http)``."""

CHAIN_RESTRICTION = re.compile(
    r"\.(securityMatchers?|requestMatcher|antMatcher|mvcMatcher|regexMatcher)\s*\("
)
"""The calls that limit a chain to some paths. A filter in such a chain applies
to those paths only."""

PLACEHOLDER = re.compile(r"\$\{\s*([A-Za-z0-9_.\-\[\]]+)\s*(?::[^}]*)?\}")
"""A configuration placeholder, ``${apikey.header}`` or ``${apikey.header:X}``;
group 1 is the property's name."""

MECHANISM_NAMES = [
    ("apikey", MECHANISM_API_KEY),
    ("api_key", MECHANISM_API_KEY),
    ("api-key", MECHANISM_API_KEY),
    ("apitoken", MECHANISM_API_KEY),
    ("jwt", MECHANISM_BEARER_TOKEN),
    ("bearer", MECHANISM_BEARER_TOKEN),
    ("token", MECHANISM_BEARER_TOKEN),
    ("basic", MECHANISM_BASIC),
    ("x509", MECHANISM_MUTUAL_TLS),
    ("certificate", MECHANISM_MUTUAL_TLS),
    ("oidc", MECHANISM_OIDC),
    ("openid", MECHANISM_OIDC),
    ("oauth", MECHANISM_OIDC),
]
"""What a name says about the mechanism, first match wins, on the lower-cased
class name of a filter or the property it reads. ``apikey`` precedes ``token``
so that an API token is a key, not a bearer token."""

RESOURCE_SERVER_OPAQUE = re.compile(r"\.opaqueToken\s*\(")
"""A resource server that asks the issuer on every request: delegated."""

RESOURCE_SERVER_JWT = re.compile(r"\.jwt\s*\(")
"""A resource server that verifies a signed token against the issuer's keys
itself: local."""

AUTHORITY_CALLS = [
    (re.compile(r"\.introspectionUri\s*\("), ENFORCEMENT_DELEGATED),
    (re.compile(r"\.issuerUri\s*\("), ENFORCEMENT_LOCAL),
    (re.compile(r"\.jwkSetUri\s*\("), ENFORCEMENT_LOCAL),
    (re.compile(r"\.decoder\s*\("), ENFORCEMENT_LOCAL),
]
"""The resource-server builder calls that name the authority inline, and
what each says about where the decision is taken."""

AUTHORITY_PROPERTIES = [
    (
        "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
        ENFORCEMENT_DELEGATED,
    ),
    ("spring.security.oauth2.resourceserver.jwt.issuer-uri", ENFORCEMENT_LOCAL),
    ("spring.security.oauth2.resourceserver.jwt.jwk-set-uri", ENFORCEMENT_LOCAL),
    (
        "spring.security.oauth2.resourceserver.jwt.public-key-location",
        ENFORCEMENT_LOCAL,
    ),
]
"""Spring's own properties for a resource server's authority, by name, and
what each says. Read from the module's configuration as names only; the
value - a URL - is never reconstructed."""

REMOTE_CLIENT_TYPES = [
    "RestTemplate",
    "RestClient",
    "WebClient",
    "HttpClient",
    "FeignClient",
    "OkHttpClient",
    "introspect",
]
"""What in a filter class says the check asks another component: an HTTP
client of any of Spring's three kinds, Feign, the JDK's, OkHttp, or the
word itself."""

AUTHORITY_SEGMENTS = ["uri", "url", "introspect", "issuer", "authority", "endpoint"]
"""What in a placeholder's name says it holds the authority a filter asks."""

CLIENT_INTERCEPTOR_TYPES = [
    "ClientHttpRequestInterceptor",
    "RequestInterceptor",
    "ExchangeFilterFunction",
]
"""Interfaces a class implements to touch every outgoing request: Spring's
``RestTemplate``, Feign, and ``WebClient``."""

HEADER_WRITE = re.compile(r"\.(set|add|header|setBearerAuth|setBasicAuth)\s*\(")
"""The calls that put a header on an outgoing request. ``set`` and ``add`` count
only where their first argument is a header - a literal, a constant of
``HttpHeaders``, or a field read from a property that names a header."""

HTTP_HEADERS_CONSTANT = re.compile(r"^HttpHeaders\.([A-Z_]+)$")
"""``HttpHeaders.AUTHORIZATION``; the header is the constant's name in the
usual spelling."""

CREDENTIAL_PREFIXES = [
    ("Bearer", MECHANISM_BEARER_TOKEN),
    ("Basic", MECHANISM_BASIC),
]
"""The scheme a header value starts with, where the property's name says
nothing about the kind."""
