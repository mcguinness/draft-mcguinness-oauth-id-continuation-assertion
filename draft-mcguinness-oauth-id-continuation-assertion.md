---
title: "Identity Continuation Assertion for OAuth 2.0 Token Exchange"
abbrev: "Identity Continuation Assertion"
category: std

docname: draft-mcguinness-oauth-id-continuation-assertion-latest
submissiontype: IETF
number:
date:
consensus: false
v: 3
area: "Security"
workgroup: "Web Authorization Protocol"
keyword:
 - oauth
 - token exchange
 - identity continuation
 - delegation
 - id-jag
venue:
  group: "Web Authorization Protocol"
  type: "Working Group"
  mail: "oauth@ietf.org"
  arch: "https://mailarchive.ietf.org/arch/browse/oauth/"
  github: "mcguinness/draft-mcguinness-oauth-id-continuation-assertion"
  latest: "https://mcguinness.github.io/draft-mcguinness-oauth-id-continuation-assertion/draft-mcguinness-oauth-id-continuation-assertion.html"

author:
 -
    fullname: "Karl McGuinness"
    organization: "Independent"
    email: "public@karlmcguinness.com"
 -
    fullname: "Aaron Parecki"
    organization: "Okta"
    email: "aaron@parecki.com"

normative:
  RFC6749:
  RFC7519:
  RFC7523:
  RFC7638:
  RFC7662:
  RFC7800:
  RFC8414:
  RFC8693:
  RFC8707:
  RFC8725:
  RFC9110:
  RFC9396:
  RFC9449:
  I-D.ietf-oauth-identity-assertion-authz-grant:
  I-D.ietf-oauth-transaction-tokens:
  I-D.parecki-oauth-jwt-dpop-grant:
  OIDC.FrontChannelLogout:
    title: "OpenID Connect Front-Channel Logout 1.0"
    target: "https://openid.net/specs/openid-connect-frontchannel-1_0.html"
    date: false
    author:
      - org: "OpenID Foundation"
  SAML2.Core:
    title: "Assertions and Protocols for the OASIS Security Assertion Markup Language (SAML) V2.0"
    target: "https://docs.oasis-open.org/security/saml/v2.0/saml-core-2.0-os.pdf"
    date: 2005-03
    author:
      - org: "OASIS"

informative:
  RFC6755:
  RFC6838:
  RFC8417:
  RFC8705:
  RFC9068:
  RFC9700:
  I-D.fletcher-transaction-token-chaining-profile:
  I-D.ietf-oauth-identity-chaining:
  I-D.ietf-wimse-arch:
  I-D.li-oauth-delegated-authorization:
  I-D.mcguinness-oauth-actor-receipts:
  I-D.mcguinness-oauth-actor-proofs:
  GRANT-MGMT:
    title: "Grant Management for OAuth 2.0"
    target: "https://openid.net/specs/oauth-v2-grant-management.html"
    date: false
    author:
      - org: "OpenID Foundation"

...

--- abstract

This document defines the Identity Continuation Assertion, a short-lived,
sender-constrained JSON Web Token (JWT) used as an OAuth 2.0 Token Exchange
subject token. It enables a workload acting on a user's behalf to obtain an
Identity Assertion JWT Authorization Grant (ID-JAG) for another service when
it lacks a suitable credential, including when the user is no longer
present.

A trusted issuer attests that a resource authorization server accepted an
earlier ID-JAG and that the resulting authorization remains active and
eligible for continuation. The workload exchanges this assertion at the
identity provider, which evaluates the requested access under the chain
authorization and current policy before issuing an onward ID-JAG. This
mechanism supports multi-hop access across resource authorization servers
that trust a common identity provider.

--- middle

# Introduction

This specification extends the Identity Assertion JWT Authorization Grant
(ID-JAG) profile {{I-D.ietf-oauth-identity-assertion-authz-grant}} so
that a service that receives a request on a user's behalf can obtain
access to other services on that user's behalf, where each service's
Resource Authorization Server (RAS) trusts a common IdP Authorization
Server (IdP).

In the base ID-JAG profile, a client exchanges a user's identity assertion
at the IdP for an ID-JAG. The client redeems the grant at a RAS for an
access token and presents the token to a resource server.

The service processing the request, called a workload in this document,
may itself need to access another service on the user's behalf. For
example, an application calls a Model Context Protocol (MCP) tool
gateway, and the gateway selects a wiki service at request time. The
gateway holds the access token it received, but the wiki's RAS does not
accept that token. The token authorizes the application's call to the
gateway; it does not establish the gateway's authority to obtain access
to the wiki on the user's behalf. When the services use pairwise subject
identifiers, the gateway may also lack the user's identifier at the
wiki. More generally, a workload may not have the user's identity
assertion, and the user may no longer be present. {{protocol-overview}}
illustrates the gateway case.

This specification separates attestation from authorization: a
Continuation Assertion Issuer (CAI) attests to facts it can verify in the
domain of the receiving service's RAS, and the IdP decides whether the
workload may continue to another service. This specification defines the
Identity Continuation Assertion, a short-lived, sender-constrained JSON
Web Token (JWT) {{RFC7519}} that the workload obtains from the CAI and
that carries the CAI's attestation. The IdP trusts the CAI to attest the
following ({{assertion-issuance}}):

* The receiving service's RAS accepted an ID-JAG and established a RAS
  authorization from it.
* That RAS authorization remains active and, by the RAS's own
  authorization semantics, eligible for continuation.
* The authenticated workload is associated with that RAS authorization.

The CAI, which can be the receiving service's RAS itself, binds the
assertion to a key controlled by the workload.

The workload acts as an OAuth client and presents the assertion to the IdP
as the subject token of an OAuth 2.0 Token Exchange request {{RFC8693}}.
The request specifies the target service and the requested access; the
assertion itself conveys no authority at the target. The IdP authenticates
the client, verifies proof of possession of the bound key, and evaluates
the request. If the IdP authorizes the request, it resolves the user's
subject identifier for the target RAS and issues an ID-JAG that the client
redeems there.

The IdP records as a hop each ID-JAG it issues that can be continued and
includes an opaque handle for the hop in the ID-JAG ({{chain-id}}). When
the IdP establishes a chain, the initial ID-JAG exchange, called the root
exchange, establishes its root hop. Each continuation creates a child of
the hop identified by the assertion's handle; the root hop and its
descendants form a chain.

At the root exchange, the IdP records restrictions on which workloads may
continue and what authority they may obtain. This chain authorization,
together with
current policy, bounds each continuation ({{chain-authorization}}). The
scope of the incoming access token alone neither authorizes nor limits
access at another resource server.

The root client's obligations are those of the base profile, and the IdP
establishes a chain only if the policy of the user's tenant at the IdP
permits continuation and the subject token of the root exchange resolves
to an active session or, optionally, a refresh token's grant.
Otherwise, an authorized exchange yields an ID-JAG without a continuation
handle ({{chain-establishment}}). A target RAS that does not implement
this specification needs only the base profile's support for redeeming
an ID-JAG sender-constrained with Demonstrating Proof of Possession (DPoP)
{{RFC9449}}, as described in {{onward-id-jag}}.

This specification complements OAuth Identity Chaining
{{I-D.ietf-oauth-identity-chaining}} and defines no new access token format.
{{decision-rule}} discusses the relationship to mechanisms for narrowing
an existing credential within a trust domain.

## Protocol Overview {#protocol-overview}

The following non-normative example illustrates a single continuation, in
which AgentApp calls ToolGateway on Alice's behalf and ToolGateway then
calls a wiki API. GatewayRAS and WikiRAS are the respective RASes, and
GatewayRAS also acts as the CAI. In the steps below, "As in ID-JAG"
identifies processing defined by the base profile and "New" identifies
the extensions defined by this specification.

~~~
AgentApp     IdP       GatewayRAS    ToolGateway         WikiRAS
  |           |             |             |                 |
  | (1) exchange ID Token for ID-JAG      |                 |
  |---------->|             |             |                 |
  | ID-JAG with handle H0  [new claim]    |                 |
  |<----------|             |             |                 |
  | (2) present ID-JAG (jwt-bearer grant) |                 |
  |------------------------>|             |                 |
  | access token; RAS binds H0 to authorization  [new]      |
  |<------------------------|             |                 |
  | (3) call: access token                |                 |
  |-------------------------------------->|                 |
  |           |             |             |                 |
  |           |             | (4) exchange access token: assertion [new]
  |           |             |<------------|                 |
  |           |             | assertion: H0 accepted, active, eligible [new]
  |           |             |------------>|                 |
  |           | (5) exchange assertion for next ID-JAG  [new]
  |           |<--------------------------|                 |
  |           | ID-JAG for wiki, handle H1 (child of H0)    |
  |           |-------------------------->|                 |
  |           |             |             | (6) present ID-JAG
  |           |             |             |---------------->|
  |           |             |             | access token; base profile
  |           |             |             |<----------------|
~~~

1. As in ID-JAG, AgentApp exchanges Alice's ID Token at the IdP for an
   ID-JAG addressed to GatewayRAS. New: the IdP records the root hop H0
   and the chain authorization and includes H0's handle in the ID-JAG
   ({{root-establishment}}, {{chain-id}}).
2. As in ID-JAG, AgentApp redeems the ID-JAG at GatewayRAS for an access
   token. New: GatewayRAS binds H0 to the resulting authorization
   ({{ras-processing}}).
3. AgentApp presents the access token to ToolGateway.
4. New: ToolGateway exchanges the access token at GatewayRAS for an
   Identity Continuation Assertion ({{assertion}}). GatewayRAS verifies
   that the authorization is active and eligible for continuation and
   that ToolGateway operates the resource identified by the token. It
   binds the assertion to the key ToolGateway proves it possesses
   ({{assertion-issuance}}).
5. New: ToolGateway exchanges the assertion at the IdP for an ID-JAG
   addressed to WikiRAS ({{token-exchange}}). The IdP authenticates
   ToolGateway, verifies possession of the same key, and authorizes wiki
   access under the chain authorization and current policy ({{validation}}).
   The ID-JAG contains Alice's wiki subject identifier and a new handle
   for H1, a child of H0 ({{onward-id-jag}}).
6. As in ID-JAG, ToolGateway redeems the ID-JAG at WikiRAS for an access
   token and calls the wiki API. WikiRAS implements only the base profile
   and ignores H1. New: a continuation-aware RAS would bind H1 as in
   step 2, allowing a further continuation ({{ras-processing}}).

Steps 4 and 5 use the token exchange grant type defined in {{RFC8693}}.
The client authenticates and presents a DPoP proof {{RFC9449}} in both
requests. The following table summarizes the exchanges in this example.

| Parameter | Assertion issuance | Continuation exchange |
|---|---|---|
| `subject_token` | Access token | Continuation assertion |
| `audience` | Omitted | WikiRAS |
| `resource` | Omitted | Wiki API |
| `scope` | Omitted | `wiki.read` |
| `access_token` in response | Continuation assertion | ID-JAG |

The `access_token` response parameter in each exchange carries the issued
security token (Section 2.2.1 of {{RFC8693}}). ToolGateway obtains the
access token for the wiki API in step 6. {{example-gateway}} provides the
messages and corresponding server state. {{implementation}} describes when
the client can reuse the access token.

## Protocol Roles {#protocol-roles}

The following roles participate in multi-hop cross-domain access
({{access}}).

IdP:
: Establishes the chain ({{root-establishment}}), authorizes each
  continuation ({{token-exchange}}), and enforces chain lifetime and
  limits ({{lifecycle}}). {{metadata}} describes issuer trust and metadata.

Continuation-aware RAS:
: Binds the handle to the authorization established at redemption
  ({{ras-processing}}), makes it available within the domain
  ({{handle-propagation}}), and advertises support ({{metadata-ras}}).

CAI:
: Verifies the authorization and the workload's association with it,
  then issues the assertion ({{assertion}}, {{assertion-issuance}}).
  {{handle-propagation}} describes how the CAI obtains the handle.
  {{separate-cai}} specifies the evidence required when the CAI and
  the accepting RAS are separate.

Continuing client:
: Obtains the assertion from the CAI ({{assertion-issuance}}), exchanges
  it at the IdP ({{token-exchange}}), and redeems the resulting ID-JAG at
  the target RAS ({{onward-id-jag}}). {{client-recovery}} describes how
  the client handles errors and lost responses.

# Conventions and Definitions {#terms}

{::boilerplate bcp14-tagged}

This specification uses the terms "client", "authorization server",
"resource server", "token endpoint", "access token", and "refresh token"
as defined in {{RFC6749}}, the terms "subject token" and "actor token"
as used in {{RFC8693}}, and the terms "JWT" and "Claim" as defined in
{{RFC7519}}.

HTTP request and response examples are non-normative. Line breaks in
form-encoded request bodies are for display only. Parameter values are
shown before form encoding. Values in angle brackets are placeholders.

The following additional terms apply.

Actor-lineage depth:
: The number of entries in the actor lineage the IdP derives from its own
  hop records, after consecutive entries for the same actor are merged and
  before any narrowing of what the onward `act` discloses
  ({{onward-id-jag}}). Tenant policy bounds it per branch
  ({{lifecycle-limits}}).

Chain:
: An IdP-held tree of hops under one chain authorization; each hop's
  parent reference gives the tree its shape ({{onward-id-jag}}), and the
  authorization bounds its lifetime ({{lifecycle}}).

Chain authorization:
: The tenant's authorization decision recorded by the IdP at the root exchange
  and associated with the chain's lifecycle anchor ({{lifecycle-anchors}}).
  It determines which actors may continue and what authority they may obtain,
  subject to current policy ({{chain-authorization}}).

Continuation Assertion Issuer (CAI):
: The role the IdP trusts to issue Identity Continuation Assertions for a
  tenant and the RAS whose hops it attests ({{assertion-issuance}}).

Continuation Handle (`identity_continuation_handle`):
: An opaque, unguessable, IdP-generated reference to one hop of a chain
  ({{chain-id}}).

Continuation-capable:
: Describes an ID-JAG that carries the `identity_continuation_handle` claim
  ({{chain-id}}).

Current actor:
: The workload presenting the assertion to the IdP, named by `act`. Its
  canonical actor identity is the (`iss`, `sub`) pair that its authentication
  to the IdP resolves to ({{client-identity}}).

Durable chain:
: A chain anchored to a refresh token's OAuth grant rather than to the user's
  IdP session, so that it can continue after logout ({{lifecycle-anchors}}).

Hop:
: One link of a chain: the IdP's record of an ID-JAG it issued, with an
  immutable reference to its parent hop unless it is the root
  ({{onward-id-jag}}). Its hop lineage is its path to the root; a hop from
  which no workload continues is terminal.

ID-JAG:
: An Identity Assertion JWT Authorization Grant
  {{I-D.ietf-oauth-identity-assertion-authz-grant}} issued for a target RAS.

Identity Continuation Assertion:
: A short-lived, sender-constrained JWT from a CAI, presented to the IdP as a
  Token Exchange `subject_token` to obtain an onward ID-JAG ({{assertion}}).

IdP Authorization Server (IdP):
: The authority that authenticates the user, determines the user's subject
  identifier for each target RAS, and issues onward grants.

Pairwise subject:
: A subject identifier specific to a RAS or group of RASes, allowing the same
  user to have different identifiers at different audiences.

Resource Authorization Server (RAS):
: An Authorization Server that protects a particular API, trusts the IdP for
  subject resolution, and exchanges an ID-JAG for an API access token.
  {{I-D.ietf-oauth-identity-assertion-authz-grant}} abbreviates this role (AS).

Tenant:
: The administrative boundary within which the chain and CAI trust are
  configured. An ID-JAG from a multi-tenant IdP names the tenant in its
  `tenant` claim (Section 6.1 of
  {{I-D.ietf-oauth-identity-assertion-authz-grant}}). The tenant is
  determined from authenticated material, never from requester-supplied
  input ({{issuer-trust}}).

Trust domain:
: An administrative and authentication boundary within which workloads can be
  directly authenticated, comparable to Workload Identity in Multi System
  Environments (WIMSE) {{I-D.ietf-wimse-arch}}. Its identifier is
  deployment-defined.

Workload:
: A service that received a request on a user's behalf and may continue it to
  a further service.

# The Identity Continuation Assertion {#assertion}

A CAI issues the assertion ({{assertion-issuance}}); the IdP validates it
({{validation}}).

## Token Type and Media Type {#names}

The Identity Continuation Assertion has token type
`urn:ietf:params:oauth:token-type:identity-continuation` and media type
`application/oauth-identity-continuation+jwt` ({{iana}}). It is a JWT
{{RFC7519}} in JSON Web Signature (JWS) Compact Serialization.

The CAI MUST set the JSON Object Signing and Encryption (JOSE) `typ` header
to `oauth-identity-continuation+jwt`. The CAI MUST sign the assertion with
an asymmetric algorithm the IdP accepts ({{security-alg}}). The assertion
MUST NOT be encrypted with JSON Web Encryption (JWE) or use nested signing.

## Claims {#assertion-claims}

The following is a non-normative example of the Identity Continuation Assertion
claim set:

~~~ json
{
  "iss": "https://cai.expenses.example/",
  "aud": "https://idp.example/",
  "identity_continuation_handle": "kW4uJ8pTe2NxA6rQvD1zYs",

  "act": {
    "iss": "https://expenses.example/",
    "sub": "expense-service"
  },

  "cnf": {
    "jkt": "base64url-expense-service-key-thumbprint"
  },

  "iat": 1710000020,
  "exp": 1710000200,
  "jti": "b8Rn5Yx1Qe4Nk2Wf6zVc9d"
}
~~~

The claims have the following meanings and requirements:

`iss`:
: REQUIRED. The CAI that issued the assertion; the IdP verifies its issuer
  trust per the issuer-trust rule of {{validation}}, and its signature per the
  well-formedness rule.

`aud`:
: REQUIRED. A single string exactly matching the IdP issuer identifier: not
  its token endpoint URL, and not the requested target.

`identity_continuation_handle`:
: REQUIRED. The hop being continued ({{chain-id}}).

`act`:
: REQUIRED. The current actor presenting the Token Exchange request, encoded
  as a single-level `act` claim per {{RFC8693}}:

  * `iss` and `sub` are REQUIRED, non-empty strings: the actor's canonical
    actor identity as {{client-identity}} defines it. Only `iss` and `sub`
    form the canonical actor identity under this document.
  * Additional members MAY carry further information about the actor but
    MUST NOT affect processing defined by this document unless another
    specification profiles their use.
  * A recipient MUST ignore members it does not understand.
  * `exp`, `nbf`, `aud`, `scope`, `cnf`, and a nested `act` MUST NOT be
    present; the IdP rejects an assertion whose `act` carries one (the
    well-formedness rule of {{validation}}).
  * The IdP compares both `iss` and `sub` with the canonical actor identity
    of the authenticated client ({{client-identity}}).

`cnf`:
: REQUIRED. A confirmation claim {{RFC7800}} binding the assertion to a key
  the current actor proves. The `cnf` claim MUST contain a `jkt` member,
  the JSON Web Key (JWK) SHA-256 thumbprint {{RFC7638}} of the DPoP key
  {{RFC9449}} ({{security-pop}}). It MUST NOT contain `jwk`, `jwe`, `kid`,
  `jku`, `x5t#S256`, or `osc`. The IdP MUST ignore other members it does not
  understand. `jkt` is the only confirmation method this document uses.

`iat`, `exp`:
: REQUIRED. `exp` MUST follow `iat`. The assertion is short-lived: a CAI
  SHOULD NOT issue a lifetime (`exp - iat`) longer than 300 seconds, and an
  IdP SHOULD accept lifetimes of up to 300 seconds. The IdP rejects a lifetime
  longer than the maximum it accepts ({{validation}}).

`nbf`:
: OPTIONAL. If present, processed as {{RFC7519}} specifies.

`jti`:
: REQUIRED. A replay-detection identifier that MUST be unique per `iss`
  during the assertion validity window, with negligible probability of
  collision. It SHOULD contain at least 128 bits of entropy.

The assertion MUST NOT contain:

* a top-level `sub`, `auth_time`, `acr`, `amr`, or `sid` claim; or
* the Token Exchange request parameters `audience`, `resource`, `scope`,
  `authorization_details`, or `requested_token_type` (these are supplied by
  the request).

The assertion occupies the `subject_token` role of Token Exchange {{RFC8693}}:
it carries no user subject, and the IdP resolves the user from the referenced
hop. It is not an {{RFC7523}} JWT-profile assertion.

Other top-level claims MAY appear but MUST be ignored for validation,
authorization, and issuance.

# Multi-Hop Cross-Domain Access {#access}

The IdP establishes the chain and the first RAS accepts the root ID-JAG
({{root-establishment}}). To continue from an accepted hop, the client
obtains an Identity Continuation Assertion from the CAI
({{assertion-issuance}}) and exchanges it at the IdP for an ID-JAG
addressed to the next RAS ({{token-exchange}}).

## Chain Establishment and Hop Acceptance {#root-establishment}

A chain begins when the IdP issues a continuation-capable ID-JAG in a
root exchange. The root subject token identifies an active IdP session
or, optionally, a refresh token's grant ({{lifecycle-anchors}}). The RAS
processing in {{ras-processing}} applies to both root and onward ID-JAGs.

### Root Exchange Request {#root-request}

The root exchange and its ID-JAG conform to the base ID-JAG profile
({{I-D.ietf-oauth-identity-assertion-authz-grant}}) except where this document
extends it to issue a continuation-capable ID-JAG. The request presents a
subject token supported by the base profile, such as an ID Token, refresh
token, or Security Assertion Markup Language (SAML) assertion:

~~~
POST /token HTTP/1.1
Host: idp.example
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange
&requested_token_type=urn:ietf:params:oauth:token-type:id-jag
&audience=https://ras.gateway.example/
&resource=https://gateway.example/
&scope=tools.invoke
&subject_token=<id_token | refresh_token | SAML assertion>
&subject_token_type=<normal-subject-token-type>
&client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer
&client_assertion=<JWT>
~~~

Processing an `actor_token` on the root exchange is outside the scope of both
this document and the base profile (Section 4.3.3 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}), and the root actor is
the authenticated client ({{root-actor}}).

### Chain Establishment {#chain-establishment}

The IdP MUST establish a chain when tenant policy permits continuation
for the root exchange and the root subject token resolves to a lifecycle
anchor ({{lifecycle-anchors}}). To establish the chain, the IdP MUST
include the root handle in the ID-JAG. If policy does not permit
continuation, the IdP MUST NOT establish a chain or include an
`identity_continuation_handle`. If the subject token resolves to no
anchor, the IdP issues the ID-JAG without a handle under the base profile.

The root request has no parameter for requesting chain establishment.
Tenant policy can restrict establishment to particular clients, grants,
or targets. Advertising support ({{metadata-idp}}) indicates capability
only.

For each root or child hop, the IdP MUST record the RAS audience it
includes in the ID-JAG. At each exchange, the IdP uses current tenant
configuration to determine which issuers it trusts to attest to that
RAS's hops ({{issuer-trust}}).

If the client retries a root exchange after losing the response, the IdP
MAY create a second chain. Any shared limits on the chain authorization
apply across all chains rooted in it ({{lifecycle-limits}}).

### Root Actor {#root-actor}

The root actor is the authenticated OAuth client, identified by the mapping
in {{client-identity}}. Section 5.1 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}} notes that requiring a
confidential client helps prevent the IdP from delegating access to any
valid client of the RAS. That consideration applies to a root exchange that
establishes a chain.

This document places no proof-of-possession requirement on the root exchange.
The root client's obligations are those of the base profile, and sender
constraint becomes a requirement for an actor that continues
({{client-identity}}).

### Chain Authorization {#chain-authorization}

The IdP MUST associate each chain with the chain authorization under
which it was established. The IdP records:

* the authenticated user and tenant;
* the root actor;
* the authentication context (`auth_time`, `acr`, `amr`);
* the lifecycle anchor; and
* restrictions on which actors may continue and what authority they may obtain.

The representation is implementation-specific. The association, root facts,
and restrictions remain fixed for the chain's lifetime. Later requests or
policy changes cannot replace the authorization, change those facts, or relax
those restrictions.

The IdP authorizes each continuation under the recorded chain
authorization and current policy ({{validation}}). Policy can restrict
access but cannot exceed that authorization. Policy evaluation is outside
the scope of this document.

The root request's audience and scope describe the root ID-JAG. They do not
by themselves authorize or limit later targets. RAS-local permissions and CAI
attestation do not independently authorize onward access.

### Continuation Handles (`identity_continuation_handle`) {#chain-id}

An `identity_continuation_handle` is an opaque, non-bearer reference to one
IdP-held hop of a chain. The IdP generates a fresh handle for each hop and
includes it in that hop's ID-JAG. Each continuation creates a child hop with
its own handle and a reference to its parent. Every onward ID-JAG includes a
handle because the IdP does not know whether the target will continue the
chain. {{privacy}} describes the resulting correlation exposure.

A handle is non-secret but security-sensitive correlation state: it confers no
authority by itself, yet a handle together with a CAI trust path and the
actor's credential is a larger compromise than the actor's credential alone
({{security-pop}}); {{handle-propagation}} limits where it travels.

The following rules apply:

1. When it establishes or continues a chain ({{root-establishment}}), the IdP
   MUST embed a fresh `identity_continuation_handle` claim in the issued
   ID-JAG, for that root or child hop, and MUST NOT reuse a handle across
   hops.

2. `identity_continuation_handle` MUST provide at least 128 bits of
   unpredictability, MUST NOT contain user-identifying information, and MUST
   consist of characters drawn from the base64url alphabet (`A`-`Z`, `a`-`z`,
   `0`-`9`, `-`, `_`); it SHOULD NOT exceed 256 characters.

3. Across a trust boundary, the handle is accepted only inside an ID-JAG (by
   the RAS) or an Identity Continuation Assertion (by the IdP), never as a
   standalone value. Inside the accepting RAS's domain, the CAI obtains it
   from RAS state or a carrier ({{handle-propagation}}); afterward it travels
   in the assertion.

4. A continuation-aware RAS binds the handle to the authorization state it
   establishes ({{ras-processing}}), and a hop is continuable only after that
   acceptance and binding ({{hop-activation}}). RASes, resource servers, and
   CAIs MUST NOT modify the value. The IdP MUST use the handle only to resolve
   hop state, subject, and policy, never as authority.

### Continuation-Aware RAS Processing {#ras-processing}

A continuation-aware RAS implements this extension and advertises the
continuation grant profile ({{metadata-ras}}). A RAS that does not implement
it processes an ordinary ID-JAG and ignores the handle. An ID-JAG that such a
RAS accepts cannot become a continuation source.

On accepting a continuation-capable ID-JAG, a continuation-aware RAS MUST:

1. accept the ID-JAG per {{I-D.ietf-oauth-identity-assertion-authz-grant}};
2. bind `identity_continuation_handle`, the ID-JAG's issuer, its `tenant`
   claim if present, and any confirmed key to the authorization state it
   establishes, and record whether the authorization is eligible for
   continuation under the RAS's own policy; and
3. when the ID-JAG's `cnf` carries `jkt`, as every onward ID-JAG's does
   ({{onward-id-jag}}) and a root ID-JAG's may, issue the access token
   bound to that key with `token_type` `DPoP` (Section 5 of {{RFC9449}}),
   never as a bearer token.

An ID-JAG from a multi-tenant IdP carries the `tenant` claim, which the RAS
validates under the base profile (Sections 4.4.1 and 6.1 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}).

Under the base profile, the RAS validates the grant, authenticates the client,
applies local authorization policy, and issues an access token. An ID-JAG
whose `cnf` carries `jkt` uses the DPoP-bound JWT grant, which verifies its
sender constraint ({{onward-id-jag}}). A root ID-JAG bound to a
certificate (`x5t#S256`) is processed as the base profile specifies
(Section 9.11.2 of {{I-D.ietf-oauth-identity-assertion-authz-grant}}).
When a root ID-JAG lacks `cnf` ({{root-establishment}}), the RAS's own
policy decides whether that access token is sender-constrained.

Three rules govern binding the handle:

* The RAS MUST bind the handle and issue the access token as one outcome: no
  access token without its binding, and no binding without a token.
* All successful redemptions of one continuation-capable ID-JAG, identified
  by its validated issuer and handle and qualified by its `tenant` claim
  if present, MUST resolve to the same hop binding, so that no
  redemption creates a distinct continuation source. A matching handle under
  another issuer is a different grant, not a retry.
* The RAS exposes the binding, its record linking the handle to authorization
  state, only within its trust domain; the handle itself travels in the access
  token or another carrier as {{handle-propagation}} describes.

#### Hop Acceptance {#hop-activation}

Two parties hold facts about a hop, neither carried on the wire:

| Fact | Held by | Meaning |
|---|---|---|
| Issuance | IdP | The IdP issued the ID-JAG and recorded the hop. |
| Acceptance | RAS | The RAS accepted the ID-JAG and bound the handle to the resulting authorization. |

The IdP learns of acceptance through a trusted CAI's attestation and maintains
no synchronized acceptance state. The CAI attests only
hops the RAS has accepted. A RAS acting as CAI attests its own hops; a separate
CAI confirms acceptance and activity according to the RAS's authorization
semantics ({{assertion-issuance}}).

An issued hop cannot be continued without a trusted CAI's attestation. Unless
the CAI is compromised ({{security-trust-model}}), no trusted CAI attests an
issued-but-rejected ID-JAG, so continuation fails closed.

A hop is continuable while a CAI trusted for its RAS can attest it as accepted
and still active, and neither it nor any ancestor is revoked; whether a
particular continuation from it succeeds is decided by the validation rules of
the continuation exchange ({{validation}}).

RAS acceptance and recorded eligibility ({{ras-processing}}) are prerequisites
for CAI issuance. The IdP authorizes downstream access
under the chain authorization and current policy ({{validation}}).

### Handle Carriers within the Domain {#handle-propagation}

Each call includes a credential or context that identifies exactly one
RAS-bound authorization. The CAI MUST use the handle bound to that
authorization, whether it reads RAS
state directly or receives a carrier derived from it. A requester chooses
which credential to present, but cannot supply or override its handle
separately. A session or subject alone is not enough to select the
authorization: doing so could attach another user's handle to the call.

When the RAS also acts as CAI, it reads the handle from its authorization
state. It may also include the handle in its access token
({{example-gateway}}). A separate CAI receives the handle through a carrier
derived from the RAS binding ({{ras-processing}}). A Transaction Token
{{I-D.ietf-oauth-transaction-tokens}} is one such carrier, an optional
intra-domain choice that this document does not require. The carrier is
accepted only within that trust domain ({{assertion-issuance}}).

An introspection response {{RFC7662}} MAY include the continuation handle
bound to the introspected token's authorization in the
`identity_continuation_handle` member. The RAS MUST NOT include this member
unless `active` is `true`.

The source of the authorization context depends on the type of call:

* For an ingress call, the access token, after the resource verifies its
  proof of possession where the token is sender-constrained.
* For a downstream call, a carrier forwarded from that ingress.
* For a scheduled run, the task named by an authenticated actor, resolved to
  the task authorization for which that actor is designated. The CAI MUST
  derive a scheduled continuation from durable RAS task authorization, not
  from a scheduler-held handle ({{security-authorization}}). The scheduler holds
  only a task identifier; each authenticated run re-derives the handle from
  active task state and still requires an assertion from a trusted CAI.

The CAI checks acceptance freshness for every carrier
({{assertion-preconditions}}).

A resource server that does not participate in continuation need not
recognize or process the continuation handle. A carrier, including an
introspection response, SHOULD NOT expose the continuation handle to a party
unless that party needs to receive, forward, or process the carrier as part
of continuation. For example, an ID-JAG client can receive an access token
containing the handle without processing the handle itself. The RAS
determines whether an introspection caller needs the handle for
continuation. Deployments keep this non-secret but security-sensitive
correlation state ({{chain-id}}) out of logs and traces, and out of any
response other than one that delivers an ID-JAG, an Identity Continuation
Assertion, or a carrier.

## Identity Continuation Assertion Issuance {#assertion-issuance}

The CAI issues the Identity Continuation Assertion that a workload presents to
continue a chain across a boundary. The CAI MUST set the assertion's `aud` to
the IdP recorded in the hop's RAS binding ({{ras-processing}}). The CAI
MUST NOT accept an IdP audience supplied by the requester. The CAI
MUST NOT issue a renewable credential, such as a refresh token, with an
assertion: such a credential would let a client obtain further
assertions without presenting a token or passing the acceptance check.

The CAI attests three facts about its own domain:

* The RAS accepted the ID-JAG for the hop.
* The authorization the RAS established from it is active and, by the RAS's
  own authorization semantics, eligible for continuation.
* The authenticated workload is associated with that authorization context,
  in which it received, or was designated to process, the request that hop
  authorized.

Whether that actor may continue, and to what, is the IdP's decision under the
chain authorization and current policy ({{validation}}).

### Assertion Issuance Request {#assertion-token-exchange}

A CAI that is an OAuth authorization server MAY issue assertions at its
token endpoint using OAuth 2.0 Token Exchange {{RFC8693}}. A RAS acting
as its own CAI SHOULD support this method so that workloads in its domain
can use a single request format to obtain assertions.

The client obtains the token endpoint from the RAS metadata
({{metadata-ras}}) or, for a separate CAI, from local configuration.
Other methods of issuance are deployment-specific. For example, a RAS
acting as its own CAI can issue an assertion from authenticated task state
without a subject token, using such a method. Such a method replaces
the request parameters, subject token types, response format, and error
codes of {{assertion-issuance}}. Every other requirement there still
applies, including actor authentication, proof of possession of the key
placed in `cnf`, the conditions of {{assertion-preconditions}}, and the
prohibition on issuing a renewable credential. Such a method provides the
client with the IdP issuer identifier that equals the assertion's `aud`
claim, and the issuer verification requirements of {{assertion-response}}
apply to that identifier.

The current actor, acting as an OAuth client, sends an HTTP POST request
to the CAI's token endpoint as specified in Section 2.1 of {{RFC8693}}.
The request body uses the `application/x-www-form-urlencoded` format
with UTF-8 encoding. The client includes each of the following parameters
exactly once.

`grant_type`:
: REQUIRED. The value `urn:ietf:params:oauth:grant-type:token-exchange`.

`requested_token_type`:
: REQUIRED. The value
  `urn:ietf:params:oauth:token-type:identity-continuation`.

`subject_token`:
: REQUIRED. Either the access token the client received on the call it is
  continuing, or the Transaction Token that carries the hop's handle for that
  call.

`subject_token_type`:
: REQUIRED. `urn:ietf:params:oauth:token-type:access_token` or
  `urn:ietf:params:oauth:token-type:txn_token`
  {{I-D.ietf-oauth-transaction-tokens}}, matching the `subject_token`.

The client MUST NOT include `audience`, `resource`, `scope`,
`authorization_details`, `actor_token`, or `actor_token_type`. The client
specifies the requested access in the continuation request ({{request}}).
The CAI identifies the actor from
the authenticated client ({{assertion-client-auth}}).

The following example uses an access token as the subject token.

~~~
POST /token HTTP/1.1
Host: cai.example
Content-Type: application/x-www-form-urlencoded
DPoP: <proof of possession of the key to be placed in cnf>

grant_type=urn:ietf:params:oauth:grant-type:token-exchange
&requested_token_type=urn:ietf:params:oauth:token-type:identity-continuation
&subject_token=<access token presented to the client>
&subject_token_type=urn:ietf:params:oauth:token-type:access_token
&client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer
&client_assertion=<JWT>
~~~

### Client Authentication {#assertion-client-auth}

The client MUST authenticate to the CAI, at its token endpoint for Token
Exchange (Section 2.3 of {{RFC6749}}). The client MUST prove possession
of its own key, with a DPoP proof {{RFC9449}} for Token Exchange. The CAI
MUST verify that proof and bind the assertion to the proven key in `cnf`.
The CAI's verification is
defense in depth: the actor proves possession of that key again to the IdP
at the continuation exchange, which is the security boundary for
continuation ({{client-identity}}).

The CAI MUST issue only for an actor it is authoritative to associate with the
RAS-accepted authorization, typically one in the RAS's trust domain; actor
authentication is deployment-specific.

### Request Validation {#assertion-preconditions}

The CAI MUST verify that the `subject_token` is one of the following
types, matches the declared `subject_token_type`, and satisfies the
conditions for its type.

Access token:
: The token is unexpired and was issued by the accepting RAS, and the CAI
  attests that RAS's hops. It is valid for a protected resource that the
  authenticated client operates, as determined from the CAI's registration
  or configuration of that client. The client acts as a resource server
  exchanging a token it received (Section 2.3 of {{RFC8693}}). A RAS
  acting as CAI resolves its own token. {{separate-cai}} describes
  resolution by a separate CAI.

Transaction Token:
: The token is valid for the CAI's trust domain under Section 12.2 of
  {{I-D.ietf-oauth-transaction-tokens}} and has the `typ` value specified
  in Section 9.1 of that specification. It was issued by the domain's
  Transaction Token Service and carries the hop's handle as chain context
  ({{handle-propagation}}, {{separate-cai}}).

Other token types, including ID-JAGs and Identity Continuation
Assertions, fail this check ({{assertion-error-response}}). The subject
token identifies the RAS authorization context. The CAI does not copy its
subject into the assertion.

For either token type, and for any other method of issuance, the CAI MUST
authenticate the actor and establish all of the following before issuing
the assertion.

1. The CAI obtained the handle through an authenticated, confidential,
   integrity-protected channel or equivalent authenticated state. When the
   subject token carries the handle, its integrity protection and the
   authenticated request satisfy this condition.

2. The actor has proved possession of the key in `cnf`.

3. The `act` claim identifies the authenticated actor. If the actor
   received an attenuated credential, the CAI has validated that
   credential, whether it is the subject token or the carrier that
   conveyed it ({{decision-rule}}).

4. The handle is bound to the RAS authorization context for the request.
   The actor received that context or was designated to perform the task
   it authorizes ({{handle-propagation}}, {{hop-activation}}).
   The actor can select among intact contexts but cannot substitute a
   handle within one. The CAI verifies the handle against that context.
   The handle alone conveys no authority ({{chain-id}}).

5. The authorization remains active and its binding records it as
   eligible for continuation. The CAI verifies these facts with evidence
   that is authoritative under the RAS's own authorization semantics,
   whatever the carrier: RAS authorization state or, if the RAS defines
   the authorization by a self-contained, short-lived token it issued,
   the validity of that token ({{separate-cai}}).

{{security-pop}} describes how these checks bind the assertion to the
authorization established at ID-JAG redemption.

A live recheck SHOULD be used where the tenant requires withdrawal of a hop's
authorization to stop fresh assertions before the RAS's token would expire.
With self-contained evidence, the CAI stops issuing when that token expires,
as for any OAuth access token. Where the evidence is a self-contained token,
the assertion's `exp` SHOULD NOT exceed that token's expiry, so that an
assertion cannot start a new continuation after the evidence that supported
it has lapsed ({{lifecycle-ending}}).

A domain may add its own conditions for issuing, for example limiting which of
its workloads may obtain assertions, but such conditions narrow issuance only.
Target or purpose hints can narrow CAI issuance, but neither they nor
propagated context expand the authority the IdP may issue ({{validation}}).

### Successful Response {#assertion-response}

A successful response is a Token Exchange response (Section 2.2.1 of
{{RFC8693}}) in which `access_token` carries the Identity Continuation
Assertion,
`issued_token_type` is
`urn:ietf:params:oauth:token-type:identity-continuation`, `token_type` is
`N_A` (not applicable), and `expires_in` reflects the assertion's lifetime.
The `access_token` member is the {{RFC8693}} response container; the assertion
is not an OAuth access token, which `token_type` `N_A` signals. This document
adds one parameter:

`identity_continuation_authorization_server`:
: REQUIRED. A JSON string containing the issuer identifier ({{RFC8414}}) of
  the authorization server at which the client exchanges the assertion for an
  ID-JAG. The CAI MUST set its value to the assertion's `aud` claim. The client
  uses this parameter to identify the IdP without decoding the assertion.

The client obtains that IdP's `token_endpoint` from its authorization server
metadata ({{RFC8414}}), retrieved with the `oauth-authorization-server`
well-known URI suffix under the issuer identifier. Before sending the assertion
or its own credentials there, the client MUST confirm that the returned `issuer`
exactly matches `identity_continuation_authorization_server`. Where the IdP
publishes no metadata, the client uses configuration bound to that issuer
identifier ({{metadata}}).

The client SHOULD present the assertion only to an IdP it is configured to
trust; this parameter identifies the destination but does not establish trust.

The response contains no `refresh_token` ({{assertion-issuance}}).

~~~
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "issued_token_type": "urn:ietf:params:oauth:token-type:identity-continuation",
  "access_token": "<Identity Continuation Assertion, compact JWS>",
  "token_type": "N_A",
  "identity_continuation_authorization_server": "https://idp.example/",
  "expires_in": 180
}
~~~

### Error Response {#assertion-error-response}

On failure, the CAI returns an error response as specified in Section 5.2
of {{RFC6749}} and Section 2.2.2 of {{RFC8693}}. The following error
codes apply.

`invalid_client`:
: Client authentication failed (Section 5.2 of {{RFC6749}}).

`invalid_request`:
: The request includes a prohibited parameter ({{assertion-token-exchange}})
  or the subject token is invalid or unacceptable under policy. Examples
  include an unknown, expired, or revoked token, a mismatch with
  `subject_token_type`, or a token invalid for the resource the client
  operates. This error also applies if the token has no bound handle or
  the binding does not record eligibility for continuation.

`unauthorized_client`:
: The client is not permitted to use this grant type.

`invalid_dpop_proof`:
: The DPoP proof is missing or invalid ({{RFC9449}}).

DPoP nonce processing and the `use_dpop_nonce` error apply unchanged from
{{RFC9449}}.

### Separate CAI {#separate-cai}

A separate CAI MUST obtain the handle and evidence of RAS acceptance and
continued eligibility from a source authoritative for that RAS within its
domain ({{deployment-topologies}}):

* the RAS's authorization state;
* its introspection response {{RFC7662}}; or
* a self-contained short-lived token issued by the RAS.

For an access-token `subject_token` ({{assertion-token-exchange}}), the CAI
uses introspection or validates a self-contained token.

The handle alone does not convey the originating IdP, tenant, or eligibility
for continuation. The introspection response's `active` member reports token
activity, not continuation eligibility (Section 2.2 of {{RFC7662}}). A
separate CAI relying on introspection therefore obtains the eligibility and
the originating IdP and tenant from deployment-defined evidence or
configuration, as the requirement above already demands.

With a Transaction Token, the handle arrives through the carrier of
{{handle-propagation}}. Validating that token alone does not establish RAS
acceptance or eligibility for continuation.

The IdP accepts a separate CAI's attestation only where it trusts that CAI to
attest the accepting RAS's hops, from tenant configuration
({{issuer-trust}}, the issuer-trust rule of {{validation}}).

## Continuation Exchange {#token-exchange}

A continuation exchange is an OAuth 2.0 Token Exchange request {{RFC8693}}
whose `subject_token` is an Identity Continuation Assertion. It uses the same
Token Exchange framework as the root exchange ({{root-establishment}}),
substituting the assertion for the root credential and adding the actor
authentication and DPoP proof described below. Because a CAI issues the
assertion, the base profile's check that the IdP issued the subject token
(Section 4.3.3 of {{I-D.ietf-oauth-identity-assertion-authz-grant}}) does
not apply; the IdP validates the assertion under this section instead.

Before a chain can continue to a target, the current actor needs a client
registration or resolvable client identity at that target's RAS
({{onward-id-jag}}).

### Continuation Request {#request}

The client sends an HTTP POST request to the IdP's token endpoint as
specified in Section 2.1 of {{RFC8693}}. The request body uses the
`application/x-www-form-urlencoded` format with UTF-8 encoding. Each of
the following parameters occurs at most once, except for `resource`.

`grant_type`:
: REQUIRED. The value `urn:ietf:params:oauth:grant-type:token-exchange`.

`requested_token_type`:
: REQUIRED. The value `urn:ietf:params:oauth:token-type:id-jag`.

`subject_token`:
: REQUIRED. An Identity Continuation Assertion ({{assertion}}).

`subject_token_type`:
: REQUIRED. The value
  `urn:ietf:params:oauth:token-type:identity-continuation`.

`audience`:
: REQUIRED. The identifier of the target RAS, as defined in Section 4.3
  of {{I-D.ietf-oauth-identity-assertion-authz-grant}}.

`resource`:
: RECOMMENDED. A resource indicator as defined in {{RFC8707}} and Section
  4.3 of {{I-D.ietf-oauth-identity-assertion-authz-grant}}. The client
  may include this parameter more than once. The IdP treats the values
  as an order-independent set.

`scope`:
: OPTIONAL. The requested scope of access, as defined in Section 3.3 of
  {{RFC6749}}.

`authorization_details`:
: OPTIONAL. A JSON array of authorization details as defined in
  {{RFC9396}}.

The client MUST NOT include `actor_token` or `actor_token_type`. The
authenticated client is the actor identified by the assertion's `act`
claim ({{client-identity}}). The client specifies the requested
access in the request parameters. The assertion omits `audience`,
`resource`, `scope`, `authorization_details`, and `requested_token_type`
({{assertion-claims}}).

The following example requests access to a travel API.

~~~
POST /token HTTP/1.1
Host: idp.example
Content-Type: application/x-www-form-urlencoded
DPoP: <proof of possession of the cnf key>

grant_type=urn:ietf:params:oauth:grant-type:token-exchange
&requested_token_type=urn:ietf:params:oauth:token-type:id-jag
&audience=https://ras.travel.example/
&resource=https://api.travel.example/
&scope=trips.read
&subject_token=<identity-continuation-assertion>
&subject_token_type=urn:ietf:params:oauth:token-type:identity-continuation
&client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer
&client_assertion=<JWT>
~~~

### Client Authentication {#client-identity}

The current actor MUST authenticate as an OAuth client with a credential that
resolves to its canonical actor identity. The canonical actor identity is the
(`iss`, `sub`) pair the IdP holds for that client.

The `iss` member identifies the actor's identity authority, which determines
issuer pairing ({{validation}}, {{security-trust-model}}) independently of the
credential parameter. If the client registration specifies no other canonical
actor identity, `iss` is the IdP's issuer identifier and `sub` is the
`client_id`. This applies, for example, to a client registered without a
workload identity that authenticates with a client secret or mutual-TLS
certificate.

The IdP MUST derive that pair from its registration of the client or its
configuration of the client's credential issuer, not from the client
authentication method, and MUST NOT accept a self-asserted mapping.

For {{RFC7523}} client authentication, the IdP MUST authorize the assertion's
issuer for the authenticated client. The canonical actor identity remains the
pair derived from the IdP's configuration ({{rationale-client-id}}).

This mapping applies to every exchange. Client authentication identifies the
root actor; this document adds no proof-of-possession requirement to the root
exchange ({{root-establishment}}). On a continuation exchange ({{request}}),
the IdP MUST also match the canonical actor identity to the assertion's `act`.

The comparison runs between actor identities, never between a raw OAuth client
identifier and an `act` value:

~~~
authenticated OAuth client
        |  authoritative mapping (IdP registration)
        v
canonical actor identity (iss, sub)
        ^
        |  equal
       act
~~~

The IdP MUST compare the actor `iss` and `sub` as case-sensitive strings with
no transformation or canonicalization ({{RFC7519}}): the assertion's `act` is
compared with the canonical actor identity. The IdP MUST resolve that
identity within the tenant recorded for the chain, from a registration of
the client in that tenant or one that applies to every tenant. A client
with neither does not match, even with equal `iss` and `sub`, and the
request fails as an `act` mismatch. Whether a resolved client is enabled
for that tenant is a matter of authorization ({{validation}}).

The actor MUST prove possession of the key in `cnf`; for the `jkt` method, that
proof is a DPoP proof {{RFC9449}}. The IdP MUST bind the onward ID-JAG to a key
the actor proves in the request. This version defines only DPoP confirmation;
the target validates it using {{RFC9449}}. Support for mutual-TLS confirmation
{{RFC8705}} remains an open question ({{open-items}}).

A request contains one DPoP proof, so the assertion and resulting ID-JAG are
bound to the same key. Client authentication may use an independent
credential. Other confirmation methods could support different keys
({{open-items}}). Key rotation takes effect when the actor obtains an
assertion bound to the new key.

### Request Validation {#validation}

An IdP that offers idempotent retry processes a request as recovery if,
within its retry window, the SHA-256 hash of the request's `subject_token`
equals the hash in the fingerprint of an ISSUED reservation
({{idempotent-retry}}). Recovery creates no new continuation and applies
only the checks in that section.

For every other request, including a later presentation of a reserved
assertion, the IdP MUST reject the request unless all of the following
conditions are satisfied. {{error-response}} specifies which error to
return if more than one condition fails.

1. **Request parameters.**
   * The request includes each parameter that {{request}} requires, and
     no parameter that {{request}} defines, other than `resource`, occurs
     more than once.
   * The `grant_type`, `requested_token_type`, and `subject_token_type`
     values are those that {{request}} specifies.
   * If `authorization_details` is present, its value is a JSON array of
     JSON objects.
   * The request includes neither `actor_token` nor `actor_token_type`.

   The authorization rule below evaluates the values of `audience`,
   `resource`, and `scope` and each authorization detail object.

2. **Assertion well-formedness.**
   * The assertion is a signed JWT in JWS Compact Serialization with a
     JOSE `typ` header parameter of `oauth-identity-continuation+jwt`.
     It is neither a JWE nor a nested JWT ({{names}}).
   * The JWT contains exactly one value for each required claim and none
     of the prohibited claims ({{assertion-claims}}).
   * The `iss`, `aud`, `identity_continuation_handle`, and `jti` values are
     non-empty strings. The `aud` value exactly matches the IdP's issuer
     identifier.
   * The `iat`, `exp`, and, if present, `nbf` values are NumericDate values.
   * Both `act` and `cnf` are JSON objects. The `cnf` claim contains a `jkt`
     member whose value is a base64url-encoded SHA-256 thumbprint, and none
     of the members that {{assertion-claims}} excludes. The `act` claim
     contains no `exp`, `nbf`, `aud`, `scope`, `cnf`, or nested `act` member.
   * The `alg` value is on the IdP's allowlist and specifies neither
     `none` nor a symmetric algorithm ({{security-alg}}, {{RFC8725}}).
   * The signature verifies with a key from the issuer's trusted
     configuration ({{metadata}}). The IdP MAY use `kid` to select a
     configured key. It does not obtain the key from a `jku`, `x5u`, or
     embedded `jwk` header parameter.

3. **Issuer trust.**
   * The handle identifies a hop the IdP issued, whose record names the
     RAS and tenant that the following checks use.
   * The `iss` value identifies the accepting RAS or an issuer the tenant
     has configured to attest to that RAS's hops ({{issuer-trust}}). The
     IdP identifies the RAS by the ID-JAG `aud` recorded for the hop,
     either a string or a one-element array.
   * The IdP trusts the issuer and the key used to verify the assertion for
     the tenant and RAS recorded for the hop ({{issuer-trust}}), and permits
     the issuer's pairing with the actor's identity authority for that
     tenant ({{client-identity}}).

4. **Current actor and binding.**
   * The `act` claim conforms to {{assertion-claims}} and identifies the
     authenticated client's canonical actor identity, resolved within the
     chain's tenant ({{client-identity}}).
   * A valid DPoP proof demonstrates possession of the `cnf` key
     ({{RFC9449}}). The IdP never accepts the assertion as a bearer token
     ({{RFC7800}}).

5. **Freshness and replay.**
   * The `iat` value is no later than the current time plus the permitted
     clock skew. The `exp` value follows `iat`, the assertion has not
     expired, and any `nbf` time has passed, allowing for the same skew
     (Section 4.1.5 of {{RFC7519}}). The IdP uses the same skew for
     reservation retention ({{validation-replay}}). The skew SHOULD NOT
     exceed 60 seconds.
   * The assertion's lifetime does not exceed the maximum the IdP accepts
     ({{assertion-claims}}).
   * The IdP has no reservation for the assertion's (`iss`, `jti`) pair
     ({{validation-replay}}).

6. **Chain state.**
   * The hop is on an active chain. A valid assertion from a CAI trusted
     for that hop's RAS attests to acceptance of the hop. No separate
     claim conveys acceptance ({{hop-activation}}).
   * Neither the hop nor any ancestor is revoked.
   * The resulting actor lineage, after merging consecutive entries for
     the same actor ({{onward-id-jag}}), is within the depth limit.
   * The continuation is within the fan-out, rate, and hop-count limits
     ({{lifecycle-limits}}).

7. **Authorization.** The IdP processes `audience`, `resource`, `scope`,
   and `authorization_details` as specified in Section 4.3.3 of
   {{I-D.ietf-oauth-identity-assertion-authz-grant}}, with the chain
   authorization associated with the referenced hop
   ({{chain-authorization}}) and current policy as the policy that
   section applies. It can therefore grant a subset of the requested
   resources and scopes, select defaults within that policy, and modify,
   filter, or omit authorization details. The IdP MUST issue an ID-JAG
   only if both the chain authorization and current policy permit the
   authenticated actor to continue from that hop and permit the authority
   represented by the resulting ID-JAG as a whole, including each
   combination of granted resource, scope, and authorization detail and
   any defaults. The IdP MUST reject the request if it cannot establish
   that authorization. The conditions, in order, are:
   * The actor may continue from the hop. This includes the client's
     enablement for the chain's tenant.
   * The `audience` identifies a RAS with which the IdP has a trust
     relationship.
   * The `audience` is permitted.
   * If `resource` is present, each value is a resource indicator as
     defined in Section 2 of {{RFC8707}}, and the IdP grants at least one
     requested resource; if it is absent, the IdP does not require it. A
     request naming a resource that the RAS does not govern fails this
     condition when the IdP rejects it under the base profile.
   * The IdP can resolve both the user's subject identifier and the
     actor's client identifier for the requested audience
     ({{onward-id-jag}}).
   * If `scope` is present, its value conforms to Section 3.3 of
     {{RFC6749}}, and the IdP grants at least one requested scope.
     If it is absent and the request carries no `authorization_details`, a
     policy default exists (Section 3.3 of {{RFC6749}}). A request that
     carries `authorization_details` can omit `scope` without a default,
     a rule of this document that lets an API use only one form of
     requirement, as Section 3.1 of {{RFC9396}} recommends.
     Rejecting a request for which the IdP grants no requested scope is
     this document's rule; the base profile would allow a grant with no
     scope.
   * Each authorization detail conforms to its type's definition and has
     a type whose authorization semantics the IdP implements (Sections 5
     and 8 of {{RFC9396}}). An IdP that refuses, rather than filters, an
     authorization detail that policy does not permit fails the request
     here (Section 6 of {{RFC9396}}). If the request carries
     `authorization_details` but no `scope`, the IdP grants at least one
     authorization detail derived from the request, a rule of this
     document like the one for scopes.
   * The granted resources, scopes, and authorization details are
     permitted in combination.

   Target or purpose hints reaching the CAI ({{assertion-preconditions}})
   MUST NOT control the IdP's target decision, and propagated context
   MUST NOT expand the authority permitted by the chain authorization
   and current policy.

### Successful Response {#success-response}

The response to a continuation exchange follows the base ID-JAG profile: the
IdP returns the ID-JAG in `access_token`, with `token_type` `N_A` (not
applicable; Section 2.2.1 of {{RFC8693}}). The IdP MUST NOT include a
`refresh_token`: a renewable credential would let the workload obtain further
grants without fresh CAI attestation, or root a new chain through the
refresh-token anchor, outside the hop's revocation dependencies. As
Section 4.3.4 of {{I-D.ietf-oauth-identity-assertion-authz-grant}}
requires, the response includes the granted `scope` if it differs from
the requested scope, including a policy default applied to an omitted
`scope`, and the granted `authorization_details` if the IdP modified,
filtered, or omitted requested authorization details. If the request
carries `authorization_details` and the IdP grants no authorization
detail, the response includes `authorization_details` with the value
`[]`, a rule of this document; the issued ID-JAG can omit the claim.

~~~
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "issued_token_type": "urn:ietf:params:oauth:token-type:id-jag",
  "access_token": "<continuation-capable ID-JAG, compact JWS>",
  "token_type": "N_A",
  "expires_in": 300
}
~~~

On success, the IdP MUST record a child hop ({{hop-activation}}) of the
presented hop before returning an ID-JAG carrying the resolved target `sub`
and the child hop's fresh handle. A successful idempotent retry returns
the previously issued grant unchanged and creates no new hop or handle
({{idempotent-retry}}).

The hop reference is delivered as the ID-JAG's `identity_continuation_handle`
claim ({{chain-id}}), a claim inside `access_token` and not a separate Token
Exchange response parameter; the accepting RAS binds it ({{ras-processing}}),
and the CAI reaches it through RAS state or intra-domain context
({{handle-propagation}}).

There is no chain-expiry response parameter: chain lifetime is authoritative
at the IdP ({{lifecycle}}), and a deployment needing advance warning conveys
it through task or authorization state, an optional ID-JAG claim, or a
management API.

### Onward ID-JAG Construction {#onward-id-jag}

The onward ID-JAG conforms to the base ID-JAG profile
({{I-D.ietf-oauth-identity-assertion-authz-grant}}), with the additions
this section specifies. As the base profile requires, its `sub` is the
IdP's subject identifier for the target audience, and `aud_sub` remains
available where the target's native subject namespace differs (Sections
3.1 and 5.2 of {{I-D.ietf-oauth-identity-assertion-authz-grant}}).

A multi-tenant IdP MUST set the onward ID-JAG's `tenant` claim to the tenant
recorded in the chain authorization ({{chain-authorization}}). The base
profile takes the tenant from the subject token (Section 6.4 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}), but this document
defines no tenant claim in the assertion. That tenant is the user's tenant
at the IdP. The target RAS tenant (`aud_tenant`) and the identifiers the
IdP selects for it follow the base profile (Sections 6.2 and 6.4 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}), so the two tenant
identifiers can differ.

Because the onward ID-JAG carries `cnf`, the actor redeems it with the
DPoP-bound JWT grant, `urn:ietf:params:oauth:grant-type:jwt-dpop`
({{I-D.parecki-oauth-jwt-dpop-grant}}), and a DPoP proof of the bound key, as
the base profile specifies for a key-bound ID-JAG (Section 9.11.1.2.1 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}). The target RAS needs
no continuation support to redeem this grant. A RAS that
does not implement this specification may issue a bearer access token under the
base profile. A continuation-aware RAS follows the binding requirements of
{{ras-processing}}, even if no further continuation occurs.

Where the recorded root authentication context contains `auth_time`, `acr`, or
`amr`, the IdP MUST include them in the onward ID-JAG unchanged. Continuation
MUST NOT extend or strengthen the authentication context, for example by
raising `acr` or adding `amr` beyond the user's root authentication.

The IdP constructs `act` as follows:

* It places the authenticated current actor atop the presented hop's lineage,
  whose origin is the authenticated client of the root exchange even if
  the root ID-JAG carries no `act` ({{root-actor}}); it never copies lineage
  from the assertion, and siblings do not contribute.
* A hop's parent reference is immutable. The IdP MUST derive lineage from
  that hop's ancestry to the root, excluding sibling branches. Storage and
  traversal methods are implementation-specific.
* Consecutive identical actors, those whose canonical actor identities are
  equal under the comparison rules of {{client-identity}}, both `iss` and
  `sub`, merge into one entry, though the hop record
  remains; policy MAY limit disclosed depth, narrowing what a target sees
  without changing the actor-lineage depth bound the IdP enforces (the
  chain-state rule of {{validation}}).
* A RAS MUST NOT read the absence of a further nested `act` as proof that no
  earlier actor exists, because policy may narrow what is disclosed: `act` is
  the disclosed actor lineage, not the authoritative history, which only the
  IdP's hop records hold.

The onward ID-JAG's `client_id` identifies the current actor's OAuth client
at the target RAS and may differ from its client identifier at the IdP.
If the IdP cannot resolve that target client identity, the request fails
with `access_denied` ({{error-response}}).

The following example shows the decoded claims of the onward ID-JAG
issued in response to the request in {{request}}. The outer `act` names
the current actor, and the nested `act` names the root actor. The `tenant`
claim names the user's tenant at the IdP, and `aud_tenant` names the
travel RAS's tenant for the same organization.

~~~ json
{
  "iss": "https://idp.example/",
  "aud": "https://ras.travel.example/",
  "sub": "travel-pairwise-subject",
  "tenant": "tenant-123",
  "aud_tenant": "acme-travel",

  "client_id": "expense-service",
  "resource": "https://api.travel.example/",
  "scope": "trips.read",

  "identity_continuation_handle": "Uc9fB3mHs5LdK7gEnX2wRj",

  "auth_time": 1710000000,
  "acr": "urn:example:loa:2",
  "amr": ["pwd", "mfa"],

  "act": {
    "iss": "https://expenses.example/",
    "sub": "expense-service",
    "act": {
      "iss": "https://expenses.example/",
      "sub": "expense-app"
    }
  },

  "cnf": {
    "jkt": "base64url-expense-service-key-thumbprint"
  },

  "iat": 1710000025,
  "exp": 1710000325,
  "jti": "idjag-travel-01"
}
~~~

### Error Response {#error-response}

On failure, the IdP returns an error response as specified in Section 5.2
of {{RFC6749}} and Section 2.2.2 of {{RFC8693}}, except for the HTTP 503
response below. Section 2.2.2 of {{RFC8693}} specifies `invalid_request` for
a subject token that is invalid or unacceptable based on policy and permits
other error codes as appropriate; this document uses `invalid_request` for
an unacceptable assertion except where it specifies a more specific code.
If client authentication
fails, the IdP MUST return `invalid_client`. Otherwise, if reservation,
hop, or limit state is temporarily unavailable to the IdP, it MUST reject
the request with HTTP status code 503 (Service Unavailable) and MAY include
a `Retry-After` header field (Section 15.6.4 of {{RFC9110}}). Otherwise,
outside recovery,
it MUST return `unauthorized_client` if the authenticated
client is not permitted to use this grant type and, if the client is
permitted, the error for the first condition of {{validation}} that fails,
taking each bullet as one condition in the order listed there. This order
withholds the errors of the chain-state rule of {{validation}} until the IdP
has authenticated the actor and verified proof of possession of the `cnf`
key. An unknown handle fails earlier, under the issuer-trust rule, which
needs the hop's RAS and tenant. The contents of an unverified assertion
never determine the response. For recovery, the order is that of
{{idempotent-retry}}.

The IdP MUST return `invalid_continuation` ({{iana}}) if the first failing
condition is that the handle identifies an issued hop that is permanently
unusable.
This occurs if the chain has expired or ended, the hop or an ancestor is
revoked, or the tenant has withdrawn the chain's permission to continue
({{lifecycle-ending}}). Each of these fails the chain-state rule of
{{validation}}. The IdP MUST NOT return `invalid_continuation` in any other
case.

For other failures, the IdP MUST use the following error codes.

`invalid_client`:
: Client authentication failed (Section 5.2 of {{RFC6749}}).

`invalid_request`:
: The token is malformed, inconsistent, or otherwise unacceptable. This
  includes failures of assertion well-formedness or issuer trust, a
  mismatch between `act` and the authenticated client's canonical actor
  identity, including a client with no registration in the chain's
  tenant, an unknown handle, an expired or not-yet-valid assertion outside
  recovery, or an assertion lifetime above the accepted maximum. This
  error also applies if the request fails the request-parameter rule of
  {{validation}}, such as by including `actor_token` or
  `actor_token_type`, or, outside recovery, if the assertion is already
  reserved. In recovery, it applies if the issued grant has expired, the
  requester's canonical actor identity does not resolve within the chain's
  tenant ({{client-identity}}), or the request does not match the
  reservation's fingerprint ({{idempotent-retry}}); a failed recovery check
  otherwise returns the error for that check, such as `invalid_client`,
  `invalid_dpop_proof`, or `invalid_continuation`.

`invalid_dpop_proof`:
: The DPoP proof is missing or invalid (Sections 4.3 and 5 of {{RFC9449}}),
  or it is a valid proof whose key does not match the assertion's `cnf`
  claim. The match to `cnf` is a requirement of this document, not of
  {{RFC9449}}, and this document assigns its failure to this code. If the
  proof's key matches `cnf` and its only defect is its nonce, the IdP
  returns `use_dpop_nonce` instead, as specified below. If the `cnf` claim
  fails the well-formedness rule of {{validation}}, the IdP returns
  `invalid_request`.

`unauthorized_client`:
: The authenticated client is not permitted to use the Token Exchange
  grant type (Section 5.2 of {{RFC6749}}). Any restriction on whether the
  actor may continue, from one hop or from every hop, is evaluated under
  the authorization rule of {{validation}}.

`invalid_grant`:
: The continuation would exceed a limit on actor-lineage depth, fan-out,
  hop count, or rate ({{lifecycle-limits}}).

`invalid_target`:
: The `audience` does not identify a RAS with which the IdP has a trust
  relationship, a requested `resource` is malformed (Section 2 of
  {{RFC8707}}) or is not governed by that RAS, the IdP would grant none
  of the requested resources, or `resource` is absent and the IdP
  requires it (Sections 4.3.3 and 4.3.4.3 of
  {{I-D.ietf-oauth-identity-assertion-authz-grant}}).

`access_denied`:
: The chain authorization or current policy does not permit this actor
  to continue from the hop, though other actors may be permitted, or does
  not permit the requested `audience` (Section 4.3.4.3 of
  {{I-D.ietf-oauth-identity-assertion-authz-grant}}). This document also
  uses this code if the IdP cannot resolve the user's subject identifier or
  the actor's client identifier at the target.

`invalid_scope`:
: The requested scope is malformed (Section 3.3 of {{RFC6749}}), the IdP
  would grant none of the requested scopes under the chain authorization
  and current policy, or the client omitted both `scope` and
  `authorization_details` and no policy default exists (Section 3.3 of
  {{RFC6749}}). This code also applies if the granted values are not
  permitted in combination, unless the request carries
  `authorization_details` but no `scope`.

`invalid_authorization_details`:
: An authorization detail does not conform to its type's definition or
  has a type whose authorization semantics the IdP does not implement
  (Sections 5 and 8 of {{RFC9396}}), or the IdP refuses an authorization
  detail that the chain authorization and current policy do not permit
  (Section 6 of {{RFC9396}}). This code also applies if the request
  carries `authorization_details` but no `scope` and either the IdP would
  grant no authorization detail derived from the request or the granted
  values are not permitted in combination.

DPoP nonce processing and the `use_dpop_nonce` error apply unchanged from
Section 8 of {{RFC9449}}. If the DPoP proof is the first failing condition
or recovery check, its key matches the assertion's `cnf` claim, and its only
defect is that it lacks a nonce the IdP requires or carries a nonce that
does not match, the IdP returns `use_dpop_nonce` instead of
`invalid_dpop_proof`.

### Client Recovery {#client-recovery}

Recovery from `invalid_continuation` requires a new root exchange, authorized
under current policy and resolving to an active anchor
({{root-establishment}}). A continuing client without a subject token of its
own that resolves to an anchor for the user ({{lifecycle-anchors}}) depends on
the root client to establish a new chain; how the root client learns of the
failure is deployment-specific.
Establishing a new chain does not reactivate the old chain's handles.

Other errors apply to the request and do not establish that the chain is
permanently unusable. A client that exceeds a rate limit can retry after
the policy-defined window. Other limit failures require a different
request unless policy changes. For example, a continuation
that exceeds the actor-lineage depth limit can fail while another that
merges into an existing lineage entry succeeds from the same hop. The
`invalid_grant` code does not identify the limit, so a client that cannot
tell which applied can retry with increasing delays and stop after a
bounded number of attempts. A retry after `invalid_grant` reuses the
assertion only while it is unexpired; after that, the client obtains a
fresh assertion, which the CAI
issues only if its conditions still hold ({{assertion-preconditions}}).

After a lost response, the client MAY retry the same assertion where the IdP
offers idempotent retry ({{idempotent-retry}}), or obtain a fresh assertion.
Expired acceptance evidence can prevent fresh assertion issuance; shared
fan-out or hop-count limits can prevent a subsequent exchange
({{lifecycle-limits}}). A fresh assertion may create an equivalent grant and
sibling hop but no additional authority.

A retry can return `invalid_request` if the request fingerprint differs,
the reservation is RESERVED or FAILED, the IdP offers no idempotent
retry, or the retry window or the issued grant has expired
({{validation}}, {{idempotent-retry}}). The response does not distinguish
these cases.
Resending the original request can still succeed if the first
presentation was still pending (RESERVED) or the failed retry differed
from the original request. To recover the
original grant, the client preserves the request fingerprint, authenticates
again, and generates a new DPoP proof with the same key. The client can
also obtain a fresh assertion. Other causes of `invalid_request`, such as
malformed requests or prohibited parameters, require correcting or
abandoning the request.

### Replay Prevention {#validation-replay}

The IdP MUST issue at most one grant per assertion, even if requests
arrive concurrently, by atomically reserving the assertion's (`iss`, `jti`)
pair after validation succeeds and before issuing the grant. Only the
first request can acquire the reservation. Failed validation neither
creates a reservation nor modifies an existing one.

The IdP MUST retain the reservation through `exp` plus the permitted
clock skew ({{validation}}). The reservation MUST be visible to every
IdP instance that accepts assertions from the issuer; an instance to which
it is unavailable rejects the request ({{error-response}}). Including `iss`
in the key permits different issuers in one tenant to use the same `jti`.
An IdP without idempotent retry need only retain the reserved pairs.

Outside recovery, a later presentation of a reserved assertion fails the
replay condition of {{validation}}.

Single use limits each assertion to one grant. It does not establish
RAS acceptance or the freshness of the CAI's evidence. With a live
check, the CAI stops issuing assertions when the authorization lapses.
With self-contained evidence, the CAI can continue issuing assertions
until the RAS token expires ({{assertion-preconditions}}, {{security-pop}}).

#### Idempotent Retry {#idempotent-retry}

An IdP MAY offer idempotent retry by binding the reservation to a fingerprint
of the request first authorized and recording the reservation as RESERVED,
ISSUED, or FAILED (distinct from the hop facts of {{hop-activation}}). These
names describe the states an IdP distinguishes, not a required representation.
Recovery, defined below, applies within the IdP's retry window to a request
whose `subject_token` hash matches the fingerprint of an ISSUED reservation
({{validation}}); the checks below, including the rest of the fingerprint,
still apply. The fingerprint MUST cover:

* `audience` as an exact string;
* the `resource` values as an order-independent set;
* `scope` as an order-independent set;
* the exact `authorization_details` JSON after form decoding (a different
  serialization is a different request);
* the `iss` and `sub` of the authenticated client's canonical actor
  identity;
* the confirmation key in `cnf` (its `jkt` thumbprint in this version); and
* a SHA-256 hash of the exact `subject_token` after form decoding, which binds
  the fingerprint to the specific assertion and its handle.

An IdP that offers idempotent retry MUST retain the ISSUED reservation, its
fingerprint, and its result for a retry window it defines, alongside the
reservation retention of {{validation-replay}}; recovery is available only
within that window and succeeds only while the issued grant is unexpired.
Recovery does not check the assertion's expiry, so within the window it can
succeed after the assertion has expired. The window is a deployment choice
and MAY be advertised or documented.

For recovery, the IdP MUST verify, in this order:

* the requester's client authentication;
* that the issued grant is unexpired;
* the request parameters (the request-parameter rule of {{validation}});
* the requester's canonical actor identity;
* the request fingerprint, which covers that identity;
* the DPoP proof of the `cnf` key; and
* that the presented hop and every ancestor remain unrevoked and the chain
  has not ended, including through anchor expiry or withdrawal of the chain's
  permission to continue ({{lifecycle-ending}}).

If these checks succeed, the IdP MUST return that grant unchanged.
Otherwise, it MUST reject the request under
{{error-response}}. The IdP never extends or reissues the grant; after its
`exp`, the client obtains a fresh assertion. If a recovered response
includes `expires_in`, it gives the grant's remaining lifetime.

Recovery applies no other validation or policy checks. Changes to actor or
target authorization, including the client's enablement for the chain's
tenant and its permission to use this grant type, or to issuer trust do
not prevent recovery of an already-issued grant. The requester's canonical
actor identity is still resolved within
the chain's tenant ({{client-identity}}). Recovery creates no hop and
consumes no fan-out, hop-count, or rate budget. Throttling repeated
requests is a deployment choice.

A reservation is RESERVED while its first presentation has not completed.
A later presentation of its assertion fails the replay condition of
{{validation}}, and the client can retry once that first presentation
completes ({{client-recovery}}). A reservation that does not reach ISSUED
before `exp` plus the permitted clock skew becomes FAILED, which is final:
a later presentation fails the freshness and replay rule of {{validation}},
and the client obtains a fresh assertion.

Application idempotency is outside the scope of this document.
{{implementation}} provides implementation guidance; discovery of optional
recovery support remains an open question ({{open-items}}).

# Chain Lifetime and Revocation {#lifecycle}

A chain is active only while its anchor and chain authorization remain
valid. A session-anchored chain ends with the session. A chain anchored
to a refresh token's grant can support an unattended agent after logout
({{example-background}}). The same revocation rules and limits apply to
both types of chain.

Four independent lifetimes determine how long the client can use each
credential or continue the chain.

| Lifetime | Effect of Expiration |
|---|---|
| Identity Continuation Assertion | The IdP rejects the assertion outside recovery. Recovery of a grant already issued for it follows {{idempotent-retry}}. |
| ID-JAG | The client can no longer redeem the grant at the target RAS. |
| Access token | The client can no longer use that token at the resource. |
| Chain | The IdP rejects new continuations from every hop in the chain. |

The IdP checks current policy at each continuation and rejects the
request if it cannot establish authorization ({{validation}}). Revoking
a hop stops continuation from that hop and its descendants at the next
attempt. With offline attenuation, a token can remain usable until it
expires without a further check by the issuing authority ({{decision-rule}}).

Revocation leaves previously issued ID-JAGs and access tokens valid for
their remaining lifetimes. An access token cannot extend the chain.

A client can redeem an ID-JAG just before it expires. Access can therefore
persist after revocation for the remaining redemption window plus the
access token lifetime, which the RAS sets independently of this document.
A refresh token can extend access further. The base profile recommends
against issuing refresh tokens.

## Anchors {#lifecycle-anchors}

The root subject token resolves to one of these anchors
({{root-establishment}}):

* an ID Token `sid` {{OIDC.FrontChannelLogout}} resolving to an active IdP
  session for that user and client;
* a SAML `SessionIndex` {{SAML2.Core}} resolving to an active IdP session
  for that user and client; or
* for a durable chain, a refresh token's OAuth grant.

The IdP MUST NOT root a chain from an unresolved anchor or an access token;
non-user-rooted authority is outside the scope of this document. `sid` and
`SessionIndex` are used only for resolution and MUST NOT enter assertions or
chain context.

Support for grant anchors is OPTIONAL; a session-anchored implementation is
complete. Without it, base processing of a
refresh-token subject is unchanged; any otherwise-authorized ID-JAG omits the
continuation handle ({{chain-establishment}}). Rotation of a refresh token
does not affect the grant anchor.

## Ending a Chain {#lifecycle-ending}

A chain ends when:

* the session it is anchored to terminates;
* the grant it is anchored to expires or is revoked; or
* tenant policy withdraws permission to continue it.

A chain MUST NOT outlive its anchor ({{lifecycle-anchors}}): a session-anchored
chain ends with the session, and only a grant-anchored chain may outlive
logout. An authorization that a session produced but that has its own
lifecycle, such as a refresh token's grant, is a grant anchor, so logout ends
a chain only when the session itself is the anchor. Ending a chain this way
bounds only new continuations; an ID-JAG already issued remains redeemable for
its own lifetime, since redemption is not a continuation.

The IdP has these duties over chain lifetime:

* it MUST bound chain lifetime by the chain authorization;
* it MUST support administrative revocation of an entire chain and MAY
  revoke an individual hop's subtree; and
* it MUST reject continuation on a revoked, expired, or ended chain.

The IdP ends a chain when it observes the withdrawal, whether through a
policy event or at the next continuation attempt, and an ended chain stays
ended: restoring the policy that withdrew permission does not revive it, its
handles remain permanently unusable ({{error-response}}), and a new chain is
needed.

RAS-local withdrawal stops fresh assertions once the CAI observes it;
self-contained acceptance evidence may remain usable until its expiry
({{assertion-preconditions}}). Outside recovery, previously issued
assertions remain subject to the IdP's current chain, trust, and
authorization checks ({{validation}}); recovery applies only the checks of
{{idempotent-retry}}.
RAS-local withdrawal does not revoke descendants accepted at other RASes;
stopping their continuation requires IdP revocation of the chain or affected
subtree.

How an IdP surfaces chains to users and administrators for review and
revocation is deployment-specific; {{GRANT-MGMT}} describes OAuth grant
management for that purpose.

## Limits {#lifecycle-limits}

Each limit applies to a hop, a chain, or a branch.

| Limit | Count | Applies to |
|---|---|---|
| Fan-out | Child hops of the presented hop | One hop |
| Hop count | All hops across all branches | One chain |
| Rate | New continuations issued in a policy-defined window | One chain |
| Actor-lineage depth | Actor entries after merging | One branch |

Rate counts successful issuances only. The IdP measures actor-lineage
depth after merging consecutive entries for the same actor and before
limiting disclosure to the target ({{onward-id-jag}}).

Tenant policy can also specify a shared hop-count or rate limit for all
chains rooted in the same chain authorization. A retried root exchange
({{root-establishment}}) MUST NOT evade that limit. Revocation of the
chain authorization applies to every chain rooted in it.

The IdP MUST enforce a finite hop-count limit on every chain, either the
tenant's configured value or the IdP's default, so that a workload
continuing as itself cannot extend a chain without bound. Fan-out and rate
limits remain optional tenant controls. Whether this document should fix a
default is open ({{open-items}}).

The IdP MUST enforce each limit that applies, including a shared limit,
even when requests arrive concurrently, so that concurrent continuations
never exceed it. The IdP enforces the applicable limits and reserves the
assertion ({{validation-replay}}) as a single outcome. A request rejected
because it would exceed a limit leaves no reservation.

# Authorization Server Metadata and Trust Configuration {#metadata}

An IdP and a Resource Authorization Server advertise support in their
metadata; the IdP configures the CAIs and actor identity authorities it trusts.

## IdP Authorization Server Metadata {#metadata-idp}

An IdP that supports this specification SHOULD signal it in its
authorization server metadata {{RFC8414}} with the following parameter:

`identity_continuation_supported`:
: OPTIONAL. Boolean, default `false`, indicating that the IdP accepts the
  `urn:ietf:params:oauth:token-type:identity-continuation` subject token type
  and issues continuation-capable ID-JAGs. Such an ID-JAG is still the
  `urn:ietf:params:oauth:token-type:id-jag` type; an IdP that sets this flag
  also lists that type in `identity_chaining_requested_token_types_supported`
  ({{I-D.ietf-oauth-identity-chaining}}). This flag adds only the continuation
  capability.

## Resource Authorization Server Metadata {#metadata-ras}

A Resource Authorization Server that binds the
`identity_continuation_handle` claim to authorization state MUST advertise
support by listing the grant profile
`urn:ietf:params:oauth:grant-profile:id-jag-continuation` in
its `authorization_grant_profiles_supported`
{{I-D.ietf-oauth-identity-assertion-authz-grant}}. This value indicates that the
server recognizes continuation-capable ID-JAGs and performs that binding
({{ras-processing}}). The base ID-JAG grant profile indicates ordinary grant
processing without handle binding.

A Resource Authorization Server that advertises
`urn:ietf:params:oauth:grant-profile:id-jag-continuation` MUST also advertise
the base `urn:ietf:params:oauth:grant-profile:id-jag` profile and the
`urn:ietf:params:oauth:grant-type:jwt-bearer` grant type on which ID-JAG
depends ({{I-D.ietf-oauth-identity-assertion-authz-grant}}). It MUST also
advertise `urn:ietf:params:oauth:grant-type:jwt-dpop`, since every onward
ID-JAG it redeems carries `cnf` ({{onward-id-jag}}).

## Issuer Trust Configuration {#issuer-trust}

The IdP MUST authorize CAI and actor identity authority pairings per tenant;
separate trust in each is insufficient ({{security-trust-model}}). The IdP
MUST scope CAI trust by issuer, keys, tenant, and the RAS it attests for.
Tenant determination MUST derive from authenticated material, not
requester-supplied input.

When a CAI's issuer identifier is that of an OAuth authorization server, the
IdP obtains its signing keys from the `jwks_uri` in that server's metadata
({{RFC8414}}); a CAI without such a `jwks_uri`, like any other CAI, uses
authenticated configuration. The IdP MUST refresh remotely obtained keys
under a bounded cache policy, so a key removed from the JWK Set stops
validating once the refresh takes effect.

The IdP evaluates issuer trust and keys against its current trusted issuer
and key state, so removing an issuer or revoking its keys de-authorizes it
for existing chains: continuation from such a CAI's assertions is refused at
the next continuation exchange (the issuer-trust rule of {{validation}}).

CAI trust is provisioned and withdrawn through deployment-specific
configuration at the IdP.

# Implementation Considerations {#implementation}

This section is non-normative.

Continuation is per authorization context, not per call. A workload
continues once to obtain an access token for a target, then reuses that
token while it remains valid and covers the requested access for the same
user, tenant, actor, key, and source hop. Using a sibling's token would tie
the call to the wrong branch for lineage and revocation.

The first call to a target takes three exchanges: the workload requests
an assertion from the CAI, exchanges it at the IdP, and redeems the ID-JAG
at the target RAS. Later calls with the same valid token take none.

Once the onward ID-JAG has expired, a replacement access token requires
another continuation with a fresh assertion, unless the target RAS issued
a refresh token ({{lifecycle}}). That continuation succeeds only if the
CAI's preconditions and the IdP's validation still pass
({{assertion-preconditions}}, {{validation}}).

Every continuation depends on IdP availability ({{decision-rule}}). A
separate CAI also needs access to the RAS's acceptance evidence.

The IdP retains hop records for the chain's lifetime. It can
defer building the tree until the first continuation if the handle still
resolves to the same root and chain authorization. Ancestry caches can speed
up lineage and revocation checks.

Replay reservations follow {{validation-replay}} even if the IdP defers
building the tree. Optional recovery also requires the issued grant and
request fingerprint ({{idempotent-retry}}).

The IdP can derive handles with a keyed one-way function if the results
remain unlinkable and meet the requirements in {{chain-id}}.

A RAS can use a local transaction to commit the handle binding and the
access token together, or a compensating action to revoke a token whose
binding did not commit ({{ras-processing}}).

For audit, the CAI can log issuance and limit enforcement, the IdP can
correlate events across the chain, and each RAS can log its local subject.

Consecutive continuations by the same actor add hops without
increasing actor-lineage depth ({{lifecycle-limits}}). Recovering an issued
grant adds no hop and consumes no budget ({{idempotent-retry}}).

Failure paths worth testing before deployment:

* Concurrent redemption of one ID-JAG.
* A crash between issuing an ID-JAG and recording its hop.
* A policy change between continuations.
* A credential from the wrong tenant.
* Local revocation after assertion issuance.

## Deployment Topologies {#deployment-topologies}

Both topologies use the same assertion and issuance checks. They differ in
how the CAI obtains the handle and confirms the RAS's authorization. Both
require the same number of exchanges. Co-location reduces configuration and
trust relationships; a separate CAI also requires a carrier and access to
acceptance evidence.

| Topology | CAI role held by | Source | Fits when |
|---|---|---|---|
| Co-located | the accepting RAS | RAS state | one operator runs the domain |
| Separate | a separate CAI the IdP trusts for the RAS | domain carrier | the RAS is shared infrastructure, the gateway is only a resource server, or keys and audit need isolation |

In {{example-gateway}}, the RAS looks up its own binding. In {{example}},
a Transaction Token carries the handle to a separate CAI, which checks
acceptance and eligibility with the RAS ({{separate-cai}}).

A signed JWT access token {{RFC9068}} can also carry the handle. It reflects
state at issuance, so a CAI relying on that token alone can miss a later
withdrawal ({{lifecycle-ending}}). For an opaque token, the introspection
response can carry the handle ({{handle-propagation}}). Token activity
alone does not establish continuation eligibility.

# Security Considerations {#security}

This document assumes TLS, correct IdP subject mapping and authorization,
and the OAuth guidance of {{RFC9700}}. The adversaries considered are a
party that captures an assertion or access token, a compromised or
misdirected workload, a party holding a handle and nothing else, a rogue or
over-scoped actor identity authority, a compromised RAS or CAI, an actor
that forges lineage, and an attacker that substitutes token types,
algorithms, or keys. {{privacy}} covers correlation and disclosure.

## Sender Constraint and Proof of Possession {#security-pop}

The following sequence starts with an ID-JAG bound to a DPoP key (`jkt`)
at a continuation-aware RAS. The key changes at the workload boundary.

1. The caller proves possession of the ID-JAG's key at the RAS. The RAS
   binds the access token to that key ({{ras-processing}}). The workload
   verifies the caller's DPoP proof on the API call ({{RFC9449}}).
2. The workload authenticates to the CAI and proves possession of its own
   key. The CAI binds the assertion to that key without comparing it to the
   caller's key, because the access token is the caller's credential and
   the assertion is the workload's ({{assertion-client-auth}}).
3. The workload authenticates as the actor in `act` and proves possession
   of the `cnf` key at the IdP ({{validation}}). The IdP binds the onward
   ID-JAG to that key. A stolen assertion alone satisfies neither check.
   Possession of the actor's client credential alone is insufficient
   without the `cnf` key.

This sequence does not extend to a RAS that does not implement this
specification, whose token binding is its own policy under the base profile
({{onward-id-jag}}).

For forwarded requests and scheduled tasks, the CAI checks that the
authenticated workload received the context or was assigned the task
({{assertion-preconditions}}). The workload still proves its own key.

A root ID-JAG can omit `cnf`, allowing the RAS to issue a bearer access
token. So can a root ID-JAG bound to a certificate, since the base profile
does not require a certificate-bound access token (Section 9.11.2 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}). A thief can use that
token to call an honest workload and induce
it to continue. The workload's own proof succeeds because it is the
legitimate actor. The resulting access can reach any target the chain
authorization and current policy permit, even beyond the root token's
audience. Binding the incoming token to the caller's key prevents this use
of a stolen token alone.

Replay of a captured assertion is confined to the IdP continuation
exchange and requires authenticating as the actor and proving possession
of its key. An unexpired assertion might still be usable after the CAI
would refuse to issue another. Without single-use, an actor whose RAS
authorization had lapsed could keep continuing from a consumed assertion
until it expired, to any target the chain authorization and current policy
permit. Single-use limits that exposure to one grant. Optional recovery
returns the same grant ({{validation-replay}}).

## Authorization Enforcement {#security-authorization}

The IdP evaluates the chain's own authorization, even if the user or actor
could obtain access under another ({{chain-authorization}}). RAS acceptance
and CAI attestation supply no onward authority. The CAI checks any offline
attenuation segment ({{assertion-preconditions}}).

Broad permissions increase the damage a compromised workload can cause.
If the chain authorization fixes the permitted targets, adding a service
to tenant policy cannot expand that list. If it leaves targets to current
policy, adding the service can expand access for every active chain under
that authorization. The same distinction applies to actors ({{validation}}).

A substituted handle could continue the wrong user's chain. The CAI checks
that the handle comes from the RAS authorization associated with the
workload's request ({{assertion-preconditions}}). For a scheduled run it
derives the handle from active task state. Accepting a handle from the
scheduler would bypass that check ({{handle-propagation}}).

Because the CAI issues only for an actor it is authoritative to associate
with the accepted authorization ({{assertion-issuance}}), a party that
merely holds a handle cannot bypass the RAS-acceptance path.

Copying root authentication context unchanged prevents an actor from raising
`acr` or `amr` to bypass a target's step-up requirements ({{onward-id-jag}}).
A grant-anchored chain can outlive the user's session ({{lifecycle-anchors}}),
so targets relying on those claims should also check `auth_time`.

## Trust in Actor Identity Authorities {#security-actor-issuers}

A rogue identity authority, or one trusted too broadly, could name an
actor in another domain or tenant, letting a workload authenticate to the
IdP as that actor. The IdP determines which authority can name an
actor from its client registrations or trusted credential issuer
configuration ({{client-identity}}).

## Conjunctive Trust and Issuer Pairing {#security-trust-model}

Two issuers may each be trusted for a tenant but serve different domains.
The IdP checks that the CAI can attest hops for the accepting RAS and
that the tenant permits the CAI and the actor's identity authority to work
together ({{issuer-trust}}). The IdP also authenticates the actor, verifies
its key proof, and checks authorization ({{validation}}). Continuation
requires all of these checks, and no one of them suffices alone. CAI
attestation of the hop and authentication of the actor are independent
checks, and neither substitutes for the other.

## Topology and Trust {#security-topology}

Even when the RAS acts as CAI, its issuer identifier alone establishes no
trust in its keys or issuer pairings. A separate CAI can isolate signing
keys, but the IdP still receives only one attestation.

A workload that obtains the assertion by exchanging the access token or
Transaction Token it holds for the call ({{assertion-token-exchange}})
presents nothing it did not already hold; what it gains is the CAI's
attestation, gated by policy and the acceptance check.

A compromised RAS can fabricate acceptance in either topology, since a
separate CAI treats the RAS's acceptance state as authoritative. A
compromised separate CAI can also attest a hop the RAS refused. Chain
authorization and current policy still bound the result.
{{lifecycle-ending}} covers delays in observing RAS withdrawal.

## Actor Chain Integrity {#security-actor-chain}

An actor could try to hide itself, impersonate a prior actor, or fabricate
a delegation. The IdP prevents this by matching the assertion's sole actor
to the authenticated client and deriving lineage from its own hop records
({{validation}}, {{onward-id-jag}}).

The disclosed `act` may be minimized and excludes offline segments the IdP
does not observe. It therefore cannot support a rule such as "deny if an
actor ever participated"; the IdP's hop records are authoritative.

## Token, Type, and Algorithm Confusion {#security-alg}

An attacker may present another JWT, such as an ID-JAG, as an assertion,
downgrade the signature algorithm, or steer verification to a key it
controls. The well-formedness rule of {{validation}} prevents each: the
required `typ` value rejects other token types, the algorithm allowlist
excludes `none` and symmetric algorithms, and the IdP takes keys only from
the issuer's trusted configuration, never from a `jku`, `x5u`, or `jwk`
header parameter.

# Privacy Considerations {#privacy}

A handle is visible to the ID-JAG client, accepting RAS, CAI, continuing
client, and IdP. Propagating it exposes it to carrier recipients, including
the audiences of an access token carrying it ({{handle-propagation}}).

Each hop has a distinct opaque handle, so handles do not provide a common
cross-RAS identifier for a user. Parties that see the same handle can link
their observations, and the IdP sees the whole chain. Even across different
handles, similar timing and matching actors in `act` can reveal a shared
transaction. The onward ID-JAG's `act` also names the prior actors to the
accepting RAS outright, with no correlation needed; policy can limit how
many prior actors that RAS sees ({{onward-id-jag}}).

# IANA Considerations {#iana}

Note: The token type URI `urn:ietf:params:oauth:token-type:id-jag` referenced by
this document is registered by
{{I-D.ietf-oauth-identity-assertion-authz-grant}} and is not registered here.

Note: The `authorization_grant_profiles_supported` metadata parameter and the
base `urn:ietf:params:oauth:grant-profile:id-jag` value referenced by this
document are defined and registered by
{{I-D.ietf-oauth-identity-assertion-authz-grant}} and are not registered here;
this document registers only the
`urn:ietf:params:oauth:grant-profile:id-jag-continuation` value.

## OAuth Extensions Error Registration

IANA is requested to register the following error in the "OAuth Extensions
Error Registry" established by {{RFC6749}}.

Error Name:
: invalid_continuation

Error Usage Location:
: token endpoint response

Related Protocol Extension:
: Identity Continuation Assertion for OAuth 2.0 Token Exchange

Change Controller:
: IETF

Specification Document(s):
: This document, {{error-response}}

## OAuth Parameters Registration

IANA is requested to register the following parameter in the "OAuth
Parameters" registry established by {{RFC6749}}.

Parameter name:
: identity_continuation_authorization_server

Parameter usage location:
: token response

Change controller:
: IETF

Specification Document(s):
: This document, {{assertion-response}}

## OAuth URI Registration

IANA is requested to register the following value in the "OAuth URI" registry
established by {{RFC6755}} and used for token type identifiers by {{RFC8693}}.

URN:
: urn:ietf:params:oauth:token-type:identity-continuation

Common Name:
: Token type URI for the Identity Continuation Assertion

Change Controller:
: IETF

Specification Document(s):
: This document, {{names}}

IANA is also requested to register the following grant-profile value in the
same registry.

URN:
: urn:ietf:params:oauth:grant-profile:id-jag-continuation

Common Name:
: Grant profile identifier for a continuation-capable ID-JAG, whose accepting
  Resource Authorization Server binds the `identity_continuation_handle` claim
  to authorization state

Change Controller:
: IETF

Specification Document(s):
: This document, {{metadata}}, {{ras-processing}}

## Media Type Registration

IANA is requested to register the following media type in the "Media Types"
registry, in the manner described in {{RFC6838}}, corresponding to the JOSE
`typ` header value `oauth-identity-continuation+jwt`.

Type name:
: application

Subtype name:
: oauth-identity-continuation+jwt

Required parameters:
: N/A

Optional parameters:
: N/A

Encoding considerations:
: binary; the `+jwt` structured syntax suffix {{RFC8417}} registers this
  encoding. An Identity Continuation Assertion is a JWT {{RFC7519}}, a series of
  base64url-encoded values (some of which may be empty) separated by period
  ('.') characters.

Security considerations:
: See {{security}} of this document.

Interoperability considerations:
: N/A

Published specification:
: This document, {{names}}

Applications that use this media type:
: Applications using OAuth 2.0 Token Exchange {{RFC8693}} to perform identity
  continuation across software-as-a-service (SaaS) boundaries.

Fragment identifier considerations:
: N/A

Additional information:
: <br>
  Deprecated alias names for this type: N/A<br>
  Magic number(s): N/A<br>
  File extension(s): N/A<br>
  Macintosh file type code(s): N/A

Person & email address to contact for further information:
: Karl McGuinness (public@karlmcguinness.com)

Intended usage:
: COMMON

Restrictions on usage:
: N/A

Author:
: Karl McGuinness, Aaron Parecki

Change controller:
: IETF

## JSON Web Token Claims Registration

IANA is requested to register the following claim in the "JSON Web Token Claims"
registry established by {{RFC7519}}.

Claim Name:
: identity_continuation_handle

Claim Description:
: An opaque, IdP-generated reference to one hop of a continuation chain,
  used to resolve the referenced hop and its chain state. This claim appears
  in an Identity Continuation Assertion and in a continuation-capable
  ID-JAG. The accepting Resource Authorization Server may also include it
  in an access token ({{handle-propagation}}).

Change Controller:
: IETF

Specification Document(s):
: This document, {{chain-id}}

## OAuth Token Introspection Response Registration

IANA is requested to register the following value in the "OAuth Token
Introspection Response" registry established by {{RFC7662}}.

Name:
: identity_continuation_handle

Description:
: The continuation handle bound to the introspected token's authorization,
  present only when `active` is `true`; {{handle-propagation}} governs its
  exposure

Change Controller:
: IETF

Specification Document(s):
: This document, {{handle-propagation}}

## OAuth Authorization Server Metadata Registration

IANA is requested to register the following value in the "OAuth Authorization
Server Metadata" registry established by {{RFC8414}}.

Metadata Name:
: identity_continuation_supported

Metadata Description:
: Boolean value indicating support for the Identity Continuation Assertion
  profile

Change Controller:
: IETF

Specification Document(s):
: This document, {{metadata}}

--- back

# Design Rationale {#rationale}

This non-normative appendix records the principal design choices.

## IdP-Mediated Continuation {#decision-rule}

Each continuation requires an available IdP to resolve the user's subject
at the target and check current authorization and chain state ({{validation}}).

Where the existing subject and issuer are accepted, a service can narrow
and forward a credential without contacting the IdP. This is offline
attenuation ({{I-D.li-oauth-delegated-authorization}}). A deployment can
use it within a domain and return to the IdP when crossing domains.
A target that does not trust the common IdP needs another trust agreement
and profile, such as {{I-D.fletcher-transaction-token-chaining-profile}}.

## CAI Attestation and ID-JAG Redemption {#rationale-grant-type}

Neither incoming credential authorizes its recipient to act as a new client
at the IdP.

* The ID-JAG names the RAS as its audience. Only the client named in
  `client_id` can redeem it ({{I-D.ietf-oauth-identity-assertion-authz-grant}}).
* The access token authorizes the caller to use the receiving workload.
  Verifying the caller's proof gives the workload no control over the
  caller's key ({{security-pop}}).

The CAI links the workload to the active authorization the RAS established
and binds the assertion to the workload's key ({{assertion-preconditions}}).
Direct exchange of either incoming credential would need rules to establish
both bindings ({{open-items}}).

The assertion omits the user subject. The IdP resolves it for the target
and returns an ID-JAG so the target can use its existing redemption
interface. Target-side resolution of a reference would require additional
target processing; it and a direct recipient-bound credential remain open
alternatives ({{open-items}}).

Asymmetric signing avoids sharing secrets between CAIs and IdPs. A single
compact JWS format simplifies parsing ({{names}}). TLS protects transport;
this document does not conceal assertion contents from the carrying workload.

## Per-Hop Handles {#rationale-handles}

Two children of the same hop share a chain but can be revoked separately.
A distinct handle for each hop lets the IdP trace its ancestry and revoke
one branch without affecting its siblings ({{chain-id}}, {{lifecycle-ending}}).
The handle reveals neither the user nor the ancestry, though observers can
still correlate its uses ({{privacy}}).

## Actor Identity and Target Client Identity {#rationale-client-id}

In {{RFC8693}}, `act` normally records a delegation relationship, the party
acting for the subject of the token that carries it. In an Identity
Continuation Assertion it instead identifies the authenticated actor
associated with the accepted authorization context, whose continuation
request the IdP evaluates ({{assertion-claims}}, {{validation}}); it asserts
no downstream authority.

Section 9.10 of {{I-D.ietf-oauth-identity-assertion-authz-grant}}
distinguishes client authentication from actor identification. This
document identifies the authenticated client of the root exchange as the
root actor ({{root-actor}}). The IdP derives the client's canonical actor
identity from its registration of the client or its configuration of the
client's credential issuer, independently of the client authentication
method ({{client-identity}}). At each continuation, the IdP also verifies
that the authenticated client's canonical actor identity matches the actor
identified by the CAI in the assertion's `act` claim ({{validation}}).

A workload can have different client identifiers at different RASes.
The canonical identity in `act` preserves its lineage across registrations
({{client-identity}}). The onward ID-JAG's `client_id` tells the target RAS
which local client can redeem the grant ({{onward-id-jag}}).

The `may_act` claim (Section 4.4 of {{RFC8693}}) can inform actor
authorization but supplies neither acceptance evidence nor target subject
resolution.

## Authorization Boundary {#rationale-boundary}

RAS scopes have audience-specific semantics. Cross-target restrictions
therefore belong in chain authorization and IdP policy
({{chain-authorization}}, {{security-authorization}}).

Deployment policy determines whether the work serves the user's or tenant's
purpose. This document defines no purpose claim or agent authorization model.

Single-use limits each assertion to one issued grant. The lifetime bound
limits how long the assertion can authorize a new continuation
({{validation-replay}}).

# Examples {#examples}

This non-normative appendix illustrates three deployments: a tool
gateway that selects its upstream at request time ({{example-gateway}}),
a SaaS chain across three domains with separate CAIs ({{example}}), and an
unattended background agent ({{example-background}}). The gateway example is
the baseline. Authorization outcomes illustrate deployment policy rather than
conformance requirements.

* "On the wire" crosses a trust boundary; "Intra-domain context" stays within
  a domain; "Server-side state" is not transmitted.
* H0, H1, and so on identify hops. Diagrams run downward in time.
* JWTs are decoded payloads without headers or signatures; client
  authentication is omitted except where shown. Key proofs use DPoP.
* The gateway uses a bearer root token; the SaaS root RAS chooses sender
  constraint. Onward continuation-aware RASes bind tokens as {{ras-processing}}
  requires.

## Gateway Example (Co-located RAS and CAI) {#example-gateway}

AgentApp calls ToolGateway for Alice and obtains access only to
ToolGateway. The gateway selects WikiAPI at request time without receiving
Alice's identity assertion. GatewayRAS also acts as CAI and carries
handles in access tokens.

All parties trust `https://idp.example/`, tenant `tenant-123`. The IdP maps
Alice's pairwise subjects at GatewayRAS and WikiRAS.

* Agent domain: confidential client `agent-app` roots the chain.
* Gateway domain: GatewayRAS at `https://ras.gateway.example/` protects
  `tool-gateway` at `https://gateway.example/` and binds root H0.
* Wiki domain: WikiRAS at `https://ras.wiki.example/` protects
  `https://api.wiki.example/`. It uses the base profile; H1 is terminal.

~~~
AgentApp        IdP       GatewayRAS/CAI     ToolGateway     WikiRAS/API
    |            |               |                |               |
    |-ID Token-->|               |                |               |
    |<-ID-JAG H0-|               |                |               |
    |-jwt-bearer: ID-JAG-------->| bind H0        |               |
    |<--access token, H0 claim---|                |               |
    |----------tool call with AT----------------->|               |
    |            |               |<--exchange AT--|               |
    |            |               |-assertion H0-->|               |
    |            |<--assertion + DPoP-------------|               |
    |            |-----------ID-JAG H1----------->|               |
    |            |               |                |-ID-JAG, DPoP->|
    |            |               |                |   (no binding)|
    |            |               |                |<---wiki AT----|
    |            |               |                |-call WikiAPI->|
    |<-------------------result-------------------|               |
~~~

### Provisioning {#example-gateway-provisioning}

The deployment uses the following registrations and trust settings. Every
item is an ordinary OAuth or ID-JAG registration except the four this document
adds: the IdP's continuation policy, its trust in GatewayRAS as an assertion
issuer, its advertisement of `identity_continuation_supported`, and
GatewayRAS's advertisement of the continuation grant profile.

**IdP** ({{client-identity}}, {{issuer-trust}}, {{root-establishment}}):

* Register confidential clients `agent-app` and `tool-gateway` in
  `tenant-123`, with canonical identities (`https://agent.example/`,
  `agent-app`) and (`https://gateway.example/`, `tool-gateway`).
* Authorize `https://gateway.example/` to issue ToolGateway's client credential.
* Trust GatewayRAS's issuer and signing keys to attest its hops.
* Authorize GatewayRAS as CAI paired with actor identity authority
  `https://gateway.example/` for `tenant-123`.
* Permit ToolGateway to continue with read access to productivity tools.
* Advertise `identity_continuation_supported` ({{metadata-idp}}).
* Record ToolGateway's client identifier at WikiRAS.

**GatewayRAS** ({{metadata-ras}}, {{assertion-preconditions}}):

* Trust the IdP as ID-JAG issuer.
* Advertise the continuation grant profile.
* Register `tool-gateway` as an OAuth client operating
  `https://gateway.example/`.

**ToolGateway:** provision a DPoP key and a gateway-domain client credential.

**WikiRAS:** trust the IdP, register ToolGateway, and support the DPoP-bound
JWT grant ({{onward-id-jag}}).

ToolGateway uses this client assertion at the IdP; its GatewayRAS exchange
uses a separate assertion addressed there ({{example-gateway-ica}}):

~~~ json
{
  "iss": "https://gateway.example/",
  "sub": "tool-gateway",
  "aud": "https://idp.example/",
  "iat": 1710000230,
  "exp": 1710000290,
  "jti": "tg-cred-01"
}
~~~

Here `iss` and `sub` match its configured canonical actor identity.

### Root Exchange {#example-gateway-root}

AgentApp exchanges Alice's ID Token at the IdP for an ID-JAG addressed to
GatewayRAS. The token's `sid` anchors the chain to her session
({{root-establishment}}):

~~~
POST /token HTTP/1.1
Host: idp.example
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange
&requested_token_type=urn:ietf:params:oauth:token-type:id-jag
&audience=https://ras.gateway.example/
&resource=https://gateway.example/
&scope=tools.invoke
&subject_token=<id_token>
&subject_token_type=urn:ietf:params:oauth:token-type:id_token
&client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer
&client_assertion=<agent-app JWT>
~~~

The chain authorization admits read access to services currently classified
as productivity tools. Adding or removing a wiki from that class changes
subsequent access without replacing the chain ({{security-authorization}}).

On the wire (decoded ID-JAG for GatewayRAS):

~~~ json
{
  "iss": "https://idp.example/",
  "aud": "https://ras.gateway.example/",
  "sub": "gateway-pairwise-subject",
  "tenant": "tenant-123",

  "client_id": "agent-app",
  "resource": "https://gateway.example/",
  "scope": "tools.invoke",

  "auth_time": 1710000200,
  "acr": "urn:example:loa:2",
  "amr": ["pwd", "mfa"],

  "identity_continuation_handle": "Qm7zXu2VtL9pKe4RaW1nHc",

  "iat": 1710000205,
  "exp": 1710000505,
  "jti": "idjag-gateway-01"
}
~~~

### GatewayRAS Binds H0 and Issues the Access Token {#example-gateway-bind}

AgentApp redeems the ID-JAG with jwt-bearer. GatewayRAS chooses a bearer
access token; the root exchange requires no sender constraint:

~~~
POST /token HTTP/1.1
Host: ras.gateway.example
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:jwt-bearer
&assertion=<the ID-JAG above>
&client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer
&client_assertion=<agent-app JWT>
~~~

GatewayRAS binds H0, the IdP, and tenant while issuing the token
({{ras-processing}}). With no ID-JAG `cnf`, there is no key to record.

Server-side state at GatewayRAS:

~~~ json
{
  "identity_continuation_handle": "Qm7zXu2VtL9pKe4RaW1nHc",
  "status": "ACCEPTED",
  "continuation_eligible": true,
  "authorization_state": "gw-authz-7a1e",
  "idp": "https://idp.example/",
  "tenant": "tenant-123",
  "client_id": "agent-app",
  "bound_at": 1710000210
}
~~~

On the wire (signed JWT access token carrying H0):

~~~ json
{
  "iss": "https://ras.gateway.example/",
  "aud": "https://gateway.example/",
  "sub": "gateway-pairwise-subject",
  "client_id": "agent-app",
  "scope": "tools.invoke",
  "identity_continuation_handle": "Qm7zXu2VtL9pKe4RaW1nHc",
  "iat": 1710000210,
  "exp": 1710000810,
  "jti": "at-gw-0001"
}
~~~

AgentApp calls the gateway with this token; it cannot alter the embedded
handle. {{security-pop}} describes bearer-ingress exposure, and {{example}}
shows a sender-constrained root.

### ToolGateway Obtains the Assertion {#example-gateway-ica}

ToolGateway validates the incoming token, selects WikiAPI, and exchanges the
token at GatewayRAS using its client credential and its own DPoP key:

~~~
POST /token HTTP/1.1
Host: ras.gateway.example
Content-Type: application/x-www-form-urlencoded
DPoP: <proof signed by the tool-gateway key>

grant_type=urn:ietf:params:oauth:grant-type:token-exchange
&requested_token_type=urn:ietf:params:oauth:token-type:identity-continuation
&subject_token=<the access token above>
&subject_token_type=urn:ietf:params:oauth:token-type:access_token
&client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer
&client_assertion=<tool-gateway JWT>
~~~

The DPoP proof demonstrates possession of the `tool-gateway` key, which
GatewayRAS places in the assertion's `cnf`. The access token is the
caller's credential and the assertion is ToolGateway's. Had the access
token been sender-constrained, GatewayRAS would not compare the token's
`cnf` with this proof ({{security-pop}}).

GatewayRAS validates the token and checks that ToolGateway operates the
resource in `aud`. It confirms that H0's authorization remains active and
eligible for continuation, then binds the assertion to ToolGateway's proven
key ({{assertion-preconditions}}).

On the wire (response naming the IdP for continuation):

~~~ json
{
  "issued_token_type": "urn:ietf:params:oauth:token-type:identity-continuation",
  "access_token": "<the assertion below, compact JWS>",
  "token_type": "N_A",
  "identity_continuation_authorization_server": "https://idp.example/",
  "expires_in": 120
}
~~~

On the wire (decoded assertion):

~~~ json
{
  "iss": "https://ras.gateway.example/",
  "aud": "https://idp.example/",
  "identity_continuation_handle": "Qm7zXu2VtL9pKe4RaW1nHc",

  "act": {
    "iss": "https://gateway.example/",
    "sub": "tool-gateway"
  },

  "cnf": {
    "jkt": "base64url-tool-gateway-key-thumbprint"
  },

  "iat": 1710000230,
  "exp": 1710000350,
  "jti": "n3Vt7Jq2Xd5PbR9wLc1eKs"
}
~~~

### ToolGateway Continues to WikiRAS {#example-gateway-continue}

ToolGateway uses `identity_continuation_authorization_server` from the
GatewayRAS response to find the IdP's token endpoint ({{assertion-response}}).
It requests an ID-JAG for WikiRAS.

The Identity Continuation Assertion in `subject_token` identifies the
authorization GatewayRAS established for H0. The separate `client_assertion`
authenticates ToolGateway to the IdP. The DPoP proof shows that ToolGateway
controls the key named in the continuation assertion's `cnf` claim.

~~~
POST /token HTTP/1.1
Host: idp.example
Content-Type: application/x-www-form-urlencoded
DPoP: <proof signed by the tool-gateway key>

grant_type=urn:ietf:params:oauth:grant-type:token-exchange
&requested_token_type=urn:ietf:params:oauth:token-type:id-jag
&audience=https://ras.wiki.example/
&resource=https://api.wiki.example/
&scope=wiki.read
&subject_token=<identity-continuation-assertion>
&subject_token_type=urn:ietf:params:oauth:token-type:identity-continuation
&client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer
&client_assertion=<tool-gateway client assertion>
~~~

The IdP applies {{validation}}:

* Issuer trust: the assertion is signed by GatewayRAS, the RAS recorded for
  H0's hop, which the issuer-trust rule accepts directly. GatewayRAS is
  trusted for this tenant and paired with ToolGateway's actor identity
  authority.
* Current actor and binding: `act` matches the authenticated client's
  canonical identity, and the DPoP proof matches `cnf`.
* Chain state: H0 belongs to an active chain, and GatewayRAS's assertion
  attests that it accepted the grant.
* Authorization: chain authorization and current policy permit `wiki.read`.
  The root `tools.invoke` scope grants no independent wiki authority.

The IdP resolves Alice's wiki subject and creates H1 with ToolGateway atop
AgentApp in the lineage.

On the wire (decoded ID-JAG for WikiRAS):

~~~ json
{
  "iss": "https://idp.example/",
  "aud": "https://ras.wiki.example/",
  "sub": "wiki-pairwise-subject",
  "tenant": "tenant-123",

  "client_id": "tool-gateway",
  "resource": "https://api.wiki.example/",
  "scope": "wiki.read",

  "auth_time": 1710000200,
  "acr": "urn:example:loa:2",
  "amr": ["pwd", "mfa"],

  "identity_continuation_handle": "Zp3kRt8VbN2wLq6YsD4mXe",

  "act": {
    "iss": "https://gateway.example/",
    "sub": "tool-gateway",
    "act": {
      "iss": "https://agent.example/",
      "sub": "agent-app"
    }
  },

  "cnf": {
    "jkt": "base64url-tool-gateway-key-thumbprint"
  },

  "iat": 1710000235,
  "exp": 1710000535,
  "jti": "idjag-wiki-01"
}
~~~

If the chain authorization excludes the target, the IdP returns
`access_denied` without ending the chain ({{example-dynamic}}).

### ToolGateway Redeems the ID-JAG at WikiRAS {#example-gateway-terminal}

ToolGateway uses `jwt-dpop` and proves possession of the same key. WikiRAS
ignores H1, issues the access token, and records no continuation binding.
ToolGateway calls WikiAPI and returns the result to AgentApp.

ToolGateway can reuse the token for further wiki calls ({{implementation}}).
For a different target, it starts again at {{example-gateway-ica}}. A
successful continuation creates a sibling of H1 under H0.

### Gateway Implementation Summary {#example-gateway-checklist}

The gateway domain adds two capabilities:

* GatewayRAS advertises continuation, binds H0 and records whether the
  authorization is eligible for continuation, carries H0 in the access
  token, and issues assertions ({{ras-processing}}, {{assertion-issuance}},
  {{metadata-ras}}).
* ToolGateway exchanges its incoming token for an assertion, then presents
  that assertion once ({{validation-replay}}) at the IdP using its own
  identity and key.

{{example-gateway-provisioning}} supplies the registrations. AgentApp and
WikiRAS use the base profile. AgentApp proves no key anywhere, and Alice's
identity assertion never reaches the gateway.

## SaaS Chain Example (Separate CAI and Transaction Token Carrier) {#example}

ExpenseApp calls ExpenseAPI, which passes the request to ExpenseService
with a Transaction Token. ExpenseService exchanges that token for an
assertion to continue to TravelAPI. TravelService handles that call and
follows the same pattern to reach BookingAPI.

All three domains trust `https://idp.example/` to map the user's pairwise
subjects. Each domain identifies its own workloads.

* Expense: `expense-app`, ExpenseRAS, Expense Transaction Token Service (TTS),
  Expense CAI, and `expense-service` behind ExpenseAPI.
* Travel: TravelRAS, Travel TTS, Travel CAI, and `travel-service`.
* Booking: BookingRAS and BookingAPI, using the base profile.

The IdP records the canonical actor identities of these workloads, the
values their `act` entries carry ({{client-identity}}):
(`https://expenses.example/`, `expense-app`), (`https://expenses.example/`,
`expense-service`), and (`https://travel.example/`, `travel-service`).

Root exchange:

~~~
ExpenseApp           IdP             ExpenseRAS          ExpenseAPI
     |                |                   |                   |
     |----ID Token--->|                   |                   |
     |<--ID-JAG H0----|                   |                   |
     |------jwt-bearer: ID-JAG, DPoP----->| bind H0           |
     |<---------------AT1-----------------|                   |
     |--------------call ExpenseAPI: AT1 + DPoP-------------->|
~~~

H0 propagation in the Expense domain:

~~~
ExpenseAPI       Expense TTS        ExpenseRAS        ExpenseService
     |                |                  |                   |
     |------AT1------>|                  |                   |
     |                |---resolve AT1--->|                   |
     |                |<----bound H0-----|                   |
     |<--TT with H0---|                  |                   |
     |-----------------request + TT with H0----------------->|
~~~

Continuation to Travel; Booking repeats the pattern:

~~~
ExpenseService    Expense CAI     IdP       TravelRAS  Travel TTS/API
       |               |           |            |             |
       |-exchange TT-->|           |            |             |
       |<--assertion---|           |            |             |
       |--assertion, actor, DPoP-->|            |             |
       |<--------ID-JAG H1---------|            |             |
       |-------jwt-dpop: ID-JAG + DPoP--------->| bind H1     |
       |<------------------AT2------------------|             |
       |-------------call TravelAPI: AT2 + DPoP-------------->|
       |               |           |            | TT with H1 to workload
~~~

### Root Exchange (H0 at ExpenseRAS) {#example-first-hop}

ExpenseApp exchanges an ID Token whose `sid` anchors the chain:

~~~
POST /token HTTP/1.1
Host: idp.example
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange
&requested_token_type=urn:ietf:params:oauth:token-type:id-jag
&audience=https://ras.expenses.example/
&resource=https://api.expenses.example/
&scope=expenses.read
&subject_token=<id_token>
&subject_token_type=urn:ietf:params:oauth:token-type:id_token
&client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer
&client_assertion=<expense-app JWT>
~~~

Chain authorization and current policy permit the illustrated access.

Server-side state (IdP authorization):

~~~
(https://ras.expenses.example/, https://api.expenses.example/)
    permitted scopes: expenses.read

(https://ras.travel.example/, https://api.travel.example/)
    permitted scopes: trips.read

(https://ras.booking.example/, https://api.booking.example/)
    permitted scopes: stays.book
~~~

On the wire (decoded ID-JAG with root H0):

~~~ json
{
  "iss": "https://idp.example/",
  "aud": "https://ras.expenses.example/",
  "sub": "expense-pairwise-subject",
  "tenant": "tenant-123",

  "client_id": "expense-app",
  "resource": "https://api.expenses.example/",
  "scope": "expenses.read",

  "auth_time": 1710000000,
  "acr": "urn:example:loa:2",
  "amr": ["pwd", "mfa"],

  "identity_continuation_handle": "kW4uJ8pTe2NxA6rQvD1zYs",

  "iat": 1710000005,
  "exp": 1710000305,
  "jti": "idjag-expense-01"
}
~~~

### ExpenseRAS Binds H0; Expense TTS Carries It {#example-context}

ExpenseApp redeems the ID-JAG at ExpenseRAS for AT1; ExpenseRAS binds H0,
the IdP, tenant, and continuation eligibility ({{ras-processing}}). AT1 does
not carry the handle.

Server-side state at ExpenseRAS:

~~~ json
{
  "identity_continuation_handle": "kW4uJ8pTe2NxA6rQvD1zYs",
  "status": "ACCEPTED",
  "continuation_eligible": true,
  "authorization_state": "at1-authz-2f9c",
  "idp": "https://idp.example/",
  "tenant": "tenant-123",
  "client_id": "expense-app",
  "bound_at": 1710000010
}
~~~

ExpenseAPI requests a Transaction Token from Expense TTS. The TTS resolves
AT1 at ExpenseRAS to obtain H0 and records the assignment to `expense-service`
in authenticated routing state. The token's `req_wl` identifies the requester
(`expense-api`). Only the routing state establishes who handles the request.
ExpenseApp, ExpenseAPI, and ExpenseService do not supply H0.

Intra-domain context (decoded Transaction Token):

~~~ json
{
  "iss": "https://tts.expenses.example/",
  "aud": "https://expenses.example/",
  "sub": "expense-pairwise-subject",
  "txn": "txn-expense-88f2",
  "scope": "expense-report:complete",
  "req_wl": "expense-api",

  "tctx": {
    "identity_continuation": {
      "iss": "https://idp.example/",
      "tenant": "tenant-123",
      "handle": "kW4uJ8pTe2NxA6rQvD1zYs"
    }
  },

  "iat": 1710000012,
  "exp": 1710000072,
  "jti": "tt-expense-0007"
}
~~~

This token stays within `expenses.example`; `tctx.identity_continuation` is
illustrative, not a standardized carrier schema.

### ExpenseService Obtains the Assertion {#example-ica}

ExpenseService exchanges the Transaction Token at Expense CAI with client
authentication and its own DPoP key:

~~~
POST /token HTTP/1.1
Host: cai.expenses.example
Content-Type: application/x-www-form-urlencoded
DPoP: <proof signed by the expense-service key>

grant_type=urn:ietf:params:oauth:grant-type:token-exchange
&requested_token_type=urn:ietf:params:oauth:token-type:identity-continuation
&subject_token=<the Transaction Token above>
&subject_token_type=urn:ietf:params:oauth:token-type:txn_token
&client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer
&client_assertion=<expense-service JWT>
~~~

The CAI verifies the token, checks ExpenseService's routing assignment, and
rechecks active, eligible authorization with ExpenseRAS before issuing
({{assertion-preconditions}}). The IdP's tenant configuration trusts this
CAI for ExpenseRAS ({{issuer-trust}}).

On the wire (decoded assertion):

~~~ json
{
  "iss": "https://cai.expenses.example/",
  "aud": "https://idp.example/",
  "identity_continuation_handle": "kW4uJ8pTe2NxA6rQvD1zYs",

  "act": {
    "iss": "https://expenses.example/",
    "sub": "expense-service"
  },

  "cnf": {
    "jkt": "base64url-expense-service-key-thumbprint"
  },

  "iat": 1710000020,
  "exp": 1710000200,
  "jti": "b8Rn5Yx1Qe4Nk2Wf6zVc9d"
}
~~~

### ExpenseService Continues to TravelRAS (H1) {#example-chained}

ExpenseService requests a TravelRAS ID-JAG using its assertion, client
credential, and DPoP proof:

~~~
POST /token HTTP/1.1
Host: idp.example
Content-Type: application/x-www-form-urlencoded
DPoP: <proof signed by the expense-service key>

grant_type=urn:ietf:params:oauth:grant-type:token-exchange
&requested_token_type=urn:ietf:params:oauth:token-type:id-jag
&audience=https://ras.travel.example/
&resource=https://api.travel.example/
&scope=trips.read
&subject_token=<identity-continuation-assertion>
&subject_token_type=urn:ietf:params:oauth:token-type:identity-continuation
&client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer
&client_assertion=<expense-service client assertion>
~~~

The IdP applies {{validation}}, including trust in Expense CAI for ExpenseRAS,
the actor/key binding, and authorization for Travel. It maps the
authenticated client to its canonical actor identity
(`https://expenses.example/`, `expense-service`), which matches `act`
({{client-identity}}). The assertion's
issuer is Expense CAI, not ExpenseRAS. The IdP relies on the assertion
rather than contacting ExpenseRAS, resolves the Travel subject,
and creates H1 with ExpenseService atop ExpenseApp.

On the wire (decoded ID-JAG):

~~~ json
{
  "iss": "https://idp.example/",
  "aud": "https://ras.travel.example/",
  "sub": "travel-pairwise-subject",
  "tenant": "tenant-123",
  "aud_tenant": "acme-travel",

  "client_id": "expense-service",
  "resource": "https://api.travel.example/",
  "scope": "trips.read",

  "identity_continuation_handle": "Uc9fB3mHs5LdK7gEnX2wRj",

  "auth_time": 1710000000,
  "acr": "urn:example:loa:2",
  "amr": ["pwd", "mfa"],

  "act": {
    "iss": "https://expenses.example/",
    "sub": "expense-service",
    "act": {
      "iss": "https://expenses.example/",
      "sub": "expense-app"
    }
  },

  "cnf": {
    "jkt": "base64url-expense-service-key-thumbprint"
  },

  "iat": 1710000025,
  "exp": 1710000325,
  "jti": "idjag-travel-01"
}
~~~

### TravelService Continues to BookingRAS (H2) {#example-third-hop}

ExpenseService redeems the ID-JAG at TravelRAS for AT2 and calls TravelAPI.
TravelRAS binds H1. Travel TTS carries H1 to TravelService in a new
Transaction Token.

Intra-domain context (excerpt):

~~~ json
"tctx": {
  "identity_continuation": {
    "iss": "https://idp.example/",
    "tenant": "tenant-123",
    "handle": "Uc9fB3mHs5LdK7gEnX2wRj"
  }
}
~~~

TravelService obtains an assertion from Travel CAI and continues to Booking
with its own credential and key. Chain authorization and policy permit
`stays.book`; the IdP creates H2 under H1 and extends lineage.

On the wire (selected ID-JAG claims):

~~~ json
{
  "aud": "https://ras.booking.example/",
  "sub": "booking-pairwise-subject",
  "client_id": "travel-service",
  "resource": "https://api.booking.example/",
  "scope": "stays.book",
  "identity_continuation_handle": "Ht6mZ2pQe8VrKx4NcWy1Jd",
  "act": {
    "iss": "https://travel.example/",
    "sub": "travel-service",
    "act": {
      "iss": "https://expenses.example/",
      "sub": "expense-service",
      "act": {
        "iss": "https://expenses.example/",
        "sub": "expense-app"
      }
    }
  }
}
~~~

TravelService redeems the ID-JAG at BookingRAS and calls BookingAPI with
AT3. BookingRAS uses the base profile and ignores H2.

### Differences from the Gateway Example {#example-differences}

* The IdP trusts a separate CAI for each continuing RAS ({{issuer-trust}}).
  For a co-located RAS, the RAS itself is the CAI, and the same conjunctive
  trust applies to both ({{security-trust-model}}).
* Each TTS derives the handle from RAS state and places it in a Transaction
  Token. The access tokens carry no handles.
* Two continuations produce three actor entries, including the root actor.
* ExpenseRAS chooses sender constraint at the root, so ExpenseApp proves its
  key at redemption and on its API call.

## Background Agent Example (Scheduled Continuation) {#example-background}

Alice authorizes BriefingAgent to summarize her calendar every morning.
The briefing needs to run even after Alice logs out, so the IdP anchors
the chain to a grant that outlives her session. The platform uses a
separate CAI and a Transaction Token carrier.

* Platform domain: PlatformRAS binds H0 to task state. Platform TTS and
  Platform CAI issue credentials for `briefing-agent`.
* Scheduler: an internal platform component that holds only the task
  identifier and triggers each run.
* Calendar domain: CalendarRAS protects CalendarAPI and is terminal for each
  run.
* Mail domain: MailRAS protects MailAPI, a later target excluded by the
  grant ({{example-dynamic}}).

BriefingAgent's canonical identity is
(`https://platform.example/`, `briefing-agent`).

### Anchoring the Chain to a Grant at Setup {#example-background-setup}

While Alice is present, BriefingAgent exchanges a refresh token at the IdP
for a root ID-JAG addressed to PlatformRAS. The refresh token's grant
anchors the chain ({{lifecycle-anchors}}). Both the grant and current policy
permit the following access.

Server-side state (IdP grant authorization):

~~~
(https://ras.platform.example/, https://api.platform.example/tasks)
    permitted scopes: task.manage

(https://ras.calendar.example/, https://api.calendar.example/)
    permitted scopes: calendar.read
~~~

When BriefingAgent redeems the ID-JAG, PlatformRAS binds H0 to the task
authorization. It stores no bearer credential in the task record.

Server-side state (PlatformRAS):

~~~
task_id:                      task-123
owner:                        alice
actor:                        briefing-agent
identity_continuation_handle: Pz6vTq1NcY4kM8bJf3RxWa  # H0
permitted_purpose:            morning-calendar-brief
schedule:                     "0 7 * * *"
governing_grant:              grant-8f2c19a4  # internal reference
expiry:                       1719450000  # local, not IdP lifetime
status:                       active
continuation_eligible:        true
~~~

Server-side state (Scheduler):

~~~
task_id: task-123
~~~

### Deriving H0 from Task State in Each Run {#example-background-run}

The following figure shows how each run derives H0 from task state:

~~~
 Scheduler   BriefingAgent      Platform TTS
     |              |                 |
     |---trigger--->|                 | task-123
     |              |-task-123+proof->|
     |              |                 | verify proof + task; derive H0
     |              |<-fresh TT(H0)---|
~~~

The Scheduler sends an authenticated trigger. The identifier `task-123`
only locates the task. BriefingAgent authenticates to the TTS and proves
possession of its key. The TTS checks that the task is active and assigned
to BriefingAgent, then reads H0 from task state ({{handle-propagation}}).
Neither the Scheduler nor BriefingAgent supplies H0.

### Continuing to CalendarRAS in Each Run {#example-background-continue}

The following figure shows how each run continues to CalendarRAS:

~~~
 BriefingAgent    Platform CAI       IdP         CalendarRAS
       |               |             |               |
       |--exchange TT->|             |               |
       |<-assertion----|             |               |
       |---------------------------->|               |
       |      assertion + DPoP       |               |
       |<----------------------------| ID-JAG(child) |
       |-------------------------------------------->|
       |                 ID-JAG                      |
       |<--------------------------------------------| access token
       |               |             |      no binding (terminal)
~~~

BriefingAgent exchanges the Transaction Token at Platform CAI. Platform
CAI applies {{assertion-preconditions}} to durable task state rather than
to an incoming user request. It authenticates BriefingAgent and verifies
its key, confirms that the Transaction Token was issued to BriefingAgent
for `task-123`, and rechecks that H0's authorization remains active and
eligible for continuation. It then issues a fresh assertion.
BriefingAgent exchanges the assertion at the IdP and redeems the resulting
ID-JAG at CalendarRAS using the same DPoP key. The assertion and onward
ID-JAG use the formats shown in {{example-ica}} and {{example-chained}},
with Platform CAI as the assertion issuer.

Each run creates a child of H0. The IdP records both hops but includes
BriefingAgent only once in `act` because it is both the root and current
actor ({{onward-id-jag}}). CalendarRAS ignores the child handle.

### A Newly Requested Target {#example-dynamic}

Adding mail to the briefing requires MailRAS. The grant excludes it, so
continuation fails even if general tenant policy permits mail access:

~~~
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "access_denied"
}
~~~

Under an authorization leaving productivity targets to current policy
({{example-gateway-root}}), adding Mail could instead permit `mail.read`
without a new chain. If the request also names an excluded `mail.send`
scope, the IdP grants `mail.read` alone. The `access_denied` failure
leaves other authorized continuations available.

### Differences from the SaaS Chain Example {#example-background-differences}

* An optional grant anchor permits continuation after logout.
* Each run derives H0 from active task state and obtains a fresh assertion.
  Stealing the task record reveals H0 but not the agent's key.
* Run-specific hops are siblings under H0.

Every chain starts with an authorized root exchange that resolves to an
active session or a supported grant anchor. Administrative policy alone
supplies no anchor ({{root-establishment}}, {{lifecycle-anchors}}).

# Open Items for Working Group Discussion {#open-items}

This non-normative appendix identifies questions for Working Group review.

\[\[ To be removed before publication as an RFC ]]

1. **Acceptance attestation.** Could a recipient-bound design, in which the IdP
   binds a continuation credential to an intended actor, actor class, trust
   domain, or key, or a target-resolved design replace the CAI assertion while
   still supplying evidence of RAS acceptance and of the actor's association
   with that context, which today only a party in the RAS's domain can provide
   ({{rationale-grant-type}})?

2. **Sender constraint.** Should continuation support mutual-TLS
   confirmation, which the base profile now defines for the ID-JAG
   (Section 9.11.2 of {{I-D.ietf-oauth-identity-assertion-authz-grant}})?
   Should the assertion and ID-JAG permit different proven keys, and how
   should supported methods be advertised ({{client-identity}})?

3. **Client establishment control.** Should root clients be able to require or
   suppress chain establishment ({{root-establishment}})? The authors' current
   position is that establishment remains a tenant policy decision, so that
   existing clients need no change to participate in a chain.

4. **Stateless handles.** Can self-verifying handles preserve ancestry and
   subtree revocation within the recommended size bound, and at what privacy
   and operational cost ({{chain-id}}, {{onward-id-jag}})?

5. **Idempotent recovery.** Should optional support be discoverable, and if so
   should an IdP advertise that it offers recovery, the retry window, or both
   ({{idempotent-retry}})?

6. **Limits.** The document recommends that an assertion's lifetime not exceed
   300 seconds, recommends that IdPs accept lifetimes of up to 300 seconds and
   leaves the maximum to deployment, and requires a finite hop-count limit
   without fixing a default ({{assertion-claims}}, {{lifecycle-limits}}).
   Should the 300-second recommendations become requirements, should this
   document fix a hop-count default, and should the accepted maximum be
   advertised in metadata?

The project issue tracker also records WG questions on authorization bounds
(#106), acceptance freshness (#107), actor identity evidence (#108), CAI
discovery (#109), bearer ingress (#110), and acceptance accountability (#41):
https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues

Further extension topics include client-requested limits or permitted actors,
intra-domain actor lineage and audit ({{I-D.mcguinness-oauth-actor-receipts}},
{{I-D.mcguinness-oauth-actor-proofs}}), non-user roots, and RAS-derived
narrowing. Scopes at different RASes can have different meanings.
RAS-derived narrowing would therefore require rules for combining the
RAS's constraints with the chain authorization ({{rationale-boundary}}).
Where the workload conveys the constraints to the IdP, a signature would
allow the IdP to verify their origin and integrity.

# Acknowledgments
{:numbered="false"}

The authors thank the Working Group participants who developed the OAuth
Identity and Authorization Chaining Across Domains and the Identity Assertion
JWT Authorization Grant specifications, on whose work this document builds.

# Document History
{:numbered="false"}

\[\[ To be removed before publication as an RFC ]]

-02

* Replaced the fixed root envelope of -01 with chain authorization based on
  recorded root facts and current tenant policy. Clarified that the CAI
  attests acceptance, eligibility, and actor association; the IdP authorizes
  onward access.
* Removed `actor_token` processing; client authentication determines the
  canonical actor identity. Distinguished disclosed actor lineage from the
  IdP's hop lineage.
* Defined assertion issuance using Token Exchange at the CAI, with an access
  token or Transaction Token and DPoP. Added the
  `identity_continuation_authorization_server` response parameter and client
  validation against the IdP's metadata issuer.
* Simplified hop state to IdP issuance and RAS acceptance, with continuation
  eligibility attested by the CAI using live or self-contained evidence.
* Removed the root exchange's proof-of-possession requirement. Specified
  DPoP-bound redemption of onward ID-JAGs and access-token binding at
  continuation-aware RASes.
* Clarified chain lifetime, withdrawal, and limits; made grant-anchor support
  optional and specified base-profile behavior when no anchor can be resolved.
* Defined optional recovery of an issued grant after a lost response while
  preserving single-use assertions. Clarified error codes and their precedence.
* Relaxed assertion lifetime, `jti` entropy, and handle-length requirements;
  permitted `nbf`; recommended capping assertion expiry at self-contained
  evidence expiry; and registered the handle as an introspection response
  member.
* Removed RAS nomination of CAIs through `identity_continuation_issuers`,
  clarified IdP configuration of CAI trust, and lifted the -01 restriction of
  CAI issuance to the RAS's trust domain, which is now typical rather than
  required.
* Reorganized the protocol description and security considerations; revised
  the introduction, examples, design rationale, and open items.
* Added Aaron Parecki as an author.

-01

* Renamed Chain Authority to Continuation Assertion Issuer and the
  direct/chained exchanges to root/continuation exchanges, and aligned with the
  base ID-JAG profile: terminology (IdP Authorization Server), Token Exchange
  request/response formatting, and `resource` cardinality (zero or more, per
  RFC 8707).
* Restructured for clarity and scope: grouped request validation into seven
  rules; split the response into success, onward ID-JAG construction, and
  errors; added a non-normative Implementation Considerations section; and
  demoted the intra-domain carrier and other deployment guidance out of
  normative text.
* Bound the originating IdP and tenant to the accepted hop, so the CAI derives
  the assertion audience from that binding rather than requester input;
  restricted CAI issuance to the RAS trust domain.
* Made the RAS `identity_continuation_issuers` advertisement a nomination only
  (the IdP establishes issuer trust and keys independently, resolving an
  authorization-server CAI's keys from its `jwks_uri`) and added a Metadata
  Disclosure security consideration.
* Tightened the security model: relocated the replay-fingerprint and
  authentication-context requirements into the protocol sections with their
  rationale in Security; narrowed `invalid_continuation` to permanently
  unusable handles; distinguished the ID-JAG, assertion, and access-token
  lifetimes; clarified that a depth-limited `act` is not proof of complete
  lineage; and made chain revocation testable.
* Rewrote the Introduction; corrected the examples and cross-references,
  expanded the root-chain envelope and design rationale, softened the
  handle-correlation claim, trimmed the open items, and marked the draft an
  individual submission.

-00

* Initial revision
