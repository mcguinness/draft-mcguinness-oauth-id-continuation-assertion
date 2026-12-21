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
  RFC10092:
  I-D.fletcher-oauth-txn-token-chaining-profile:
  I-D.ietf-oauth-actor-profile:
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

This specification defines a continuation profile of the Identity
Assertion JWT Authorization Grant (ID-JAG) that supports multi-hop
cross-domain access. A service that receives a request on a user's
behalf can obtain its own ID-JAG to call another service. The service
need not hold the user's identity assertion, and the user need not be
present.

The continuation profile defines the Identity Continuation Assertion,
a short-lived, sender-constrained JSON Web Token (JWT). The assertion
links the service to an authorization established by redeeming an
earlier ID-JAG. A trusted issuer attests that the authorization is
active and eligible for continuation. The service presents the
assertion in OAuth 2.0 Token Exchange. The identity provider decides
whether to issue the next ID-JAG. This process can repeat across
services that support continuation.

--- middle

# Introduction

An application calls a gateway to retrieve a wiki page on a user's
behalf. The application's access token authorizes the call to the
gateway. The gateway needs its own access token to call the wiki.

Under the base Identity Assertion JWT Authorization Grant (ID-JAG)
profile {{I-D.ietf-oauth-identity-assertion-authz-grant}}, a client
obtains an ID-JAG from the IdP Authorization Server (IdP) and redeems
it at a Resource Authorization Server (RAS) for an access token.

The gateway typically has neither the user's identity assertion nor
a refresh token. It may also lack the user's identifier at the wiki.

The application's ID-JAG identifies the client that can redeem it.
The access token authorizes a call to the gateway. Neither tells the
IdP that the RAS accepted that ID-JAG and that the gateway is
associated with the resulting authorization.

The Identity Continuation Assertion ({{assertion}}) supplies that
evidence to the IdP. The gateway presents this JSON Web Token (JWT)
{{RFC7519}} as the subject token in OAuth 2.0 Token Exchange
{{RFC8693}}. The IdP decides whether to issue an ID-JAG for the wiki.
The wiki's RAS decides what access to grant.
The incoming token's scope alone neither grants nor limits access
to the wiki ({{chain-authorization}}).

This profile applies when the RASes trust a common IdP. When the
application obtains its ID-JAG, it need not know which services
the gateway will call.

This specification complements OAuth Identity and Authorization
Chaining Across Domains {{RFC10092}} and defines no new access
token format. For offline attenuation, see {{decision-rule}}.

## Relationship to ID-JAG {#protocol-roles}

The application, called the root client, follows the base profile.
The gateway, a workload acting on the user's behalf, serves the
incoming request as a resource server and acts as the continuing
client when requesting access to the next service.

A Continuation Assertion Issuer (CAI) attests that the workload is
associated with an active RAS authorization eligible for continuation.
The RAS can act as the CAI ({{deployment-topologies}}).

The IdP, the CAI, the continuing workload, and each RAS from which
workloads continue implement this specification. The root client
uses the base profile unchanged. A RAS from which no workload
continues needs only the base profile and the DPoP-bound JWT grant
(`urn:ietf:params:oauth:grant-type:jwt-dpop`), used to redeem onward
ID-JAGs ({{onward-redemption}}). The IdP enables
continuation from a root exchange only if tenant policy permits it
and the root subject token resolves to an active session or, where
supported, a grant. Otherwise, it issues an ordinary ID-JAG
({{chain-establishment}}).

## Protocol Overview {#protocol-overview}

In this example, AgentApp asks ToolGateway, a Model Context Protocol
(MCP) gateway, to retrieve a travel policy from the wiki for Alice.
GatewayRAS acts as the CAI. GatewayRAS and WikiRAS both trust Alice's
IdP. For configuration, HTTP messages, and error handling, see
{{example-gateway}}.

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

Here the IdP starts a chain when it issues AgentApp's ID-JAG. It records
the root hop and includes an opaque reference to that hop in the
ID-JAG. GatewayRAS binds this continuation handle to the authorization
and issues an access token. If the ID-JAG omits the handle, AgentApp
can still call ToolGateway, but ToolGateway cannot continue from that
authorization. The access
token itself need not carry the handle, because the binding stays in
GatewayRAS's authorization state ({{handle-propagation}}).

### ToolGateway Calls the Wiki API {#overview-continuation}

ToolGateway validates AgentApp's call as a resource server. It then
acts as a client using Demonstrating Proof of Possession (DPoP)
{{RFC9449}}. ToolGateway signs a fresh proof with its own key for
each of the three token requests.

1. At GatewayRAS, ToolGateway exchanges the incoming access token for
   an assertion bound to its own key ({{assertion-token-exchange}}).
   It verifies the returned IdP issuer identifier ({{assertion-response}}).
2. At the IdP, ToolGateway presents the assertion as `subject_token`
   to obtain an ID-JAG for WikiRAS ({{request}}). The IdP resolves
   Alice from the handle. Chain authorization and current policy permit
   `wiki.read` even though the incoming token grants only `tools.invoke`.
3. At WikiRAS, ToolGateway presents the ID-JAG in `assertion` using
   the base profile's DPoP-bound JWT grant ({{onward-redemption}}).
   WikiRAS ignores the new handle. Only the resulting access token
   authorizes the wiki API call.

ToolGateway can reuse that access token for later calls under the
same incoming authorization while it remains valid ({{token-reuse}}).

# Conventions and Definitions {#terms}

{::boilerplate bcp14-tagged}

This specification uses "client", "authorization server", "resource server",
"token endpoint", "access token", and "refresh token" as defined in
{{RFC6749}}. It uses "subject token" as in {{RFC8693}} and "JWT" and "Claim"
as defined in {{RFC7519}}.

Section 2.1 of {{I-D.ietf-oauth-identity-assertion-authz-grant}} defines
the IdP Authorization Server and Resource Authorization Server (RAS)
roles. Section 3 of that specification defines the Identity Assertion
JWT Authorization Grant (ID-JAG).

HTTP examples are non-normative. All requests use HTTPS. Line
breaks and indentation in form-encoded bodies are for display only.
Values in angle brackets are placeholders for complete values.
Repeated placeholders represent the same value. The examples omit
HTTP message framing and show JWT claims without JOSE headers or
signatures.

The following additional terms apply.

Chain:
: A tree of hops maintained by the IdP under one chain authorization.

Chain authorization:
: The facts and restrictions the IdP records at the root exchange.
  Together with current policy, they determine who may continue
  and what authority they may obtain ({{chain-authorization}}).

Continuation handle (`identity_continuation_handle`):
: An opaque, unguessable reference the IdP generates for one hop
  ({{chain-id}}).

Current actor:
: The workload identified by `act` that presents the assertion.

Hop:
: The IdP's record of an ID-JAG issued in a chain. Each hop except
  the root has an immutable parent. Its ancestry is the path to the
  root. A hop is terminal if no workload continues from it.
  The OAuth Actor Profile for Delegation {{I-D.ietf-oauth-actor-profile}}
  uses "hop" for one `act` object ({{onward-actor}}).

Pairwise subject:
: A subject identifier specific to a RAS or group of RASes.

Tenant:
: The administrative boundary within which the chain and CAI trust are
  configured.

Trust domain:
: An administrative boundary within which workloads can be directly
  authenticated (see {{I-D.ietf-wimse-arch}}). Its identifier is
  deployment-defined.

Workload:
: A service processing a request or performing an authorized task
  on a user's behalf.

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

In {{protocol-overview}}, GatewayRAS issues the following Identity
Continuation Assertion to ToolGateway. The `act` claim identifies
ToolGateway, and `cnf` identifies its key. The IdP uses the handle to
resolve Alice's identity. This non-normative example uses the key
thumbprint from Section 6.1 of {{RFC9449}}.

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
    "jkt": "0ZcOCORZNYy-DWpqq30jZyJGHTN0d2HglBV3uiguA4I"
  },

  "iat": 1710000230,
  "exp": 1710000350,
  "jti": "n3Vt7Jq2Xd5PbR9wLc1eKs"
}
~~~

`iss`:
: REQUIRED. The issuer identifier of the CAI.

`aud`:
: REQUIRED. A single string that exactly matches the IdP issuer
  identifier. Neither the IdP's token endpoint URL nor the requested
  target is a valid audience.

`identity_continuation_handle`:
: REQUIRED. The handle of the hop being continued ({{chain-id}}).

`act`:
: REQUIRED. A single actor object (Section 4.1 of {{RFC8693}}).
  It identifies the workload that will present the assertion to the
  IdP. The CAI attests to its association with the accepted
  authorization ({{issuance-checks}}). The assertion grants no
  downstream authority ({{continuation-authorization}}).

  * The `iss` and `sub` members are REQUIRED non-empty strings. These two
    members alone form the canonical actor identity ({{client-identity}}).
  * Additional members MAY carry further information about the actor but
    MUST NOT affect processing defined by this document unless another
    specification profiles their use.
  * A recipient MUST ignore members it does not understand.
  * The `act` claim MUST NOT contain `exp`, `nbf`, `aud`, `scope`, `cnf`,
    or a nested `act`. The IdP rejects an assertion containing any of
    these members in `act` ({{assertion-validation}}).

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

* A top-level `sub`, `auth_time`, `acr`, `amr`, `sid`, or `SessionIndex`
  claim.
* The Token Exchange parameters `audience`, `resource`, `scope`,
  `authorization_details`, or `requested_token_type`. These belong in
  the request.

The IdP resolves the user from the hop. The assertion serves as a
Token Exchange `subject_token` {{RFC8693}}. The JWT profile of
{{RFC7523}} does not apply.

Other top-level claims MAY appear but MUST be ignored for validation,
authorization, and issuance.

# Multi-Hop Cross-Domain Access {#access}

The exchange and redemption procedures in Sections 4.3 and 4.4 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}} apply at each hop
except where this profile specifies otherwise.

The IdP records a hop when it issues an ID-JAG in a chain. At
redemption, a continuation-aware RAS binds the handle to the
resulting authorization ({{ras-processing}}). The CAI uses that
binding to issue an assertion ({{assertion-issuance}}). The IdP
uses the handle in the assertion to evaluate the next request under
the chain authorization and current policy ({{token-exchange}}).

The Token Exchanges at the CAI ({{assertion-token-exchange}}) and
IdP ({{request}}) both return `N_A` in `token_type`. The
`issued_token_type` parameter (Section 2.2.1 of {{RFC8693}})
identifies the type of token returned. Before using the
`access_token` value, the continuing client MUST verify that
`issued_token_type` matches the `requested_token_type` it sent.

The following table locates the main processing rules for each role.

| Role | Processing rules |
|:-----|:-----------------|
| IdP | {{root-establishment}}, {{chain-id}}, {{token-exchange}}, {{onward-id-jag}}, {{validation-replay}}, {{lifecycle}}, {{metadata-idp}}, {{issuer-trust}}, {{idempotent-retry}} |
| Continuation-aware RAS | {{chain-id}}, {{ras-processing}}, {{handle-propagation}}, {{onward-redemption}}, {{metadata-ras}} |
| CAI | {{assertion}}, {{chain-id}}, {{assertion-issuance}} |
| Continuing client | {{assertion-issuance}}, {{request}}, {{continuation-proof}}, {{success-response}}, {{onward-redemption}}, {{client-recovery}} |

## Root Exchange {#root-establishment}

An ID-JAG is continuation-capable if it contains the
`identity_continuation_handle` claim ({{chain-id}}). A chain begins
when the IdP issues such an ID-JAG in a root exchange.

### Root Exchange Request {#root-request}

The root client follows Section 4.3 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}, presenting an ID
Token, a Security Assertion Markup Language (SAML) assertion or
a refresh token where supported. The request has no continuation
parameter. Processing an `actor_token` is outside the scope of both
profiles. See {{example-gateway-root}} for AgentApp's ID-JAG.

### Chain Establishment {#chain-establishment}

For a new root ID-JAG, the IdP MUST establish a chain when all of
the following conditions hold.

* Tenant policy permits continuation for the root exchange.
* The root subject token resolves to a lifecycle anchor
  ({{lifecycle-anchors}}).
* Adding the root hop would not exceed any shared hop-count limit
  that applies to the root exchange ({{chain-authorization}},
  {{lifecycle-limits}}).

When establishing a chain, the IdP records the chain authorization
({{chain-authorization}}) and MUST include the root handle in the
ID-JAG ({{chain-id}}).

If any condition fails, the IdP MUST NOT establish a chain or
include a handle. It issues any otherwise authorized ID-JAG under
the base profile. The absence of a handle is the only indication
that no chain was established. The response does not identify
which condition failed.

If hop or limit state needed to establish a chain is temporarily
unavailable, the IdP rejects the root exchange with HTTP 503 instead
of issuing an ID-JAG without a handle ({{error-response}}). A root
exchange that tenant policy does not permit to continue, or whose
subject token resolves to no lifecycle anchor, needs no chain state.
The IdP processes it under the base profile.

Tenant policy can restrict continuation to particular clients, grants,
or targets. IdP metadata ({{metadata-idp}}) indicates capability only.

For each root or child hop, the IdP MUST record the RAS audience
from the ID-JAG's `aud` claim. At each exchange, the IdP uses current
tenant configuration to determine trusted issuers for that RAS
({{issuer-trust}}).

If the client retries a root exchange after losing the response, the
IdP MAY create a second chain subject to the same conditions. Returning
the original ID-JAG, where supported, adds no hop.

### Root Client {#root-actor}

The IdP records the authenticated root client ({{chain-authorization}}).
Authentication alone does not make that client a prior actor. Only
the root ID-JAG's `act` claim supplies delegation from the root exchange
({{onward-actor}}). This document does not define how a root ID-JAG
obtains `act`, but an extension can. For example, the OAuth Actor
Profile for Delegation defines `actor_token` processing that places
`act` in an ID-JAG (Sections 5.2 and 6.3 of
{{I-D.ietf-oauth-actor-profile}}). The root client can later become
an actor by continuing the chain itself ({{token-exchange}}).

The base profile's client authentication considerations apply
(Section 9.1 of {{I-D.ietf-oauth-identity-assertion-authz-grant}}).
This profile adds no proof-of-possession requirement to the root
exchange ({{continuation-proof}}).

## Continuation Handles (`identity_continuation_handle`) {#chain-id}

A handle identifies one hop. Every onward ID-JAG carries a handle
because the IdP does not know whether a workload will continue from
that hop.
The target RAS determines whether the resulting authorization is
eligible for continuation ({{ras-processing}}). Handles are
non-secret but sensitive to disclosure
({{handle-disclosure}}, {{security-authorization}}, {{privacy}}).

1. When establishing a chain ({{root-establishment}}) or continuing it
   ({{token-exchange}}), the IdP MUST include a fresh
   `identity_continuation_handle` claim in the ID-JAG for the root or
   child hop. The IdP MUST NOT reuse a handle across hops.

2. `identity_continuation_handle` MUST provide at least 128 bits of
   unpredictability and MUST NOT contain user-identifying information.
   It MUST use only characters from the base64url alphabet (`A`-`Z`,
   `a`-`z`, `0`-`9`, `-`, `_`). It SHOULD NOT exceed 256 characters.

3. Across a trust boundary, the RAS accepts the handle only in an
   ID-JAG and the IdP only in an Identity Continuation Assertion.
   Neither accepts a standalone handle. The CAI obtains the handle
   within the RAS's domain ({{handle-propagation}}).

4. RASes, resource servers, and CAIs MUST NOT modify the handle.
   The IdP MUST use it only to resolve hop state, subject, and policy,
   never as authority.

## ID-JAG Processing at a Continuation-Aware RAS {#ras-processing}

A continuation-aware RAS advertises the continuation grant profile
({{metadata-ras}}). Other RASes process the ID-JAG under the
base profile and ignore the handle. A workload cannot continue from
an ID-JAG accepted by such a RAS.

When accepting a continuation-capable ID-JAG, a continuation-aware RAS
MUST do all of the following.

1. Apply Section 4.4 of {{I-D.ietf-oauth-identity-assertion-authz-grant}},
   including local authorization and client authentication or proof
   of possession, as applicable. A sender-constrained ID-JAG requires
   proof of possession even when the client authenticates. For a
   multi-tenant IdP, validate `tenant` (Sections 4.4.1 and 6.1 of
   that profile).
2. Bind the `identity_continuation_handle` claim, the ID-JAG's issuer,
   its `tenant` claim if present, and any confirmed key to the resulting
   authorization state. Record whether the RAS's own policy makes that
   authorization eligible for continuation.
3. If the `cnf` claim contains a `jkt` member, bind the access token to
   that key and issue it with `token_type` set to `DPoP` (Section 5 of
   {{RFC9449}}), never as a bearer token.

The DPoP-bound JWT grant applies to every onward ID-JAG and to
DPoP-bound root ID-JAGs ({{onward-redemption}}). For certificate-bound
root ID-JAGs, see Section 9.11.2 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}. Without `cnf` on
a root ID-JAG, local policy determines access token binding.

### Hop Acceptance {#hop-activation}

The IdP records issuance. The RAS records acceptance. Continuation
requires acceptance and a handle binding. A valid assertion from a
CAI trusted for the hop's RAS attests to acceptance. The IdP needs
no separate acceptance claim or state synchronization with the RAS.
If the RAS never accepted the ID-JAG, an uncompromised RAS and CAI
cannot supply the evidence that continuation requires
({{security-topology}}), so continuation from that hop fails closed.

* The RAS MUST bind the handle and issue the access token together.
  Neither operation can succeed without the other.
* The RAS MUST bind all successful redemptions of the same
  continuation-capable ID-JAG, including retries, to the same hop.
  The validated issuer, handle and `tenant` claim, if present, identify
  the grant. If the RAS establishes distinct authorizations for that
  hop, it determines eligibility separately for each ({{ras-processing}}).
* The RAS exposes the binding only within its trust domain. The handle
  can travel in an access token or other carrier ({{handle-propagation}}).

## Assertion Issuance at the CAI {#assertion-issuance}

The CAI attests to three facts about its own domain.

* The RAS accepted the ID-JAG.
* The resulting authorization remains active and eligible for continuation
  under the RAS's own authorization semantics.
* The workload is associated with that authorization.

The IdP decides whether to issue the next ID-JAG ({{validation}}).

### Issuance Requirements {#assertion-preconditions}

For Token Exchange ({{assertion-token-exchange}}) and all other
issuance methods ({{other-issuance}}), the CAI MUST set `aud` to
the IdP issuer identifier in the RAS binding ({{ras-processing}}).
It MUST NOT accept a requester-supplied IdP audience.

It MUST NOT issue a renewable credential, such as a refresh token,
with the assertion. Renewal could let the workload obtain another
assertion without the CAI rechecking the RAS authorization.

#### Authentication and Proof of Possession at the CAI {#assertion-client-auth}

The client MUST authenticate to the CAI. For Token Exchange, it does
so at the CAI's token endpoint (Section 2.3 of {{RFC6749}}). The
client MUST prove possession of its own key, using a DPoP proof
{{RFC9449}} for Token Exchange.

The CAI MUST verify the proof and bind the assertion to the proven
key in `cnf`. The IdP checks possession of the same key independently
({{continuation-proof}}).

The CAI MUST issue an assertion only if it has authority to attest
to the actor's association with the RAS authorization. How the domain
authenticates the actor is deployment-specific.

#### Common Issuance Checks {#issuance-checks}

For every issuance method, the CAI MUST authenticate the actor and
establish all of the following before issuing the assertion.

1. Handle integrity. The CAI obtained the handle through an
   authenticated, confidential, integrity-protected channel or
   equivalent authenticated state. When the subject token carries the
   handle, its integrity protection and the authenticated request
   satisfy this condition.

2. Proof of possession. The actor has proved possession of the key in
   `cnf`.

3. Actor identity. The `act` claim carries the canonical actor
   identity that the IdP uses for the authenticated actor
   ({{actor-identification}}). The CAI derives `act.iss` and `act.sub`
   from its trusted mapping of the actor to that identity. The mapping
   is deployment-specific. If the actor received an attenuated
   credential, the CAI has validated that credential, whether it is
   the subject token or the carrier that conveyed it
   ({{decision-rule}}).

4. Authorization binding. The handle is bound to the RAS authorization
   for this request ({{hop-activation}}). The actor is associated with
   that authorization in one of the following ways.

   * For a direct request, the actor received the access token for
     that authorization at a protected resource it operates
     ({{subject-token-validation}}). The CAI relies on the authenticated
     resource operator to have received and validated the call,
     including any required proof of possession ({{security-pop}}).
   * For a forwarded request or a scheduled run, authenticated state
     in the domain designates the actor for that request or task.
     For example, a Transaction Token Service records the assignment
     when it issues the carrier, or the RAS records it when the task
     is assigned. Holding a carrier is not enough, because a
     Transaction Token passes unmodified to downstream workloads
     (Section 12.2 of {{I-D.ietf-oauth-transaction-tokens}}).

5. Acceptance and eligibility. The authorization for this request
   remains active and its binding records eligibility for continuation.
   Eligibility of another authorization bound to the same hop does
   not satisfy this check. The CAI checks RAS authorization state.
   If the RAS defines the authorization by a self-contained,
   short-lived token it issued and that token conveys eligibility,
   the CAI can instead verify that token ({{separate-cai}}).

The CAI SHOULD perform a live recheck if the tenant requires that
withdrawing an authorization stop issuance before the RAS token
expires.
When relying on a self-contained token, the CAI stops issuing
assertions at token expiry. The assertion's `exp` SHOULD NOT exceed the
token's expiry ({{lifecycle-ending}}). Otherwise, the workload could
start a new continuation after the supporting evidence expires.

A domain can further restrict issuance by workload, target or purpose.
Hints and propagated context cannot expand the IdP's authority
({{continuation-authorization}}).

### Authorization Evidence {#handle-propagation}

Each request identifies exactly one RAS authorization. The CAI MUST
use the handle bound to that authorization, whether it reads RAS state
directly or uses a carrier. The requester can select an intact context
but cannot supply or override its handle separately. A subject or
session alone cannot identify the authorization.

| Request | Source of the authorization context |
|:--------|:------------------------------------|
| Direct | Incoming access token ({{example-gateway}}) |
| Forwarded | Carrier derived from the incoming call ({{example-context}}) |
| Scheduled | Durable RAS task authorization ({{example-background}}) |

For a sender-constrained access token, the resource server first
verifies the caller's proof of possession. A forwarded request can
use a Transaction Token {{I-D.ietf-oauth-transaction-tokens}}.
Carriers are accepted only within the RAS's trust domain.

For each scheduled run, the authenticated actor names its assigned
task. The CAI MUST resolve the handle afresh from the active, durable
RAS authorization for that task. A handle supplied by the scheduler
cannot establish this binding ({{security-authorization}}). Each run
requires a fresh assertion.

A RAS acting as CAI reads its own binding. It can include the handle
in an access token. An introspection response {{RFC7662}} MAY include
the bound handle in `identity_continuation_handle`. The RAS MUST NOT
include that member unless `active` is `true`.

#### Evidence Sources for a Separate CAI {#separate-cai}

A separate CAI MUST obtain the handle and evidence of acceptance and
continued eligibility from a source authoritative for the RAS within
its domain. The sources are RAS authorization state, an introspection
response or a self-contained, short-lived token issued by the RAS.
The handle alone conveys no IdP, tenant or eligibility information.
Its presence in an access token or introspection response establishes
the handle binding but not eligibility. The CAI obtains eligibility
from RAS state or other authoritative evidence supplied by the RAS,
and the IdP and tenant from evidence or configuration.

* For an access token, use introspection or validate a self-contained
  token. Introspection's `active` member reports only token activity
  (Section 2.2 of {{RFC7662}}). If eligibility is absent, the CAI can
  check RAS state for the same authorization.
* For a Transaction Token, verify its handle against one of these
  sources. The Transaction Token alone cannot establish acceptance
  or eligibility.

The IdP checks tenant trust in the CAI for this RAS ({{validation}}).

#### Handle Disclosure {#handle-disclosure}

A resource server that does not participate in continuation need not
recognize or process the handle. A carrier, including an introspection
response, SHOULD NOT expose the handle to a party unless that party
needs to receive, forward, or process the carrier for continuation.

The RAS decides whether an introspection caller needs the handle.

Deployments keep handles out of logs and traces. They exclude handles
from all responses except those that deliver an ID-JAG, an Identity
Continuation Assertion, or a carrier.

### Assertion Request to the CAI {#assertion-token-exchange}

A CAI that is an OAuth authorization server MAY issue assertions at its
token endpoint using OAuth 2.0 Token Exchange {{RFC8693}}. A RAS acting
as its own CAI SHOULD support this method so that workloads in its domain
can use a single request format to obtain assertions.

When the RAS acts as CAI, the client uses the `token_endpoint` in
the RAS's authorization server metadata (Section 2 of {{RFC8414}}).
For a separate CAI, the client uses local configuration.

The client sends a Token Exchange request to the CAI's token
endpoint (Section 2.1 of {{RFC8693}}) with each of these parameters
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
requests access at the IdP ({{request}}). The CAI identifies the actor
from client authentication ({{assertion-client-auth}}).

ToolGateway presents AgentApp's access token as the subject token.
It authenticates with its own client assertion and signs the DPoP
proof with its own key. For a Transaction Token, see {{example-ica}}.

~~~
POST /token HTTP/1.1
Host: ras.gateway.example
Content-Type: application/x-www-form-urlencoded
DPoP: <gateway-proof-for-gatewayras>

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange
&requested_token_type=
  urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aidentity-continuation
&subject_token=<gateway-access-token>
&subject_token_type=
  urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token
&client_assertion_type=
  urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer
&client_assertion=<gateway-client-jwt-for-gatewayras>
~~~

### Subject Token Validation {#subject-token-validation}

For Token Exchange, the CAI MUST verify that the `subject_token` is one
of the following types, matches the declared `subject_token_type`, and
satisfies the conditions for its type.

Access token:
: The accepting RAS issued the token and the CAI attests that RAS's
  hops. The token is unexpired and valid for a protected resource that
  the authenticated client operates, as determined by the CAI's
  registration or configuration of that client.

  The client acts as a resource server (Section 2.3 of {{RFC8693}}).
  A RAS acting as CAI resolves its own token. For a separate CAI, see
  {{separate-cai}}.

Transaction Token:
: The token is valid for the CAI's trust domain under Section 12.2 of
  {{I-D.ietf-oauth-transaction-tokens}} and has the `typ` value specified
  in Section 9.1 of that specification. It was issued by the domain's
  Transaction Token Service and carries the hop's handle in a
  deployment-specific encoding ({{handle-propagation}}, {{separate-cai}}).

Other token types, including ID-JAGs and Identity Continuation
Assertions, fail this check ({{assertion-error-response}}). The CAI does
not copy the token's subject into the assertion.

### Successful Response from the CAI {#assertion-response}

The CAI returns the assertion in `access_token` under Section 2.2.1
of {{RFC8693}}. It sets `issued_token_type` to
`urn:ietf:params:oauth:token-type:identity-continuation`,
`token_type` to `N_A` and `expires_in` to the assertion's lifetime.
The value `N_A` indicates that the assertion is not an OAuth access token.
The response omits `refresh_token` ({{assertion-preconditions}}).

This document adds one response parameter.

`identity_continuation_authorization_server`:
: REQUIRED. A JSON string containing the IdP issuer identifier
  ({{RFC8414}}). The CAI MUST set its value to the assertion's
  `aud` claim. The client uses this parameter to identify the IdP
  without decoding the assertion.

Before sending the assertion or its credentials to the IdP, the
client MUST verify, independently of the CAI response, that it
trusts that IdP for continuation from this RAS. The client can use
local configuration or federation policy.

If the IdP publishes metadata, the client retrieves it using the
returned issuer identifier and the `oauth-authorization-server`
well-known URI suffix (Section 3 of {{RFC8414}}). Before sending
the assertion or its credentials to `token_endpoint`, the client
MUST verify that the metadata's `issuer` exactly matches
`identity_continuation_authorization_server`. If the IdP publishes no
metadata, the client uses configuration bound to that identifier.

GatewayRAS returns the assertion and the IdP issuer identifier.

~~~
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<continuation-assertion>",
  "issued_token_type":
    "urn:ietf:params:oauth:token-type:identity-continuation",
  "token_type": "N_A",
  "identity_continuation_authorization_server":
    "https://idp.example/",
  "expires_in": 120
}
~~~

For the decoded assertion, see {{assertion-claims}}. ToolGateway
uses the issuer identifier as shown in {{example-gateway-ica}}.

### Error Response from the CAI {#assertion-error-response}

If the Token Exchange request fails, the CAI returns an error response
as specified in Section 5.2 of {{RFC6749}} and Section 2.2.2 of
{{RFC8693}}. The following error codes apply.

`invalid_client`:
: Client authentication failed (Section 5.2 of {{RFC6749}}).

`invalid_request`:
: The request or the subject token is invalid, or one of the checks in
  {{issuance-checks}} fails, in one of the following ways.

  * The request includes a prohibited parameter
    ({{assertion-token-exchange}}).
  * The subject token fails {{subject-token-validation}}. This
    includes an unknown, expired, or revoked token, a token invalid
    for the resource the client operates, or a mismatch with
    `subject_token_type`.
  * The CAI cannot establish the handle's integrity (check 1).
  * An attenuated credential fails validation (check 3).
  * The authorization has no bound handle, or the token carries a
    different handle (check 4).
  * The authorization is no longer active, or its binding does not
    record eligibility for continuation (check 5).

`access_denied`:
: The subject token is valid, but the actor may not obtain an
  assertion for that authorization, for one of the following reasons.
  Reissuing the subject token does not resolve this error.

  * The CAI lacks authority to attest to the actor's association with
    the RAS authorization ({{assertion-client-auth}}).
  * The CAI has no trusted mapping of the authenticated actor to a
    canonical actor identity (check 3 in {{issuance-checks}}).
  * No authenticated state designates the actor for a forwarded
    request or scheduled run (check 4 in {{issuance-checks}}).
  * A restriction the domain adds on issuance applies.

`unauthorized_client`:
: The client is not permitted to use this grant type.

`invalid_dpop_proof`:
: The DPoP proof is missing or invalid ({{RFC9449}}).

DPoP nonce processing and the `use_dpop_nonce` error apply unchanged from
{{RFC9449}}.

### Other Issuance Methods {#other-issuance}

A deployment can use another issuance method. For example, a RAS
acting as CAI can use authenticated task state without a subject token.

An alternative method replaces only the Token Exchange request
parameters, subject token types, response format, and error codes.
All other requirements in {{assertion-issuance}} apply, including
{{assertion-preconditions}} and {{handle-propagation}}.

The method supplies the client with the IdP issuer identifier matching
the assertion's `aud`. The client verifies it as in {{assertion-response}}.

## Continuation Exchange at the IdP {#token-exchange}

The continuing client exchanges the CAI's assertion for an ID-JAG.
It specifies the target RAS and requested access only in this
exchange and needs a resolvable client identity at the target RAS
({{onward-actor}}).

### Continuation Request to the IdP {#request}

The client sends the Token Exchange request defined in Section 4.3
of {{I-D.ietf-oauth-identity-assertion-authz-grant}} to the IdP's
token endpoint. The `grant_type` (Section 2.1 of {{RFC8693}}),
`requested_token_type`, `audience`, `resource`, `scope`, and
`authorization_details` parameters follow the base profile.
This profile changes the values of the two subject token parameters.

`subject_token`:
: REQUIRED. An Identity Continuation Assertion ({{assertion}}).

`subject_token_type`:
: REQUIRED. The value
  `urn:ietf:params:oauth:token-type:identity-continuation`.

Of the parameters above, only `resource` may occur more than once.
The IdP treats its values as an order-independent set.

The client MUST NOT include `actor_token` or `actor_token_type`. The
assertion's `act` claim identifies the authenticated client as the actor
({{client-identity}}).

ToolGateway requests `wiki.read` at the IdP. It presents the assertion
from GatewayRAS as the `subject_token`, authenticates with a separate
`client_assertion`, and signs a fresh proof with the same DPoP key.

~~~
POST /token HTTP/1.1
Host: idp.example
Content-Type: application/x-www-form-urlencoded
DPoP: <gateway-proof-for-idp>

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange
&requested_token_type=
  urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aid-jag
&subject_token=<continuation-assertion>
&subject_token_type=
  urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aidentity-continuation
&audience=https%3A%2F%2Fras.wiki.example%2F
&resource=https%3A%2F%2Fapi.wiki.example%2F
&scope=wiki.read
&client_assertion_type=
  urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer
&client_assertion=<gateway-client-jwt-for-idp>
~~~

### Authentication and Proof of Possession at the IdP {#continuation-proof}

The IdP authenticates the client and determines its canonical actor
identity ({{client-identity}}). The client can authenticate with a
credential separate from the key bound to the assertion.

The continuing client MUST prove possession of the key identified by
`cnf`. The IdP never accepts the assertion as a bearer token ({{RFC7800}}).
The client sends one DPoP proof {{RFC9449}}. The IdP MUST bind the
onward ID-JAG to the DPoP key identified by the assertion's
`cnf.jkt`. This document defines only DPoP confirmation.
To rotate the key, the client obtains an assertion bound to the new
key. The target RAS verifies the binding ({{onward-redemption}}).

### Request Validation {#validation}

For a new grant, assertion validation and issuer trust replace the
subject token validation in Section 4.3.3 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}. The IdP verifies
the issuing CAI's authority for the hop.

The IdP applies the request-parameter check (check 1) before it
determines whether a request qualifies for recovery, with the same
errors on both paths. If the IdP offers idempotent retry and the
request qualifies for recovery ({{idempotent-retry}}), the IdP then
applies only the checks in {{recovery-checks}}.

Otherwise, the IdP MUST reject the request unless all of the following
checks pass. The numbered checks apply in the order listed. Within a
numbered check, conditions that result in different errors apply in
the order listed, and conditions that result in the same error can
apply in any order. {{continuation-authorization}} specifies the
order within the authorization check. A failed check results in
`invalid_request` unless another error is specified for that failure.
{{error-response}} specifies precedence.

1. Request parameters. The request includes every required parameter
   in {{request}}, including inherited parameters. Only `resource`
   may repeat among those listed. The three type parameters
   (`grant_type`, `requested_token_type` and `subject_token_type`)
   have the specified values. Neither `actor_token` nor
   `actor_token_type` is present. If present, `authorization_details`
   is a JSON array of objects. A `resource` value that does not
   conform to Section 2 of {{RFC8707}} results in `invalid_target`.
   A `scope` value that does not conform to Section 3.3 of {{RFC6749}}
   results in `invalid_scope`. The authorization check evaluates
   `audience`, `resource`, `scope` and individual authorization
   details.

2. Assertion format and signature. The assertion meets the
   requirements in {{assertion-validation}}.

3. Issuer trust. The handle identifies a hop the IdP issued. An
   unknown handle fails because the IdP cannot identify the RAS
   and tenant. For the hop's recorded tenant and ID-JAG audience
   (`aud`), all of the following hold.

   * The issuer (`iss`) is the RAS named in that audience or a CAI
     the tenant authorizes for that RAS's hops ({{issuer-trust}}).
   * The IdP trusts the issuer and signing key for that tenant and
     RAS ({{issuer-trust}}).
   * The IdP permits the issuer's pairing with the actor's identity
     authority for that tenant ({{client-identity}}).

4. Current actor and binding. The `act` claim conforms to
   {{assertion-claims}} and matches the authenticated client's
   canonical actor identity in the chain's tenant ({{client-identity}}).
   A valid DPoP proof demonstrates possession of the `cnf` key
   ({{RFC9449}}). A failed proof check results in the error that
   {{error-response}} specifies for DPoP proofs.

5. Freshness and replay. Allowing for the clock skew in
   {{validation-replay}}, `iat` is not in the future, the assertion has
   not expired, and any `nbf` time has passed (Section 4.1.5 of
   {{RFC7519}}). The `exp` value follows `iat`. The assertion's lifetime
   does not exceed the IdP's maximum ({{assertion-claims}}). The IdP has
   no reservation for the assertion's (`iss`, `jti`) pair
   ({{validation-replay}}).

6. Chain state. Both of the following hold.

   * The chain is active and neither the hop nor any ancestor is
     revoked. The error is `invalid_continuation` if the chain has
     expired or ended, the tenant has withdrawn permission to continue
     the chain, or the hop or an ancestor is revoked
     ({{lifecycle-ending}}).
   * The continuation is within the hop-count limit and any fan-out
     and rate limits ({{lifecycle-limits}}). Failure results in
     `invalid_grant`, not `invalid_continuation`, because exceeding a
     limit prevents a new grant while the chain remains active.

7. Authorization. The actor may continue from this hop and the entire
   grant is authorized ({{continuation-authorization}}).

#### Assertion Format and Signature {#assertion-validation}

The IdP verifies the following properties of `subject_token`.

* The assertion has the signed, compact JWS format and `typ` in
  {{names}}. It is neither encrypted nor nested.
* Each required claim has exactly one value and no prohibited claim is
  present ({{assertion-claims}}).
* The `iss`, `aud`, `identity_continuation_handle`, and `jti` values are
  non-empty strings. The `aud` value exactly matches the IdP's issuer
  identifier.
* The `iat`, `exp`, and optional `nbf` values are NumericDate values.
* Both `act` and `cnf` are JSON objects. Neither contains a member
  prohibited for that claim by {{assertion-claims}}. The `jkt` member
  of `cnf` is present and is a base64url-encoded SHA-256 thumbprint.
  A malformed `cnf` fails this check.
* The `alg` value is on the IdP's allowlist and specifies neither
  `none` nor a symmetric algorithm ({{security-alg}}, {{RFC8725}}).
* The signature verifies with a key from the issuer's trusted
  configuration ({{issuer-trust}}), whatever tenant or RAS that key
  is trusted for. Check 3 in {{validation}} applies that scope once
  the handle identifies the hop. The IdP MAY use `kid` to select
  a configured key. It does not obtain the key from a `jku`, `x5u`, or
  embedded `jwk` header parameter.

#### Authorization of the Continuation {#continuation-authorization}

For the authorization check, the IdP MUST issue an
ID-JAG only if both the chain authorization ({{chain-authorization}})
and current policy permit the actor to continue from the hop and permit
the entire grant, including defaults. The IdP MUST reject the request
if it cannot establish that authorization.

The IdP first applies the following checks, in order.

1. Actor. The client is enabled for the chain's tenant and the actor
   may continue from this hop. Failure results in `access_denied`.

2. Target trust and grant support. The `audience` identifies a RAS
   the IdP trusts. The IdP establishes that the RAS supports the
   DPoP-bound JWT grant ({{onward-redemption}}) through its
   `grant_types_supported` metadata or prior configuration
   (Section 7.1 of {{I-D.parecki-oauth-jwt-dpop-grant}}).
   Failure of either check results in `invalid_target`.

3. Target authorization. The requested audience is permitted, and
   policy permits disclosure of the proposed ID-JAG's entire `act`
   claim to both the client and the target RAS ({{onward-actor}}).
   Failure results in `access_denied`.

Checking the actor first keeps an unauthorized actor from learning
which targets the IdP trusts or permits, and checking the target next
keeps an unusable target from producing grant errors.

After these checks pass, the IdP processes the requested grant as
specified in Section 4.3.3 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}, applying the chain
authorization for the referenced hop and current policy. If the IdP
cannot resolve the user's subject identifier or the actor's client
identifier at the target RAS ({{onward-id-jag}}), the error is
`access_denied`.

The IdP returns `invalid_authorization_details` if it does not
support an authorization detail type or if an object does not
conform to its type definition (Section 5 of {{RFC9396}}). The IdP
can still filter valid details based on policy.

The following table gives the minimum grant for each form of request.
The IdP returns the listed error if it cannot meet that minimum or if
the granted values are not permitted in combination. A request that
includes `scope` uses the first row even if it also includes
`authorization_details`.

| Request | Minimum grant | Error |
|:--------|:--------------|:------|
| `scope` present | At least one requested scope | `invalid_scope` |
| Details only | At least one detail derived from the request | `invalid_authorization_details` |
| Neither | A policy default scope (Section 3.3 of {{RFC6749}}) | `invalid_scope` |

If grant processing fails for more than one reason, the IdP MAY return
any one of the corresponding errors.

When the client omits `resource`, the IdP can issue a grant without
a resource restriction only if both the chain authorization and
current policy permit it. If a restriction is necessary, the IdP
either selects one or more permitted default resources or requires
an explicit `resource`. In the latter case, the omission results in
`invalid_target` (Section 4.3.3 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}).

A request with `authorization_details` can omit `scope` even
when no default exists. This lets an API use a single form of
authorization requirement, as Section 3.1 of {{RFC9396}} recommends.

Target or purpose hints reaching the CAI ({{issuance-checks}})
MUST NOT control the IdP's target decision. Propagated context MUST NOT
expand the authority permitted by the chain authorization and current
policy.

### Successful Response from the IdP {#success-response}

The IdP returns the onward ID-JAG ({{onward-id-jag}}) in the
`access_token` parameter of the response defined in Section 4.3.4
of {{I-D.ietf-oauth-identity-assertion-authz-grant}}. The base
profile governs reporting of the granted scope and authorization
details. If the client omitted `scope` and the IdP applied a default,
the response includes that scope.

The IdP MUST NOT include a `refresh_token`. A renewable credential
could let the workload obtain further grants without fresh CAI
attestation or start a new chain anchored to the refresh token's grant.
Either would bypass the hop's revocation dependencies.

If the client requested authorization details and the IdP grants
none, this document requires the response to include
`authorization_details` with the value `[]`. In this case the ID-JAG
can omit the claim.

Before issuing a new grant, the IdP reserves the assertion
({{validation-replay}}). On success, the IdP MUST record a child hop
of the presented hop before returning an ID-JAG
carrying the resolved target `sub` and the child hop's fresh handle.
A successful idempotent retry returns the previously issued grant
unchanged and creates no new hop or handle ({{recovery-checks}}).

The response has no separate parameter for the handle or chain
expiry. Deployments can signal expiry through task or authorization
state, an optional ID-JAG claim or a management API.

For the response to ToolGateway, see {{example-gateway-continue}}.
For the decoded ID-JAG and its redemption, see {{onward-example}}
and {{example-gateway-terminal}}.

### Error Response from the IdP {#error-response}

Except for HTTP 503, errors follow Section 5.2 of {{RFC6749}} and
Section 2.2.2 of {{RFC8693}}. An invalid or unacceptable subject
token results in `invalid_request` unless a more specific error
applies.

If client authentication fails, the IdP MUST return `invalid_client`.
Otherwise, if processing reaches a step that needs reservation, hop,
or limit state and that state is temporarily unavailable to the IdP,
the IdP MUST reject the request with HTTP status code 503 (Service
Unavailable) and MAY include a `Retry-After` header field
(Section 15.6.4 of {{RFC9110}}). The same applies to a root exchange
that would establish a chain ({{chain-establishment}}). A request that
fails an earlier check needing no such state gets that check's error.
The request-parameter check in {{validation}} needs no such state and
precedes the decision on recovery. An IdP that offers idempotent retry
needs reservation state to determine whether a well-formed request
qualifies for recovery ({{idempotent-retry}}).

If neither applies and the request qualifies for recovery,
the IdP MUST use the error code for the first failed check in
{{recovery-checks}}.

For other failures outside recovery, the IdP MUST return the first
applicable error in this order.

1. If the request fails the request-parameter check in
   {{validation}}, that check determines the error.
2. Otherwise, if the client lacks permission to use the Token Exchange
   grant type, the error is `unauthorized_client`. Whether the actor
   may continue from this hop is a separate authorization check.
3. Otherwise, the first failed check in {{validation}} determines the
   error. If the authorization check fails for more than one reason,
   {{continuation-authorization}} specifies which errors the IdP can
   return. An unverified assertion never determines the response.

The following rules apply to both paths.

* When the IdP reaches the proof check, a missing or invalid DPoP
  proof results in `invalid_dpop_proof` (Sections 4.3 and 5 of
  {{RFC9449}}). This profile adds a comparison of the proof's key with
  the assertion's `cnf` to that check, so a proof signed with another
  key also results in `invalid_dpop_proof`. If the key matches `cnf` and
  the only defect is a missing or incorrect required nonce, the error
  is `use_dpop_nonce` (Section 8 of {{RFC9449}}).
* The IdP withholds chain-state errors until the actor authenticates
  and proves possession of the key. The IdP MUST return
  `invalid_continuation` if the first failed check establishes that
  the handle identifies an issued hop that is permanently unusable.
  The IdP MUST NOT return it otherwise.

For client error handling, see {{client-recovery}}.

### Actor Identity at the IdP {#client-identity}

In a continuation exchange, the IdP authenticates the client and
determines its canonical actor identity.

#### Mapping the Client to an Actor {#actor-identification}

The current actor MUST authenticate as an OAuth client with a credential
that resolves to its canonical actor identity, the (`iss`, `sub`) pair
the IdP holds for that client.

The IdP MUST derive the pair from its registration of the client or
its configuration of the client's credential issuer, independently of
the client authentication method. The IdP MUST NOT accept a
self-asserted mapping.

Unless the registration specifies another identity, `iss` is the
IdP's issuer identifier and `sub` is the `client_id`. For example,
this default applies to a client registered without a workload
identity that authenticates with a client secret or mutual TLS.

The IdP uses the canonical `iss` to identify the actor's identity
authority for issuer pairing ({{validation}}, {{security-trust-model}}).
For {{RFC7523}} client authentication on continuation, the IdP MUST
authorize the client assertion's issuer for the authenticated client.
The configured mapping still determines the actor identity
({{rationale-client-id}}).

On continuation, the IdP MUST match the mapped pair to
(`act.iss`, `act.sub`). The IdP MUST compare both values as
case-sensitive strings without transformation or canonicalization
({{RFC7519}}). It never compares `act` directly with a client identifier.

#### Tenant-Specific Registration {#tenant-registration}

The IdP MUST resolve the identity within the chain's tenant using a
registration for that tenant or one that applies to every tenant.

Without either registration, the request fails as an `act` mismatch
even if both strings match. Whether a resolved client is enabled for
the tenant is an authorization decision ({{continuation-authorization}}).
Recovery of a previously issued grant omits this decision
({{recovery-checks}}).

## Onward ID-JAG Construction and Redemption {#onward-id-jag}

The IdP constructs the onward ID-JAG under Section 3.1 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}. Sections 5.2, 6.2,
and 6.4 of that profile govern subject resolution and target tenant
selection. The table shows how continuation determines the following
claims when present.

| Claim | Source of the value |
|:------|:--------------------|
| `client_id` | Current actor's client identifier at the target RAS |
| `tenant` | User's tenant in the chain authorization |
| `auth_time`, `acr`, `amr` | Recorded root authentication context |
| `act` | Current actor and any inherited `act` ({{onward-actor}}) |
| `cnf` | `jkt` containing the thumbprint of the continuing client's DPoP key |
| `identity_continuation_handle` | Fresh handle for the child hop |

### Subject, Tenant, and Authentication Context {#onward-subject}

A multi-tenant IdP MUST set `tenant` to the user's tenant recorded in
the chain authorization ({{chain-authorization}}). The base profile
takes this value from the subject token. The Identity Continuation
Assertion defines no `tenant` claim.

Where the recorded root authentication context contains `auth_time`,
`acr`, or `amr`, the IdP MUST include them in the onward ID-JAG
unchanged. Continuation MUST NOT extend or strengthen the authentication
context, for example by raising `acr` or adding `amr` beyond the user's
root authentication.

### Actor and Client Identifier {#onward-actor}

The outermost `act` identifies the authenticated current actor
(Section 4.1 of {{RFC8693}}). The assertion supplies no prior actors.
The IdP MUST apply the following rules and table to construct the
onward ID-JAG's `act`.

1. Inherit the `act` claim of the ID-JAG the IdP issued for the hop
   identified by the handle. If that ID-JAG has no `act`, there is
   no inherited actor.
2. If there is an inherited actor, use "Same actor" only if the
   outermost inherited object contains both `iss` and `sub` and they
   exactly match the current actor's canonical (`iss`, `sub`) pair
   ({{client-identity}}). Otherwise use "Different actor", even if
   `sub` matches and `iss` is absent.
3. In each new object, include the current actor's canonical `iss`
   and `sub`. The object can carry other members defined by IdP policy.
   Include other members from the assertion's `act` only if another
   specification profiles their use.

| Inherited actor | Result |
|:----------------|:-------|
| None | Create an object for the current actor. |
| Same actor | Retain the entire inherited object unchanged. |
| Different actor | Nest the inherited object unchanged in the `act` member of a new object for the current actor. |

An unchanged object preserves all member values as JSON values,
including nested actors and extension members. A missing nested
`act` does not mean the chain has no earlier hop
({{security-actor-chain}}).

Hop accounting does not depend on `act` ({{lifecycle-limits}}).
These construction rules alone do not require
the exchanges to conform to the OAuth Actor Profile for Delegation.
Where that profile applies, its limits on visible `act` objects
apply independently of the hop count
(Sections 3.1 and 3.6.1 of {{I-D.ietf-oauth-actor-profile}}).

The onward ID-JAG's `client_id` identifies the current actor's OAuth
client at the target RAS. It can differ from the client identifier
at the IdP. Failure to resolve it results in `access_denied`
({{continuation-authorization}}).

### Example ID-JAG for WikiRAS {#onward-example}

In the ID-JAG returned in {{example-gateway-continue}}, `client_id` is
`wiki-gw-27`, ToolGateway's client identifier at WikiRAS. It differs
from the `sub` in the outer `act`, which keeps ToolGateway's canonical
identity, `tool-gateway`. AgentApp's root ID-JAG has no `act`, so
there is no nested `act`. The `tenant` claim identifies Alice's
tenant at the IdP. WikiRAS uses `acme-wiki` for the same tenant
(`aud_tenant`).

~~~ json
{
  "iss": "https://idp.example/",
  "aud": "https://ras.wiki.example/",
  "sub": "wiki-pairwise-subject",
  "tenant": "tenant-123",
  "aud_tenant": "acme-wiki",

  "client_id": "wiki-gw-27",
  "resource": "https://api.wiki.example/",
  "scope": "wiki.read",

  "auth_time": 1710000200,
  "acr": "urn:example:loa:2",
  "amr": ["pwd", "mfa"],

  "identity_continuation_handle": "Zp3kRt8VbN2wLq6YsD4mXe",

  "act": {
    "iss": "https://gateway.example/",
    "sub": "tool-gateway"
  },

  "cnf": {
    "jkt": "0ZcOCORZNYy-DWpqq30jZyJGHTN0d2HglBV3uiguA4I"
  },

  "iat": 1710000235,
  "exp": 1710000535,
  "jti": "idjag-wiki-01"
}
~~~

### Redeeming the Onward ID-JAG {#onward-redemption}

The onward ID-JAG carries `cnf`. Section 9.11.1.1 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}} recommends that the
client check the binding against its DPoP key. If the client detects
that `cnf.jkt` is missing or does not match that key, it MUST NOT
present the grant to the target RAS.

To redeem the ID-JAG, the client uses the DPoP-bound JWT grant
(`urn:ietf:params:oauth:grant-type:jwt-dpop`) and a fresh proof of
the bound key ({{I-D.parecki-oauth-jwt-dpop-grant}}, Section 9.11.1.2.1
of {{I-D.ietf-oauth-identity-assertion-authz-grant}}).

* A RAS that does not implement continuation can accept this grant
  and may issue a bearer access token under the base profile.
* A continuation-aware RAS follows the binding requirements in
  {{ras-processing}} even if no further continuation occurs.

## Replay Prevention {#validation-replay}

The IdP MUST issue at most one grant per assertion, even if requests
arrive concurrently, by atomically reserving the assertion's (`iss`, `jti`)
pair after validation succeeds and before issuing the grant. Only the
first request can acquire the reservation. Failed validation neither
creates a reservation nor modifies an existing one.

Including `iss` in the reservation key prevents one issuer's assertion
identifiers from interfering with another issuer's replay protection,
even if two CAIs trusted in one tenant use the same `jti` value.

Single use establishes neither RAS acceptance nor the freshness of the
CAI's evidence ({{issuance-checks}}).

The IdP applies the same clock skew to `iat`, `exp`, and `nbf` during
validation ({{validation}}) and to reservation retention. The skew
SHOULD NOT exceed 60 seconds.

The IdP MUST retain the reservation through `exp` plus the permitted
clock skew. If reservation state is temporarily unavailable to the
IdP, the IdP rejects the request ({{error-response}}).

For replay prevention, an IdP without idempotent retry need retain
only the reserved pairs. For recovery, see {{idempotent-retry}}.

## Handling Errors from the IdP {#client-recovery}

For common IdP errors ({{error-response}}), the client can take
the following actions.

| Response | Client action |
|:---------|:--------------|
| `invalid_request` | Correct a malformed request; otherwise obtain a fresh assertion or stop. If a fresh assertion fails the same way, stop ({{permanent-failure}}). See {{lost-response}} for retries. |
| `access_denied` | Stop this attempt. Another actor may have permission. |
| `invalid_target` | Check the audience, resource requirements, and target support for `jwt-dpop`. Correct the request or stop ({{continuation-authorization}}). |
| `invalid_grant` | Check continuation limits ({{client-limits}}). |
| `invalid_continuation` | Stop using this hop ({{permanent-failure}}). |
| `invalid_dpop_proof` | Correct the proof and sign it with the key bound to the assertion. If that key is unavailable, obtain a fresh assertion. |
| `use_dpop_nonce` | Sign a fresh proof with the supplied nonce ({{RFC9449}}). |
| HTTP 503 | Retry after the indicated delay, if any. |

### Permanent Continuation Failure {#permanent-failure}

Only `invalid_continuation` establishes permanent failure of the
presented hop. An ended chain requires a new, authorized root
exchange with an active anchor ({{root-establishment}}). A client
without a suitable subject token depends on the root client for
that exchange. Old handles remain unusable.

For a new grant, an IdP that has discarded an ended chain's hop
records ({{implementation-state}}) cannot resolve the handle and
returns `invalid_request` (check 3 in {{validation}}).

If a well-formed request with a fresh assertion again fails with
`invalid_request`, the chain may have ended or the CAI and the IdP
may map the client to different actor identities (check 4 in
{{validation}}, {{implementation-provisioning}}).

### Continuation Limits {#client-limits}

The `invalid_grant` error does not identify which limit the request
would exceed ({{lifecycle-limits}}). If the client cannot identify
the limit, it can retry with increasing delays for a bounded number
of attempts.

For a rate limit, the client can wait for the policy window to end.
Unless policy changes, a fan-out limit requires another eligible
hop and a per-chain hop-count limit requires another eligible chain.
An exhausted shared hop-count limit prevents continuation on every
chain to which it applies ({{lifecycle-limits}}). A root exchange
that would establish a new chain
under an exhausted shared hop-count limit yields an ID-JAG without a
handle ({{chain-establishment}}), so a later request to the CAI fails
with `invalid_request` ({{assertion-error-response}}). If the IdP
instead returns the original ID-JAG to a retried root exchange, that
ID-JAG keeps its handle.

After `invalid_grant`, the client can reuse the assertion only until
expiry. A new assertion requires all applicable issuance checks
({{assertion-issuance}}).

### Lost Responses and Retries {#lost-response}

After a lost response, the client MAY retry the same assertion if the
IdP offers idempotent retry ({{idempotent-retry}}), or obtain a fresh
assertion.

* To recover the original grant, preserve the request fingerprint
  ({{request-fingerprint}}), authenticate again and sign a fresh
  DPoP proof with the same key.
* A fresh assertion can yield an equivalent grant and a sibling hop.
  Issuance still depends on fresh acceptance evidence and applicable
  limits ({{lifecycle-limits}}).

On retry, `invalid_request` does not distinguish a fingerprint
mismatch, a pending or failed reservation, unsupported retry, or
expiry of the retry window or grant. Retrying the original request
can still succeed if the first presentation was pending or the
failed retry differed from the original.

# Chain Authorization and Lifetime {#lifecycle}

A chain is active only while its anchor and chain authorization
remain valid. Credential and chain lifetimes are independent.

| Expiration | Effect |
|:-----------|:-------|
| Assertion | Only recovery can succeed ({{recovery-checks}}). |
| ID-JAG | The RAS no longer accepts it for redemption. |
| Access token | The client can no longer use it at the resource. |
| Chain | No hop in the chain can continue. |

Revoking a chain authorization, chain or subtree does not invalidate
issued ID-JAGs or access tokens. Redemption just before expiry can
extend access by the token lifetime the RAS selects. A refresh token
can extend access further, though the base profile recommends against
issuing one. Offline attenuation can also leave a credential usable
until expiry ({{decision-rule}}). None of these extends the chain.

## Chain Authorization {#chain-authorization}

The IdP MUST associate each chain with the chain authorization under
which it was established. The IdP determines which root exchanges are
governed by the same permission to continue. It can associate a new
chain with an existing chain authorization only if all of the
following hold.

* That chain authorization has not been revoked.
* Its recorded root facts match the root exchange: the same user,
  tenant, root client, authentication context, and lifecycle anchor.
* Its recorded restrictions are those that apply to the root exchange.

A retry after a lost response or an exchange of a rotated refresh
token for the same grant can meet these conditions. For each chain
authorization that meets them, its shared limits apply to the root
exchange and the resulting chain, even if the IdP associates that
chain with another authorization ({{lifecycle-limits}}).

The IdP records the following information.

* The authenticated user and tenant.
* The authenticated root client ({{root-actor}}).
* The authentication context (`auth_time`, `acr`, `amr`).
* The lifecycle anchor.
* Restrictions on which actors may continue and what authority they
  may obtain.
* Any maximum lifetime of the chain.

The representation is implementation-specific. The association,
root facts, restrictions and any maximum lifetime remain fixed for
the chain's lifetime.
Current policy can narrow access within those bounds ({{validation}}).

The root audience and scope alone neither authorize nor limit later
targets. RAS permissions and CAI attestation confer no onward access.

## Lifecycle Anchors {#lifecycle-anchors}

The IdP resolves the root subject token to a lifecycle anchor
({{root-establishment}}).

* The `sid` claim of an ID Token {{OIDC.FrontChannelLogout}} or a SAML
  `SessionIndex` {{SAML2.Core}} resolves to an active IdP session for
  that user and client.
* A refresh token's OAuth grant can serve as a lifecycle anchor.

The IdP MUST NOT root a chain from an unresolved anchor or an access
token. Authority that does not derive from a user is outside the scope
of this document. The IdP uses `sid` and `SessionIndex` only to
resolve the lifecycle anchor. These identifiers from the root subject
token MUST NOT appear in Identity Continuation Assertions or in access
tokens or other carriers that convey a handle ({{handle-propagation}}).

Support for grant anchors is OPTIONAL. Session anchors alone suffice.
Without grant anchors, the IdP processes a refresh-token subject under
the base profile and omits the continuation handle from any otherwise
authorized ID-JAG ({{chain-establishment}}). Refresh token rotation
does not affect the grant anchor.

## Chain Termination and Revocation {#lifecycle-ending}

A chain MUST NOT outlive its anchor. The IdP MUST bound chain
lifetime by the chain authorization. It MUST support administrative
revocation of an entire chain and MAY revoke a hop's subtree.
It MUST reject continuation on a revoked, expired or ended chain.
If the chain authorization specifies a maximum lifetime, the chain
expires when that interval has elapsed since the IdP established the
chain. Expiry ends the chain.

| Event | Effect |
|:------|:-------|
| Session ends | Chains anchored to that session end. |
| Grant expires or is revoked | Chains anchored to that grant end. |
| Tenant withdraws permission to continue the chain | The chain ends when the IdP observes it. |
| IdP revokes a chain authorization | All chains associated with that authorization end. |
| IdP revokes a chain | All hops in that chain become unusable. |
| IdP revokes a subtree | The hop and its descendants cannot continue. |
| RAS withdraws authorization | The CAI stops issuance on observing it. |

Revoking a chain authorization removes its shared limits from chains
associated with other chain authorizations. Those chains remain
subject to all other applicable limits ({{lifecycle-limits}}).
Revoking an individual chain leaves its chain authorization in place.

Only grant-anchored chains can outlive logout ({{example-background}}),
even if the session produced the grant. Through a policy event or at
the next continuation, the IdP observes that the tenant has withdrawn
permission to continue the chain.
Restoring permission cannot revive an ended chain. Ending a chain
blocks both continuation and recovery ({{recovery-checks}}).

RAS withdrawal can take effect later if the CAI relies on
self-contained evidence ({{issuance-checks}}). Existing assertions
remain subject to {{validation}} or, for recovery, {{recovery-checks}}.
RAS withdrawal alone does not stop continuation from descendants
accepted at other RASes. Ending the chain or revoking the subtree at
the IdP does.

Each deployment determines how users and administrators review and
revoke chains at the IdP. {{GRANT-MGMT}} describes OAuth grant
management for this purpose.

## Limits {#lifecycle-limits}

Each limit applies to a hop, a chain, or, if shared, several chains.

| Limit | Count | Applies to |
|---|---|---|
| Fan-out | Child hops of the presented hop | One hop |
| Hop count | Every hop, including the root | One chain, or several if shared |
| Rate | New continuations issued in a policy-defined window | One chain, or several if shared |

The rate limit counts only successful issuances. Each new grant
is a hop. The hop count includes every hop in the chain, including
siblings, regardless of actor identity ({{onward-actor}}) or
nesting depth.

Tenant policy can set shared hop-count and rate limits on a chain
authorization. A root exchange that meets the conditions for using
an existing chain authorization ({{chain-authorization}}) MUST NOT
evade its shared limits, whether it retries an earlier root exchange
or presents a rotated refresh token of the same grant.

Each shared hop-count limit counts every hop, including the root,
in each chain it covers. A shared rate limit counts only new
continuations in its policy window. Ending a chain does not erase
its contribution to a limit that still applies to other chains.

The IdP MUST enforce a finite hop-count limit on every chain, using
the tenant's configured value or the IdP's default. This prevents a
workload continuing as itself from extending a chain indefinitely.
Fan-out and rate limits are optional tenant controls. Whether this
document should specify a default remains open ({{open-items}}).

The IdP MUST enforce all applicable limits, including shared limits,
so even concurrent exchanges cannot exceed them. For a continuation,
the IdP enforces the limits and reserves the assertion
({{validation-replay}}) as a single outcome. A request rejected
because it would exceed a limit leaves no reservation.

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
  (Section 3 of {{RFC10092}}).

## Resource Authorization Server Metadata {#metadata-ras}

A RAS that binds the `identity_continuation_handle` claim to
authorization state MUST list
`urn:ietf:params:oauth:grant-profile:id-jag-continuation` in its
`authorization_grant_profiles_supported` metadata parameter
{{I-D.ietf-oauth-identity-assertion-authz-grant}}. Listing it indicates
that the RAS recognizes continuation-capable ID-JAGs and binds their
handles ({{ras-processing}}). The base profile alone indicates ordinary
grant processing without handle binding. Advertising the continuation
grant profile does not identify the CAI ({{assertion-token-exchange}}).

A RAS advertising `urn:ietf:params:oauth:grant-profile:id-jag-continuation`
MUST also advertise the base `urn:ietf:params:oauth:grant-profile:id-jag`
profile and the `urn:ietf:params:oauth:grant-type:jwt-bearer` grant type
on which ID-JAG depends
({{I-D.ietf-oauth-identity-assertion-authz-grant}}). It MUST also
advertise `urn:ietf:params:oauth:grant-type:jwt-dpop` because every
onward ID-JAG it redeems carries the `cnf` claim ({{onward-redemption}}).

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

The IdP applies current issuer and key configuration to new grants,
including on existing chains. Recovery follows {{recovery-checks}}.

# Idempotent Retry (Optional) {#idempotent-retry}

An IdP MAY offer idempotent retry by binding the reservation
({{validation-replay}}) to a fingerprint of the first authorized
request. It records reservation state as RESERVED, ISSUED or FAILED,
independently of hop acceptance. These names describe the states an
IdP distinguishes, not a required representation.

Within the retry window, the IdP processes a request as recovery
if the SHA-256 hash of `subject_token` matches that in an ISSUED
reservation. Recovery requires a full fingerprint match and the
other checks in {{recovery-checks}}. All other requests follow
{{validation}}.

## Request Fingerprint and Reservation State {#request-fingerprint}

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

The fingerprint covers only these values. Recovery still requires
fresh client authentication ({{recovery-checks}}), but the client
registration and credential used do not participate in matching.
Another registration of the same canonical actor can therefore recover
the grant by authenticating and proving possession of the `cnf` key.

Recovery preserves the original ID-JAG's `client_id`. A client that
authenticates at redemption still uses the registration identified
by `client_id` at the target RAS (Section 4.4.1 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}).

In addition to the retention required by {{validation-replay}}, an
IdP offering idempotent retry MUST retain the ISSUED reservation, its
fingerprint, and its result for a retry window it defines. The IdP MAY
advertise or document that window.

While the first presentation is pending (RESERVED), a second
presentation fails the replay check ({{validation}}). The client can
retry once the first presentation completes ({{client-recovery}}).

A reservation that has not reached ISSUED before `exp` plus the
permitted clock skew becomes FAILED. This state is final. Subsequent
presentations fail the freshness and replay check in {{validation}},
and the client obtains a fresh assertion.

Application idempotency is out of scope. Discovery of retry support
remains open ({{open-items}}).

## Recovery of an Issued Grant {#recovery-checks}

Recovery ({{idempotent-retry}}) can succeed only within the retry
window and before the issued grant expires. It can succeed after
the assertion expires.

For recovery, the IdP MUST verify the following conditions in order.
A failed check results in `invalid_request` unless the check specifies
another error. {{error-response}} specifies precedence.

1. The requesting client authenticates successfully. Failure results
   in `invalid_client`.
2. The request satisfies the request-parameter check in {{validation}}.
   Failure results in the error that check specifies.
3. The issued grant has not expired.
4. The requester's canonical actor identity resolves within the chain's
   tenant ({{tenant-registration}}).
5. The request matches the fingerprint, including that identity.
6. The DPoP proof demonstrates possession of the `cnf` key. A failed
   proof check results in the error that {{error-response}} specifies
   for DPoP proofs.
7. Neither the hop identified by the assertion nor any ancestor is
   revoked. The chain has not ended, including through chain expiry,
   anchor expiry or withdrawal of permission to continue
   ({{lifecycle-ending}}). Failure results in `invalid_continuation`.

If these checks succeed, the IdP MUST return the grant unchanged.
Otherwise, it MUST reject the request under {{error-response}}.
The IdP never extends or reissues the grant. If the response includes
`expires_in`, it gives the grant's remaining lifetime. After the grant
expires, the client obtains a fresh assertion.

Recovery applies no other validation or policy checks. Changes to issuer
trust or to actor or target authorization do not prevent recovery. This
includes changes to the client's enablement for the chain's tenant and to
its permission to use the grant type.

Revoking only the child hop created by the original exchange blocks
continuation from that child. The client can still recover the
unexpired ID-JAG under the conditions above ({{lifecycle-ending}}).

Recovery adds no hop and consumes no fan-out, hop-count, or rate
budget. Deployments can throttle repeated requests.

# Security Considerations {#security}

This document assumes TLS, correct subject mapping and authorization
by the IdP, and the OAuth guidance in {{RFC9700}}. {{privacy}} covers
correlation and disclosure.

The security considerations address the following adversaries.

* A party that captures an assertion or access token
  ({{security-pop}}).
* A party that holds only a handle ({{chain-id}}).
* A compromised or misdirected workload, including one that presents
  a substituted handle ({{security-authorization}}).
* A rogue or overly trusted actor identity authority
  ({{security-actor-issuers}}, {{security-trust-model}}).
* A compromised RAS or CAI ({{security-topology}}).
* An actor that hides itself or fabricates delegation
  ({{security-actor-chain}}).
* An attacker that substitutes token types, algorithms, or keys
  ({{security-alg}}).

## Sender Constraint and Proof of Possession {#security-pop}

The workload proves possession of its own key at the CAI and IdP.
The CAI binds the assertion to that key ({{assertion-client-auth}}).
The access token is the caller's credential and the assertion is the
workload's, so the CAI does not compare the caller's key with the
workload's key. Verifying the
caller's proof gives the workload no control over the caller's key.
The workload's proof alone cannot establish its association with
the authorization ({{issuance-checks}}).

A chain of proofs links each onward grant to the ID-JAG the RAS
accepted. If that ID-JAG is DPoP-bound, its redeemer proves the bound
key to the RAS, which binds the handle to the resulting authorization
and the access token to that key ({{ras-processing}}). For a direct
request with a sender-constrained access token, the workload verifies
the caller's proof as a resource server ({{handle-propagation}}). It
then authenticates to the CAI and proves its own key, which the CAI
places in `cnf`. For a forwarded request or a scheduled run, the
workload does not see the caller's proof. Authenticated state that
designates the actor takes the place of that verification (check 4 in
{{issuance-checks}}).

For a direct request, the CAI cannot tell from the access token
whether the resource operator received a valid call. A compromised
operator can request continuation with any valid token it holds for
its resource. The CAI's other issuance checks and the IdP's
authorization checks still apply.

A stolen assertion alone satisfies neither client authentication nor
proof of possession. Even an attacker with the workload's client
credential still needs the key bound to the assertion ({{validation}}).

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

A previously issued assertion can remain usable after the CAI stops
issuing assertions for that authorization. Without single use, an
actor whose RAS authorization had lapsed could reuse a consumed
assertion until it expires, for any target the chain authorization
and current policy permit. Single use bounds that exposure to one
grant. Optional recovery returns the same grant
({{recovery-checks}}).

## Authorization Enforcement {#security-authorization}

The IdP applies the authorization for this chain even if the user or
actor has broader access under another ({{chain-authorization}}).

Broad permissions increase the damage a compromised workload can cause.

* If the chain authorization fixes the permitted targets, adding a
  service to tenant policy cannot expand that list.
* If it leaves targets to current policy, adding the service can expand
  access for every active chain under that authorization.

The same distinction applies to actors ({{validation}}).

A substituted handle could continue the wrong user's chain. The CAI
issues assertions only for actors it has authority to associate with
the RAS authorization ({{assertion-client-auth}}). It checks the handle
against that authorization for the workload's request
({{issuance-checks}}). For a scheduled run, taking a
handle from the scheduler would bypass the check against active task
state ({{handle-propagation}}).

Copying root authentication context unchanged prevents an actor from raising
`acr` or `amr` to bypass a target's step-up requirements ({{onward-subject}}).
A grant-anchored chain can outlive the user's session ({{lifecycle-anchors}}),
so targets relying on those claims should also check `auth_time`.

## Trust in Actor Identity Authorities {#security-actor-issuers}

A rogue identity authority or one trusted too broadly could name an
actor in another domain or tenant, letting a workload authenticate to
the IdP as that actor. The IdP determines which authority can name
each actor from client registrations or trusted credential issuer
configuration ({{client-identity}}).

An IdP that maps several client registrations to one canonical actor
treats them as one recipient for recovery when they prove possession
of the same confirmation key ({{request-fingerprint}}). Recovery then
returns the original grant, including inherited actor members, to any
of those registrations. If the target RAS accepts proof of possession
without client authentication, the recovering client can also redeem
the grant with that key under the original `client_id` (Section 4.4.1
of {{I-D.ietf-oauth-identity-assertion-authz-grant}}). A deployment
that needs to keep these registrations separate for recovery assigns
them distinct canonical actor identities.

## Pairing CAIs with Actor Identity Authorities {#security-trust-model}

A tenant might trust a CAI for one domain and an actor identity
authority for another. Trusting both independently could allow the
CAI to attest to an actor outside its domain. The IdP checks that
the tenant permits the pairing and that the CAI can attest to hops
for the accepting RAS ({{issuer-trust}}).

Even an authorized pairing cannot substitute for authenticating the
actor, verifying possession of the key, or authorizing the request
({{validation}}).

## Compromise of a RAS or CAI {#security-topology}

Even when the RAS acts as CAI, its issuer identifier alone establishes
no trust in its keys or issuer pairings. A separate CAI can isolate
signing keys, but the IdP still receives only one attestation.

* A compromised RAS can fabricate acceptance because even a separate
  CAI relies on the RAS for authoritative evidence.
* A compromised separate CAI can attest to a hop the RAS refused.

In either case, the IdP authenticates the requesting client and
verifies that its identity matches the actor named in the assertion
({{actor-identification}}). A compromised CAI can bind the assertion
to a key it controls. Proof of possession of that key provides no
independent protection against CAI compromise. Chain authorization
and current policy bound the effects of compromise in either topology.

{{lifecycle-ending}} covers delays in observing RAS withdrawal.

## Actor Chain Integrity {#security-actor-chain}

An actor could try to hide itself, impersonate a prior actor, or
fabricate a delegation. The IdP matches the assertion's sole actor
to the authenticated client ({{validation}}). The assertion cannot
carry a nested `act` ({{assertion-claims}}), so only the IdP's state
for the referenced hop supplies prior actors ({{onward-actor}}).

Inherited actor objects retain their original member values
({{onward-actor}}). When the same actor continues, the IdP compares
only `iss` and `sub` to establish that match. An extension member such
as the actor's team name can be out of date.

Nested actors are informational (Section 4.1 of {{RFC8693}}).
The `act` claim can omit a root client and does not record every
hop or offline participant. The IdP's hop records are authoritative
for ancestry and revocation. A rule such as "deny if a given actor
ever participated" therefore cannot be enforced from `act` alone.

## Token Substitution and Signature Validation {#security-alg}

The checks in {{assertion-validation}} address three attacks.

* Explicit typing prevents substitution of another JWT, such as an
  ID-JAG, for the assertion.
* The algorithm allowlist prevents downgrade to an unsigned assertion
  or a symmetric algorithm.
* Selecting verification keys only from trusted issuer configuration
  prevents an attacker from substituting a key it controls.

# Privacy Considerations {#privacy}

The ID-JAG client, accepting RAS, CAI, continuing client, and IdP see
the handle. Propagation also exposes it to carrier recipients, including
the audiences of an access token carrying it ({{handle-propagation}}).

Each hop has a distinct opaque handle, so handles provide no common
user identifier across RASes. Parties that see the same handle can
link their observations, and the IdP sees the entire chain. Even with
different handles, similar timing and matching actors in the `act`
claim can reveal a shared transaction.

The client uses the same DPoP key at the CAI, the IdP and the target
RAS in one continuation. These parties can correlate the requests
by the key's thumbprint. To limit correlation across continuations,
clients should avoid reusing a key across unrelated users or sessions
(Section 8 of {{I-D.parecki-oauth-jwt-dpop-grant}}).

The client and target RAS can see inherited actor identifiers and
extension members in the onward ID-JAG. The IdP denies a new grant
if policy forbids disclosure ({{continuation-authorization}}).
Successful recovery returns the original grant without rechecking
disclosure policy, including to another registration of the same
actor ({{recovery-checks}}, {{security-actor-issuers}}).

Descendant grants preserve inherited actor objects unchanged. When
creating an actor object, the IdP can minimize disclosure by including
only members suitable for every later recipient on that branch. This
reduces the risk of a later denial under disclosure policy.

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
: This document, {{metadata-ras}}, {{ras-processing}}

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
  present only when `active` is `true`. {{handle-disclosure}} governs
  exposure of the handle.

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
: This document, {{metadata-idp}}

--- back

# Implementation Considerations {#implementation}

This appendix is non-normative.

## Deployment Topologies {#deployment-topologies}

The RAS can act as CAI, or a separate CAI can attest to the RAS's
hops. Both arrangements use the same client exchanges.

| Property | Co-located CAI | Separate CAI |
|:---------|:---------------|:-------------|
| Assertion issuer | The accepting RAS | A CAI the tenant authorizes for the RAS's hops |
| Authorization evidence | RAS state | RAS state, introspection, or a short-lived, self-contained RAS token ({{separate-cai}}) |
| How the gateway locates the CAI | RAS token endpoint, if it issues assertions by Token Exchange | Local configuration |
| Typical use | One operator runs the domain | A shared RAS or isolated signing keys |
| Example | {{example-gateway}} | {{example}} |

Advertising handle binding alone neither identifies the CAI nor
indicates support for assertion issuance by Token Exchange
({{metadata-ras}}).

Choose the evidence source ({{separate-cai}}) according to how soon
withdrawal needs to take effect. A JWT access token {{RFC9068}} can
reflect stale state. Introspection can establish token activity
without establishing continuation eligibility.

## Client Registration and Provisioning {#implementation-provisioning}

Before deployment, check the following
({{example-gateway-provisioning}}).

* The gateway's resource registration at the CAI.
* Which IdPs the gateway trusts for continuation from each RAS,
  independently of the CAI response ({{assertion-response}}).
* The gateway's credentials at each token endpoint and one DPoP key
  for the three requests in this continuation ({{overview-continuation}},
  {{privacy}}).
* The gateway's actor mapping and issuer pairing at the IdP. The CAI
  and the IdP need to map the gateway's registrations to the same
  canonical actor identity ({{issuance-checks}}, {{actor-identification}}).
  Otherwise every continuation fails the `act` comparison with
  `invalid_request`.
* The gateway's client identifier at the target RAS.
* The target RAS's support for the DPoP-bound JWT grant
  ({{onward-redemption}}). For a target without it, the IdP returns
  `invalid_target` ({{continuation-authorization}}).
* For an IdP with tenant-specific registrations, a gateway
  registration that applies to each tenant whose chains the gateway
  continues ({{tenant-registration}}). The CAI response identifies
  only the IdP, and the assertion names no tenant, so the gateway
  selects its registration from configuration.
* The continuation grant profile in the metadata of each RAS from
  which workloads continue ({{metadata-ras}}). As with the base
  profile, the listing shows that the RAS implements the processing
  rules, not that it accepts a particular request (Section 7.2 of
  {{I-D.ietf-oauth-identity-assertion-authz-grant}}).

## Access Token Reuse {#token-reuse}

A gateway can cache a target access token under the incoming RAS
authorization that led to its issuance. Reuse requires the same
incoming authorization, user, tenant, actor, key, and source hop.
The gateway also checks that the token is valid and covers the request.
Distinct authorizations for the same hop can differ in continuation
eligibility ({{hop-activation}}). Matching user and target alone could
select a sibling hop with different delegation and revocation
dependencies. If the gateway cannot establish a match, it requests
a new token.

After ID-JAG expiry, replacing the access token requires a new
continuation unless the target RAS issued a refresh token.

## Server State {#implementation-state}

* The IdP retains hop records for the life of the chain. It can defer
  building the tree if handles resolve to the same root and chain
  authorization and replay reservations remain in force.
* An IdP that offers idempotent retry retains enough hop and chain
  state to apply the recovery checks ({{recovery-checks}}) throughout
  the retry window, even after the chain ends.
* Storing each hop's issued `act` value, if any, lets the IdP carry
  delegation forward without traversing the tree ({{onward-actor}}).
  Revocation still depends on ancestry.
* The IdP can derive unlinkable handles with a keyed one-way function
  subject to {{chain-id}}.
* The RAS can commit the binding and access token in one transaction.
* For audit, the CAI can log issuance, the IdP can correlate chain
  events, and each RAS can log its local subject.

## Deployment Tests {#deployment-tests}

Testing before deployment can cover the following cases.

* Concurrent redemption of one ID-JAG.
* A crash between issuing an ID-JAG and recording its hop.
* A policy change between continuations.
* A credential from the wrong tenant.
* Local revocation after assertion issuance.

## Design Considerations {#rationale}

### IdP-Mediated Continuation {#decision-rule}

A workload can narrow a credential offline when the next service
accepts its issuer and subject. This is offline attenuation
({{I-D.li-oauth-delegated-authorization}}). Crossing domains can
require a new subject identifier and a fresh policy decision.
Continuation depends on an available IdP trusted by both domains.
Deployments can use offline attenuation within a domain and return to
the IdP when crossing domains. For other trust arrangements, see
{{I-D.fletcher-oauth-txn-token-chaining-profile}}.

### CAI Attestation and ID-JAG Redemption {#rationale-grant-type}

An ID-JAG authorizes the client named in `client_id` to redeem it at
the RAS named in `aud`. An access token authorizes the caller that
presents it. Receiving either token does not authorize the recipient
to present it as its own credential. Direct exchange of either token
under {{RFC8693}} would require additional rules to establish the
recipient's authority to continue and to bind the exchange to its
identity and key ({{open-items}}). The Identity Continuation
Assertion provides both. The CAI attests to the workload's
association with an accepted, eligible authorization and binds the
assertion to the workload's key ({{assertion-issuance}}).

The IdP evaluates the CAI's evidence when deciding whether to issue
the onward ID-JAG.
The target RAS can use its existing ID-JAG redemption interface
without processing the assertion or establishing trust in the CAI.

Asymmetric signing avoids sharing secrets between the CAI and IdP.
TLS protects transport. The workload can read the assertion.

### Per-Hop Handles {#rationale-handles}

A handle per hop lets the IdP revoke a branch independently of its
siblings. Repeated use of a handle is observable ({{privacy}}).

### Actor Identity and Target Client Identity {#rationale-client-id}

Client authentication alone does not establish actor identity
(Section 9.10 of {{I-D.ietf-oauth-identity-assertion-authz-grant}}).
The IdP can map different registrations to the same actor
({{client-identity}}). In the assertion, `act` identifies the workload.
In the ID-JAG, `act` expresses delegation and `client_id` identifies
the client that can redeem the grant at the target RAS
({{onward-actor}}).

The `may_act` claim (Section 4.4 of {{RFC8693}}) can inform the IdP's
decision whether an actor may continue. It provides no evidence of
RAS acceptance and does not resolve the user's subject at the target.

### Authorization Boundary {#rationale-boundary}

Scopes have audience-specific meanings. The IdP enforces cross-target
restrictions through chain authorization and current policy
({{chain-authorization}}). Deployment policy determines whether an
action serves the user's or tenant's purpose. This document defines
no purpose claim or agent authorization model.

Single use limits each assertion to one issued grant. The assertion's
lifetime limits how long the actor can present it for a new grant
({{validation-replay}}).

# Examples {#examples}

These examples are non-normative. The gateway example follows one
request from AgentApp to ToolGateway and then to the wiki API
({{protocol-overview}}). The other examples show how the source of
the continuation handle and the lifetime of the chain can vary.

## Gateway with a Co-located RAS and CAI {#example-gateway}

AgentApp requests the travel policy on Alice's behalf. ToolGateway
validates the request as a resource server, then acts as a client to
obtain a token for the wiki API. It makes three token requests on the
first call. Each response carries its result in `access_token`.

| Server | Request parameter | Value sent | Result |
|:-------|:------------------|:-----------|:-------|
| GatewayRAS | `subject_token` | Gateway token | Assertion |
| IdP | `subject_token` | Assertion | ID-JAG |
| WikiRAS | `assertion` | ID-JAG | Wiki token |

Only the last token authorizes the wiki API call. ToolGateway can
use the continuation assertion without decoding it. It never
receives Alice's ID Token.

### Gateway Configuration {#example-gateway-provisioning}

ToolGateway has client registrations at GatewayRAS, the IdP, and
WikiRAS, each with its own client identifier.

| Server | ToolGateway's client identifier |
|:-------|:--------------------------------|
| GatewayRAS | `gateway-local-42` |
| IdP | `tool-gateway` |
| WikiRAS | `wiki-gw-27` |

ToolGateway uses a separate JWT client assertion addressed to each
server. Each client assertion's `sub` is ToolGateway's client
identifier at that server (Section 3 of {{RFC7523}}). GatewayRAS and
the IdP map their registrations to the same canonical actor identity,
(`https://gateway.example/`, `tool-gateway`). GatewayRAS uses that
pair in the assertion's `act` ({{issuance-checks}}). The IdP derives
it independently when it authenticates ToolGateway
({{actor-identification}}).

ToolGateway also has a DPoP key. It signs a fresh proof with that key
for each token request and each wiki API request, using the method
and URI of that request ({{RFC9449}}).

* GatewayRAS protects `https://gateway.example/` and acts as the CAI.
  GatewayRAS registers ToolGateway as the operator of that resource.
  ToolGateway uses the `token_endpoint` in GatewayRAS metadata
  (Section 2 of {{RFC8414}}).
* ToolGateway trusts the IdP `https://idp.example/` for continuation
  from GatewayRAS. For `tenant-123`, the IdP trusts GatewayRAS to
  attest to its hops and permits its
  pairing with ToolGateway's identity authority,
  `https://gateway.example/` ({{issuer-trust}}). The IdP maps
  ToolGateway to client `wiki-gw-27` at WikiRAS.
* ToolGateway maps the travel policy lookup to the audience
  `https://ras.wiki.example/`, resource `https://api.wiki.example/`,
  and scope `wiki.read`.
* WikiRAS trusts the IdP as an ID-JAG issuer and supports `jwt-dpop`.
  It does not implement continuation. The IdP trusts WikiRAS as a
  target, and its configuration for WikiRAS records `jwt-dpop`
  support ({{continuation-authorization}}).

### GatewayRAS Binds H0 and Issues an Access Token {#example-gateway-root}

AgentApp exchanges Alice's ID Token for an ID-JAG addressed to
GatewayRAS ({{overview-root}}). The IdP anchors the chain to Alice's
session and permits ToolGateway to read from eligible productivity
tools. The wiki is currently eligible.

The decoded root ID-JAG carries the handle for the root hop (H0).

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

AgentApp redeems the ID-JAG using `jwt-bearer`. The root exchange
requires no sender constraint. This ID-JAG has no `cnf` claim, so
GatewayRAS chooses whether to bind the access token to a key
({{ras-processing}}). Here AgentApp sends a DPoP proof at redemption
and GatewayRAS binds the token to that key. AgentApp needs no
support for continuation.

GatewayRAS binds H0 to the authorization when it issues the access
token. The following example shows local state at GatewayRAS.
The `cnf` value records the access token's binding to AgentApp's
DPoP key. ToolGateway proves possession of a different key when it
requests an assertion ({{security-pop}}).

~~~ json
{
  "identity_continuation_handle": "Qm7zXu2VtL9pKe4RaW1nHc",
  "status": "ACCEPTED",
  "continuation_eligible": true,
  "authorization_state": "gw-authz-7a1e",
  "idp": "https://idp.example/",
  "tenant": "tenant-123",
  "client_id": "agent-app",
  "cnf": {
    "jkt": "Eh_kjZzRZXBIkyP-4mu_GuN9nRkVf4xT3Bjqk-b24IY"
  },
  "bound_at": 1710000210
}
~~~

The signed JWT access token carries the same handle and key binding.
The eligibility decision stays at GatewayRAS.

~~~ json
{
  "iss": "https://ras.gateway.example/",
  "aud": "https://gateway.example/",
  "sub": "gateway-pairwise-subject",
  "client_id": "agent-app",
  "scope": "tools.invoke",
  "identity_continuation_handle": "Qm7zXu2VtL9pKe4RaW1nHc",
  "cnf": {
    "jkt": "Eh_kjZzRZXBIkyP-4mu_GuN9nRkVf4xT3Bjqk-b24IY"
  },
  "iat": 1710000210,
  "exp": 1710000810,
  "jti": "at-gw-0001"
}
~~~

AgentApp calls ToolGateway with this access token and a fresh proof.
The following excerpt shows the request headers.

~~~
POST /mcp HTTP/1.1
Host: gateway.example
Authorization: DPoP <gateway-access-token>
DPoP: <agent-app-proof>
~~~

ToolGateway validates the access token, including its issuer,
audience, and expiration, and checks that `tools.invoke` permits
the call. It verifies AgentApp's proof against the request and the
token, including the access token hash (`ath`) and key binding
(Section 7 of {{RFC9449}}). If validation fails, processing stops here.

GatewayRAS could also issue a bearer access token. In that case,
the token omits `cnf` and AgentApp uses the Bearer scheme without a
DPoP proof ({{security-pop}}). ToolGateway uses its own DPoP key
in the following steps in either case.

### ToolGateway Requests an Assertion from GatewayRAS {#example-gateway-ica}

ToolGateway sends the incoming access token as `subject_token`
({{assertion-token-exchange}}). It supplies its own credentials and
proof. It neither forwards AgentApp's proof nor sends the handle as
a parameter. The wiki target and scope appear only in the next
exchange.

~~~
POST /token HTTP/1.1
Host: ras.gateway.example
Content-Type: application/x-www-form-urlencoded
DPoP: <gateway-proof-for-gatewayras>

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange
&requested_token_type=
  urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aidentity-continuation
&subject_token=<gateway-access-token>
&subject_token_type=
  urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token
&client_assertion_type=
  urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer
&client_assertion=<gateway-client-jwt-for-gatewayras>
~~~

GatewayRAS verifies that ToolGateway operates the resource, checks
that the authorization for H0 remains active and eligible, and binds
the assertion to ToolGateway's key ({{assertion-preconditions}}).
For the decoded assertion, see {{assertion-claims}}.

~~~
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<continuation-assertion>",
  "issued_token_type":
    "urn:ietf:params:oauth:token-type:identity-continuation",
  "token_type": "N_A",
  "identity_continuation_authorization_server":
    "https://idp.example/",
  "expires_in": 120
}
~~~

In this exchange and the next, `token_type` is `N_A`. Neither
`access_token` value authorizes an API call. ToolGateway checks
`issued_token_type` in each response ({{access}}) and stops if the
type is missing or differs from the one it requested.

ToolGateway checks that `identity_continuation_authorization_server`
identifies an IdP it trusts for continuation from GatewayRAS.
It retrieves the IdP's metadata and checks that `issuer` exactly
matches that identifier before using
`token_endpoint` ({{assertion-response}}). If either check fails,
ToolGateway stops without sending the assertion or its credentials.

### ToolGateway Requests an ID-JAG from the IdP {#example-gateway-continue}

ToolGateway uses the `access_token` value from GatewayRAS as the
`subject_token`. It identifies WikiRAS in `audience` and the wiki API
in `resource` ({{request}}). It authenticates to the IdP and signs a
new proof with the same key it used at GatewayRAS.

~~~
POST /token HTTP/1.1
Host: idp.example
Content-Type: application/x-www-form-urlencoded
DPoP: <gateway-proof-for-idp>

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange
&requested_token_type=
  urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aid-jag
&subject_token=<continuation-assertion>
&subject_token_type=
  urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aidentity-continuation
&audience=https%3A%2F%2Fras.wiki.example%2F
&resource=https%3A%2F%2Fapi.wiki.example%2F
&scope=wiki.read
&client_assertion_type=
  urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer
&client_assertion=<gateway-client-jwt-for-idp>
~~~

The IdP verifies the assertion, ToolGateway's identity and key, and
the authorization for `wiki.read` ({{validation}}). The incoming
`tools.invoke` scope alone grants no wiki access. The IdP creates
a child hop (H1) and returns the ID-JAG shown in {{onward-example}}.

~~~
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<wiki-id-jag>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:id-jag",
  "token_type": "N_A",
  "expires_in": 300
}
~~~

The IdP omits `scope` because it granted the requested `wiki.read`
scope ({{success-response}}). If the IdP grants less than requested,
ToolGateway checks whether the grant covers the operation before
redeeming the ID-JAG ({{example-gateway-checklist}}).

### ToolGateway Redeems the ID-JAG at WikiRAS {#example-gateway-terminal}

ToolGateway checks that the ID-JAG's `cnf` claim contains the `jkt`
thumbprint of its DPoP key ({{onward-redemption}}). If the check
fails, it stops before contacting WikiRAS. Otherwise, it sends the
`access_token` value from the IdP unchanged in `assertion` and uses
the DPoP-bound JWT grant at WikiRAS. The separate `client_assertion`
authenticates ToolGateway to WikiRAS.

~~~
POST /token HTTP/1.1
Host: ras.wiki.example
Content-Type: application/x-www-form-urlencoded
DPoP: <gateway-proof-for-wikiras>

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Ajwt-dpop
&assertion=<wiki-id-jag>
&client_assertion_type=
  urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer
&client_assertion=<gateway-client-jwt-for-wikiras>
~~~

WikiRAS checks that `client_id` in the ID-JAG identifies the
authenticated client, `wiki-gw-27`. It verifies the proof against
the ID-JAG's `cnf` claim and ignores the child handle. In this
deployment, WikiRAS binds the wiki access token to ToolGateway's key.

~~~
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<wiki-access-token>",
  "token_type": "DPoP",
  "expires_in": 600,
  "scope": "wiki.read"
}
~~~

WikiRAS can narrow the grant, so ToolGateway checks that the access
token's scope covers the lookup. A RAS that does not implement
continuation can return `Bearer` in `token_type` instead
({{onward-redemption}}). If ToolGateway requires DPoP protection, it
discards such a response (Section 5 of {{RFC9449}}). Here
`token_type` is `DPoP`, so ToolGateway signs a fresh proof for the
GET request with `ath` set to the hash of the wiki access token
(Section 7 of {{RFC9449}}).

~~~
GET /pages/travel-policy HTTP/1.1
Host: api.wiki.example
Authorization: DPoP <wiki-access-token>
DPoP: <gateway-proof-for-wiki-api>
~~~

ToolGateway returns the travel policy to AgentApp.

### Reuse and Error Handling {#example-gateway-checklist}

ToolGateway validates each incoming call before checking its cache.
In this example, it matches the incoming authorization by considering
a cached wiki token only if AgentApp presents the same incoming
access token. A second redemption of AgentApp's ID-JAG at GatewayRAS
can create a different authorization for H0, with different
continuation eligibility ({{hop-activation}}).

ToolGateway checks that the user, tenant, actor, key, and source
hop match and that the cached wiki token is valid and covers the
lookup ({{token-reuse}}). If no cached token qualifies, ToolGateway
starts again at {{example-gateway-ica}}. It signs a fresh proof for
each wiki API call.

* If GatewayRAS returns `invalid_request`, ToolGateway stops this
  attempt. The access token might authorize the gateway call but
  have no eligible continuation binding ({{assertion-error-response}}).
* If a token endpoint returns `use_dpop_nonce` with a `DPoP-Nonce`
  header field, ToolGateway retries at that endpoint with a fresh
  proof containing the supplied nonce (Section 8 of {{RFC9449}}).
* If the IdP denies the wiki audience with `access_denied`, ToolGateway
  cannot complete the lookup. Other targets can remain available.
* At the IdP, `invalid_grant` indicates a continuation limit
  ({{client-limits}}). At WikiRAS, it means WikiRAS rejected the
  ID-JAG (Section 4.4.1 of
  {{I-D.ietf-oauth-identity-assertion-authz-grant}}), for example
  because ToolGateway authenticated as a client other than the one
  in `client_id`.
* If the IdP returns `invalid_continuation`, ToolGateway stops using
  this hop for continuation. In this example it depends on AgentApp
  to establish a new chain ({{permanent-failure}}).
* If the IdP response is lost, ToolGateway can obtain a fresh
  assertion. If the IdP supports idempotent retry, ToolGateway can
  instead repeat the same exchange with the original assertion,
  renewed client authentication, and a fresh proof from the same key
  ({{lost-response}}). The IdP issues at most one grant per assertion
  ({{validation-replay}}). Recovery returns that grant. Using a fresh
  assertion can consume another hop.

A later request can receive a partial grant. Suppose AgentApp asks
ToolGateway to update the travel policy, and ToolGateway requests
`wiki.read wiki.write` with a fresh assertion. If current policy
permits only `wiki.read`, the IdP can grant that scope alone. The
response and the ID-JAG then carry `"scope": "wiki.read"`
({{success-response}}). ToolGateway checks the granted scope before
redeeming the ID-JAG. Since the update requires `wiki.write`,
ToolGateway skips redemption and reports the missing permission to
AgentApp instead of repeating the request. If ToolGateway had also
requested authorization details, the IdP would report any changes in
`authorization_details`, using `[]` if it granted none.

### What the Gateway Domain Implements {#example-gateway-implements}

Compared with an ordinary ID-JAG deployment, the gateway domain adds
the following.

* GatewayRAS binds the handle when it redeems a continuation-capable
  ID-JAG, records whether the authorization is eligible for
  continuation, and advertises the continuation grant profile
  ({{ras-processing}}, {{metadata-ras}}). It places the handle in the
  access token and, as the CAI, issues assertions at its token
  endpoint ({{assertion-issuance}}).
* ToolGateway exchanges the incoming access token for an assertion,
  presents the assertion to the IdP with its own credentials and
  DPoP proof, and redeems the onward ID-JAG with the DPoP-bound JWT
  grant ({{token-exchange}}, {{onward-redemption}}).

AgentApp and WikiRAS use the base profile unchanged.

## A Separate CAI and a Transaction Token {#example}

In a second deployment, ExpenseApp calls ExpenseAPI. ExpenseAPI
routes the request to ExpenseService, which needs access to TravelAPI.
The IdP trusts a separate Expense CAI to attest to hops accepted by
ExpenseRAS in this tenant ({{separate-cai}}). The chain authorization
permits `expenses.read` at ExpenseRAS, `trips.read` at TravelRAS, and
`stays.book` at BookingRAS.

### ExpenseAPI Forwards the Request {#example-context}

ExpenseApp redeems its root ID-JAG at ExpenseRAS using `jwt-bearer`
with a DPoP proof. ExpenseRAS binds the root hop (H0) to the
authorization and issues a DPoP-bound access token (AT1) that does
not carry the handle. The binding stays in ExpenseRAS state.

ExpenseAPI verifies AT1 and the proof on the incoming request and
asks the Expense Transaction Token Service (TTS) for a Transaction
Token (TT). The TTS resolves AT1 at ExpenseRAS to obtain H0 and
records the assignment to ExpenseService.

~~~
ExpenseAPI       Expense TTS        ExpenseRAS        ExpenseService
     |                |                  |                   |
     |------AT1------>|                  |                   |
     |                |---resolve AT1--->|                   |
     |                |<----bound H0-----|                   |
     |<--TT with H0---|                  |                   |
     |-----------------request + TT with H0----------------->|
~~~

The following selected claims illustrate a local carrier format
({{handle-propagation}}).

~~~ json
{
  "req_wl": "expense-api",
  "tctx": {
    "identity_continuation": {
      "iss": "https://idp.example/",
      "tenant": "tenant-123",
      "handle": "kW4uJ8pTe2NxA6rQvD1zYs"
    }
  }
}
~~~

The `tctx.identity_continuation` encoding is illustrative. This
document standardizes no carrier schema.

### ExpenseService Exchanges the Transaction Token {#example-ica}

ExpenseService sends the request in {{example-gateway-ica}} to
its configured Expense CAI using its own client credential and
DPoP key. The following form parameters replace the access token
and its type.

~~~
subject_token=<expense-transaction-token>
&subject_token_type=
  urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Atxn_token
~~~

The CAI verifies the Transaction Token and checks the assignment in
the TTS routing state (check 4 in {{issuance-checks}}). The assignment
links ExpenseService to the specific ExpenseRAS authorization for AT1.
The `req_wl` claim identifies ExpenseAPI, which requested the token.
It does not establish the assignment to ExpenseService.

The CAI confirms with ExpenseRAS that this authorization is active,
eligible for continuation, and bound to H0 ({{separate-cai}}).
It issues an assertion identifying the Expense CAI in `iss`
(`https://cai.expenses.example/`) and ExpenseService in `act`.

### ExpenseService and TravelService Continue {#example-third-hop}

ExpenseService presents the assertion to the IdP. The IdP checks
that it trusts the Expense CAI for ExpenseRAS, the RAS recorded for
H0 in this tenant (check 3 in {{validation}}). The IdP issues an
ID-JAG with scope `trips.read`. ExpenseService redeems it at TravelRAS,
which binds the child hop (H1) and issues a DPoP-bound access token
(AT2).

~~~
ExpenseService    Expense CAI     IdP       TravelRAS     TravelAPI
       |               |           |            |             |
       |-exchange TT-->|           |            |             |
       |<--assertion---|           |            |             |
       |----assertion + DPoP------>|            |             |
       |<--------ID-JAG H1---------|            |             |
       |-------jwt-dpop: ID-JAG + DPoP--------->| bind H1     |
       |<------------------AT2------------------|             |
       |-------------call TravelAPI: AT2 + DPoP-------------->|
~~~

The Travel TTS carries H1's handle, `Uc9fB3mHs5LdK7gEnX2wRj`, to
TravelService in a new Transaction Token. TravelService obtains an
assertion from the Travel CAI using its own credential and key.
It requests `stays.book` at BookingRAS. The IdP authorizes the
request and creates a child of H1.

The root ID-JAG (H0) has no `act`, so the ID-JAG for TravelRAS (H1)
identifies only ExpenseService in `act`. The ID-JAG for BookingRAS
identifies TravelService as the current actor and nests the `act`
from H1 unchanged ({{onward-actor}}).

~~~ json
{
  "act": {
    "iss": "https://travel.example/",
    "sub": "travel-service",
    "act": {
      "iss": "https://expenses.example/",
      "sub": "expense-service"
    }
  }
}
~~~

In this example, BookingRAS accepts grants with nested actors.
A BookingRAS that applies the OAuth Actor Profile for Delegation
and refuses pre-chained assertions would reject this ID-JAG at
redemption with `invalid_grant`, even if it supports `jwt-dpop`
(Section 4.2 of {{I-D.ietf-oauth-actor-profile}}).

## Scheduled Continuation {#example-background}

Alice uses AssistantApp to set up a summary of her calendar each
morning. AssistantApp holds a refresh token from Alice's grant. At
setup, it exchanges the refresh token for a root ID-JAG addressed to
PlatformRAS. The IdP anchors the chain to the grant, which outlives
Alice's session ({{lifecycle-anchors}}). At this root exchange,
tenant policy limits onward access to `calendar.read` at CalendarRAS.
The IdP records that restriction in the chain authorization
({{chain-authorization}}).

AssistantApp redeems the ID-JAG and uses the resulting access token
to create the task. PlatformRAS binds H0 to the durable task
authorization and assigns the task to BriefingAgent, a platform
workload.

BriefingAgent holds no refresh token or other credential from Alice's
grant, so it cannot make a root exchange of its own. Each run
continues the chain from H0 instead.

Two records govern each run. Alice's grant anchors the chain, so
revoking the grant ends the chain whatever the task state says
({{lifecycle-ending}}). PlatformRAS's task authorization is local
state with its own status and expiry. Disabling the task stops the
CAI from issuing assertions, even while the chain remains active
({{issuance-checks}}).

The scheduler holds only the task identifier (`task-123`) and sends
it in an authenticated trigger. BriefingAgent authenticates to the
Platform TTS and proves possession of its key. The TTS verifies that
the task is active and assigned to BriefingAgent. It derives H0 from
task state and issues a fresh Transaction Token (TT).

~~~
Scheduler        BriefingAgent        Platform TTS
    |                   |                   |
    |--- task-123 ----->|                   |
    |                   |-task-123 + proof->|
    |                   |                   | Read H0 from task state
    |                   |<-- TT with H0 ----|
~~~

BriefingAgent exchanges the token at the Platform CAI ({{example-ica}}).
The CAI verifies the assignment and confirms with PlatformRAS that
H0 remains bound to the active, eligible task authorization. It
issues a fresh assertion.

BriefingAgent exchanges the assertion at the IdP for an ID-JAG with
scope `calendar.read` and redeems it at CalendarRAS. Each successful
continuation creates a child of H0. Each grant identifies BriefingAgent
(`https://platform.example/`, `briefing-agent`) as the current actor.
These grants are siblings. None inherits `act` from a previous day's
grant ({{onward-actor}}).

At the hop-count limit, an otherwise valid request fails with
`invalid_grant`. Waiting for the next run does not reset the limit
({{client-limits}}). Further runs need a new chain. Only a new root
exchange, such as one by AssistantApp, can establish one, and only if
no shared hop-count limit that applies to that exchange is exhausted
({{lifecycle-limits}}).

### A Target Outside the Chain Authorization {#example-dynamic}

Before the chain reaches that limit, BriefingAgent requests access
to MailRAS using a fresh assertion. The IdP trusts MailRAS, which
supports `jwt-dpop`, and tenant policy permits mail access. The chain
authorization established for Alice's calendar task excludes MailRAS,
so the IdP denies the requested audience
({{continuation-authorization}}).

~~~
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "access_denied"
}
~~~

The denial leaves the calendar authorization in effect.

If the chain authorization instead allows mail access and tenant
policy permits only `mail.read`, the IdP can grant part of a request
for `mail.read mail.send`. In that case, the response and the ID-JAG
both carry `"scope": "mail.read"` ({{success-response}}).

# Open Items for Working Group Discussion {#open-items}

\[\[ To be removed before publication as an RFC ]]

* Who can attest to RAS acceptance and the actor's association with
  the resulting authorization ({{rationale-grant-type}})?
  Could a target-resolved or recipient-bound design replace the
  CAI assertion and supply both forms of evidence? In a
  recipient-bound design, the IdP would
  bind the continuation credential to an intended actor, actor
  class, trust domain, or key.
* Should the root client be able to require or suppress chain
  establishment? Leaving this to tenant policy lets existing
  clients participate unchanged. In {{overview-continuation}},
  the chain authorization and current policy permit `wiki.read`
  even though the incoming token grants only `tools.invoke`, so
  narrowing its own request does not let the root client limit
  onward access.
* Should the chain authorization fix the permitted targets at the
  root exchange, or may it let current policy add targets to an
  active chain ({{security-authorization}})?
* Should a RAS allow continuation from a bearer access token? A
  stolen token can induce an honest gateway to continue, potentially
  to targets added after the root exchange ({{security-pop}}).
* Should continuation support mutual TLS {{RFC8705}} or distinct
  keys for the assertion and the ID-JAG? How would participants
  advertise supported methods?
* Can self-verifying handles support subtree revocation within the
  recommended size? What are the privacy and operational costs?
* Should idempotent retry ({{idempotent-retry}}) remain an optional
  part of this profile or be defined in a separate specification?
  How would clients discover support and the retry window?
* Should the IdP conceal whether an assertion has an issued
  reservation from a client that lacks permission to use Token
  Exchange? Can it do so while preserving recovery after withdrawal
  of that permission ({{recovery-checks}})?
* Should the 300-second lifetime recommendations in {{assertion-claims}}
  be mandatory? Should the IdP advertise the maximum assertion
  lifetime it accepts?
* Should this specification define a default hop-count limit? How
  can a recurring task continue after reaching that limit
  ({{example-background}})?
* Should the IdP be able to remove members from an inherited actor
  object for a particular recipient, instead of denying the grant
  ({{privacy}})?
* Should the IdP check whether the target RAS accepts pre-chained
  assertions before issuing an ID-JAG with a nested `act`? Issuance
  consumes a hop even if redemption fails ({{example-third-hop}}).
* Should a continuing client be able to tell a denial that applies to
  the actor for the entire hop from a denial for the requested
  target? Could the `actor_unauthorized` error of
  {{I-D.ietf-oauth-actor-profile}} express that distinction?

See the [issue tracker][issues] for other open questions.

[issues]: https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues

Possible extensions include client-requested limits or permitted
actors, intra-domain lineage and audit
({{I-D.mcguinness-oauth-actor-receipts}},
{{I-D.mcguinness-oauth-actor-proofs}}), non-user roots, and
RAS-derived narrowing. Such narrowing would require rules for combining
the RAS's constraints with the chain authorization ({{rationale-boundary}}).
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

-03

* Aligned with ID-JAG -06. The continuation request inherits the
  base profile's parameters and grant processing. Allowed partial
  grants, defined minimum grants, and used `access_denied` for
  authorization failures. These include a denied actor, a disallowed
  audience, and a subject or client identifier that the IdP cannot
  resolve at the target. `unauthorized_client` now means only that the
  client lacks permission to use the Token Exchange grant type.
  Specified how the IdP enforces resource restrictions when the
  client omits `resource`.
* Preserved established delegation across hops without treating
  every root client as an actor. Removed the separate actor-lineage
  depth limit and the option to limit disclosed actor depth. The IdP
  instead denies a grant unless policy permits disclosure of its
  entire `act` claim. Replaced the -02 prohibition on inferring actor
  history with an explanation of why a single actor does not imply
  a single hop. Named the OAuth Actor Profile for Delegation as one
  source of a root `act` claim.
* Let the IdP decide which root exchanges share a chain authorization
  when their recorded root facts and restrictions match. A root
  exchange that presents a rotated refresh token, like a retried one,
  cannot evade shared hop-count and rate limits. Revoking a chain
  authorization ends its chains and removes its shared limits from
  other chains.
  When an applicable shared hop-count limit is exhausted, a new
  root ID-JAG omits the handle. Returning the original ID-JAG on
  retry preserves its handle.
* Required the IdP to establish that the target RAS supports the
  DPoP-bound JWT grant before issuing an onward ID-JAG and, for a
  multi-tenant IdP, to set `tenant` from the chain authorization.
  Kept `jkt` as the required confirmation method in the assertion's
  `cnf`, prohibited the other listed confirmation members, and
  clarified that the IdP ignores unknown members. This profile
  requires access-token key binding at a continuation-aware RAS only
  when `cnf` contains `jkt`. A certificate-bound root ID-JAG follows
  the base profile and can yield a bearer access token.
* Revised error precedence. HTTP 503 applies when processing needs
  unavailable reservation, hop, or limit state, including at a root
  exchange that would establish a chain. Fixed the order within a
  check only where errors differ, and moved `resource` and `scope`
  syntax into the request-parameter check, which precedes the decision
  on recovery. Moved optional idempotent retry to its own section
  and replaced per-instance reservation visibility with outcome
  requirements. Limited the fingerprint to the listed values so that
  another registration of the same canonical actor can recover an
  issued grant. The IdP now uses the hash of `subject_token` to
  identify requests for recovery. Recovery still requires a full
  fingerprint match and preserves the original target `client_id`.
* Required the client to trust the IdP independently of the CAI
  response and to verify the issued token type. A client that
  detects a missing or mismatched key binding in the onward ID-JAG
  does not redeem it. The CAI checks eligibility separately for each
  authorization bound to one hop, requires authenticated designation
  of the actor for forwarded and scheduled requests, and maps each
  issuance failure to one error. It returns `access_denied` when the
  actor may not obtain an assertion for the authorization. A request
  to the CAI excludes `authorization_details`.
* Stated that the CAI derives `act` from the canonical actor identity
  the IdP uses, and that a handle in a token or introspection response
  establishes the binding but not eligibility. Defined chain expiry
  and stated that the hop count includes siblings.
* Reorganized the document around one gateway example. Moved
  implementation guidance to Appendix A with the design rationale,
  condensed the security considerations, and cited RFC 10092. Added
  examples of a partial grant and of a scheduled task run by a
  workload other than the root client.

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
