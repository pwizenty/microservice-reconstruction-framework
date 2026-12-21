# Plan: §3.8 Unauthenticated traffic

**Status 2026-12-21: done, measured end to end.** Two generated proposals
on Lakeside Mutual for `authentication:PolicyManagement`, 3 services
accepting unauthenticated requests → 2 each, §3.1's open operations 18 → 6
on the way with no new §3.6 finding; the first REPAIR COMPLETE on a probe
that only asked for refusal, the probe given its second direction, the
second REPAIR COMPLETE on both (`../../validation/2026-12-21-unauthenticated-traffic/`).
The rule judges a service no other service calls on the request half alone
(§6 below required both of every service). **The MRF half (§4) is built**,
measured and documented in `../unauthenticated-traffic.md`. Three things differ from the plan as
written: a `RequestAuthentication` with `mechanism = none` is emitted for a
chain that registers no check, so the two unguarded backends are a fact and
not an absence; the callee fact carries the `filter` class and, where the
chain is limited, the `pattern`; the caller fact carries the `header` or
`headerProperty` beside `credentialProperty`. §7 below misstates the corpus:
only the Customer Core checks an API key, the Self-Service backend checks a
user token, and the two other backends check nothing (§3 of the document).
The LEMMA half uses its own cause id `authentication:<Service>` rather than
§3.7's `endpoint:`, because the verify step classifies a record by the id's
prefix; the request names §3.7's cause for the same channel as the
transport half.

**Half of this one is already in production.** The paper prescribes two
refactorings and insists both apply; MRF reconstructs the evidence for one of
them and LEMMA already judges it.

## 1. The smell

Ponce et al. §3.8: a microservice accepts a request without establishing who
sent it. Violates authenticity. **14 of the 58 studies.**

Suggested refactorings — and §3 is explicit that where a smell lists several,
"the refactorings associated to a smell should all be applied":

| | Serves |
|---|---|
| **Use Mutual TLS** | §3.7 and §3.8 |
| **Use OpenID Connect** | §3.8 and §3.9 |

So a channel with mutual TLS and no caller identity in the request is **still
this smell**, and so is a channel with a bearer token over plaintext. Both halves
are required.

## 2. What a detection needs

| | |
|---|---|
| Whether the transport authenticates the caller | **reconstructed** — `ServerEndpoint.clientAuth`, `GrpcServer.clientAuth` |
| Whether the application authenticates the caller | missing — a token, an API key, an OIDC resource-server configuration |
| Which paths are exempt from the application check | §3.1's `declaredOpen` |
| Whether a *caller* sends a credential | missing. The paired half of the row above |

Rows two and four are symmetric, and both are needed: a callee that demands a
token and a caller that sends none is a broken system; a callee that demands none
is this smell.

## 3. What MRF reads today

| | |
|---|---|
| `clientAuth` per connector | **done**, `server.py`, A1 in the backlog |
| `clientAuth` for a Node gRPC endpoint | **done**, `javascript.py` — the third argument of `ServerCredentials.createSsl` |
| An application-level credential check | nothing |
| A caller's own credential | nothing. `ServiceCall` says what is called and over what transport, not what is sent with it |

Measured: `clientAuth = need` was reached on all three protocols of Lakeside
Mutual only after the mutual-TLS patches, and verified in both negative
directions — a certificate from an authority no service trusts is refused over
REST, STOMP and gRPC alike. That is the §3.7 half, and it is evidence for this
smell too.

## 4. The facts to reconstruct

**On the callee** — the application-level check, not single-valued because a
service may run several:

| Field | Values | From |
|---|---|---|
| `mechanism` | `apiKey`, `bearerToken`, `basic`, `oidc`, `mutualTls`, `unresolved` | filter and configuration names |
| `headerProperty` | the property naming the header, e.g. `apikey.header` | the configuration reader |
| `keySetProperty` | the property holding the accepted set, **by name only** | the configuration reader |
| `scope` | `allRequests`, `pathPattern`, `unresolved` | where the filter is registered |
| `valueSource` | the file | the reader |

**On the caller** — what it sends, so the pair can be judged:

| Field | Values | From |
|---|---|---|
| `credentialKind` | `apiKey`, `bearerToken`, `basic`, `clientCertificate`, `none`, `unresolved` | the client's own configuration and the interceptor that sets the header |
| `credentialProperty` | the property the value is taken from | the configuration reader |
| `valueSource` | the file | the reader |

`mutualTls` appears in `mechanism` deliberately: it lets the detection see both
halves in one vocabulary instead of joining two fact families at judgement time.

**No credential value is ever reconstructed**, by the same rule as §3.6 — only
the property that holds it.

## 5. The LEMMA side

```text
// What a service requires of a caller, above the transport.
aspect RequestAuthentication for microservices {
    string mechanism;
    string headerProperty;
    string keySetProperty;
    string scope;
}

// What a caller sends. Pairs with the above across a reconstructed call.
aspect CallCredential for microservices {
    string credentialKind;
    string credentialProperty;
}
```

Neither single-valued. `CallCredential` sits beside `ServiceCall` and
`ServiceCallEndpoint` on the calling service, which is where the existing
client-side facts live.

## 6. The detection rule

Per channel, as §3.7 already works, so the two rules can share
`ChannelVerdict` rather than drift:

| Transport authenticates? | Application authenticates? | Outcome |
|---|---|---|
| `clientAuth = need` | yes | judged clean |
| `clientAuth = need` | no | **finding** — *mutual TLS without request authentication*; the paper requires both |
| no | yes | **finding** — *request authentication over an unauthenticated transport*; and §3.7 reports the channel too |
| no | no | **finding**, the plain case |
| anything | `unresolved` | **not decidable** |
| the callee has no `RequestAuthentication` fact at all | **never looked at** |
| the path is `declaredOpen` in §3.1's facts | judged clean, **and listed** |

A caller whose `credentialKind = none` against a callee that requires a
mechanism is reported as a **mismatch**, separately from the smell: it is
probably a reconstruction gap rather than a security defect, and labelling it a
finding would put a reading error in the same list as a real one.

Root cause: reuse §3.7's `endpoint:<service>` / `broker:<transport>` cause ids, so
a refactoring that secures a channel closes both smells' causes at once. **This
is the reason to build §3.8 after §3.7 rather than independently.**

## 7. What the corpus offers

| | |
|---|---|
| The API-key layer | all three backends check an API key in a filter: `apikey.header=Authorization` with `apikey.validkeys` on `customer-core` and `apikey.value` on the two callers. A real, complete caller/callee pair |
| Measured live | a valid certificate under a name its certificate carries returned **`401`** — the application's API-key check, which is what proved the channel had been established and is exactly this smell's fact |
| The whitelist | `GET /cities/{postalCode}` answered `200` with no credential at all |
| The unauthenticated writer | `POST /policies` returned `200` with no credential, and both called the Customer Core and emitted a business event — the strongest positive case in the corpus |
| The token header | `token.header=X-Auth-Token` on the self-service backend, a second mechanism beside the API key |
| OIDC | absent. `oidc` is fixture-only |

So the sample gives this smell a better test than it gives §3.7: the
unauthenticated cases are real and already measured.

## 8. Cost and dependencies

| | |
|---|---|
| New MRF code | a filter-registration reader, extensions to the client detectors for the caller half, two meta-data facts |
| New LEMMA code | two aspects in four technology models, a detector sharing `ChannelVerdict` and the cause ids with §3.7, report section, fixtures |
| Depends on | §3.1 for `declaredOpen`, soft — without it the whitelist reads as a finding. §3.7, for the cause ids and the verdict vocabulary |
| Blocks | nothing |
| Size | medium |

## 9. The resolution

As §3.7's (ADR-0010), and more than any other smell in this folder it **is**
§3.7's: the two share cause ids, so one patch can close a cause under both
rules, and half of every finding here is resolved by `resolve-non-secured-
communication` already.

**Refactorings**, both, because the paper says both apply: *Use Mutual TLS*
for the transport half, *Use OpenID Connect* for the application half. On a
system with no identity provider, the application half the skill can deliver
honestly is a credential check on every operation that has none — the API-key
filter this sample already runs on three backends, extended to the paths that
escape it — and the OIDC recipe is recorded for systems that have an issuer.

**One invocation covers one cause, `endpoint:<service>` or
`broker:<transport>`**, the same unit as §3.7. The request states which half is
missing, read from §6's table: *mutual TLS without request authentication*,
*request authentication over an unauthenticated transport*, or both. The skill
does only the missing half, and delegates the transport half to §3.7's skill
rather than re-implementing it.

**Skill**: `resolve-unauthenticated-traffic`, citing §3.8. References:

| Recipe | Covers |
|---|---|
| `references/api-key-filter.md` | registering the existing filter for every path, with the whitelist from §3.1's `declaredOpen` as the only exceptions |
| `references/caller-credential.md` | the caller side: the interceptor that sets the header, and the property it reads — never the value |
| `references/oidc-resource-server.md` | `spring.security.oauth2.resourceserver.jwt.*`, where an issuer exists |
| `references/transport-half.md` | one paragraph: invoke §3.7's skill, do not duplicate it |

**Invariants**:

- Never satisfy the application half by weakening it: no `permitAll` beyond
  the declared whitelist, no filter that accepts an empty key.
- Never introduce the credential as a literal. The caller's half of this patch
  adds a header and a property; the value comes from the environment, or the
  patch has traded §3.8 for §3.6 — and the §3.6 detector runs on the result
  to show it.
- Never edit the models.

**Definition of done, in MRF's recognition rules**:

| Cause | Done when MRF reconstructs |
|---|---|
| `endpoint:<service>` | every `ServerEndpoint` with `clientAuth = need` **and** a `RequestAuthentication` with `scope = allRequests` or a `pathPattern` covering every operation not `declaredOpen`; every reconstructed caller with a `CallCredential` whose `credentialKind` matches the callee's `mechanism` |
| `broker:<transport>` | the transport half only. §10 says the queue legs are not judged by this rule, so a broker cause here is §3.7's cause, closed by §3.7's skill |

**Gates**:

1. The cause's findings are gone under **both** rules, §3.7 and §3.8, and no
   *mismatch* line remains — a callee now requiring a key that one of its
   reconstructed callers does not send is a broken system, not a resolved one.
2. Build in the worktree.
3. Build on a clean checkout, with no generated key material and no `.env`.
4. The system starts, and the probes already measured for this smell flip:
   `POST /policies` without a credential → `401`; with a valid certificate
   under the right name but no key → still `401`; with both → `200`.

**What the corpus can verify**: the best case in the folder. The three
API-key pairs are real, the unauthenticated writer is real and measured, and
the mutual-TLS half has already been produced and verified by the five
recorded §3.7 proposals — so a §3.8 run on Lakeside Mutual starts from a
transport that is done and has only the application half to prove.

**What it cannot verify**: OIDC, end to end. No issuer, no fixture that runs
one, and a resource-server configuration that points at a URL the deployment
does not serve passes every gate except *the system starts* — which is exactly
why that gate exists.

**Pitfall this smell adds**: resolving the transport half first and declaring
victory. The §3.7 verification reports `GATES PASSED` on a cause whose
channel still accepts any caller that holds a certificate; this rule is what
keeps that from reading as secure, and its skill must never be invoked without
the §3.8 finding in the request.

## 10. Not in this plan

- **OpenID Connect provider configuration.** §3.9 needs it properly; here only
  `mechanism = oidc` is recorded, from the resource-server properties.
- **Token validation correctness.** Whether a signature is actually checked,
  whether the audience is verified. A name in a configuration is the evidence
  this reconstruction can offer.
- **Judging the strength of an API key.**
- **The messaging legs.** A broker credential is already reported as
  `credentialsConfigured`, and whether the broker *enforces* it is in the
  broker's own configuration, which MRF does not read. Stated here because a
  reader will otherwise expect the six queue channels to be judged by this rule
  as well; they are not.

## 11. Open questions

- **Is mutual TLS alone enough?** The paper says both refactorings apply, so
  this plan reports a finding. But a system where the certificate *is* the
  identity is a defensible design, and reporting it next to a plaintext
  unauthenticated endpoint flattens a real difference. **Recommendation:** keep
  the finding, give it its own reason text, and group it under a separate cause
  so a reader can filter it out — never suppress it in the rule.
- Should the caller half block the first step? It doubles the reading work.
  **Recommendation:** callee first, caller in a second step, since the callee
  half alone already decides the smell.
