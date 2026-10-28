# Plan: §3.5 Non-encrypted data exposure

**Needs two things the reconstruction has no notion of**: where data rests, and
which data is sensitive. The first is readable; the second is a judgement
someone has to supply.

## 1. The smell

Ponce et al. §3.5: sensitive data is stored unencrypted, so reading the storage
reads the data. Violates confidentiality, integrity and authenticity. 12 of the
58 studies.

Suggested refactoring: **Encrypt all Sensitive Data at Rest** — data encryption.

## 2. What a detection needs

| | |
|---|---|
| Where each service stores data | partly — the datasource properties are read, and the compose file names the stores |
| Whether that storage is encrypted | missing |
| Which structures or fields are sensitive | **missing, and not derivable from code** |
| Whether a field is encrypted at the application level | missing |

**Row three is the problem, and no amount of reading solves it.** Whether
`Customer.birthday` is sensitive is a decision about the domain, not a property
of the source. A rule that guesses from field names — `*ssn*`, `*birth*`,
`*iban*` — will be wrong in both directions on any real system, and a
reconstruction that reports a guess as a fact breaks rule 1 of this folder.

So this plan's central design decision is: **sensitivity is an input, not a
finding.** MRF reconstructs what is stored and how; the sensitivity marking comes
from an annotation in the sources where one exists, and otherwise from a list
the author supplies.

## 3. What MRF reads today

| | |
|---|---|
| JPA entities, their fields and types | **done**, the data phase; 21 entities in Lakeside Mutual |
| `@Column`, `@AttributeOverride`, `@Embedded`, `@Enumerated` | **done**, as field aspects |
| `spring.datasource.*` | read into `ServiceConfiguration`, used for nothing yet |
| Whether the database is encrypted | nothing. It is not in the application's sources at all |
| A sensitivity marking | nothing, and no annotation in either sample system states one |

## 4. The facts to reconstruct

**On the microservice** — where it stores data:

| Field | Values | From |
|---|---|---|
| `kind` | `jpa`, `mongo`, `file`, `unresolved` | the dependency and the datasource properties |
| `urlProperty` | the property holding the connection URL, by name | the configuration reader |
| `urlScheme` | the scheme of the URL where it is a literal, e.g. `jdbc:h2:mem` | the configuration reader |
| `transportEncrypted` | `true`, `false`, `unresolved` | `useSSL`, `sslmode`, `tls` in the URL or properties |
| `atRestEncryption` | `declared`, `absent`, `unresolved` | an encryption property where the driver has one |
| `valueSource` | the file | the reader |

**On the data structure or field** — whether the application encrypts it:

| Field | Values | From |
|---|---|---|
| `sensitivity` | `declared`, `unmarked` | an annotation, where the sources carry one |
| `applicationEncryption` | the converter or encoder class, absent where none | `@Convert`, `@ColumnTransformer`, a `PasswordEncoder` on the field's setter |
| `valueSource` | the file | the reader |

**`atRestEncryption = absent` is not a finding on its own**, and the field name
says `declared`/`absent`/`unresolved` rather than `enabled`/`disabled` for that
reason: a database encrypted by the volume it sits on declares nothing in the
application's configuration, and the application genuinely cannot know.

## 5. The LEMMA side

```text
// Where a service stores data, and what the application's own configuration
// says about encryption. It cannot say what the storage layer does.
aspect DataStore for microservices {
    string kind;
    string urlProperty;
    string urlScheme;
    string transportEncrypted;
    string atRestEncryption;
}

// Whether a structure is marked sensitive, and whether the application
// encrypts it before storing it.
aspect StoredDataProtection for types, fields {
    string sensitivity;
    string applicationEncryption;
}
```

`StoredDataProtection` on `types, fields` follows the existing pattern —
`Valid<singleval> for fields, parameters` and
`UserDetails<singleval> for types, domainParameters` both target several.

## 6. The detection rule

| Input | Outcome |
|---|---|
| `sensitivity = declared` and `applicationEncryption` absent and `atRestEncryption = absent` | **finding** — marked sensitive, stored in the clear |
| `sensitivity = declared` and either encryption present | judged clean |
| `sensitivity = unmarked` | **not decidable**, always. The system has not said whether this data is sensitive, and the detection must not decide for it |
| no `DataStore` fact | **never looked at** |
| `atRestEncryption = unresolved` | **not decidable** |

Root cause: `dataStore:<service>`.

**The expected result on a system with no sensitivity markings is: nothing
decided, everything listed.** That is not a failure of the rule. A report saying
"21 structures, none marked sensitive, so no judgement was possible" is a true
and useful statement, and far better than 21 guesses. The report should name the
missing input explicitly and say how to supply it.

## 7. What the corpus offers

Measured: **21 JPA entities** in Lakeside Mutual, `@Column` and
`@AttributeOverride` throughout, `spring.datasource.password = sa` in three
services — H2 in-memory stores. **No encryption-at-rest configuration anywhere,
and nothing marking any field sensitive.**

So the sample produces **not decidable for every structure**, which tests the
rule's honesty and nothing else. Both the finding case and the clean case are
**fixture-only**, and the fixture has to invent the sensitivity annotation,
since neither sample system has one.

This is the weakest-tested plan in the folder together with §3.3, and unlike
§3.3 the gap is in the *input* rather than in what exists to read.

## 8. Cost and dependencies

| | |
|---|---|
| New MRF code | a datasource reader, a field-level annotation reader, two meta-data facts, and **a decision about where sensitivity comes from** |
| New LEMMA code | two aspects in four technology models, a detector, a report section that names the missing input, two fixtures |
| Depends on | A7 if a structure is to carry both its own marking and an external list as separate evidence |
| Blocks | nothing |
| Size | large, and most of it is the sensitivity question rather than code |

## 9. Not in this plan

- **Reading the database's own configuration.** An H2, Postgres or MongoDB
  server's encryption settings are not in the application repository.
- **Volume and disk encryption.** Same reason, one layer further out.
- **Backups.**
- **Data in transit.** §3.7 for service-to-service, and `transportEncrypted`
  here is only about the database connection.
- **Guessing sensitivity from field names.** Deliberate, and the single most
  important exclusion in this plan.

## 10. Open questions

- **Where does the sensitivity marking come from?** Three options: an annotation
  the system under study has to add, which makes the detection useless on
  unmodified systems; an author-supplied list keyed by qualified name, which is
  honest but is a second input file the toolchain has never had; or a name
  heuristic, which rule 1 forbids reporting as a fact. **Recommendation:** the
  author-supplied list, marked as such in every finding, with the annotation
  read when present. **This needs a decision before anything is built, and it
  may need an ADR**, since a second input to the reconstruction is a change to
  its contract.
- Should `sensitivity = unmarked` really produce nothing? A system with 21
  unmarked structures and a plaintext store is probably exposed. **But the
  detection cannot show it**, and the alternative is a rule whose findings a
  reviewer cannot check — which is the one thing ADR-0010's measurement
  discipline exists to prevent.
