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

This specification defines the Identity Continuation Assertion, a
short-lived, sender-constrained JSON Web Token (JWT). A service uses
this assertion in OAuth 2.0 Token Exchange to request an Identity
Assertion JWT Authorization Grant (ID-JAG) for another service on a
user's behalf. The service need not hold the user's identity assertion,
and the user need not be present.

An issuer trusted by the identity provider attests that the service is
associated with an active authorization derived from an earlier ID-JAG and
eligible for continuation. The identity provider decides whether to issue
the next ID-JAG. The process can repeat across services that support
continuation.

--- middle

# Introduction

To process a protected resource request, an OAuth 2.0 resource server
{{RFC6749}} may need to call another service on the user's behalf.
In doing so, the resource server acts as an OAuth client (Section 1 of
{{RFC8693}}).

For example, an application calls a tool gateway that needs to retrieve a
page from a wiki. The application's access token authorizes the request to
the gateway. The gateway needs a separate access token to call the wiki API.
The authorization servers for the gateway and the wiki trust the same
identity provider.

Under the Identity Assertion JWT Authorization Grant (ID-JAG) profile
{{I-D.ietf-oauth-identity-assertion-authz-grant}}, a client obtains an
ID-JAG from the IdP Authorization Server (IdP) and redeems it at a
Resource Authorization Server (RAS) for an access token.

To obtain the ID-JAG, the client presents an identity assertion issued to it
or, where supported, a refresh token bound to it (Section 4.3 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}).

In the example, the application can present the user's ID Token. The
gateway typically has neither credential, and the user may no longer
be present. With pairwise subject identifiers, the gateway may also
lack the user's identifier at the wiki.

This specification extends the ID-JAG profile by defining the Identity
Continuation Assertion, a short-lived, sender-constrained JSON Web Token
(JWT) {{RFC7519}}. The receiving service (the workload) uses the assertion
as the subject token in an OAuth 2.0 Token Exchange request {{RFC8693}}
to obtain an ID-JAG for another service (the target). This process is
called continuation.

A Continuation Assertion Issuer (CAI) trusted by the IdP issues the
assertion to the workload. In the example, the gateway's RAS acts as
the CAI. The gateway exchanges the application's access token at that
RAS for an Identity Continuation Assertion.

The CAI attests that the gateway is associated with the authorization
established when the application redeemed its ID-JAG and that the
authorization remains active and eligible for continuation.

The gateway exchanges the assertion at the IdP for an ID-JAG addressed
to the wiki's RAS.

The assertion itself conveys no authority at the target. In deciding
whether to issue the requested ID-JAG, the IdP applies current policy
and the restrictions recorded at the initial exchange
({{chain-authorization}}). The scope of the incoming access token alone
neither authorizes nor limits access at the target.

As in the base profile, the target RAS decides whether to accept the
ID-JAG and what access to grant.

This specification complements OAuth Identity Chaining
{{I-D.ietf-oauth-identity-chaining}} and defines no new access token
format. {{decision-rule}} discusses narrowing a credential within a
trust domain.

## Protocol Roles {#protocol-roles}

An entity can perform more than one of the following roles
({{access}}).

Root client:
: Obtains an ID-JAG for the first service and redeems it for an access
  token as in the base profile ({{root-request}}).

IdP Authorization Server:
: Issues ID-JAGs. When the IdP establishes a chain, it records each
  ID-JAG as a hop and includes an opaque handle for that hop in the
  ID-JAG ({{root-establishment}}, {{chain-id}}). The IdP decides which
  continuations to authorize ({{token-exchange}}) and enforces chain
  lifetime and limits ({{lifecycle}}).

Resource Authorization Server (RAS):
: Accepts an ID-JAG and issues an access token for a protected resource.
  A continuation-aware RAS binds the handle to the resulting
  authorization ({{ras-processing}}), makes the handle available within
  its domain ({{handle-propagation}}), and advertises support
  ({{metadata-ras}}).

Resource server:
: Validates the access token presented by the client and serves the
  protected resource. It can act as a continuing client when it needs
  to call another service on the user's behalf.

Continuation Assertion Issuer (CAI):
: Verifies that the authorization is active and, under the RAS's own
  authorization semantics, eligible for continuation, and that the
  workload is associated with it. The CAI then issues an
  Identity Continuation Assertion to the workload ({{assertion-issuance}}).
  The RAS and CAI can be separate ({{separate-cai}}).

Continuing client:
: Obtains the assertion from the CAI, exchanges it at the IdP for an
  ID-JAG, and redeems the ID-JAG at the target RAS ({{onward-id-jag}}).
  {{client-recovery}} describes how the client handles errors and lost
  responses.

## Protocol Overview {#protocol-overview}

In this non-normative example, AgentApp asks ToolGateway, a Model
Context Protocol (MCP) gateway, to retrieve a travel policy from a
wiki on Alice's behalf. ToolGateway receives the request as a resource
server and calls the wiki API as an OAuth client.

GatewayRAS issues access tokens for ToolGateway and acts as the CAI.
WikiRAS issues access tokens for the wiki API. Both authorization
servers trust Alice's IdP for single sign-on and subject resolution.

~~~
  AgentApp        IdP    GatewayRAS        ToolGateway         WikiRAS
(root client)               (RAS)       (resource server)   (target RAS)
      |  ID Token  |          |                 |                 |
      |----------->|          |                 |                 |
      | ID-JAG for |          |                 |                 |
      | GatewayRAS |          |                 |                 |
      |<-----------|          |                 |                 |
      |         ID-JAG        |                 |                 |
      |---------------------->|                 |                 |
      |      Access token     |                 |                 |
      |<----------------------|                 |                 |
      |      API request with access token      |                 |
      |---------------------------------------->|                 |
      |            |          |                 |                 |
      |            |  GatewayRAS (CAI)     ToolGateway            |
      |            |          |        (continuing client)        |
      |            |          |                 |                 |
      |            |          |   Access token  |                 |
      |            |          |<----------------|                 |
      |            |          |   Continuation  |                 |
      |            |          |    Assertion    |                 |
      |            |          |---------------->|                 |
      |            |   Continuation Assertion   |                 |
      |            |<---------------------------|                 |
      |            |     ID-JAG for WikiRAS     |                 |
      |            |--------------------------->|                 |
      |            |          |                 |      ID-JAG     |
      |            |          |                 |---------------->|
      |            |          |                 |   Access token  |
      |            |          |                 |<----------------|
~~~

### AgentApp Calls ToolGateway {#overview-root}

As in the base ID-JAG profile, AgentApp exchanges Alice's ID Token at
the IdP for an ID-JAG addressed to GatewayRAS. This is the root exchange
({{root-request}}). The root request has no parameter for continuation.

This specification adds two steps to this call: the IdP establishes a
chain, and GatewayRAS binds the root hop's handle. The IdP establishes
the chain here because tenant policy permits continuation and Alice's ID
Token resolves to her active IdP session ({{chain-establishment}}). It
includes the root hop's handle in the ID-JAG and records the chain
authorization, which restricts which workloads may continue and what
authority they may obtain ({{chain-authorization}}).

AgentApp redeems the ID-JAG at GatewayRAS using the `jwt-bearer` grant.
GatewayRAS binds the handle to the resulting authorization
({{ras-processing}}) and issues an access token. AgentApp presents
that token to ToolGateway. ToolGateway validates the access token and
never receives Alice's ID Token.

If the IdP does not establish a chain, AgentApp can still obtain an
access token and call ToolGateway. ToolGateway cannot continue from
that authorization.

### ToolGateway Calls the Wiki API {#overview-continuation}

ToolGateway now acts as the continuing client. It uses its own
Demonstrating Proof of Possession (DPoP) key {{RFC9449}} to sign a fresh
proof for each of the following token requests. This specification
defines the requests to GatewayRAS and the IdP; the redemption at
WikiRAS follows the base profile.

ToolGateway authenticates to GatewayRAS and presents the incoming access
token as the `subject_token` in a Token Exchange request {{RFC8693}}.
GatewayRAS verifies that ToolGateway operates the resource identified by
the token. Under its own authorization semantics, GatewayRAS determines
that the authorization remains active and eligible for continuation. It
issues an Identity Continuation Assertion that carries the root hop's
handle and is bound to ToolGateway's DPoP key ({{assertion}},
{{assertion-issuance}}).

ToolGateway authenticates to the IdP and presents the assertion as the
`subject_token` in a Token Exchange request. ToolGateway specifies the
`audience` (WikiRAS), `resource` (the wiki API), and `scope`
(`wiki.read`) only in this request ({{token-exchange}}).

The IdP uses the handle to locate the root hop and checks that it trusts
GatewayRAS to attest to that hop ({{issuer-trust}}). It verifies
ToolGateway's proof of possession and applies the chain authorization
and current policy ({{validation}}).

The IdP records a child hop and issues an ID-JAG for WikiRAS bound to
the same key. The ID-JAG carries the child hop's handle and Alice's
subject identifier for WikiRAS, which can differ from her identifier at
GatewayRAS ({{onward-id-jag}}).

As in the base profile, ToolGateway redeems the ID-JAG at WikiRAS in the
`assertion` parameter of the DPoP-bound JWT grant (`jwt-dpop`,
Section 4.4 of {{I-D.ietf-oauth-identity-assertion-authz-grant}}).
WikiRAS supports DPoP-bound ID-JAGs but does not implement continuation.
It ignores the handle and issues the wiki access token. A
continuation-aware RAS would bind the handle to the authorization to
allow further continuation ({{ras-processing}}).

Each token endpoint returns its result in `access_token`. Only the
access token from WikiRAS authorizes ToolGateway to call the wiki API.
ToolGateway retrieves the policy and returns it to AgentApp.

{{example-gateway}} shows the messages and server state.
{{metadata}} describes trust configuration and {{implementation}}
describes token reuse.

The root client's obligations are unchanged. A target RAS that does not
implement continuation, such as WikiRAS, needs only the base profile's
support for DPoP-bound ID-JAGs ({{onward-id-jag}}).

# Conventions and Definitions {#terms}

{::boilerplate bcp14-tagged}

This specification uses "client", "authorization server", "resource server",
"token endpoint", "access token", and "refresh token" as defined in
{{RFC6749}}. It uses "subject token" as in {{RFC8693}} and "JWT" and "Claim"
as defined in {{RFC7519}}.

This specification uses the roles "IdP Authorization Server" and "Resource
Authorization Server" as defined in Section 2.1 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}. The latter is abbreviated
as RAS in this document. The term "ID-JAG" refers to the Identity Assertion
JWT Authorization Grant defined in Section 3 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}.

HTTP request and response examples are non-normative. Line breaks in
form-encoded request bodies are for display only. Parameter values are
shown before form encoding. Values in angle brackets are placeholders.

The following additional terms apply.

Chain:
: A tree of hops the IdP maintains under one chain authorization.
  Parent references link the hops ({{onward-id-jag}}). The authorization
  limits the chain's lifetime ({{lifecycle}}).

Chain authorization:
: The tenant's authorization decision that the IdP records at the root
  exchange. It determines which actors may continue and what authority they
  may obtain, subject to current policy ({{chain-authorization}}).

Continuation Assertion Issuer (CAI):
: The role the IdP trusts to issue Identity Continuation Assertions for a
  tenant and the RAS whose hops it attests ({{assertion-issuance}}).

Continuation Handle (`identity_continuation_handle`):
: An opaque, unguessable, IdP-generated reference to one hop of a chain
  ({{chain-id}}).

Current actor:
: The workload that presents the assertion to the IdP, named by the `act`
  claim ({{client-identity}}).

Hop:
: The IdP's record of an ID-JAG it issued in a chain, with an immutable
  reference to its parent hop unless it is the root ({{onward-id-jag}}). A
  hop's lineage is its path to the root, and a hop is terminal if no
  workload continues from it.

Identity Continuation Assertion:
: A short-lived, sender-constrained JWT from a CAI, presented to the IdP as a
  Token Exchange `subject_token` to obtain an onward ID-JAG ({{assertion}}).

Pairwise subject:
: A subject identifier specific to a RAS or group of RASes, allowing the same
  user to have different identifiers at different audiences.

Tenant:
: The administrative boundary within which the chain and CAI trust are
  configured. An ID-JAG from a multi-tenant IdP names the tenant in its
  `tenant` claim (Section 6.1 of
  {{I-D.ietf-oauth-identity-assertion-authz-grant}}).

Trust domain:
: An administrative and authentication boundary within which workloads can be
  directly authenticated, comparable to Workload Identity in Multi System
  Environments (WIMSE) {{I-D.ietf-wimse-arch}}. Its identifier is
  deployment-defined.

Workload:
: A service that receives a request on a user's behalf and may continue
  it to another service.

# The Identity Continuation Assertion {#assertion}

The CAI issues the assertion ({{assertion-issuance}}). The IdP validates
it ({{validation}}).

## Token Type and Media Type {#names}

The Identity Continuation Assertion has token type
`urn:ietf:params:oauth:token-type:identity-continuation` and media type
`application/oauth-identity-continuation+jwt` ({{iana}}). It is a JWT
{{RFC7519}} in JSON Web Signature (JWS) Compact Serialization.

The CAI MUST set the JSON Object Signing and Encryption (JOSE) `typ`
header parameter to `oauth-identity-continuation+jwt`. The CAI MUST sign
the assertion with an asymmetric algorithm the IdP accepts
({{security-alg}}). The assertion MUST NOT be encrypted with JSON Web
Encryption (JWE) or use nested signing.

## Claims {#assertion-claims}

The following non-normative example shows the claims in an Identity
Continuation Assertion.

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

The following requirements apply to the claims.

`iss`:
: REQUIRED. The CAI that issued the assertion. The IdP verifies the
  signature ({{assertion-validation}}) and applies the issuer-trust
  rule of {{validation}}.

`aud`:
: REQUIRED. A single string that exactly matches the IdP issuer
  identifier. Neither the IdP's token endpoint URL nor the requested
  target is a valid audience.

`identity_continuation_handle`:
: REQUIRED. The handle of the hop being continued ({{chain-id}}).

`act`:
: REQUIRED. A single-level `act` claim per {{RFC8693}} identifying the
  current actor making the Token Exchange request.

  * The `iss` and `sub` members are REQUIRED non-empty strings. These two
    members alone form the canonical actor identity ({{client-identity}}).
  * Additional members MAY carry further information about the actor but
    MUST NOT affect processing defined by this document unless another
    specification profiles their use.
  * A recipient MUST ignore members it does not understand.
  * The `act` claim MUST NOT contain `exp`, `nbf`, `aud`, `scope`, `cnf`,
    or a nested `act`. The IdP rejects an assertion containing any of
    these members in `act` ({{assertion-validation}}).
  * The IdP compares both `iss` and `sub` with the canonical actor identity
    of the authenticated client ({{client-identity}}).

`cnf`:
: REQUIRED. A confirmation claim {{RFC7800}} that binds the assertion
  to a key the current actor proves it possesses. This specification
  uses only the `jkt` confirmation method.

  * The `cnf` claim MUST contain the `jkt` member, the JSON Web Key (JWK)
    SHA-256 thumbprint {{RFC7638}} of the DPoP key {{RFC9449}}
    ({{security-pop}}).
  * The `cnf` claim MUST NOT contain `jwk`, `jwe`, `kid`, `jku`,
    `x5t#S256`, or `osc`.
  * The IdP MUST ignore other members it does not understand.

`iat`, `exp`:
: REQUIRED. `exp` MUST follow `iat`. The CAI SHOULD NOT issue an
  assertion with a lifetime (`exp - iat`) longer than 300 seconds.
  The IdP SHOULD accept lifetimes up to 300 seconds. It rejects
  lifetimes above the maximum it accepts ({{validation}}).

`nbf`:
: OPTIONAL. If present, processed as {{RFC7519}} specifies.

`jti`:
: REQUIRED. A replay-detection identifier that MUST be unique per `iss`
  during the assertion validity window, with negligible probability of
  collision. It SHOULD contain at least 128 bits of entropy.

The assertion MUST NOT contain any of the following.

* A top-level `sub`, `auth_time`, `acr`, `amr`, or `sid` claim.
* The Token Exchange parameters `audience`, `resource`, `scope`,
  `authorization_details`, or `requested_token_type`. These belong in
  the request.

The assertion is a Token Exchange `subject_token` {{RFC8693}} and carries no
user subject. The IdP resolves the user from the referenced hop. The JWT
profile of {{RFC7523}} does not apply to the assertion.

Other top-level claims MAY appear but MUST be ignored for validation,
authorization, and issuance.

# Multi-Hop Cross-Domain Access {#access}

The IdP can establish a chain in a root exchange ({{root-establishment}}).
Each ID-JAG in the chain carries a handle that identifies its hop
({{chain-id}}). A continuation-aware RAS that accepts a root or onward
ID-JAG binds the handle to the resulting authorization
({{ras-processing}}).

The CAI obtains that handle from RAS state or from a carrier within the
RAS's domain ({{handle-propagation}}). To continue from an accepted hop,
the client obtains an Identity Continuation Assertion from the CAI
({{assertion-issuance}}) and exchanges it at the IdP for an ID-JAG
addressed to the next RAS ({{token-exchange}}).

## Root Exchange {#root-establishment}

An ID-JAG is continuation-capable if it contains the
`identity_continuation_handle` claim ({{chain-id}}). A chain begins when the
IdP issues such an ID-JAG in a root exchange. The root subject token
identifies an active IdP session or, optionally, a refresh token's grant
({{lifecycle-anchors}}).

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

The authenticated client is the root actor ({{root-actor}}). Processing
an `actor_token` in the root exchange is outside the scope of both this
document and the base profile (Section 4.3.3 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}).

### Chain Establishment {#chain-establishment}

The IdP MUST establish a chain when both conditions hold.

* Tenant policy permits continuation for the root exchange.
* The root subject token resolves to a lifecycle anchor
  ({{lifecycle-anchors}}).

To establish the chain, the IdP MUST include the root handle in the
ID-JAG. If policy does not permit continuation, the IdP MUST NOT
establish a chain or include the `identity_continuation_handle` claim.
If the subject token resolves to no anchor, the IdP issues the ID-JAG
without a handle under the base profile.

Tenant policy can restrict chain establishment to particular clients,
grants, or targets. The root request has no parameter to request a
chain. Advertising support ({{metadata-idp}}) indicates capability only.

For each root or child hop, the IdP MUST record the RAS audience it
includes in the ID-JAG. At each exchange, the IdP uses current tenant
configuration to determine which issuers it trusts to attest to that
RAS's hops ({{issuer-trust}}).

If the client retries a root exchange after losing the response, the IdP
MAY create a second chain. Any shared limits on the chain authorization
apply across all chains rooted in it ({{lifecycle-limits}}).

### Root Actor {#root-actor}

The root actor is the authenticated client, identified as specified in
{{client-identity}}. Requiring a confidential client helps prevent the IdP
from delegating access to any valid client of the RAS (Section 5.1 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}). This consideration also
applies when the root exchange establishes a chain.

The base profile governs the root client's obligations. This document adds
no proof-of-possession requirement to the root exchange but requires sender
constraint for actors that continue ({{client-identity}}).

### Chain Authorization {#chain-authorization}

The IdP MUST associate each chain with the chain authorization under
which it was established. The IdP records the following information.

* The authenticated user and tenant.
* The root actor.
* The authentication context (`auth_time`, `acr`, `amr`).
* The lifecycle anchor.
* Restrictions on which actors may continue and what authority they
  may obtain.

The representation is implementation-specific. The association, root
facts, and restrictions remain fixed for the chain's lifetime. Neither
a later request nor a policy change can replace the authorization,
alter those facts, or relax the restrictions.

At each continuation, current policy can further restrict access within
the recorded chain authorization ({{validation}}). How the IdP evaluates
policy is outside the scope of this document.

The root request's audience and scope describe the root ID-JAG. They do not
by themselves authorize or limit later targets. RAS-local permissions and CAI
attestation do not independently authorize onward access.

## Continuation Handles (`identity_continuation_handle`) {#chain-id}

An `identity_continuation_handle` is an opaque, non-bearer reference to
one hop in the IdP's records. Each continuation creates a child hop with
its own handle and a reference to its parent. The IdP includes a handle
in every onward ID-JAG because it does not know whether the target will
continue the chain. {{privacy}} describes the resulting correlation
exposure.

A handle is non-secret but security-sensitive: it confers no authority by
itself, but a handle together with a CAI trust path and the actor's
credential is a larger compromise than the actor's credential alone
({{security-pop}}, {{security-topology}}). {{handle-propagation}} limits
where handles travel.

The following rules apply.

1. When establishing a chain ({{root-establishment}}) or continuing it
   ({{token-exchange}}), the IdP MUST include a fresh
   `identity_continuation_handle` claim in the ID-JAG for the root or
   child hop. The IdP MUST NOT reuse a handle across hops.

2. `identity_continuation_handle` MUST provide at least 128 bits of
   unpredictability and MUST NOT contain user-identifying information.
   It MUST use only characters from the base64url alphabet (`A`-`Z`,
   `a`-`z`, `0`-`9`, `-`, `_`). It SHOULD NOT exceed 256 characters.

3. Across a trust boundary, the RAS accepts the handle only in an ID-JAG
   and the IdP only in an Identity Continuation Assertion. Neither accepts
   a standalone handle. Within the accepting RAS's domain, the CAI obtains
   the handle from RAS state or a carrier ({{handle-propagation}}) and
   includes it in the assertion.

4. A continuation-aware RAS binds the handle to the authorization state
   it establishes ({{ras-processing}}). Only after acceptance and binding
   can a workload continue from the hop ({{hop-activation}}). RASes,
   resource servers, and CAIs MUST NOT modify the handle. The IdP MUST use
   it only to resolve hop state, subject, and policy, never as authority.

## Continuation-Aware RAS Processing {#ras-processing}

A continuation-aware RAS implements this extension and advertises the
continuation grant profile ({{metadata-ras}}). Other RASes process the
ID-JAG under the base profile and ignore the handle. A workload cannot
continue from an ID-JAG accepted by such a RAS.

When accepting a continuation-capable ID-JAG, a continuation-aware RAS
MUST do all of the following.

1. Accept the ID-JAG under {{I-D.ietf-oauth-identity-assertion-authz-grant}}.
2. Bind the `identity_continuation_handle` claim, the ID-JAG's issuer,
   its `tenant` claim if present, and any confirmed key to the resulting
   authorization state. Record whether the RAS's own policy makes that
   authorization eligible for continuation.
3. If the `cnf` claim contains a `jkt` member, bind the access token to
   that key and issue it with `token_type` set to `DPoP` (Section 5 of
   {{RFC9449}}), never as a bearer token.

Under the base profile, the RAS validates the grant, authenticates the
client, applies local authorization policy, and issues an access token.
An ID-JAG from a multi-tenant IdP carries the `tenant` claim, which the
RAS validates under Sections 4.4.1 and 6.1 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}.

Sender constraint depends on the ID-JAG's `cnf` claim.

* Every onward ID-JAG carries `jkt` in `cnf`. A root ID-JAG may also
  carry it. In either case, the RAS verifies the sender constraint
  using the DPoP-bound JWT grant ({{onward-id-jag}}).
* For a root ID-JAG bound to a certificate (`x5t#S256`), the RAS follows
  Section 9.11.2 of {{I-D.ietf-oauth-identity-assertion-authz-grant}}.
* If a root ID-JAG lacks `cnf` ({{root-establishment}}), the RAS applies
  its own policy to decide whether to sender-constrain the access token.

Three rules govern the handle binding.

* The RAS MUST bind the handle and issue the access token together.
  Neither operation can succeed without the other.
* All successful redemptions of the same continuation-capable ID-JAG MUST
  resolve to the same hop binding. This prevents any redemption, including a
  retry, from creating a distinct continuation source. The validated issuer,
  handle, and `tenant` claim, if present, identify the ID-JAG. The same
  handle under another issuer identifies a different grant.
* The RAS exposes the binding between the handle and authorization state
  only within its trust domain. The handle itself travels in the access
  token or another carrier ({{handle-propagation}}).

### Hop Acceptance {#hop-activation}

The IdP and the RAS record distinct facts about each hop. Neither
record travels on the wire.

| Fact | Held by | Meaning |
|---|---|---|
| Issuance | IdP | The IdP issued the ID-JAG and recorded the hop. |
| Acceptance | RAS | The RAS accepted the ID-JAG and bound the handle to the resulting authorization. |

The IdP learns of acceptance through a trusted CAI's attestation.
It maintains no synchronized acceptance state. A RAS acting as CAI
attests its own hops. A separate CAI confirms acceptance and activity
under the RAS's authorization semantics ({{assertion-issuance}}).

The CAI issues an assertion only if the RAS accepted the ID-JAG and
recorded eligibility for continuation ({{ras-processing}}). Unless
compromised, a trusted CAI will never attest acceptance of a rejected
grant ({{security-topology}}).

Continuation requires both of the following.

* A CAI trusted for the RAS attests that the RAS accepted the hop
  and that the authorization remains active.
* Neither the hop nor any ancestor has been revoked.

The IdP decides whether to authorize each request under the chain
authorization and current policy ({{validation}}).

## Handle Carriers within the Domain {#handle-propagation}

Each call includes a credential or context that identifies exactly one
RAS-bound authorization. The CAI MUST use the handle bound to that
authorization, whether it reads RAS state directly or receives a carrier
derived from that state. The requester can choose which credential to
present but cannot supply or override its handle separately.

A session or subject alone is insufficient to select the authorization.
Doing so could attach another user's handle to the call.

A RAS acting as CAI reads the handle from its authorization state and
may include it in the access token ({{example-gateway}}).

A separate CAI receives the handle in a carrier derived from the RAS
binding ({{ras-processing}}). A Transaction Token
{{I-D.ietf-oauth-transaction-tokens}} is one option. The carrier is
accepted only within that trust domain ({{assertion-issuance}}).

An introspection response {{RFC7662}} MAY include the continuation handle
bound to the introspected token's authorization in the
`identity_continuation_handle` member. The RAS MUST NOT include this member
unless `active` is `true`.

The source of the authorization context depends on the call.

* For an ingress call, the access token supplies the context. If the
  token is sender-constrained, the resource server first verifies proof
  of possession.
* For a downstream call, a carrier forwarded from that ingress supplies
  the context.
* For a scheduled run, the authenticated actor names a task. The task
  resolves to the authorization for which that actor is designated.

The CAI MUST derive a scheduled continuation from durable RAS task
authorization. A handle held by the scheduler cannot serve this purpose
({{security-authorization}}). The scheduler holds only a task identifier.
Each authenticated run derives the handle anew from active task state
and requires an assertion from a trusted CAI.

The CAI checks acceptance freshness for every carrier
({{assertion-preconditions}}).

A resource server that does not participate in continuation need not
recognize or process the handle. A carrier, including an introspection
response, SHOULD NOT expose the handle to a party unless that party
needs to receive, forward, or process the carrier for continuation.

For example, an ID-JAG client can receive an access token containing
the handle without processing the handle itself. The RAS determines
whether an introspection caller needs the handle for continuation.

Deployments keep this non-secret but security-sensitive correlation
state ({{chain-id}}) out of logs and traces. They exclude it from all
responses except those that deliver an ID-JAG, an Identity Continuation
Assertion, or a carrier.

## Identity Continuation Assertion Issuance {#assertion-issuance}

The CAI attests three facts about its own domain.

* The RAS accepted the ID-JAG for the hop.
* The resulting authorization is active and eligible for continuation
  under the RAS's own authorization semantics.
* The authenticated workload is associated with that authorization
  context. It received the request authorized by the hop or was
  designated to process it.

The IdP decides whether the actor may continue, and with what authority,
under the chain authorization and current policy ({{validation}}).

The following requirements apply regardless of the method used to issue
the assertion ({{assertion-token-exchange}}). The CAI MUST set the
assertion's `aud` claim to the IdP issuer identifier recorded in the
hop's RAS binding ({{ras-processing}}). The CAI MUST NOT accept an IdP
audience supplied by the requester.

The CAI MUST NOT issue a renewable credential, such as a refresh token,
with an assertion. Such a credential would let the client obtain further
assertions without presenting a token or passing the acceptance check.

### Assertion Issuance Request {#assertion-token-exchange}

A CAI that is an OAuth authorization server MAY issue assertions at its
token endpoint using OAuth 2.0 Token Exchange {{RFC8693}}. A RAS acting
as its own CAI SHOULD support this method so that workloads in its domain
can use a single request format to obtain assertions.

When the RAS acts as CAI, the client obtains the token endpoint from
RAS metadata ({{metadata-ras}}). For a separate CAI, the client uses
local configuration.

A deployment can use another issuance method. For example, a RAS acting
as its own CAI can issue an assertion from authenticated task state
without a subject token. The following rules apply to such methods.

* The method replaces the request parameters, subject token types,
  response format, and error codes of {{assertion-issuance}}.
* All other requirements in that section apply, including actor
  authentication, proof of possession of the key in `cnf`, the checks
  in {{assertion-preconditions}}, and the prohibition on issuing a
  renewable credential.
* The method gives the client the IdP issuer identifier matching the
  assertion's `aud` claim. The client verifies that identifier as
  specified in {{assertion-response}}.

For Token Exchange, the client sends an HTTP POST request to the
CAI's token endpoint as specified in Section 2.1 of {{RFC8693}}.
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
The CAI identifies the actor from the authenticated client
({{assertion-client-auth}}).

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

The client MUST authenticate to the CAI. For Token Exchange, it does so
at the CAI's token endpoint (Section 2.3 of {{RFC6749}}). The client
MUST prove possession of its own key, using a DPoP proof {{RFC9449}}
for Token Exchange. The CAI MUST verify the proof and bind the assertion
to the proven key in the `cnf` claim.

The CAI verifies the proof for defense in depth. The continuing client
proves possession of the same key again to the IdP at the continuation
exchange, the security boundary for continuation ({{client-identity}}).

The CAI MUST issue an assertion only if it has authority to attest to
the actor's association with the RAS authorization. The actor typically
belongs to the RAS's trust domain. Actor authentication is
deployment-specific.

### Request Validation {#assertion-preconditions}

The CAI MUST verify that the `subject_token` is one of the following
types, matches the declared `subject_token_type`, and satisfies the
conditions for its type.

Access token:
: The accepting RAS issued the token and the CAI attests that RAS's
  hops. The token is unexpired and valid for a protected resource that
  the authenticated client operates, as determined by the CAI's
  registration or configuration of that client.

  The client acts as a resource server exchanging a token it received
  (Section 2.3 of {{RFC8693}}). A RAS acting as CAI resolves its own
  token. {{separate-cai}} describes resolution by a separate CAI.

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

For both token types and all other issuance methods, the CAI MUST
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

5. The authorization remains active and the binding records eligibility
   for continuation. Regardless of the carrier, the CAI uses evidence
   authoritative under the RAS's own authorization semantics
   ({{separate-cai}}). It checks RAS authorization state or, if the RAS
   defines the authorization by a self-contained, short-lived token it
   issued, verifies that token's validity.

{{security-pop}} describes how these checks bind the assertion to the
authorization established at ID-JAG redemption.

The CAI SHOULD perform a live recheck if the tenant requires withdrawal
of a hop's authorization to stop new assertions before the RAS token
expires.

When the evidence is a self-contained token, the CAI stops issuing
assertions when the token expires, as for any OAuth access token. The
assertion's `exp` SHOULD NOT exceed the token's expiry. This prevents a
new continuation from starting after the supporting evidence expires
({{lifecycle-ending}}).

A domain can further restrict issuance, for example by limiting which
workloads can obtain assertions. Target or purpose hints can also
restrict issuance. Neither these hints nor propagated context can
expand the authority the IdP may grant ({{validation}}).

### Successful Response {#assertion-response}

On success, the CAI returns a Token Exchange response (Section 2.2.1
of {{RFC8693}}) with the following parameters.

* The `access_token` member defined in {{RFC8693}} carries the Identity
  Continuation Assertion.
* `issued_token_type` is
  `urn:ietf:params:oauth:token-type:identity-continuation`.
* `token_type` is `N_A` (not applicable), indicating that the assertion
  is not an OAuth access token.
* `expires_in` reflects the assertion's lifetime.

This specification adds one response parameter.

`identity_continuation_authorization_server`:
: REQUIRED. A JSON string containing the issuer identifier ({{RFC8414}}) of
  the authorization server at which the client exchanges the assertion for an
  ID-JAG. The CAI MUST set its value to the assertion's `aud` claim. The client
  uses this parameter to identify the IdP without decoding the assertion.

The client uses the issuer identifier to locate the IdP's token endpoint.

* If the IdP publishes metadata {{RFC8414}}, the client obtains
  `token_endpoint` by retrieving that metadata using the
  `oauth-authorization-server` well-known URI suffix under the issuer
  identifier. Before sending the assertion or its credentials to that
  endpoint, the client MUST verify that the metadata's `issuer` exactly
  matches `identity_continuation_authorization_server`.
* If the IdP publishes no metadata, the client uses configuration bound to
  the issuer identifier ({{metadata}}).

The client SHOULD present the assertion only to an IdP it is configured
to trust. The response parameter identifies the destination but does
not establish trust.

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

A separate CAI MUST obtain the handle and evidence of RAS acceptance
and continued eligibility from one of the following sources authoritative
for the RAS within its domain ({{deployment-topologies}}).

* The RAS's authorization state.
* The RAS's introspection response {{RFC7662}}.
* A self-contained, short-lived token issued by the RAS.

If the `subject_token` is an access token ({{assertion-token-exchange}}),
the CAI uses introspection or validates a self-contained token.

The handle alone conveys no information about the originating IdP, tenant,
or eligibility for continuation. The `active` member of an introspection
response reports only token activity (Section 2.2 of {{RFC7662}}). A
separate CAI that uses introspection therefore obtains the originating IdP,
tenant, and eligibility from deployment-defined evidence or configuration,
as the requirement above already demands.

A Transaction Token carries the handle ({{handle-propagation}}).
Validating that token alone does not establish RAS acceptance or
eligibility for continuation.

The IdP accepts a separate CAI's attestation only if tenant configuration
establishes trust in that CAI for the accepting RAS's hops
({{issuer-trust}}, the issuer-trust rule of {{validation}}).

## Continuation Exchange {#token-exchange}

Like the root exchange ({{root-establishment}}), the continuation
exchange uses OAuth 2.0 Token Exchange {{RFC8693}}. The client presents
the Identity Continuation Assertion as the `subject_token`,
authenticates, and proves possession of the key bound to the assertion
({{client-identity}}).

Because the CAI issued the assertion, the IdP validates it under
{{validation}} in place of the base profile's check that the IdP
issued the subject token (Section 4.3.3 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}).

The client needs a registration or a resolvable client identity
at the target RAS ({{onward-id-jag}}).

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
assertion's `act` claim identifies the authenticated client as the actor
({{client-identity}}).

The client requests access to the target in this exchange. The assertion
omits `audience`, `resource`, `scope`, `authorization_details`, and
`requested_token_type` ({{assertion-claims}}).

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

The current actor MUST authenticate as an OAuth client with a credential
that resolves to its canonical actor identity, the (`iss`, `sub`) pair
the IdP holds for that client.

The IdP MUST derive the pair from its registration of the client or
its configuration of the client's credential issuer, independently of
the client authentication method. The IdP MUST NOT accept a
self-asserted mapping.

Unless the registration specifies another canonical actor identity,
`iss` is the IdP's issuer identifier and `sub` is the `client_id`.
For example, this default applies to a client registered without a
workload identity that authenticates with a client secret or mutual TLS.

The `iss` member identifies the actor's identity authority. That
authority determines issuer pairing independently of the credential
parameter ({{validation}}, {{security-trust-model}}). For {{RFC7523}}
client authentication, the IdP MUST authorize the client assertion's
issuer for the authenticated client. The IdP's configured mapping still
determines the actor identity ({{rationale-client-id}}).

The same mapping applies to both exchanges.

* In a root exchange, client authentication identifies the root actor.
  This document adds no proof-of-possession requirement
  ({{root-establishment}}).
* In a continuation exchange ({{request}}), the IdP MUST match the
  canonical actor identity to the assertion's `act` claim. It never
  compares `act` directly with an OAuth client identifier.

~~~
authenticated OAuth client
        |  authoritative mapping (IdP registration)
        v
canonical actor identity (iss, sub)
        ^
        |  equal
       act
~~~

The IdP MUST compare the actor's `iss` and `sub` as case-sensitive
strings without transformation or canonicalization ({{RFC7519}}).
The IdP MUST resolve the identity within the chain's tenant using a
registration for that tenant or one that applies to every tenant.

Without either registration, the request fails as an `act` mismatch
even if both strings match. Whether a resolved client is enabled for
the tenant is an authorization decision ({{continuation-authorization}}).
Recovery omits this decision ({{idempotent-retry}}).

The continuing client MUST prove possession of the key identified by
`cnf`. For `jkt`, the client sends a DPoP proof {{RFC9449}}. The IdP
MUST bind the onward ID-JAG to a key the client proves in the request.
The target RAS verifies the binding using {{RFC9449}}.

This version defines only DPoP confirmation. The request carries one
DPoP proof, so the assertion and the ID-JAG use the same key. The
client can authenticate with a separate credential. To rotate the key, the
client obtains an assertion bound to the new key.

Other confirmation methods could allow different keys. Support for
mutual-TLS confirmation {{RFC8705}} remains open ({{open-items}}).

### Request Validation {#validation}

For requests that qualify for recovery, the IdP applies only the
checks in {{idempotent-retry}}.

Otherwise, the IdP MUST reject the request unless all of the following
conditions hold. {{error-response}} specifies which error to return if
more than one condition fails.

1. Request parameters. The request includes each parameter required by
   {{request}}. No parameter defined there occurs more than once, except
   for `resource`. The `grant_type`, `requested_token_type`, and
   `subject_token_type` values are those specified in {{request}}. If
   present, `authorization_details` is a JSON array of objects. The
   request includes neither `actor_token` nor `actor_token_type`.

   The IdP evaluates the values of `audience`, `resource`, and `scope`
   and each object in `authorization_details` under the authorization
   rule ({{continuation-authorization}}).

2. Assertion well-formedness. The assertion meets the format and
   signature requirements in {{assertion-validation}}.

3. Issuer trust. The handle identifies a hop the IdP issued. The hop
   record supplies the tenant and the ID-JAG's `aud` value, a string
   or a one-element array identifying the accepting RAS.

   The `iss` claim identifies the accepting RAS or an issuer the tenant
   authorizes to attest to that RAS's hops. The IdP trusts the issuer and
   signing key for the hop's tenant and RAS ({{issuer-trust}}) and
   permits the issuer's pairing with the actor's identity authority
   for that tenant ({{client-identity}}).

4. Current actor and binding. The `act` claim conforms to
   {{assertion-claims}} and identifies the authenticated client's
   canonical actor identity in the chain's tenant ({{client-identity}}).
   A valid DPoP proof demonstrates possession of the `cnf` key
   ({{RFC9449}}). The IdP never accepts the assertion as a bearer token
   ({{RFC7800}}).

5. Freshness and replay. Allowing for clock skew, `iat` is not in the
   future, the assertion has not expired, and any `nbf` time has passed
   (Section 4.1.5 of {{RFC7519}}). The `exp` value follows `iat`. The
   assertion's lifetime does not exceed the maximum the IdP accepts
   ({{assertion-claims}}). The IdP has no reservation for the assertion's
   (`iss`, `jti`) pair ({{validation-replay}}).

   The IdP applies the same clock skew to `iat`, `exp`, `nbf`, and
   reservation retention ({{validation-replay}}). The skew SHOULD NOT
   exceed 60 seconds.

6. Chain state. The hop belongs to an active chain. Neither the hop nor
   any ancestor is revoked. After consecutive entries for the same actor
   are merged ({{onward-id-jag}}), the actor lineage is within the depth
   limit. The continuation is within the fan-out, rate, and hop-count
   limits ({{lifecycle-limits}}).

   A valid assertion from a CAI trusted for the hop's RAS attests to
   acceptance of the hop. No separate claim conveys acceptance
   ({{hop-activation}}).

7. Authorization. The actor may continue from this hop and the resulting
   grant is authorized ({{continuation-authorization}}).

#### Assertion Format and Signature {#assertion-validation}

Under the assertion well-formedness rule of {{validation}}, the IdP
checks that the assertion in `subject_token` satisfies all of the
following conditions.

* It is a signed JWT in JWS Compact Serialization. The `typ` header
  parameter is `oauth-identity-continuation+jwt`. The assertion is
  neither a JWE nor a nested JWT ({{names}}).
* Each required claim has exactly one value and no prohibited claim is
  present ({{assertion-claims}}).
* The `iss`, `aud`, `identity_continuation_handle`, and `jti` values are
  non-empty strings. The `aud` value exactly matches the IdP's issuer
  identifier.
* The `iat`, `exp`, and optional `nbf` values are NumericDate values.
* Both `act` and `cnf` are JSON objects. Neither contains a member
  prohibited for that claim by {{assertion-claims}}. The `jkt` member
  of `cnf` is present and is a base64url-encoded SHA-256 thumbprint.
* The `alg` value is on the IdP's allowlist and specifies neither
  `none` nor a symmetric algorithm ({{security-alg}}, {{RFC8725}}).
* The signature verifies with a key from the issuer's trusted
  configuration ({{issuer-trust}}). The IdP MAY use `kid` to select
  a configured key. It does not obtain the key from a `jku`, `x5u`, or
  embedded `jwk` header parameter.

#### Authorization of the Continuation {#continuation-authorization}

Under the authorization rule of {{validation}}, the IdP MUST issue an
ID-JAG only if both the chain authorization ({{chain-authorization}})
and current policy permit the actor to continue from the hop and permit
the entire grant, including defaults. The IdP MUST reject the request
if it cannot establish that authorization.

The IdP processes `audience`, `resource`, `scope`, and
`authorization_details` under Section 4.3.3 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}. For that processing,
the IdP applies both the chain authorization for the referenced hop
and current policy. Subject to both, the IdP can grant a subset of
the requested resources and scopes, select defaults, and modify,
filter, or omit authorization details.

The following conditions apply in the order listed.

* The client is enabled for the chain's tenant and the actor may
  continue from this hop.
* The `audience` identifies a RAS the IdP trusts.
* The requested audience is permitted.
* If `resource` is present, each value conforms to Section 2 of
  {{RFC8707}} and the IdP grants at least one requested resource. If
  `resource` is absent, the IdP does not require it. This condition also
  fails if the IdP rejects the request under the base profile because a
  `resource` value identifies a resource the RAS does not govern.
* The IdP can resolve the user's subject identifier and the actor's
  client identifier at the target RAS ({{onward-id-jag}}).
* If `scope` is present, it conforms to Section 3.3 of {{RFC6749}} and
  the IdP grants at least one requested scope. If the request omits
  both `scope` and `authorization_details`, a policy default scope exists
  (Section 3.3 of {{RFC6749}}).
* Each authorization detail conforms to its type definition and the
  IdP implements the semantics of that type (Sections 5 and 8 of
  {{RFC9396}}). This condition fails if the IdP refuses the request
  because of a disallowed detail (Section 6 of {{RFC9396}}). For a
  request with `authorization_details` and no `scope`, the IdP grants at
  least one detail derived from the request.
* Both the chain authorization and current policy permit each combination
  of granted resources, scopes, and authorization details.

The minimum grants for scopes and authorization details are specific to
this document. Allowing a request with `authorization_details` to omit
`scope` without a default lets an API use a single form of authorization
requirement, as Section 3.1 of {{RFC9396}} recommends.

Target or purpose hints reaching the CAI ({{assertion-preconditions}})
MUST NOT control the IdP's target decision. Propagated context MUST NOT
expand the authority permitted by the chain authorization and current
policy.

### Successful Response {#success-response}

The response follows the base ID-JAG profile (Section 4.3.4 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}): the IdP returns the
ID-JAG in `access_token` and sets `token_type` to `N_A` (not applicable;
Section 2.2.1 of {{RFC8693}}).

The IdP MUST NOT include a `refresh_token`. A renewable credential
could let the workload obtain further grants without fresh CAI
attestation or start a new chain anchored to the refresh token's grant.
Either would bypass the hop's revocation dependencies.

Section 4.3.4 of {{I-D.ietf-oauth-identity-assertion-authz-grant}}
specifies when the IdP reports the access granted.

* The response includes `scope` if the granted scope differs from the
  request, including when the IdP applies a default to an omitted `scope`.
* The response includes the granted `authorization_details` if the IdP
  modified, filtered, or omitted any requested detail.

If the request includes `authorization_details` and the IdP grants no
authorization detail, this document requires the response to include
`authorization_details` with the value `[]`. In this case the ID-JAG
can omit the claim.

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

The `identity_continuation_handle` claim appears inside the ID-JAG
({{chain-id}}). There is no separate handle parameter. A
continuation-aware RAS binds the handle at redemption
({{ras-processing}}). The CAI obtains it from RAS state or a carrier
within the domain ({{handle-propagation}}).

The IdP determines chain lifetime ({{lifecycle}}). The response has no
chain-expiry parameter. Deployments can convey advance notice through
task or authorization state, an optional ID-JAG claim, or a management
API.

### Onward ID-JAG Construction {#onward-id-jag}

The onward ID-JAG follows the base profile
{{I-D.ietf-oauth-identity-assertion-authz-grant}} with the extensions
below. The `sub` claim is the IdP's subject identifier for the target
audience. The IdP can include `aud_sub` if the target uses a different
subject namespace (Sections 3.1 and 5.2 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}).

A multi-tenant IdP MUST set `tenant` to the user's tenant recorded in
the chain authorization ({{chain-authorization}}). The base profile
takes this value from the subject token. The Identity Continuation
Assertion defines no `tenant` claim.

The IdP and the target RAS can use different tenant identifiers
(`tenant` and `aud_tenant`) for the same organization. The IdP selects
the target tenant and its identifiers as specified in Sections 6.2 and 6.4 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}.

The onward ID-JAG carries `cnf`. To redeem it, the client uses the
DPoP-bound JWT grant (`urn:ietf:params:oauth:grant-type:jwt-dpop`)
and a DPoP proof of the bound key ({{I-D.parecki-oauth-jwt-dpop-grant}},
Section 9.11.1.2.1 of {{I-D.ietf-oauth-identity-assertion-authz-grant}}).

* A RAS that does not implement continuation can accept this grant
  and may issue a bearer access token under the base profile.
* A continuation-aware RAS follows the binding requirements in
  {{ras-processing}} even if no further continuation occurs.

Where the recorded root authentication context contains `auth_time`, `acr`, or
`amr`, the IdP MUST include them in the onward ID-JAG unchanged. Continuation
MUST NOT extend or strengthen the authentication context, for example by
raising `acr` or adding `amr` beyond the user's root authentication.

The following rules govern the `act` claim.

* The IdP MUST derive the lineage from the presented hop's ancestry
  to the root, excluding sibling branches. Each parent reference is
  immutable. Storage and traversal methods are implementation-specific.
* The IdP places the authenticated current actor at the head of that
  lineage. The authenticated root client remains its origin even if
  the root ID-JAG omits `act` ({{root-actor}}). The IdP never copies
  lineage from the assertion.
* Consecutive entries with the same canonical `iss` and `sub`
  ({{client-identity}}) merge into one entry. The hop records remain.
* Policy MAY limit the depth disclosed to the target. This does not
  change the actor-lineage depth limit the IdP enforces
  (the chain-state rule of {{validation}}).

Because policy can limit disclosure, a RAS MUST NOT infer from the
absence of a nested `act` that no earlier actor exists. Only the IdP's
hop records provide the authoritative history.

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

Except for the HTTP 503 response below, the IdP follows Section 5.2
of {{RFC6749}} and Section 2.2.2 of {{RFC8693}}. For an invalid or
unacceptable subject token, {{RFC8693}} specifies `invalid_request`
and permits other appropriate codes. The IdP uses `invalid_request`
unless this document specifies a more specific error.

If client authentication fails, the IdP MUST return `invalid_client`.
Otherwise, if reservation, hop, or limit state is temporarily unavailable,
the IdP MUST reject the request with HTTP status code 503 (Service
Unavailable) and MAY include a `Retry-After` header field (Section 15.6.4
of {{RFC9110}}).

For other failures outside recovery, the IdP MUST return the first
applicable error in the following order.

1. If the client is not permitted to use the Token Exchange grant type,
   the error is `unauthorized_client`.
2. Otherwise, the error is that of the first failed condition in
   {{validation}}. The order listed determines precedence both among
   the rules and within each rule. This includes the conditions in
   {{assertion-validation}} for assertion well-formedness and in
   {{continuation-authorization}} for authorization.

This order withholds chain-state errors until the IdP authenticates
the actor and verifies possession of the `cnf` key. An unknown handle
fails the issuer-trust rule because the IdP cannot identify the hop's
RAS and tenant. An unverified assertion never determines the response.

For recovery, the order in {{idempotent-retry}} applies.

The IdP MUST return `invalid_continuation` ({{iana}}) if the first
check to fail establishes that the handle identifies an issued hop
that is permanently unusable. The chain-state rule of {{validation}}
detects this failure in the following cases ({{lifecycle-ending}}).

* The chain has expired or ended.
* The hop or an ancestor has been revoked.
* The tenant has withdrawn permission to continue the chain.

The IdP MUST NOT return `invalid_continuation` in any other case.

For other failures, the IdP MUST use the following error codes.

`invalid_client`:
: Client authentication failed (Section 5.2 of {{RFC6749}}).

`invalid_request`:
: The request fails the request-parameter rule of {{validation}}, for
  example by including `actor_token` or `actor_token_type`, or the
  token is malformed, inconsistent, or otherwise unacceptable.

  Outside recovery, this includes the following failures.

  * The assertion fails the well-formedness or issuer-trust rule.
    An unknown handle fails issuer trust.
  * The `act` claim does not match the authenticated client's canonical
    actor identity. This includes a client with no applicable
    registration in the chain's tenant ({{client-identity}}).
  * The assertion has expired, is not yet valid, exceeds the maximum
    lifetime, or is already reserved.

  During recovery, `invalid_request` also applies if the grant has expired,
  the requester's canonical actor identity cannot be resolved in the chain's
  tenant, or the request does not match the reservation's fingerprint
  ({{idempotent-retry}}). Other failed recovery checks return their own
  errors, such as `invalid_client`, `invalid_dpop_proof`, or
  `invalid_continuation`.

`invalid_dpop_proof`:
: The DPoP proof is missing or invalid (Sections 4.3 and 5 of {{RFC9449}}).
  This document also assigns this code to a valid proof whose key does
  not match the assertion's `cnf` claim. A `cnf` claim that fails
  {{assertion-validation}} results in `invalid_request`. For a nonce
  failure alone, see `use_dpop_nonce` below.

`unauthorized_client`:
: The authenticated client is not permitted to use the Token Exchange
  grant type (Section 5.2 of {{RFC6749}}). Any restriction on whether the
  actor may continue, from one hop or from every hop, is evaluated under
  {{continuation-authorization}}.

`invalid_grant`:
: The continuation would exceed a limit on actor-lineage depth, fan-out,
  hop count, or rate ({{lifecycle-limits}}).

`invalid_target`:
: One of the following conditions holds
  (Sections 4.3.3 and 4.3.4.3 of
  {{I-D.ietf-oauth-identity-assertion-authz-grant}}).

  * The `audience` does not identify a RAS the IdP trusts.
  * A `resource` value is malformed (Section 2 of {{RFC8707}}).
  * The IdP rejects the request because a `resource` value identifies a
    resource the RAS does not govern.
  * The IdP would grant none of the requested resources.
  * The IdP requires `resource` and the client omitted it.

`access_denied`:
: The chain authorization or current policy denies this actor permission
  to continue from the hop or denies the requested `audience` (Section
  4.3.4.3 of {{I-D.ietf-oauth-identity-assertion-authz-grant}}). Other
  actors may still have permission. This document also uses this code
  if the IdP cannot resolve the user's subject identifier or the actor's
  client identifier at the target.

`invalid_scope`:
: The requested scope is malformed (Section 3.3 of {{RFC6749}}), or the IdP
  would grant none of the requested scopes under the chain authorization and
  current policy. This code also applies if the client omitted both `scope`
  and `authorization_details` and no policy default exists (Section 3.3 of
  {{RFC6749}}). It also applies if the granted values are not permitted in
  combination, unless the request carries `authorization_details` but no
  `scope`.

`invalid_authorization_details`:
: A detail does not conform to its type definition, the IdP does not
  implement the type's semantics (Sections 5 and 8 of {{RFC9396}}), or
  the IdP refuses a detail disallowed under the chain authorization
  and current policy (Section 6 of {{RFC9396}}).

  This code also applies if the client supplied `authorization_details`
  without `scope` and either the IdP would grant no detail derived from the
  request or the granted values are not permitted in combination.

`use_dpop_nonce`:
: The DPoP proof is the first failed validation or recovery check, its key
  matches `cnf`, and its only defect is a missing required nonce or a nonce
  mismatch. The IdP returns this error in place of `invalid_dpop_proof`.
  DPoP nonce processing otherwise applies unchanged from Section 8 of
  {{RFC9449}}.

### Replay Prevention {#validation-replay}

The IdP MUST issue at most one grant per assertion, even if requests
arrive concurrently, by atomically reserving the assertion's (`iss`, `jti`)
pair after validation succeeds and before issuing the grant. Only the
first request can acquire the reservation. Failed validation neither
creates a reservation nor modifies an existing one.

The IdP MUST retain the reservation through `exp` plus the permitted
clock skew ({{validation}}). The reservation MUST be visible to every
IdP instance that accepts assertions from the issuer. An instance that
cannot access it rejects the request ({{error-response}}).

Including `iss` in the key lets different issuers in one tenant use
the same `jti`. An IdP without idempotent retry need only retain the
reserved pairs. Outside recovery, presenting a reserved assertion again
fails the replay condition of {{validation}}.

Single use limits each assertion to one grant. It does not establish
RAS acceptance or the freshness of the CAI's evidence. With a live
check, the CAI stops issuing assertions when the authorization lapses.
With self-contained evidence, the CAI can continue issuing assertions
until the RAS token expires ({{assertion-preconditions}}, {{security-pop}}).

#### Idempotent Retry {#idempotent-retry}

An IdP MAY offer idempotent retry by binding the reservation to a
fingerprint of the first authorized request and recording its state as
RESERVED, ISSUED, or FAILED. These reservation states are distinct from
hop issuance and acceptance ({{hop-activation}}). Their representation
is implementation-specific.

An IdP that offers idempotent retry processes a request as recovery if,
within its retry window, the SHA-256 hash of the request's `subject_token`
matches the hash in the fingerprint of an ISSUED reservation.
Recovery creates no new continuation. The checks below still apply,
including comparison of the entire fingerprint. All other requests
follow {{validation}}.

The fingerprint MUST cover all of the following.

* The exact `audience` string.
* The `resource` values as an order-independent set.
* The `scope` values as an order-independent set.
* The exact `authorization_details` JSON after form decoding. A
  different serialization constitutes a different request.
* The `iss` and `sub` of the authenticated client's canonical actor
  identity.
* The confirmation key in `cnf` (its `jkt` thumbprint in this version).
* A SHA-256 hash of the exact `subject_token` after form decoding.
  This binds the fingerprint to the assertion and its handle.

In addition to the retention required by {{validation-replay}}, an
IdP offering idempotent retry MUST retain the ISSUED reservation, its
fingerprint, and its result for a retry window it defines. The IdP MAY
advertise or document that window.

Recovery can succeed only within the retry window and before the
issued grant expires. It can succeed after the assertion expires.

For recovery, the IdP MUST verify the following conditions in order.

1. The requesting client authenticates successfully.
2. The issued grant has not expired.
3. The request satisfies the request-parameter rule of {{validation}}.
4. The requester's canonical actor identity resolves within the chain's
   tenant ({{client-identity}}).
5. The request matches the fingerprint, including that identity.
6. The DPoP proof demonstrates possession of the `cnf` key.
7. Neither the presented hop nor any ancestor is revoked. The chain
   has not ended, including through anchor expiry or withdrawal of
   permission to continue ({{lifecycle-ending}}).

If these checks succeed, the IdP MUST return the grant unchanged.
Otherwise, it MUST reject the request under {{error-response}}.
The IdP never extends or reissues the grant. If the response includes
`expires_in`, it gives the grant's remaining lifetime. After the grant
expires, the client obtains a fresh assertion.

Recovery applies no other validation or policy checks. Changes to issuer
trust or to actor or target authorization do not prevent recovery. This
includes changes to the client's enablement for the chain's tenant and to
its permission to use the grant type.

Recovery adds no hop and consumes no fan-out, hop-count, or rate
budget. Deployments can throttle repeated requests.

While the first presentation is pending (RESERVED), a second
presentation fails the replay check ({{validation}}). The client can
retry once the first presentation completes ({{client-recovery}}).

A reservation that has not reached ISSUED before `exp` plus the
permitted clock skew becomes FAILED. This state is final. Subsequent
presentations fail the freshness and replay rule of {{validation}},
and the client obtains a fresh assertion.

Application idempotency is outside the scope of this document.
{{implementation}} gives implementation guidance. Discovery of retry
support remains open ({{open-items}}).

### Client Error Handling {#client-recovery}

An `invalid_continuation` error indicates that the hop identified by the
continuation handle is permanently unusable ({{error-response}}). If the
chain has ended, continuing requires a new root exchange that current
policy authorizes and that resolves to an active anchor
({{root-establishment}}). A new chain does not reactivate old handles.

A continuing client without its own subject token that resolves to an
anchor for the user ({{lifecycle-anchors}}) depends on the root client
to establish the new chain. How the root client learns of the failure
is deployment-specific.

Other errors apply to the request and do not establish that the hop is
permanently unusable.

The `invalid_grant` error does not identify which limit the request
exceeded.

* For a rate limit, the client can retry after the policy-defined window.
* Other limits require a different request unless policy changes.
  For example, a request that merges consecutive entries for the same
  actor can succeed where adding an actor would exceed the depth limit.
* If the client cannot identify the limit, it can retry with increasing
  delays for a bounded number of attempts.

After `invalid_grant`, the client can reuse the assertion only until it
expires. The CAI issues a fresh assertion only if the conditions in
{{assertion-preconditions}} still hold.

After a lost response, the client MAY retry the same assertion if the
IdP offers idempotent retry ({{idempotent-retry}}), or obtain a fresh
assertion.

* To recover the original grant, the client preserves the request
  fingerprint, authenticates again, and generates a fresh DPoP proof
  with the same key.
* A fresh assertion can yield an equivalent grant and a sibling hop
  without adding authority. Expired acceptance evidence can prevent
  issuance. Shared fan-out or hop-count limits can prevent the exchange
  ({{lifecycle-limits}}).

A retry can return `invalid_request` for a fingerprint mismatch, a
RESERVED or FAILED reservation, lack of retry support, or expiry of
the retry window or grant ({{validation}}, {{idempotent-retry}}).
The response does not distinguish these cases.

Resending the original request can still succeed if the first
presentation was pending or the failed retry differed from the
original. The client can also obtain a fresh assertion. For a malformed
request or a prohibited parameter, the client corrects or abandons the
request.

# Chain Lifetime and Revocation {#lifecycle}

A chain is active only while its anchor and chain authorization remain
valid. A session-anchored chain ends with the session. A chain anchored
to a refresh token's grant can support an unattended agent after logout
({{example-background}}). Both have the same revocation rules and limits.

Credential and chain lifetimes are independent.

| Lifetime | Effect of Expiration |
|---|---|
| Identity Continuation Assertion | The IdP rejects the assertion outside recovery. Recovery of a grant already issued for it follows {{idempotent-retry}}. |
| ID-JAG | The client can no longer redeem the grant at the target RAS. |
| Access token | The client can no longer use that token at the resource. |
| Chain | The IdP rejects new continuations from every hop in the chain. |

The IdP checks current policy at each continuation and rejects the
request if it cannot establish authorization ({{validation}}). Revoking
a hop blocks continuation from that hop and its descendants at the next
attempt. With offline attenuation, a token can remain usable until it
expires without another check by the issuing authority
({{decision-rule}}).

Revocation leaves issued ID-JAGs and access tokens valid until they
expire. A client can redeem an ID-JAG just before expiry, so access can
persist for the remaining redemption window plus the access token
lifetime. The RAS sets that lifetime independently of this document.
An access token cannot extend the chain. A refresh token can extend
access further, though the base profile recommends against issuing one.

## Anchors {#lifecycle-anchors}

The IdP resolves the root subject token to a lifecycle anchor
({{root-establishment}}).

* The `sid` claim of an ID Token {{OIDC.FrontChannelLogout}} or a SAML
  `SessionIndex` {{SAML2.Core}} resolves to an active IdP session for
  that user and client.
* A refresh token's OAuth grant can serve as a lifecycle anchor.

The IdP MUST NOT root a chain from an unresolved anchor or an access
token. Authority that does not derive from a user is outside the scope
of this document. The identifiers `sid` and `SessionIndex` serve only
for resolution and MUST NOT appear in assertions or chain context.

Support for grant anchors is OPTIONAL. Session anchors alone suffice.
Without grant anchors, the IdP processes a refresh-token subject under
the base profile and omits the continuation handle from any otherwise
authorized ID-JAG ({{chain-establishment}}). Refresh token rotation
does not affect the grant anchor.

## Ending a Chain {#lifecycle-ending}

A chain MUST NOT outlive its anchor ({{lifecycle-anchors}}). It ends
when any of the following occurs.

* The session that anchors the chain terminates.
* The grant that anchors the chain expires or is revoked.
* Tenant policy withdraws permission to continue the chain.

Logout ends a session-anchored chain. Only a grant-anchored chain can
outlive logout. An authorization with its own lifetime, such as a
refresh token's grant, is a grant anchor even if the session produced it.

The IdP enforces the following rules.

* It MUST bound chain lifetime by the chain authorization.
* It MUST support administrative revocation of an entire chain and MAY
  revoke an individual hop's subtree.
* It MUST reject continuation on a revoked, expired, or ended chain.

The IdP ends the chain when it observes policy withdrawal, through a
policy event or at the next continuation attempt. Restoring permission
cannot revive the chain. Its handles remain permanently unusable
({{error-response}}), so continuation requires a new chain.

Ending a chain blocks new continuations and recovery ({{idempotent-retry}}).
Redemption is a separate operation, so an issued ID-JAG remains redeemable
until it expires.

Withdrawal at a RAS has narrower effects.

* The CAI stops issuing assertions when it observes withdrawal.
  Self-contained acceptance evidence may remain usable until it expires
  ({{assertion-preconditions}}).
* Outside recovery, the IdP checks existing assertions against current
  chain state, trust, and authorization ({{validation}}). Recovery
  applies only the checks in {{idempotent-retry}}.
* Withdrawal does not revoke descendants accepted at other RASes.
  Stopping continuation from those hops requires IdP revocation of the
  chain or the affected subtree.

Each deployment determines how users and administrators review and
revoke chains at the IdP. {{GRANT-MGMT}} describes OAuth grant
management for this purpose.

## Limits {#lifecycle-limits}

Each limit applies to a hop, a chain, or a branch.

| Limit | Count | Applies to |
|---|---|---|
| Fan-out | Child hops of the presented hop | One hop |
| Hop count | All hops across all branches | One chain |
| Rate | New continuations issued in a policy-defined window | One chain |
| Actor-lineage depth | Actor entries after merging | One branch |

The rate limit counts only successful issuances. The IdP measures
actor-lineage depth after merging consecutive entries for the same
actor and before limiting disclosure to the target ({{onward-id-jag}}).

Tenant policy can set a shared hop-count or rate limit across all chains
rooted in the same chain authorization. A retried root exchange
({{root-establishment}}) MUST NOT evade that limit. Revoking the chain
authorization affects every chain rooted in it.

The IdP MUST enforce a finite hop-count limit on every chain, using
the tenant's configured value or the IdP's default. This prevents a
workload continuing as itself from extending a chain indefinitely.
Fan-out and rate limits are optional tenant controls. Whether this
document should specify a default remains open ({{open-items}}).

The IdP MUST enforce all applicable limits, including shared limits,
so even concurrent continuations cannot exceed them. The IdP enforces
the limits and reserves the assertion ({{validation-replay}}) as a
single outcome. A request rejected because it would exceed a limit
leaves no reservation.

# Authorization Server Metadata and Trust Configuration {#metadata}

Metadata describes the capabilities of the IdP and RAS. The IdP
configures which CAIs and actor identity authorities it trusts.

## IdP Authorization Server Metadata {#metadata-idp}

An IdP that supports this specification SHOULD advertise support with
the following authorization server metadata parameter {{RFC8414}}.

`identity_continuation_supported`:
: OPTIONAL. Boolean, default `false`. Indicates whether the IdP accepts
  the `urn:ietf:params:oauth:token-type:identity-continuation` subject
  token type and issues continuation-capable ID-JAGs. This flag adds
  only the continuation capability. An IdP that sets it also lists the
  ID-JAG token type `urn:ietf:params:oauth:token-type:id-jag` in
  `identity_chaining_requested_token_types_supported`
  ({{I-D.ietf-oauth-identity-chaining}}).

## Resource Authorization Server Metadata {#metadata-ras}

A RAS that binds the `identity_continuation_handle` claim to
authorization state MUST list
`urn:ietf:params:oauth:grant-profile:id-jag-continuation` in its
`authorization_grant_profiles_supported` metadata parameter
{{I-D.ietf-oauth-identity-assertion-authz-grant}}. This profile indicates
that the RAS recognizes continuation-capable ID-JAGs and binds their
handles ({{ras-processing}}). The base profile alone indicates ordinary
grant processing without handle binding. Advertising the continuation
profile does not identify the CAI ({{assertion-token-exchange}}).

A RAS advertising `urn:ietf:params:oauth:grant-profile:id-jag-continuation`
MUST also advertise the base `urn:ietf:params:oauth:grant-profile:id-jag`
profile and the `urn:ietf:params:oauth:grant-type:jwt-bearer` grant type
on which ID-JAG depends
({{I-D.ietf-oauth-identity-assertion-authz-grant}}). It MUST also
advertise `urn:ietf:params:oauth:grant-type:jwt-dpop` because every
onward ID-JAG it redeems carries the `cnf` claim ({{onward-id-jag}}).

## Issuer Trust Configuration {#issuer-trust}

The IdP MUST authorize pairings of CAIs and actor identity authorities
per tenant. Trusting each separately is insufficient
({{security-trust-model}}). The IdP MUST scope CAI trust by issuer,
keys, tenant, and the RAS whose hops the CAI attests. The IdP MUST
determine the tenant from authenticated material and never from
requester-supplied input.

If the CAI uses the issuer identifier of an OAuth authorization server,
the IdP obtains the CAI's signing keys from the `jwks_uri` in that
server's metadata ({{RFC8414}}). For CAIs without such a `jwks_uri`,
the IdP uses authenticated configuration. The IdP MUST refresh remotely
obtained keys under a bounded cache policy. Once the refresh takes
effect, a key removed from the JWK Set can no longer validate assertions.

The IdP uses current issuer and key configuration even for existing
chains. After removing a CAI or revoking its keys, the IdP rejects
new continuations based on that CAI's assertions under the issuer-trust
rule of {{validation}}. Recovery follows {{idempotent-retry}}.

Deployments grant and withdraw CAI trust through IdP configuration.

# Implementation Considerations {#implementation}

This section is non-normative.

In {{protocol-overview}}, ToolGateway makes three token requests for
its first wiki call. While it can reuse the access token, subsequent
calls require no exchange ({{token-reuse}}).

## Deployment Topologies {#deployment-topologies}

First determine which RAS accepted the ID-JAG and which CAI can attest
to that acceptance. The RAS's continuation grant profile advertises
handle binding. It does not identify the CAI ({{metadata-ras}}).

Co-located RAS and CAI:
: The RAS looks up its own binding and issues the assertion. The
  client can use the RAS's token endpoint if it supports assertion
  issuance by Token Exchange ({{example-gateway}}). This arrangement
  reduces configuration when one operator runs the domain.

Separate CAI:
: The client uses local configuration to locate the CAI. The CAI needs
  the handle and evidence that the RAS accepted the grant and that
  the authorization remains active and eligible ({{separate-cai}}).
  This arrangement can suit a shared RAS, a gateway operator that
  runs only the resource server, or a deployment that isolates signing
  keys and audit logs.

Both deployments use the same assertion, issuance checks, and number
of client exchanges. A Transaction Token is one option for conveying
the handle to a separate CAI ({{example}}).

A signed JWT access token {{RFC9068}} can carry the handle but reflects
state at issuance. A CAI relying on it alone can miss a later withdrawal
({{lifecycle-ending}}). For an opaque token, the introspection response
can carry the handle ({{handle-propagation}}). Token activity alone
does not establish continuation eligibility.

## Client Registration and Provisioning {#implementation-provisioning}

{{example-gateway-provisioning}} illustrates the following configuration
for a gateway that uses Token Exchange to obtain an assertion.

* At the CAI, associate the gateway's client registration with the
  protected resource it operates.
* At the IdP, register the gateway and configure its actor identity.
  Authorize the CAI and its signing keys for the accepting RAS and
  tenant. Permit the pairing of the CAI with the actor's identity
  authority for that tenant ({{issuer-trust}}).
* At the target RAS, register the gateway for DPoP-bound ID-JAG
  redemption. The IdP needs to resolve the gateway's client identifier
  at that RAS ({{onward-id-jag}}).

If the incoming access token is DPoP-bound, the gateway verifies the
caller's proof. For each token request, the gateway signs a fresh proof
with its own DPoP key ({{security-pop}}).

The gateway can use the issuer identifier returned by the CAI to locate
the IdP without parsing the assertion. {{assertion-response}} specifies
the trust and metadata checks.

## Access Token Reuse {#token-reuse}

Continuation is per authorization context, not per call. The client
can reuse an access token while it remains valid and covers
the requested access for the same user, tenant, actor, key, and source
hop. A sibling hop can have the same user and target. Reusing its
token would associate the call with the wrong branch for lineage and
revocation.

Once the onward ID-JAG expires, replacing the access token requires
a fresh assertion and another continuation unless the target RAS
issued a refresh token ({{lifecycle}}). Each new continuation depends
on IdP availability ({{decision-rule}}) and successful checks at both
the CAI and the IdP ({{assertion-preconditions}}, {{validation}}).

## Server State {#implementation-state}

* The IdP retains hop records for the chain's lifetime. It can defer
  building the tree until the first continuation if the handle still
  resolves to the same root and chain authorization. Caching ancestry
  can speed up lineage and revocation checks.
* Replay reservations apply even if the IdP defers building the tree
  ({{validation-replay}}). Recovery also requires the issued grant and
  request fingerprint ({{idempotent-retry}}).
* The IdP can derive handles with a keyed one-way function if they
  remain unlinkable and satisfy {{chain-id}}.
* The RAS can commit the handle binding and access token in one local
  transaction or revoke the token if the binding fails ({{ras-processing}}).
* For audit, the CAI can log issuance and limit enforcement, the IdP
  can correlate chain events, and each RAS can log its local subject.

Consecutive continuations by the same actor add hops without increasing
actor-lineage depth ({{lifecycle-limits}}). Recovering an issued grant
adds no hop and consumes no budget ({{idempotent-retry}}).

## Deployment Tests {#deployment-tests}

Before deployment, test the following cases.

* Concurrent redemption of one ID-JAG.
* A crash between issuing an ID-JAG and recording its hop.
* A policy change between continuations.
* A credential from the wrong tenant.
* Local revocation after assertion issuance.

# Security Considerations {#security}

This document assumes TLS, correct subject mapping and authorization
by the IdP, and the OAuth guidance in {{RFC9700}}. It considers the
following threats.

* An attacker captures an assertion or access token.
* A workload is compromised or misdirected.
* An attacker holds only a handle.
* An actor identity authority is rogue or trusted too broadly.
* A RAS or CAI is compromised.
* An actor forges lineage.
* An attacker substitutes token types, algorithms, or keys.

{{privacy}} covers correlation and disclosure.

## Sender Constraint and Proof of Possession {#security-pop}

When a caller redeems an ID-JAG bound to a DPoP key (`jkt`) at a
continuation-aware RAS, the key changes at the workload boundary.

1. The caller proves possession of the ID-JAG's key at the RAS. The
   RAS binds the access token to that key ({{ras-processing}}). The
   workload verifies the caller's DPoP proof on the API call
   ({{RFC9449}}).
2. The workload authenticates to the CAI and proves possession of its
   own key. The CAI binds the assertion to that key without comparing
   it to the caller's key. The access token belongs to the caller and
   the assertion to the workload ({{assertion-client-auth}}).
3. At the IdP, the workload authenticates as the actor in the `act`
   claim and proves possession of the key in the `cnf` claim
   ({{validation}}). The IdP binds the onward ID-JAG to that key.
   A stolen assertion alone satisfies neither check. An attacker with
   the actor's client credential still needs the `cnf` key.

A RAS that does not implement this specification sets its own token
binding policy under the base profile ({{onward-id-jag}}).

For forwarded requests and scheduled tasks, the CAI checks that the
authenticated workload received the context or was assigned the task
({{assertion-preconditions}}). The workload still proves possession of
its own key.

A RAS can issue a bearer access token if the root ID-JAG omits `cnf`
or is bound to a certificate. The base profile does not require a
certificate-bound access token in the latter case (Section 9.11.2 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}).

An attacker can use a stolen bearer token to induce an honest workload
to continue. The workload's proof succeeds because it is the
legitimate actor. Access can reach any target the chain authorization
and current policy permit, even beyond the root token's audience.
Binding the incoming token to the caller's key prevents this use of a
stolen token alone.

Replay of a captured assertion is possible only at the IdP continuation
exchange and requires actor authentication and proof of possession of
the actor's key. An unexpired assertion may remain usable after the CAI
would refuse to issue another.

Without a single-use rule, an actor whose RAS authorization had lapsed
could reuse a consumed assertion until expiry for any target the chain
authorization and current policy permit. Single use limits that exposure
to one grant. Optional recovery returns the same grant
({{validation-replay}}).

## Authorization Enforcement {#security-authorization}

The IdP evaluates the chain's own authorization even if the user or
actor could obtain access under another ({{chain-authorization}}).
Neither RAS acceptance nor CAI attestation authorizes onward access.
The CAI checks any offline attenuation segment
({{assertion-preconditions}}).

Broad permissions increase the damage a compromised workload can cause.

* If the chain authorization fixes the permitted targets, adding a
  service to tenant policy cannot expand that list.
* If it leaves targets to current policy, adding the service can expand
  access for every active chain under that authorization.

The same distinction applies to actors ({{validation}}).

A substituted handle could continue the wrong user's chain. The CAI
checks the handle against the RAS authorization for the workload's
request ({{assertion-preconditions}}). For scheduled runs, the CAI
derives the handle from active task state. Accepting a handle from the
scheduler would bypass that check ({{handle-propagation}}).

The CAI issues assertions only for actors it has authority to associate
with the accepted authorization ({{assertion-issuance}}). Possession of
a handle alone cannot bypass RAS acceptance.

Copying root authentication context unchanged prevents an actor from raising
`acr` or `amr` to bypass a target's step-up requirements ({{onward-id-jag}}).
A grant-anchored chain can outlive the user's session ({{lifecycle-anchors}}),
so targets relying on those claims should also check `auth_time`.

## Trust in Actor Identity Authorities {#security-actor-issuers}

A rogue identity authority or one trusted too broadly could name an
actor in another domain or tenant, letting a workload authenticate to
the IdP as that actor. The IdP determines which authority can name
each actor from client registrations or trusted credential issuer
configuration ({{client-identity}}).

## Conjunctive Trust and Issuer Pairing {#security-trust-model}

Two issuers trusted for the same tenant may serve different domains.
The IdP checks that the CAI can attest hops for the accepting RAS and
that the tenant permits the pairing of the CAI and the actor's identity
authority ({{issuer-trust}}).

The IdP also authenticates the actor, verifies proof of possession, and
checks authorization ({{validation}}). Continuation requires all of these
checks, and no one of them suffices alone. CAI attestation and actor
authentication are independent, and neither substitutes for the other.

## Topology and Trust {#security-topology}

Even when the RAS acts as CAI, its issuer identifier alone establishes no
trust in its keys or issuer pairings. A separate CAI can isolate signing
keys, but the IdP still receives only one attestation.

A workload can exchange the access token or Transaction Token it
already holds for the call ({{assertion-token-exchange}}). The
exchange adds the CAI's attestation, subject to policy and the
acceptance check.

Chain authorization and current policy bound the effects of compromise
in either topology.

* A compromised RAS can fabricate acceptance even with a separate CAI,
  since that CAI treats RAS acceptance state as authoritative.
* A compromised separate CAI can attest a hop the RAS refused.

{{lifecycle-ending}} covers delays in observing RAS withdrawal.

## Actor Chain Integrity {#security-actor-chain}

An actor could try to hide itself, impersonate a prior actor, or fabricate
a delegation. The IdP prevents this by matching the assertion's sole actor
to the authenticated client and deriving lineage from its own hop records
({{validation}}, {{onward-id-jag}}).

The IdP may limit the actor lineage it discloses in `act`. The claim
also excludes offline segments the IdP does not observe. It cannot
support a rule such as "deny if an actor ever participated." The IdP's
hop records are authoritative.

## Token, Type, and Algorithm Confusion {#security-alg}

The checks in {{assertion-validation}} address three attacks.

* The required `typ` value prevents token substitution: the IdP does not
  accept another JWT, such as an ID-JAG, as an assertion.
* The signature algorithm allowlist prevents algorithm downgrade by
  excluding `none` and symmetric algorithms.
* The IdP prevents key substitution by taking keys only from the issuer's
  trusted configuration, never from a `jku`, `x5u`, or embedded `jwk` header
  parameter, so an attacker cannot select a key it controls.

# Privacy Considerations {#privacy}

The ID-JAG client, accepting RAS, CAI, continuing client, and IdP see
the handle. Propagation also exposes it to carrier recipients, including
the audiences of an access token carrying it ({{handle-propagation}}).

Each hop has a distinct opaque handle, so handles provide no common
user identifier across RASes. Parties that see the same handle can
link their observations, and the IdP sees the entire chain. Even with
different handles, similar timing and matching actors in the `act`
claim can reveal a shared transaction.

The onward ID-JAG's `act` claim directly identifies prior actors to
the accepting RAS. Policy can limit how many it sees ({{onward-id-jag}}).

# IANA Considerations {#iana}

{{I-D.ietf-oauth-identity-assertion-authz-grant}} registers the token
type URI `urn:ietf:params:oauth:token-type:id-jag`.

{{I-D.ietf-oauth-identity-assertion-authz-grant}} also defines and
registers the `authorization_grant_profiles_supported` metadata
parameter and its base `urn:ietf:params:oauth:grant-profile:id-jag`
value. This document registers only the additional
`urn:ietf:params:oauth:grant-profile:id-jag-continuation` value for
that parameter.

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

Each continuation requires an available IdP to resolve the user's
subject at the target and check current authorization and chain state
({{validation}}).

If the target accepts the existing subject and issuer, a service can narrow
and forward a credential without contacting the IdP. This is offline
attenuation ({{I-D.li-oauth-delegated-authorization}}). Deployments can use
it within a domain and return to the IdP when crossing domains.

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

The assertion omits the user subject. The IdP resolves it for the
target and returns an ID-JAG so the target can use its existing
redemption interface. Resolving a reference at the target would add
processing there. That approach and a direct recipient-bound credential
remain open alternatives ({{open-items}}).

Asymmetric signing avoids sharing secrets between CAIs and IdPs.
A single compact JWS format simplifies parsing ({{names}}). TLS
protects transport. This document does not conceal assertion contents
from the workload that carries it.

## Per-Hop Handles {#rationale-handles}

A distinct handle for each hop lets the IdP trace its ancestry and
revoke one branch without affecting siblings in the same chain
({{chain-id}}, {{lifecycle-ending}}). The handle reveals neither the
user nor the ancestry, though observers can correlate its uses
({{privacy}}).

## Actor Identity and Target Client Identity {#rationale-client-id}

In {{RFC8693}}, the `act` claim normally records a delegation by naming
the party acting for the token's subject. In an Identity Continuation
Assertion, it identifies the authenticated actor associated with the
accepted authorization context. The IdP evaluates that actor's
continuation request ({{assertion-claims}}, {{validation}}). The claim
asserts no downstream authority.

Section 9.10 of {{I-D.ietf-oauth-identity-assertion-authz-grant}}
distinguishes client authentication from actor identification. This document
applies that distinction as follows:

* At the root exchange, the authenticated client is the root actor
  ({{root-actor}}).
* Regardless of the authentication method, the IdP derives the client's
  canonical actor identity from the client registration or credential
  issuer configuration ({{client-identity}}).
* At each continuation, the IdP verifies that this identity matches the
  actor the CAI names in the assertion's `act` claim ({{validation}}).

A workload can have different client identifiers at different RASes.
The canonical identity in `act` preserves its lineage across
registrations ({{client-identity}}). The onward ID-JAG's `client_id`
claim tells the target RAS which local client can redeem the grant
({{onward-id-jag}}).

The `may_act` claim (Section 4.4 of {{RFC8693}}) can inform actor
authorization but supplies neither acceptance evidence nor target subject
resolution.

## Authorization Boundary {#rationale-boundary}

RAS scopes have audience-specific semantics. Cross-target restrictions
therefore belong in chain authorization and IdP policy
({{chain-authorization}}, {{security-authorization}}).

Deployment policy determines whether the work serves the user's or tenant's
purpose. This document defines no purpose claim or agent authorization model.

Single use limits each assertion to one issued grant. The assertion's
lifetime limits how long the actor can present it for a new grant
({{validation-replay}}).

# Examples {#examples}

These examples are non-normative. Their authorization outcomes illustrate
deployment policy rather than conformance requirements.

* A tool gateway selects its target at request time. This baseline uses
  a bearer root access token ({{example-gateway}}).
* A SaaS chain spans three domains with separate CAIs. The root RAS
  sender-constrains the access token ({{example}}).
* A background agent runs unattended after logout ({{example-background}}).

Onward continuation-aware RASes bind tokens as {{ras-processing}}
requires. H0, H1, and so on identify hops. Time runs downward in diagrams.

* "On the wire" crosses a trust boundary.
* "Intra-domain context" stays within a domain.
* "Server-side state" is not transmitted.

The examples show decoded JWT payloads without headers or signatures.
They omit some client authentication details. Key proofs use DPoP.

## Gateway Example (Co-located RAS and CAI) {#example-gateway}

AgentApp can call only ToolGateway on Alice's behalf. ToolGateway selects
WikiAPI at request time without receiving Alice's identity assertion.
GatewayRAS also acts as the CAI and includes handles in access tokens.

All parties trust `https://idp.example/`, tenant `tenant-123`. The IdP maps
Alice's pairwise subjects at GatewayRAS and WikiRAS.

* Agent domain: the confidential client `agent-app` initiates the root
  exchange.
* Gateway domain: GatewayRAS at `https://ras.gateway.example/` protects
  `tool-gateway` at `https://gateway.example/` and binds root H0.
* Wiki domain: WikiRAS at `https://ras.wiki.example/` protects
  `https://api.wiki.example/`. It uses the base profile. H1 is terminal.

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

Four settings supplement ordinary OAuth and ID-JAG registrations. The
IdP sets continuation policy, trusts GatewayRAS to issue assertions, and
advertises `identity_continuation_supported`. GatewayRAS advertises the
continuation grant profile.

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

ToolGateway uses a separate client assertion for GatewayRAS
({{example-gateway-ica}}). The following assertion addresses the IdP.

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

The `iss` and `sub` claims match ToolGateway's configured canonical actor
identity.

### Root Exchange {#example-gateway-root}

AgentApp exchanges Alice's ID Token at the IdP for an ID-JAG addressed to
GatewayRAS. The ID Token's `sid` claim anchors the chain to her session
({{root-establishment}}).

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

Chain authorization permits read access to services currently classified
as productivity tools. Changes to a wiki's membership in this class
affect subsequent access without replacing the chain
({{security-authorization}}).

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

AgentApp redeems the ID-JAG using `jwt-bearer`. The root exchange
requires no sender constraint. GatewayRAS chooses a bearer access token.

~~~
POST /token HTTP/1.1
Host: ras.gateway.example
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:jwt-bearer
&assertion=<the ID-JAG above>
&client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer
&client_assertion=<agent-app JWT>
~~~

At issuance, GatewayRAS binds H0, the IdP, and the tenant to the
authorization ({{ras-processing}}). Without an ID-JAG `cnf` claim,
GatewayRAS has no key to record.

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

AgentApp calls ToolGateway with this token. Altering the handle would
invalidate the signature. {{security-pop}} describes the risks of
accepting a bearer token. {{example}} shows a sender-constrained root.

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

The access token is AgentApp's credential. ToolGateway proves possession of
its own key for the assertion. Even for a sender-constrained access token,
GatewayRAS would not compare the token's `cnf` claim with ToolGateway's
proof ({{security-pop}}).

GatewayRAS validates the token, checks that ToolGateway operates the
resource named in the `aud` claim, and confirms that H0's authorization
remains active and eligible for continuation. It binds the assertion
to ToolGateway's key via the thumbprint in the `cnf` claim
({{assertion-preconditions}}).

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

GatewayRAS returns `https://idp.example/` in
`identity_continuation_authorization_server`. ToolGateway trusts this
issuer by configuration. It obtains the token endpoint from the IdP's
metadata and verifies that the `issuer` exactly matches the returned
identifier before sending credentials or the assertion
({{assertion-response}}).

ToolGateway requests an ID-JAG for WikiRAS.

* The Identity Continuation Assertion in the `subject_token` parameter
  identifies the authorization GatewayRAS established for H0.
* The `client_assertion` parameter authenticates ToolGateway to the IdP.
* The DPoP proof shows that ToolGateway controls the key identified by
  the continuation assertion's `cnf` claim.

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

The IdP applies the rules in {{validation}}, including these checks.

* Issuer trust. GatewayRAS signed the assertion. As the RAS recorded
  for H0, it can attest H0 directly. The IdP trusts GatewayRAS for
  this tenant and permits its pairing with ToolGateway's actor
  identity authority.
* Current actor and binding. The `act` claim matches the authenticated
  client's canonical identity. The DPoP proof matches `cnf`.
* Chain state. H0 belongs to an active chain. GatewayRAS's assertion
  attests that it accepted the grant.
* Authorization. Chain authorization and current policy permit
  `wiki.read`. The root scope `tools.invoke` grants no wiki access.

The IdP resolves Alice's wiki subject and creates H1, nesting AgentApp's
entry within ToolGateway's `act` claim.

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

ToolGateway can reuse the token for further wiki calls ({{token-reuse}}).
For a different target, it starts again at {{example-gateway-ica}}. A
successful continuation creates a sibling of H1 under H0.

### Gateway Implementation Summary {#example-gateway-checklist}

The gateway domain implements continuation in two places.

* GatewayRAS advertises continuation, binds H0, and records the
  authorization's eligibility for continuation. It includes H0 in the
  access token and issues assertions ({{ras-processing}},
  {{assertion-issuance}}, {{metadata-ras}}).
* ToolGateway exchanges the incoming token for an assertion and presents
  it once at the IdP using its own identity and key ({{validation-replay}}).

{{example-gateway-provisioning}} lists the registrations. AgentApp and
WikiRAS use the base profile. AgentApp sends no DPoP proof. Alice's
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

The IdP records each actor's canonical identity. The corresponding
`act` entries carry these pairs ({{client-identity}}).

* (`https://expenses.example/`, `expense-app`)
* (`https://expenses.example/`, `expense-service`)
* (`https://travel.example/`, `travel-service`)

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

The following diagram shows the continuation to Travel. Booking repeats the
same steps.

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

ExpenseApp exchanges an ID Token whose `sid` claim anchors the chain to
the user's session.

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

ExpenseApp redeems the ID-JAG at ExpenseRAS for AT1. ExpenseRAS binds
H0, the IdP, the tenant, and continuation eligibility to the authorization
({{ras-processing}}). AT1 carries no handle.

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

ExpenseAPI requests a Transaction Token from Expense TTS. The TTS
resolves AT1 at ExpenseRAS to obtain H0. ExpenseApp, ExpenseAPI, and
ExpenseService do not supply H0.

The token's `req_wl` claim identifies the requester (`expense-api`).
Only the authenticated routing state recorded by the TTS establishes
that `expense-service` handles the request.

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

This token stays within `expenses.example`. The
`tctx.identity_continuation` structure is only an example. This
specification defines no carrier schema.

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

Expense CAI verifies the token and checks ExpenseService's routing
assignment. Before issuing the assertion, it rechecks with ExpenseRAS
that the authorization remains active and eligible for continuation
({{assertion-preconditions}}). The IdP trusts this CAI for ExpenseRAS
in this tenant ({{issuer-trust}}).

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

The IdP applies {{validation}}. It trusts Expense CAI to attest for
ExpenseRAS and relies on its assertion without contacting ExpenseRAS.

The IdP maps the authenticated client to
(`https://expenses.example/`, `expense-service`), matching the `act`
claim ({{client-identity}}). It verifies the actor's key binding and
authorization for Travel, resolves the user's Travel subject, and
creates H1 with ExpenseApp nested in ExpenseService's `act` claim.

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

TravelService obtains an assertion from Travel CAI and continues to
Booking with its own credential and key. Chain authorization and policy
permit `stays.book`. The IdP creates H2 under H1 and adds TravelService
to the actor lineage.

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
  The same trust checks apply when the RAS itself acts as the CAI
  ({{security-trust-model}}).
* Each TTS derives the handle from RAS state and places it in a Transaction
  Token. The access tokens carry no handles.
* Two continuations produce three actor entries, including the root actor.
* ExpenseRAS sender-constrains AT1, so ExpenseApp proves possession of
  its key both at redemption and when it calls ExpenseAPI.

## Background Agent Example (Scheduled Continuation) {#example-background}

Alice authorizes BriefingAgent to summarize her calendar every morning.
To allow briefings after Alice logs out, the IdP anchors the chain to
a grant that outlives her session. The platform uses a separate CAI and
carries the handle in a Transaction Token.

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

Platform TTS derives H0 from task state on each run.

~~~
 Scheduler   BriefingAgent      Platform TTS
     |              |                 |
     |---trigger--->|                 | task-123
     |              |-task-123+proof->|
     |              |                 | verify proof + task; derive H0
     |              |<-fresh TT(H0)---|
~~~

The Scheduler sends an authenticated trigger. The identifier `task-123`
only locates the task. Neither the Scheduler nor BriefingAgent supplies H0.

BriefingAgent authenticates to the TTS and proves possession of its key.
The TTS verifies that the task is active and assigned to BriefingAgent,
then reads H0 from task state ({{handle-propagation}}).

### Continuing to CalendarRAS in Each Run {#example-background-continue}

On each run, BriefingAgent obtains a new access token for CalendarAPI.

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

BriefingAgent exchanges the Transaction Token at Platform CAI. With no
incoming user request, Platform CAI applies {{assertion-preconditions}}
to durable task state.

* It authenticates BriefingAgent and verifies its key proof.
* It confirms that Platform TTS issued the Transaction Token to
  BriefingAgent for `task-123`.
* It rechecks that H0's authorization remains active and eligible for
  continuation.

Platform CAI then issues a fresh assertion. BriefingAgent uses the same DPoP
key to exchange the assertion at the IdP and redeem the resulting ID-JAG at
CalendarRAS. The assertion and ID-JAG use the formats shown in
{{example-ica}} and {{example-chained}}, respectively, with Platform CAI as
the assertion issuer.

Each run creates a child of H0. The IdP records both hops but includes
BriefingAgent only once in the `act` claim because it is both the root
and current actor ({{onward-id-jag}}). CalendarRAS ignores the child
handle.

### A Newly Requested Target {#example-dynamic}

Adding mail to the briefing requires MailRAS. The grant excludes
MailRAS, so the IdP denies continuation even if general tenant policy
permits mail access.

~~~
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "access_denied"
}
~~~

The `access_denied` error leaves other authorized continuations available.

If chain authorization leaves productivity targets to current policy
({{example-gateway-root}}), adding Mail could permit `mail.read` without
a new chain. If the request also includes an excluded `mail.send` scope,
the IdP grants only `mail.read`.

### Differences from the SaaS Chain Example {#example-background-differences}

* An optional grant anchor permits continuation after logout.
* Each run derives H0 from active task state and obtains a fresh assertion.
  Stealing the task record reveals H0 but not the agent's key.
* The hops for successive runs are siblings under H0.

Every chain starts with an authorized root exchange that resolves to an
active session or a supported grant anchor. Administrative policy alone
supplies no anchor ({{root-establishment}}, {{lifecycle-anchors}}).

# Open Items for Working Group Discussion {#open-items}

This non-normative appendix identifies questions for Working Group review.

\[\[ To be removed before publication as an RFC ]]

1. **Acceptance attestation.** Only a party in the RAS's domain can
   currently attest RAS acceptance and the actor's association with the
   resulting authorization ({{rationale-grant-type}}). Could a
   target-resolved or recipient-bound design replace the CAI assertion
   and supply both forms of evidence? In a recipient-bound design,
   the IdP would bind the continuation credential to an intended actor,
   actor class, trust domain, or key.

2. **Sender constraint.** The base profile defines mutual-TLS confirmation
   for the ID-JAG
   (Section 9.11.2 of {{I-D.ietf-oauth-identity-assertion-authz-grant}}).
   Should continuation support this method? Should the assertion and
   ID-JAG permit different proven keys? How should participants advertise
   supported methods ({{client-identity}})?

3. **Client establishment control.** Should root clients be able to
   require or suppress chain establishment ({{root-establishment}})?
   The authors currently favor leaving this decision to tenant policy so
   existing clients can participate without changes.

4. **Stateless handles.** Can self-verifying handles preserve ancestry
   and subtree revocation within the recommended size bound? What would
   the privacy and operational costs be ({{chain-id}}, {{onward-id-jag}})?

5. **Idempotent recovery.** Should clients be able to discover support
   for optional recovery? If so, should the IdP advertise support, the
   retry window, or both ({{idempotent-retry}})?

6. **Limits.** This specification recommends that CAIs limit assertion
   lifetimes to 300 seconds and that IdPs accept lifetimes up to 300
   seconds ({{assertion-claims}}). Should both recommendations become
   requirements? Each deployment sets its own maximum accepted lifetime.
   Should the IdP advertise that maximum in metadata?

   This specification requires a finite hop-count limit
   ({{lifecycle-limits}}). Should it also specify a default?

The project issue tracker also records WG questions on authorization bounds
(#106), acceptance freshness (#107), actor identity evidence (#108), CAI
discovery (#109), bearer ingress (#110), and acceptance accountability (#41):
https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues

Other possible extensions include client-requested limits or permitted
actors, intra-domain actor lineage and audit
({{I-D.mcguinness-oauth-actor-receipts}},
{{I-D.mcguinness-oauth-actor-proofs}}), non-user roots, and RAS-derived
narrowing.

Scopes can mean different things at different RASes. RAS-derived
narrowing would therefore require rules for combining the RAS's
constraints with the chain authorization ({{rationale-boundary}}).
If the workload conveys the constraints to the IdP, a signature would
let the IdP verify their origin and integrity.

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
