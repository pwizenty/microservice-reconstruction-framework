"""Names by which a service's access control is recognised in its sources.

The security smell *Insufficient access control* - §3.1 of Ponce et al.
(2022) - is a microservice that does not restrict who may invoke which of its
operations. Spring states the restriction at two levels, and a reader that
sees one of them reports the system wrongly: Lakeside Mutual guards almost
nothing with ``@PreAuthorize`` and nearly everything through a
``SecurityFilterChain``, so a detection built on the annotation alone would
report every operation of a system that does authorize.

The names here are the API of Spring Security, read from the source text the
way :mod:`mrf.utilities.node` reads a gRPC credential: a call to one of them
is the evidence, and nothing needs a dataflow. That is also the limit - a
chain assembled in a helper method or a matcher fed from a method call is
reported as ``unresolved``, never as open and never as guarded.

Nothing here decides whether an operation is insufficiently guarded. Whether
``/customers/{id}`` falls under ``/customers/**`` is a judgement about which
operations a rule covers, and ADR-0009 puts judgements on the LEMMA side; the
reader reports the pattern as written.
"""

import re

from mrf.utilities.communication import METHOD, VALUE_SOURCE

__all__ = ["METHOD", "VALUE_SOURCE"]
"""Re-exported so the Spring Security reader keeps one place to import from."""

ACCESS_RULE = "AccessRule"
"""Meta-data name of one path rule of a service's filter chain.

Equal to the name of the service aspect a LEMMA technology model declares, as
:data:`mrf.utilities.communication.SERVER_ENDPOINT` is. One entry per pattern
a matcher names, so a matcher over a whitelist of twelve paths yields twelve.
"""

SECURITY_FILTER_CHAIN = "SecurityFilterChain"
"""Meta-data name of the filter chain a service configures, one per chain.

Reported beside the rules because a chain that declares no rule is a fact of
its own: in Spring Security 6 it means every request is permitted, which is
not the same as a service whose configuration was never read.
"""

PRE_AUTHORIZE = "PreAuthorize"
"""Meta-data name of a method-security annotation on an operation.

One name for the three annotations Spring honours, with :data:`MECHANISM`
saying which one stated it; the LEMMA technology model declares the aspect
under this name.
"""

# Keys of an AccessRule entry. ``method`` and ``valueSource`` are the keys the
# other facts already use and stay in :mod:`mrf.utilities.communication`.
PATTERN = "pattern"
ACCESS = "access"
ROLE = "role"
DECLARED_OPEN = "declaredOpen"
"""Key stating that a pattern comes from a named constant of the configuration.

``AUTH_WHITELIST`` is a decision somebody wrote down. A rule that opens a
path from such a constant and a rule that opens it inline read the same to
Spring and differently to a reviewer, and the detection has to tell them
apart - the sum of the declared exceptions is the attack surface a system
admits to.
"""

# Keys of a SecurityFilterChain entry.
AUTHORIZATION = "authorization"
CSRF_DISABLED = "csrfDisabled"
METHOD_SECURITY = "methodSecurity"

# Key of a PreAuthorize entry added by this reader.
MECHANISM = "mechanism"

# Values of ``access``.
ACCESS_PERMIT_ALL = "permitAll"
ACCESS_AUTHENTICATED = "authenticated"
ACCESS_DENY_ALL = "denyAll"
ACCESS_HAS_ROLE = "hasRole"
ACCESS_HAS_AUTHORITY = "hasAuthority"
ACCESS_UNRESOLVED = "unresolved"

# Values of ``authorization``.
AUTHORIZATION_CONFIGURED = "configured"
AUTHORIZATION_NONE = "none"
AUTHORIZATION_UNRESOLVED = "unresolved"

ANY_REQUEST = "anyRequest"
"""Pattern reported for ``anyRequest()``, which matches whatever no earlier
matcher took. Reported by the name Spring gives it rather than as ``/**``,
because the two are not the same matcher and the reader reports what is
written."""

TRUE = "true"
FALSE = "false"

SECURITY_CONFIGURATION_ANNOTATIONS = ["EnableWebSecurity"]
"""Annotation that marks a class as the web security configuration."""

METHOD_SECURITY_ANNOTATIONS = ["EnableMethodSecurity", "EnableGlobalMethodSecurity"]
"""Annotations that make the method-security annotations take effect at all.

Without one of them a ``@PreAuthorize`` is a comment, which is why the chain
fact says whether one is present.
"""

FILTER_CHAIN_TYPE = "SecurityFilterChain"
"""Return type of the bean method that builds the chain, Spring Security 5.7+."""

LEGACY_CONFIGURER = "WebSecurityConfigurerAdapter"
"""Base class of the configuration before 5.7, whose ``configure(HttpSecurity)``
states the same chain."""

METHOD_SECURITY_MECHANISMS = {
    "PreAuthorize": "preAuthorize",
    "Secured": "secured",
    "RolesAllowed": "rolesAllowed",
}
"""Annotations that guard one operation, and the value of ``mechanism`` for each.

``@PostAuthorize``, ``@PreFilter`` and SpEL beyond the text of the expression
are out: they decide after the call or over its data, which is not who may
invoke it.
"""

AUTHORIZE_CALL = re.compile(r"\.authorize(?:Http)?Requests\s*\(")
"""The call that opens the block of path rules, lambda style or legacy style."""

MATCHER = re.compile(
    r"\.(requestMatchers|antMatchers|mvcMatchers|regexMatchers|anyRequest)\s*\("
)
"""The calls that name what a rule applies to."""

TERMINAL = re.compile(
    r"\s*\.(permitAll|authenticated|fullyAuthenticated|denyAll|hasRole|hasAnyRole"
    r"|hasAuthority|hasAnyAuthority|anonymous|rememberMe|access|hasIpAddress|not)"
    r"\s*\("
)
"""The calls that say what a rule grants. Those not in the ``access``
vocabulary are reported as ``unresolved``."""

TERMINAL_ACCESS = {
    "permitAll": ACCESS_PERMIT_ALL,
    "authenticated": ACCESS_AUTHENTICATED,
    "fullyAuthenticated": ACCESS_AUTHENTICATED,
    "denyAll": ACCESS_DENY_ALL,
    "hasRole": ACCESS_HAS_ROLE,
    "hasAnyRole": ACCESS_HAS_ROLE,
    "hasAuthority": ACCESS_HAS_AUTHORITY,
    "hasAnyAuthority": ACCESS_HAS_AUTHORITY,
}
"""Terminal call to the value of ``access``. ``fullyAuthenticated`` only adds
that remember-me does not count, which is still *authenticated* to the smell."""

HTTP_METHOD = re.compile(r"^HttpMethod\.([A-Z]+)$")
"""A method argument of a matcher, ``HttpMethod.OPTIONS``."""

STRING_LITERAL = re.compile(r'"((?:[^"\\]|\\.)*)"')
"""One string literal, with escapes."""

IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
"""A bare name - a constant of the class, or something the reader cannot see."""

CSRF_DISABLED_CALL = re.compile(
    r"\.csrf\s*\(\s*(?:AbstractHttpConfigurer::disable|\w+\s*->\s*\w+\s*\.\s*disable\s*\(\s*\))\s*\)"
    r"|\.csrf\s*\(\s*\)\s*\.\s*disable\s*\(\s*\)"
)
"""The three shapes of switching CSRF protection off: a method reference, a
lambda, and the legacy chain. Reconstructed as a field of the chain fact and
left out of the smell: the paper's §3.1 is about who may invoke what."""
