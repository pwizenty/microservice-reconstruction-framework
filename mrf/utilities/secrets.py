"""Names by which a configuration property is recognised as a credential.

The security smell *Hardcoded secrets* - §3.6 of Ponce et al. (2022) - is a
credential kept in a form anyone reading the repository can use. Deciding
whether a property holds a credential at all is a name question, and the names
live here for the same reason the Spring annotations live in
:mod:`mrf.utilities.sping`: they are technology vocabulary, not architecture.

The tables key on the **segments of a dotted property name**, not on substrings
of it. ``apikey.header=Authorization`` and ``token.header=X-Auth-Token`` are
header names rather than credentials, and both match a naive ``*key*`` or
``*token*`` pattern. Lakeside Mutual declares five such properties, so a
substring match would report more false positives than findings.

Nothing here decides whether a credential is *exposed*. That is the value's
form - a literal or a placeholder - and the decision itself belongs to the
LEMMA validation (ADR-0009).
"""

CONFIGURED_CREDENTIAL = "ConfiguredCredential"
"""Meta-data name of one credential-shaped property of a service.

Equal to the name of the service aspect a LEMMA technology model declares, as
:data:`mrf.utilities.communication.SERVER_ENDPOINT` is.
"""

# Keys of a ConfiguredCredential entry. ``property``, ``profile`` and
# ``valueSource`` are the keys the other facts already use, and stay in
# :mod:`mrf.utilities.communication` so there is one spelling of each.
KIND = "kind"
VALUE_FORM = "valueForm"
PLACEHOLDER = "placeholder"
HAS_DEFAULT = "hasDefault"
"""Key stating that a placeholder carries a default in the repository.

``${DB_PASSWORD:sa}`` is a placeholder to the reader and a literal to anyone
who runs the system without setting ``DB_PASSWORD``. The fact says that a
default exists and never what it is: the default is a value, and no value of a
credential leaves the sources.
"""

NOT_SECRET_SEGMENTS = [
    "header",
    "expiration",
    "username",
    "user",
    "name",
    "alias",
    "enabled",
    "algorithm",
    "issuer",
    "type",
    "store-type",
    "url",
    "uri",
    "location",
    "path",
    "provider",
    "required",
    "length",
]
"""Last segments that make a property no credential, whatever precedes them.

Applied before every other table, because the prefix is what misleads:
``token.header`` and ``apikey.header`` are the properties Lakeside Mutual
actually declares, and the credential tables below would otherwise claim both.
A ``*.password-policy`` style property is not covered - it is not a segment any
sample declares, and guessing at one is how a table grows wrong.
"""

SECRET_SEGMENTS = [
    "password",
    "passwd",
    "secret",
    "client-secret",
    "credential",
    "credentials",
    "private-key",
    "privatekey",
    "access-key",
    "secret-key",
    "signing-key",
    "api-key",
    "apikey",
    "apisecret",
    "validkeys",
    "token",
    "key-password",
    "keypassword",
    "keystore-password",
    "truststore-password",
    "key-store-password",
    "trust-store-password",
]
"""Last segments that name a credential by themselves.

``spring.datasource.password`` and ``spring.activemq.password`` of Lakeside
Mutual are both reached by the first entry.
"""

SECRET_OWNER_SEGMENTS = [
    "apikey",
    "api-key",
    "apikeys",
    "token",
    "secret",
    "secrets",
    "credential",
    "credentials",
    "key",
    "keys",
]
"""Segments that make the property they own a credential's value.

``apikey.value`` holds a key under a last segment - ``value`` - that says
nothing on its own. The owner says it instead. Only in combination with
:data:`SECRET_VALUE_SEGMENTS`, so ``apikey.header`` stays out.
"""

SECRET_VALUE_SEGMENTS = [
    "value",
    "values",
    "key",
    "keys",
    "validkeys",
    "secret",
    "password",
]
"""Last segments that hold the value of whatever the owner segment names."""

KIND_DATABASE = "database"
KIND_BROKER = "broker"
KIND_API_KEY = "apiKey"
KIND_TOKEN = "token"
KIND_KEY_STORE = "keyStore"
KIND_UNCLASSIFIED = "unclassified"
"""What kind of credential a property holds.

The kind is what a report groups by: moving every ``spring.datasource.password``
of a system into a secret store is one piece of work, regardless of how many
services declare one. ``unclassified`` is kept rather than guessed - a property
whose name says it is a credential and not which kind is still a finding.
"""

KIND_PREFIXES: list[tuple[str, str]] = [
    ("spring.datasource.", KIND_DATABASE),
    ("spring.r2dbc.", KIND_DATABASE),
    ("spring.jpa.", KIND_DATABASE),
    ("spring.activemq.", KIND_BROKER),
    ("spring.artemis.", KIND_BROKER),
    ("spring.rabbitmq.", KIND_BROKER),
    ("spring.kafka.", KIND_BROKER),
    ("spring.jms.", KIND_BROKER),
    ("apikey.", KIND_API_KEY),
    ("api-key.", KIND_API_KEY),
    ("token.", KIND_TOKEN),
    ("jwt.", KIND_TOKEN),
    ("server.ssl.", KIND_KEY_STORE),
    ("management.server.ssl.", KIND_KEY_STORE),
    ("spring.ssl.", KIND_KEY_STORE),
]
"""Property prefixes that name the kind of credential beneath them.

Longest match wins, so ``management.server.ssl.`` is not read as ``server.``.
"""

KIND_SEGMENTS: list[tuple[str, str]] = [
    ("keystore-password", KIND_KEY_STORE),
    ("key-store-password", KIND_KEY_STORE),
    ("truststore-password", KIND_KEY_STORE),
    ("trust-store-password", KIND_KEY_STORE),
    ("key-password", KIND_KEY_STORE),
    ("keypassword", KIND_KEY_STORE),
    ("api-key", KIND_API_KEY),
    ("apikey", KIND_API_KEY),
    ("apisecret", KIND_API_KEY),
    ("validkeys", KIND_API_KEY),
    ("token", KIND_TOKEN),
]
"""Last segments that name the kind where no prefix does.

Read only after :data:`KIND_PREFIXES`, so ``spring.datasource.password`` stays a
database credential and a bare ``github.token`` still gets a kind.
"""

VALUE_FORM_LITERAL = "literal"
VALUE_FORM_PLACEHOLDER = "placeholder"
VALUE_FORM_EMPTY = "empty"
"""Form of a credential's value.

The whole smell is in this field. ``spring.datasource.password = sa`` and
``spring.datasource.password = ${DB_PASSWORD}`` are the same property under the
same name, and only the first one is the credential in the repository.
``empty`` is neither: an empty password is a real default on some stores and a
value supplied elsewhere on others, and the LEMMA side reports it as not
decidable rather than as clean.
"""

SEGMENT_SEPARATOR = "."
