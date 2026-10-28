# Plan: §3.8 Unauthenticated traffic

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

## 9. Not in this plan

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

## 10. Open questions

- **Is mutual TLS alone enough?** The paper says both refactorings apply, so
  this plan reports a finding. But a system where the certificate *is* the
  identity is a defensible design, and reporting it next to a plaintext
  unauthenticated endpoint flattens a real difference. **Recommendation:** keep
  the finding, give it its own reason text, and group it under a separate cause
  so a reader can filter it out — never suppress it in the rule.
- Should the caller half block the first step? It doubles the reading work.
  **Recommendation:** callee first, caller in a second step, since the callee
  half alone already decides the smell.
