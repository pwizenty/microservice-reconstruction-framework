"""Credential-shaped configuration properties of a service, and their form.

The security smell *Hardcoded secrets* - §3.6 of Ponce et al. (2022) - is a
credential kept in the repository in a form anyone reading the repository can
use. The input is already there: :mod:`configuration` keeps every property of a
service's ``application*.properties`` and ``application*.yml`` by name, and
already tells a literal from a placeholder. What this module adds is the
classification - which of those properties hold a credential at all - and the
form of the value.

**The value itself is never reconstructed.** Not as a field, not as evidence,
not truncated. A reconstruction that copies ``sa`` into MongoDB and from there
into a generated model has published the credential into two more places and
made the smell worse. The messaging fact set the precedent: ``MessageQueue``
reports ``credentialsConfigured`` and never what the credential is.

Facts only, as ADR-0009 requires. That a password is a literal is not yet the
smell: the file may be mounted at deployment rather than committed, and the
decision belongs to the LEMMA validation.
"""

import logging
from dataclasses import dataclass

from mrf.plugins.common.common_plugin import Data
from mrf.plugins.service.communication.configuration import (
    ServiceConfiguration,
    is_placeholder,
    split_placeholder,
)
from mrf.utilities.communication import PROFILE, PROPERTY, VALUE_SOURCE
from mrf.utilities.secrets import (
    CONFIGURED_CREDENTIAL,
    HAS_DEFAULT,
    KIND,
    KIND_PREFIXES,
    KIND_SEGMENTS,
    KIND_UNCLASSIFIED,
    NOT_SECRET_SEGMENTS,
    PLACEHOLDER,
    SECRET_OWNER_SEGMENTS,
    SECRET_SEGMENTS,
    SECRET_VALUE_SEGMENTS,
    SEGMENT_SEPARATOR,
    VALUE_FORM,
    VALUE_FORM_EMPTY,
    VALUE_FORM_LITERAL,
    VALUE_FORM_PLACEHOLDER,
)

logger = logging.getLogger(__name__)


@dataclass
class ConfiguredCredential:
    """One credential-shaped property of a service.

    Attributes:
        property_name: Name of the property, as the configuration states it
        kind: What the credential is for - ``database``, ``broker``,
            ``apiKey``, ``token``, ``keyStore`` or ``unclassified``
        value_form: ``literal``, ``placeholder`` or ``empty``
        placeholder: Name the placeholder references, ``None`` for any other
            form
        profile: Profile the property was found under, ``None`` for the default
            configuration
        value_source: File the property was read from, or ``None``
        has_default: Whether a placeholder carries a default - a value the
            repository states for whoever does not set the referenced name.
            Never the default itself
    """

    property_name: str
    kind: str
    value_form: str
    placeholder: str | None = None
    profile: str | None = None
    value_source: str | None = None
    has_default: bool = False


def configured_credentials(
    configuration: ServiceConfiguration,
) -> list[ConfiguredCredential]:
    """Reconstruct the credential-shaped properties of one service.

    The default configuration first, then each profile in a fixed order, so two
    runs over the same sources report the same list. A property a profile
    restates is a fact of its own: a credential in
    ``application-test.properties`` is in the repository too, and whether it
    guards anything is the reader's judgement rather than this phase's.

    Args:
        configuration: Configuration of the service

    Returns:
        [ConfiguredCredential]: The credentials, ordered by profile and name
    """
    credentials = [
        credential
        for name in sorted(configuration.properties)
        if (credential := __credential(configuration, name, None)) is not None
    ]
    for profile in sorted(configuration.profile_properties):
        credentials.extend(
            credential
            for name in sorted(configuration.profile_properties[profile])
            if (credential := __credential(configuration, name, profile)) is not None
        )
    return credentials


def is_credential(property_name: str) -> bool:
    """Decide whether a property name says the property holds a credential.

    Three tables, in this order:

    1. a last segment that makes the property no credential whatever precedes
       it - ``token.header`` is a header name,
    2. a last segment that names a credential on its own - ``*.password``,
    3. an owner segment that names a credential whose last segment only says
       *value* - ``apikey.value``.

    A property matching none of them yields nothing rather than a credential of
    unknown kind. Reporting every property as a possible secret is how a
    detection becomes unread.

    Args:
        property_name: Name of the property

    Returns:
        bool: Whether the property is credential-shaped
    """
    segments = __segments(property_name)
    if not segments:
        return False

    last = segments[-1]
    if last in NOT_SECRET_SEGMENTS:
        return False
    if last in SECRET_SEGMENTS:
        return True
    owner = segments[-2] if len(segments) > 1 else ""
    return owner in SECRET_OWNER_SEGMENTS and last in SECRET_VALUE_SEGMENTS


def kind_of(property_name: str) -> str:
    """Name what a credential is for, from the property's name.

    The prefix decides where there is one, because it names the store:
    ``spring.datasource.password`` is a database credential and
    ``spring.activemq.password`` a broker one, under the same last segment. The
    longest prefix wins, so ``management.server.ssl.`` is not read as a plain
    ``server.``.

    Args:
        property_name: Name of the property

    Returns:
        str: The kind, or ``unclassified`` when no table names one
    """
    name = property_name.lower()
    matches = [prefix for prefix, _ in KIND_PREFIXES if name.startswith(prefix)]
    if matches:
        longest = max(matches, key=len)
        return next(kind for prefix, kind in KIND_PREFIXES if prefix == longest)

    segments = __segments(property_name)
    last = segments[-1] if segments else ""
    for segment, kind in KIND_SEGMENTS:
        if last == segment:
            return kind
    return KIND_UNCLASSIFIED


def value_form(value: str) -> tuple[str, str | None]:
    """The form of a credential's value, and the name a placeholder references.

    Args:
        value: Value as the configuration states it

    Returns:
        The form - ``literal``, ``placeholder`` or ``empty`` - and the
        referenced property or environment variable where the value is a
        placeholder, ``None`` otherwise
    """
    text = value.strip()
    if not text:
        return VALUE_FORM_EMPTY, None
    if is_placeholder(text):
        name, _ = split_placeholder(text)
        return VALUE_FORM_PLACEHOLDER, name or None
    return VALUE_FORM_LITERAL, None


def credential_data(credential: ConfiguredCredential) -> Data:
    """One credential-shaped property as meta-data.

    Attached to the operation node that deploys the service, because the
    configuration file is what the container ships and the secret store the
    refactoring moves the value into is a deployment concern. The value is
    absent by design, not by omission: see the module docstring.

    Args:
        credential: The credential, as :func:`configured_credentials` reads it

    Returns:
        Data: The fact, under the name the LEMMA technology model declares
    """
    data = Data(CONFIGURED_CREDENTIAL)
    values = {
        PROPERTY: credential.property_name,
        KIND: credential.kind,
        VALUE_FORM: credential.value_form,
    }
    if credential.placeholder is not None:
        values[PLACEHOLDER] = credential.placeholder
    if credential.profile is not None:
        values[PROFILE] = credential.profile
    if credential.value_source is not None:
        values[VALUE_SOURCE] = credential.value_source
    if credential.has_default:
        values[HAS_DEFAULT] = "true"
    data.values = values
    return data


def has_default(value: str) -> bool:
    """Whether a placeholder states a default beside the name it references.

    ``${DB_PASSWORD:sa}`` resolves to ``sa`` wherever ``DB_PASSWORD`` is not
    set, so the credential is in the repository after all - under a form that
    reads as referenced. Reported as a fact of its own rather than folded into
    the form, so the LEMMA side can judge it; and reported as a boolean, so
    the default never leaves the sources. An empty default, ``${NAME:}``, is
    no default.

    Args:
        value: Value as the configuration states it

    Returns:
        bool: Whether the value is a placeholder with a non-empty default
    """
    text = value.strip()
    if not is_placeholder(text):
        return False
    _, default = split_placeholder(text)
    return bool(default and default.strip())


def __credential(
    configuration: ServiceConfiguration, property_name: str, profile: str | None
) -> ConfiguredCredential | None:
    """One property as a credential, or ``None`` when it holds none."""
    if not is_credential(property_name):
        return None

    values = (
        configuration.properties
        if profile is None
        else configuration.profile_properties[profile]
    )
    form, placeholder = value_form(values[property_name])
    defaulted = has_default(values[property_name])
    # The origin of a profile's property is keyed by profile, because the same
    # property name exists once per file.
    origin_key = property_name if profile is None else f"{profile}:{property_name}"
    logger.debug(
        "%s declares the credential %s as %s.",
        configuration.module,
        property_name,
        form,
    )
    return ConfiguredCredential(
        property_name=property_name,
        kind=kind_of(property_name),
        value_form=form,
        placeholder=placeholder,
        profile=profile,
        value_source=configuration.origins.get(origin_key),
        has_default=defaulted,
    )


def __segments(property_name: str) -> list[str]:
    """Split a dotted property name into its lower-cased segments."""
    return [
        segment
        for segment in property_name.strip().lower().split(SEGMENT_SEPARATOR)
        if segment
    ]
