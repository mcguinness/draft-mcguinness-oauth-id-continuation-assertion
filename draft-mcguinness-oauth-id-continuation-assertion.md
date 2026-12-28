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
pi:
  toc: yes
  tocdepth: 4
  sortrefs: yes
  symrefs: yes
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
  RFC7518:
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
  RFC9964:
  I-D.ietf-oauth-identity-assertion-authz-grant:
  I-D.ietf-oauth-transaction-tokens:
  I-D.parecki-oauth-jwt-dpop-grant:
  OIDC.Discovery:
    title: "OpenID Connect Discovery 1.0 incorporating errata set 2"
    target: "https://openid.net/specs/openid-connect-discovery-1_0.html"
    date: 2023-12
    author:
      - org: "OpenID Foundation"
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
  RFC8017:
  RFC8417:
  RFC8705:
  RFC9068:
  RFC9700:
  RFC10092:
  I-D.fletcher-oauth-txn-token-chaining-profile:
  I-D.ietf-oauth-actor-profile:
  I-D.ietf-wimse-arch:
  I-D.li-oauth-delegated-authorization:
  GRANT-MGMT:
    title: "Grant Management for OAuth 2.0"
    target: "https://openid.net/specs/oauth-v2-grant-management.html"
    date: false
    author:
      - org: "OpenID Foundation"

...

--- abstract

This specification defines a continuation profile of the Identity
Assertion JWT Authorization Grant (ID-JAG) for multi-hop cross-domain
access. A service acting for a user can obtain its own ID-JAG to call
another service. The user need not be present, and the service need not
hold the user's identity assertion.

A trusted issuer links the service to an active authorization
established by redeeming an earlier ID-JAG and attests that the
authorization permits continuation. The service presents this evidence
as a short-lived, sender-constrained JSON Web Token (JWT), the Identity
Continuation Assertion, in OAuth 2.0 Token Exchange. The identity
provider decides whether to issue the next ID-JAG. This process can
repeat across services that support continuation.

--- middle

# Introduction

This specification lets a workload acting on a user's behalf obtain
its own Identity Assertion JWT Authorization Grant (ID-JAG) to access
an API in another domain. It applies equally to an API that calls
another API, a workload that receives a forwarded request, and a
workload that runs a scheduled task for the user ({{examples}}).

Under the ID-JAG profile
{{I-D.ietf-oauth-identity-assertion-authz-grant}} (the base profile),
a client exchanges the user's identity assertion at the IdP
Authorization Server (IdP) for an ID-JAG. It redeems that grant at
the first API's Resource Authorization Server (RAS) for an access token.

This specification assumes that the RAS for each API trusts the same
IdP. It also assumes that the IdP can identify the user to each RAS,
even when the APIs use different subject identifiers.

The workload that makes the next call cannot redeem a grant issued
to another client. It may have neither the user's identity assertion
nor a refresh token. This specification adds two steps that let the
workload obtain its own grant for the same user.

1. The workload requests an Identity Continuation Assertion (ICA) from
   a Continuation Assertion Issuer (CAI) trusted by the IdP. The CAI
   binds the assertion to the workload's key. The RAS that accepted
   the earlier ID-JAG can act as the CAI.
2. The workload presents the assertion to the IdP in OAuth 2.0 Token
   Exchange {{RFC8693}} for an ID-JAG addressed to the next API's RAS.

The IdP binds the new ID-JAG to the workload's Demonstrating Proof of
Possession (DPoP) key {{RFC9449}}. The workload uses the DPoP-bound
JWT grant ({{onward-redemption}}) to redeem the ID-JAG at the next
API's RAS for an access token. If that RAS permits continuation,
another workload can repeat these steps from the new authorization.

Each credential has a different purpose. The assertion is evidence for
the IdP, the ID-JAG is a grant for a RAS, and only the access token
authorizes calls to the API.

The assertion carries the opaque handle that the IdP placed in the
earlier ID-JAG. The IdP uses the handle to identify the user and the
restrictions on continuation. The CAI attests to three facts the IdP
cannot infer from issuance.

* The RAS accepted the earlier ID-JAG.
* The resulting authorization is active and permits continuation.
* The workload is associated with that authorization.

The IdP enables continuation according to tenant policy and decides
whether to issue each ID-JAG. Each RAS decides what access to grant and,
if it implements continuation, whether to permit continuation from the
resulting authorization.

The evidence linking a workload to an authorization depends on the
request or task ({{handle-propagation}}). For example, a coding
assistant asks a gateway to read a ticket. The assistant's access
token authorizes the call to the gateway. The gateway needs its own
access token to call the issue tracker, so it starts by presenting
the assistant's token to the CAI. The assistant need not know which
APIs the gateway calls.

{{protocol-overview}} shows the gateway's three token requests to
access the issue tracker. {{minimal-implementation}} lists each
party's responsibilities.

## Relationship to Other Specifications {#relationships}

### Identity Assertion JWT Authorization Grant {#protocol-roles}

The continuation profile builds on the base profile. The base profile
does not allow an ID-JAG to be reused at a different downstream RAS, but
it allows the IdP to issue a new one for each subsequent hop (Section 9.4
of {{I-D.ietf-oauth-identity-assertion-authz-grant}}). The continuation
profile defines how the workload making the next call obtains it.

The client that obtains the first ID-JAG (the root client) uses the base profile
unchanged. The workload requesting the next ID-JAG (the continuing
client) uses the base profile's parameters to identify the next RAS
and the requested access, but presents a different subject token.

Each RAS still trusts the IdP, validates ID-JAGs, resolves users, and
applies local policy. The ID-JAG format and token type remain
unchanged. This specification defines no new access token format.

The continuation profile adds the following capabilities.

* The IdP can include a handle in an ID-JAG. A RAS that implements
  continuation (a continuation-aware RAS) binds it to the authorization
  only when policy permits continuation ({{ras-processing}}). Other
  RASes ignore it.
* The CAI issues a signed assertion for the authorization. The
  continuing client presents it as the subject token
  ({{token-exchange}}).
* The IdP binds the resulting ID-JAG (the onward ID-JAG) to the
  client's DPoP key. Any RAS accepting it needs the DPoP-bound JWT
  grant ({{onward-redemption}}).
* The IdP links each onward ID-JAG to its parent and enforces chain
  authorization and limits ({{lifecycle}}).

### Identity and Authorization Chaining Across Domains {#relationship-chaining}

The ID-JAG specification profiles OAuth Identity and Authorization
Chaining Across Domains {{RFC10092}}, in which the authorization server
in the client's domain issues a grant trusted in the next domain.

In the continuation profile, the IdP issues every ID-JAG. The target
RAS trusts the IdP and need not trust the preceding RAS or CAI.

## Protocol Overview {#protocol-overview}

In this example, Alice asks AgentApp, a coding assistant, to summarize a
ticket. AgentApp asks ToolGateway, a Model Context Protocol (MCP)
gateway, to read the ticket from an issue tracker. GatewayRAS acts as
the Continuation Assertion Issuer (CAI). GatewayRAS and TrackerRAS both
trust Alice's IdP. TrackerRAS does not implement continuation.

Steps 4 and 5 in the figure are the two steps this specification adds.
{{example-gateway}} shows the configuration, HTTP messages, and error
handling.

~~~
  AgentApp        IdP    GatewayRAS        ToolGateway       TrackerRAS
(root client)               (RAS)       (resource server)   (target RAS)
(1)   |  ID Token  |          |                 |                 |
      |----------->|          |                 |                 |
      | ID-JAG for |          |                 |                 |
      | GatewayRAS |          |                 |                 |
      |<-----------|          |                 |                 |
(2)   |         ID-JAG        |                 |                 |
      |---------------------->|                 |                 |
      |      Access token     |                 |                 |
      |<----------------------|                 |                 |
(3)   |      API request with access token      |                 |
      |---------------------------------------->|                 |
      |            |          |                 |                 |
      |            |  GatewayRAS (CAI)     ToolGateway            |
      |            |          |        (continuing client)        |
      |            |          |                 |                 |
(4)   |            |          |   Access token  |                 |
      |            |          |<----------------|                 |
      |            |          |   Continuation  |                 |
      |            |          |    Assertion    |                 |
      |            |          |---------------->|                 |
(5)   |            |   Continuation Assertion   |                 |
      |            |<---------------------------|                 |
      |            |   ID-JAG for TrackerRAS    |                 |
      |            |--------------------------->|                 |
(6)   |            |          |                 |      ID-JAG     |
      |            |          |                 |---------------->|
      |            |          |                 |   Access token  |
      |            |          |                 |<----------------|
~~~

### AgentApp Calls ToolGateway {#overview-root}

AgentApp uses the base profile unchanged. The IdP and GatewayRAS record
what they need for a later continuation.

1. AgentApp exchanges Alice's ID Token at the IdP for an ID-JAG for
   GatewayRAS. If tenant policy permits continuation and the other
   conditions in {{chain-establishment}} hold, the IdP starts a chain,
   records the ID-JAG as its root hop, and includes a continuation
   handle, an opaque reference to that hop.
2. AgentApp redeems the ID-JAG at GatewayRAS for an access token. If
   GatewayRAS permits continuation, it binds the handle to the resulting
   authorization. The access token need not carry the handle
   ({{handle-disclosure}}).
3. AgentApp calls ToolGateway with the access token, and ToolGateway
   validates the call as a resource server.

If the ID-JAG has no handle or GatewayRAS does not bind it, AgentApp can
still make this call, but ToolGateway cannot continue from the
authorization.

### ToolGateway Calls the Issue Tracker API {#overview-continuation}

ToolGateway now acts as a client. For each of the following requests, it
signs a fresh DPoP proof {{RFC9449}} with its own key.

{: start="4"}
4. At GatewayRAS, ToolGateway exchanges the incoming access token for an
   Identity Continuation Assertion bound to its key
   ({{assertion-token-exchange}}). GatewayRAS, acting as the CAI, first
   checks that the authorization is active, permits continuation, and is
   associated with ToolGateway. Before contacting the IdP named in the
   response, ToolGateway verifies that it trusts that IdP for
   continuation from GatewayRAS ({{idp-issuer-validation}}).
5. At the IdP, ToolGateway presents the assertion to obtain an ID-JAG
   for TrackerRAS with the scope `tickets.read` ({{request}}). The IdP
   uses the handle to identify Alice and the chain. The chain
   authorization and current policy determine what ToolGateway can
   obtain. The incoming access token's scope, `tools.invoke`, does not.
6. At TrackerRAS, ToolGateway redeems the ID-JAG with the DPoP-bound JWT
   grant ({{onward-redemption}}). TrackerRAS decides what access to
   grant and issues an access token. It ignores the handle in the
   ID-JAG.

Only the access token from step 6 authorizes calls to the issue tracker
API. ToolGateway can reuse it for later calls under the same incoming
authorization while it remains valid ({{token-reuse}}).

# Conventions and Definitions {#terms}

{::boilerplate bcp14-tagged}

This specification uses "client", "authorization server", "resource
server", "token endpoint", "access token", and "refresh token" as
defined in {{RFC6749}}, "subject token" as in {{RFC8693}}, and "JWT" and
"Claim" as defined in {{RFC7519}}. Section 2.1 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}} defines the IdP
Authorization Server and Resource Authorization Server (RAS) roles.
Section 3 of that specification defines the Identity Assertion JWT
Authorization Grant (ID-JAG).

All requests use HTTPS. HTTP examples are non-normative and follow these
conventions.

* Line breaks and indentation in form-encoded bodies are for display
  only.
* Values in angle brackets are placeholders for complete values.
  Repeated placeholders represent the same value.
* The examples omit HTTP message framing and show JWT claims without
  JOSE headers or signatures.

The following additional terms apply.

Carrier:
: A token or other representation that conveys a continuation handle
  within the RAS's trust domain. Examples include an access token, a
  Transaction Token, and an introspection response.

Chain:
: A tree of hops maintained by the IdP under one chain authorization.

Chain authorization:
: The facts and restrictions the IdP records at the root exchange.
  Together with current policy, they determine who may continue
  and what authority they may obtain ({{chain-authorization}}).

Continuation Assertion Issuer (CAI):
: An issuer the IdP trusts to issue Identity Continuation Assertions for
  authorizations at a RAS. The RAS can act as the CAI
  ({{deployment-topologies}}).

Continuation handle (`identity_continuation_handle`):
: An opaque, unguessable reference the IdP generates for one hop
  ({{chain-id}}).

Continuation-aware RAS:
: A RAS that implements continuation. It decides whether to permit
  continuation from each authorization ({{ras-processing}}).

Continuing client:
: A workload acting as the OAuth client that requests an assertion and
  an onward ID-JAG.

Current actor:
: The workload identified by `act` that presents the assertion.

Hop:
: The IdP's record of an ID-JAG issued in a chain. Each hop except
  the root has an immutable parent. Its ancestry is the path to the
  root.
  The OAuth Actor Profile for Delegation {{I-D.ietf-oauth-actor-profile}}
  uses "hop" for one `act` object ({{onward-actor}}).

Onward ID-JAG:
: An ID-JAG the IdP issues in a continuation exchange
  ({{token-exchange}}).

RAS authorization:
: The authorization a RAS establishes when it accepts an ID-JAG. If a RAS
  accepts the same ID-JAG more than once, it can establish several
  authorizations for one hop and decides separately whether each permits
  continuation ({{hop-activation}}).

Root client:
: The client that makes a root exchange ({{root-actor}}).

Root exchange:
: A Token Exchange under the base profile in which a client presents an
  identity assertion, or a refresh token where supported, to obtain an
  ID-JAG ({{root-request}}).

Root ID-JAG:
: An ID-JAG the IdP issues in a root exchange ({{root-establishment}}).

Tenant:
: The administrative boundary within which the chain and CAI trust are
  configured.

Trust domain:
: An administrative boundary within which workloads can be directly
  authenticated (see {{I-D.ietf-wimse-arch}}). Its identifier is
  deployment-defined.

Workload:
: Software that processes a request or performs an authorized task on a
  user's behalf.

# The Identity Continuation Assertion {#assertion}

The CAI issues the assertion ({{assertion-issuance}}), and the IdP
validates it ({{validation}}). The assertion serves as a Token Exchange
`subject_token` {{RFC8693}} with the token type
`urn:ietf:params:oauth:token-type:identity-continuation`. The JWT
profile of {{RFC7523}} does not apply.

The examples in this section and {{access}} use the scenario in
{{protocol-overview}}.

## JWT Header {#names}

The assertion is a JWT {{RFC7519}} in JSON Web Signature (JWS) Compact
Serialization. Its media type is
`application/oauth-identity-continuation+jwt` ({{iana}}).

The CAI MUST set the JSON Object Signing and Encryption (JOSE) `typ`
header parameter to `oauth-identity-continuation+jwt`. The CAI MUST sign
the assertion with an asymmetric algorithm the IdP accepts
({{security-alg}}). The assertion MUST NOT be encrypted with JSON Web
Encryption (JWE) or use nested signing. The CAI SHOULD identify the
signing key in the `kid` header parameter.

The IdP MUST support both `ES384` and `PS256` {{RFC7518}}, and the CAI
MUST support at least one of them. The CAI and the IdP SHOULD also
support `ML-DSA-65` {{RFC9964}}. An RSA key used to sign assertions MUST
be at least 3072 bits. The IdP decides which supported algorithms it
allows for each CAI ({{assertion-validation}}).

## Claims {#assertion-claims}

In the following example, `act` identifies the current actor, `cnf`
identifies the continuing client's key (Section 6.1 of {{RFC9449}}), and
the handle lets the IdP identify the user.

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
: REQUIRED. One actor object (Section 4.1 of {{RFC8693}}) identifying
  the presenting workload. The CAI attests to that workload's
  association with the accepted authorization ({{issuance-checks}}).
  The assertion grants no downstream authority
  ({{continuation-authorization}}).

  * The `iss` and `sub` members are REQUIRED non-empty strings. These two
    members alone form the canonical actor identity ({{client-identity}}).
  * Additional members MAY describe the actor but MUST NOT affect
    processing defined by this specification unless another
    specification profiles their use.
  * Recipients MUST ignore unknown members.
  * `act` MUST NOT contain `exp`, `nbf`, `aud`, `scope`, `cnf`, or a
    nested `act` ({{assertion-validation}}).

`cnf`:
: REQUIRED. A confirmation claim {{RFC7800}} binding the assertion to
  the actor's proven key. This specification uses only `jkt`.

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

The IdP resolves the user from the hop. The assertion MUST NOT contain
any of the following.

* A top-level `sub`, `auth_time`, `acr`, `amr`, `sid`, or `SessionIndex`
  claim.
* The Token Exchange parameters `audience`, `resource`, `scope`,
  `authorization_details`, or `requested_token_type`. These belong in
  the request.

Other top-level claims MAY appear but MUST be ignored for validation,
authorization, and issuance.

# Multi-Hop Cross-Domain Access {#access}

The exchange and redemption procedures in Sections 4.3 and 4.4 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}} apply at each hop
unless the continuation profile specifies otherwise. The IdP records
one hop for each ID-JAG it issues in a chain.

1. In the root exchange, the IdP establishes a chain and issues the
   root client an ID-JAG containing a continuation handle
   ({{root-establishment}}).
2. A continuation-aware RAS accepts the ID-JAG. If it permits
   continuation, it binds the handle to the resulting authorization
   ({{ras-processing}}).
3. The CAI uses that binding to issue an assertion to the continuing
   client ({{assertion-issuance}}).
4. In the continuation exchange, the IdP validates the assertion and
   evaluates the client's request under the chain authorization and
   current policy. If both permit the request, the IdP issues an onward
   ID-JAG containing a new handle ({{token-exchange}}).
5. The client redeems that ID-JAG at the target RAS
   ({{onward-redemption}}).

If the target RAS permits continuation, it binds the new handle to
the resulting authorization. A workload can then obtain an assertion
for the new hop and continue from it.

{{client-recovery}} covers errors and lost responses. {{lifecycle}}
defines chain authorization, lifetime, and limits.

## Root Exchange at the IdP {#root-establishment}

A chain starts with a root ID-JAG containing
`identity_continuation_handle`. Any ID-JAG with that claim is
continuation-capable.

### Root Exchange Request {#root-request}

The root client sends the Token Exchange request defined in Section 4.3
of {{I-D.ietf-oauth-identity-assertion-authz-grant}}. The subject token
is an ID Token, a Security Assertion Markup Language (SAML) assertion, or
a refresh token where supported. This specification adds no request
parameter. Processing an `actor_token` is outside the scope of both
profiles. See {{example-gateway-root}} for an example root ID-JAG.

### Chain Establishment {#chain-establishment}

For a new root ID-JAG, the IdP MUST establish a chain if all of the
following conditions are met.

* Tenant policy permits continuation for the root exchange. Policy can
  restrict continuation to particular clients, grants, or targets. IdP
  metadata indicates capability only ({{metadata-idp}}).
* The root subject token resolves to a lifecycle anchor
  ({{lifecycle-anchors}}).
* Adding the root hop would respect every applicable shared hop-count
  limit ({{lifecycle-limits}}).

When establishing the chain, the IdP records the chain authorization
({{chain-authorization}}) and MUST include the root handle
({{chain-id}}).

If any condition fails, the IdP MUST NOT establish a chain or include a
handle. It issues any otherwise authorized ID-JAG under the base
profile. The missing handle signals the outcome without identifying the
failed condition.

A session that has ended, or that the IdP has no record of, provides no
anchor. If session, grant, chain, hop, or limit state that the IdP needs
is temporarily unavailable, the IdP rejects the exchange with HTTP 503
instead of issuing an ID-JAG without a handle ({{error-response}}). The
IdP needs no chain state when policy does not permit continuation or no
anchor exists.

For every root or child hop the IdP MUST record the RAS audience
(`aud`). Current tenant configuration determines trusted issuers for
that RAS at each exchange ({{issuer-trust}}).

If the root client repeats the exchange after a lost response, the IdP
MAY establish another chain under the same conditions. If the IdP instead
returns the original ID-JAG, it adds no hop.

### Continuation Handles {#chain-id}

Every onward ID-JAG carries a handle because the target RAS decides
whether to permit continuation ({{ras-processing}}). Handles are
non-secret but sensitive ({{handle-disclosure}}, {{privacy}}).

The IdP MUST include a fresh `identity_continuation_handle` claim in the
ID-JAG for each root hop ({{chain-establishment}}) and child hop
({{token-exchange}}). It MUST NOT reuse a handle across hops.

The handle MUST provide at least 128 bits of unpredictability and MUST
NOT contain user-identifying information. It MUST use only characters
from the base64url alphabet (`A`-`Z`, `a`-`z`, `0`-`9`, `-`, `_`). It
SHOULD NOT exceed 256 characters.

Across a trust boundary, the RAS accepts the handle only in an ID-JAG and
the IdP only in an Identity Continuation Assertion. Neither accepts a
standalone handle. The CAI obtains the handle within the RAS's domain
({{handle-propagation}}).

RASes, resource servers, and CAIs MUST NOT modify the handle. The IdP
MUST use it only to resolve hop state, subject, and policy, never as
authority.

### Root Client {#root-actor}

The IdP records the authenticated root client ({{chain-authorization}}).
Authentication alone does not make that client a prior actor. Only the
root ID-JAG's `act` claim supplies delegation from the root exchange
({{onward-actor}}). The root client can later become an actor by
continuing the chain itself ({{token-exchange}}), but only if it meets
the same issuance checks as any other client ({{issuance-checks}}).

An extension can supply the root ID-JAG's `act` claim, for example
through `actor_token` (Sections 5.2 and 6.3 of
{{I-D.ietf-oauth-actor-profile}}).

The base profile's client authentication rules apply (Section 9.1 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}). The continuation
profile adds no proof-of-possession requirement to the root exchange.

## ID-JAG Processing at the RAS {#ras-processing}

A continuation-aware RAS advertises the continuation grant profile
({{metadata-ras}}). Other RASes ignore handles and process ID-JAGs
under the base profile. Continuation ends there.

When accepting a continuation-capable ID-JAG, a continuation-aware RAS
MUST process it as follows.

1. The RAS applies Section 4.4 of
   {{I-D.ietf-oauth-identity-assertion-authz-grant}}, including local
   authorization. It verifies client authentication, proof of possession,
   or both, as that section requires. For a multi-tenant IdP, the RAS
   validates `tenant` (Sections 4.4.1 and 6.1 of that profile).
2. If the RAS's own policy explicitly permits continuation from the
   resulting authorization, the RAS binds the
   `identity_continuation_handle` claim, the ID-JAG's issuer, its
   `tenant` claim if present, and any confirmed key to the authorization
   state. Otherwise, including when the RAS has no such policy, it does
   not bind the handle.
3. If the `cnf` claim contains a `jkt` member, the RAS binds the access
   token to that key and issues it with `token_type` set to `DPoP`
   (Section 5 of {{RFC9449}}), never as a bearer token.

A bound handle means the RAS permits continuation from that
authorization. The RAS can remove the binding without ending the
authorization.

The DPoP-bound JWT grant applies to every onward ID-JAG and to
DPoP-bound root ID-JAGs ({{onward-redemption}}). For certificate-bound
root ID-JAGs, see Section 9.11.2 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}. Without `cnf` on a
root ID-JAG, local policy determines access token binding.

### Hop Acceptance {#hop-activation}

The IdP records issuance. The RAS records acceptance and decides
whether to bind the handle. The trusted CAI attests to both acceptance
and binding, so the IdP needs no separate acceptance claim or state
synchronization. If the RAS never accepted the ID-JAG, an uncompromised
RAS and CAI cannot supply the required evidence ({{security-topology}}),
so continuation from that hop fails closed.

If the RAS binds the handle, it MUST do so together with issuing the
access token. It exposes the binding only within its trust domain
({{handle-disclosure}}).

Access tokens obtained with one ID-JAG, including by refresh, MUST NOT
support continuation from the hop of a different ID-JAG. Otherwise, a
token could be used to avoid the revocation and restrictions of its own
chain.

The RAS MUST associate all successful redemptions of the same
continuation-capable ID-JAG, including retries, with the same hop. The
validated issuer, handle, and `tenant` claim, if present, identify the
grant. The RAS decides separately for each resulting authorization
whether to bind the handle.

### Handle Disclosure {#handle-disclosure}

The following rules govern disclosure of the handle.

* A RAS can include the handle in an access token. An introspection
  response {{RFC7662}} MAY include the handle in the
  `identity_continuation_handle` member.
* The RAS MUST NOT include a handle in an access token or introspection
  response unless the handle is bound to that token's authorization. It
  MUST NOT include the introspection response member unless `active` is
  `true`.
* A carrier, including an introspection response, SHOULD NOT expose the
  handle to a party unless that party needs to receive, forward, or
  process the carrier for continuation. The RAS decides whether an
  introspection caller needs the handle.
* A resource server that does not participate in continuation need not
  recognize or process the handle.
* Deployments keep handles out of logs and traces. They exclude handles
  from all responses except those that deliver an ID-JAG, an Identity
  Continuation Assertion, or a carrier.

## Assertion Issuance at the CAI {#assertion-issuance}

Every issuance method requires evidence of RAS acceptance, active
permission to continue, and the workload's association with the
authorization.

### Issuance Requirements {#assertion-preconditions}

The CAI MUST set `aud` to the IdP issuer identifier in the RAS binding
({{ras-processing}}). It MUST NOT accept a requester-supplied IdP
audience. It MUST NOT issue a renewable credential such as a refresh
token with the assertion. Renewal could bypass a fresh check of the RAS
authorization.

#### Authentication and Proof of Possession {#assertion-client-auth}

The client MUST authenticate to the CAI and prove possession of its
own key. For Token Exchange, it authenticates at the CAI's token
endpoint (Section 2.3 of {{RFC6749}}) and sends a DPoP proof
{{RFC9449}}. How the domain authenticates the actor is
deployment-specific.

The CAI MUST bind the assertion to the proven key in `cnf`. If the
incoming access token is bound to the caller's key, the workload can
use a different key. The CAI does not compare the two keys
({{security-pop}}).

#### Issuance Checks {#issuance-checks}

Before issuing an assertion, the CAI MUST establish that all of the
following conditions are met.

1. Handle integrity. The CAI obtained the handle through an
   authenticated, confidential, integrity-protected channel or equivalent
   authenticated state. When the subject token carries the handle, its
   integrity protection and the authenticated request satisfy this
   condition.

2. Authentication and proof of possession. The actor has authenticated to
   the CAI and proved possession of the key identified by `cnf`
   ({{assertion-client-auth}}).

3. Actor identity. The CAI has a trusted mapping from the authenticated
   actor to the IdP's canonical actor identity ({{client-identity}}) and
   sets `act.iss` and `act.sub` from it. If that identity differs by
   tenant, the CAI uses the mapping for the tenant in the RAS binding
   ({{ras-processing}}, {{separate-cai}}).

4. Authorization binding. The handle is bound to this request's RAS
   authorization ({{hop-activation}}). The CAI has authority to attest
   to the actor's association with that authorization and verifies the
   condition below that applies to the request.

   * For a direct request, the actor received the access token at a
     resource it operates ({{subject-token-validation}}). The CAI trusts
     the authenticated actor to have received and validated the call,
     including any required proof of possession ({{security-pop}}).
   * For a forwarded request or scheduled run, authenticated domain state
     designates the actor for the request or task. A carrier alone
     cannot establish assignment because a Transaction Token passes
     unchanged to downstream workloads (Section 12.2 of
     {{I-D.ietf-oauth-transaction-tokens}}).

5. Current authorization. Permitted evidence ({{handle-propagation}},
   {{separate-cai}}) shows that this authorization remains active and
   the handle remains bound to it. Another authorization for the same
   hop cannot substitute.

Local restrictions on workload, target, or purpose govern issuance only.
The assertion names the IdP in `aud` and carries no target restriction,
so the workload can request another target. The IdP enforces target
restrictions through chain authorization and current policy
({{continuation-authorization}}).

### Authorization Evidence {#handle-propagation}

Each request identifies exactly one RAS authorization. A subject or
session alone is insufficient. The CAI obtains the bound handle from RAS
state or a carrier and copies it unchanged ({{chain-id}}). It accepts
carriers only within the RAS's trust domain. The requester can select
which authorization to continue but cannot supply or override its handle
separately. The following table lists the evidence for each type of
request.

| Request | Evidence | Processing |
|:--------|:---------|:-----------|
| Direct ({{example-gateway}}) | Incoming access token | If the token is sender-constrained, the resource server first verifies the caller's proof of possession. |
| Forwarded ({{example-context}}) | Carrier derived from the call | The CAI verifies the actor's assignment to the request ({{issuance-checks}}). |
| Scheduled ({{example-background}}) | Durable RAS task authorization | The authenticated actor names the task. The CAI verifies the assignment ({{issuance-checks}}). |

A forwarded request can use a Transaction Token
{{I-D.ietf-oauth-transaction-tokens}}. For a scheduled run using Token
Exchange, the actor names the task to the domain's Transaction Token
Service and presents the resulting Transaction Token to the CAI
({{example-background}}). With another issuance method, the actor can
name the task to the CAI directly ({{other-issuance}}).

Each scheduled run requires a fresh assertion. The CAI MUST resolve the
handle afresh from the active, durable RAS authorization for that task.
A scheduler-supplied handle cannot establish the binding
({{security-authorization}}).

A RAS acting as CAI reads its own binding. The RAS can withdraw the
authorization or remove the binding before the token expires. If the
tenant requires issuance to stop at that point, the CAI SHOULD check RAS
state or use fresh introspection.

When the CAI relies on a self-contained token or a cached introspection
response, it stops issuing assertions when the token expires. The CAI
cannot rely on a cached response alone if the token's expiry is unknown.
The assertion's `exp` SHOULD NOT exceed the token's expiry. Otherwise,
the workload could start a continuation after the supporting evidence
expires ({{lifecycle-ending}}).

#### Evidence Sources for a Separate CAI {#separate-cai}

A separate CAI MUST obtain the handle and evidence that it remains
bound to the active authorization from one of the following
authoritative sources in the RAS's domain.

* RAS authorization state.
* An introspection response.
* A short-lived, self-contained token from the RAS.

A Transaction Token alone is insufficient. The CAI verifies its handle
against one of these sources.

The CAI MUST determine the accepted ID-JAG's issuer from that evidence,
because the handle alone cannot identify it. The CAI can use a configured
issuer instead only if the same IdP issued every ID-JAG for which the CAI
could still accept evidence. If there are several IdPs, the RAS and CAI
agree how the evidence identifies the issuer. If the actor mapping
depends on the chain's tenant, they also agree how the evidence
identifies that tenant ({{issuance-checks}}).

Before relying on a handle in a token or introspection response, the
CAI MUST establish through metadata ({{metadata-ras}}) or configuration
that the RAS followed {{ras-processing}} when producing that evidence.
Advertising the continuation grant profile suffices unless the RAS
might have used an earlier draft ({{deployment-topologies}}).

A handle in a valid token or active response then establishes
acceptance and permission. If evidence is incomplete, the CAI can check
current RAS state for that authorization. Without sufficient evidence
it issues no assertion.

### Issuance by Token Exchange {#assertion-token-exchange}

An OAuth authorization server acting as CAI MAY issue assertions by
Token Exchange {{RFC8693}} at its token endpoint. A RAS acting as CAI
SHOULD support this method. Clients use its `token_endpoint` (Section 2
of {{RFC8414}}) or local configuration for a separate CAI.

#### Assertion Request {#assertion-request}

The client sends a Token Exchange request to the CAI's token
endpoint (Section 2.1 of {{RFC8693}}) with the following parameters, each
exactly once.

`grant_type`:
: REQUIRED. The value `urn:ietf:params:oauth:grant-type:token-exchange`.

`requested_token_type`:
: REQUIRED. The value
  `urn:ietf:params:oauth:token-type:identity-continuation`.

`subject_token`:
: REQUIRED. Either the access token the client received on the call it is
  continuing, or a Transaction Token that carries the hop's handle for a
  forwarded request or scheduled run.

`subject_token_type`:
: REQUIRED. The value `urn:ietf:params:oauth:token-type:access_token` or
  `urn:ietf:params:oauth:token-type:txn_token`
  {{I-D.ietf-oauth-transaction-tokens}}, matching the `subject_token`.

The client MUST NOT include `audience`, `resource`, `scope`,
`authorization_details`, `actor_token`, or `actor_token_type`. The client
requests access at the IdP ({{request}}). The CAI identifies the actor
from client authentication ({{assertion-client-auth}}).

In the following example, the client presents the access token it received
from its caller as the subject token. It authenticates with its own
client assertion and signs the DPoP proof with its own key. For a
Transaction Token, see {{example-ica}}.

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

#### Subject Token Validation {#subject-token-validation}

The CAI MUST verify that `subject_token` matches `subject_token_type`
and meets the corresponding requirements below.

Access token:
: The accepting RAS issued the unexpired token and the CAI attests to
  that RAS's hops. The token is valid for a resource the authenticated
  client operates according to CAI registration or configuration.

  The client acts as resource server (Section 2.3 of {{RFC8693}}). A
  RAS acting as CAI resolves its own token. For a separate CAI, see
  {{separate-cai}}.

Transaction Token:
: The domain's Transaction Token Service issued the token. It is valid
  for the CAI's trust domain under Section 12.2 of
  {{I-D.ietf-oauth-transaction-tokens}} and uses the `typ` value
  specified in Section 9.1 of that specification. It carries the
  hop's handle in a deployment-specific encoding
  ({{handle-propagation}}, {{separate-cai}}).

  The token or authenticated state associated with it also identifies
  the RAS authorization being continued. The handle alone does not,
  because several authorizations can share a hop ({{hop-activation}}).

Other token types, including ID-JAGs and Identity Continuation
Assertions, fail this check ({{assertion-error-response}}). The CAI does
not copy the token's subject into the assertion.

#### Successful Response {#assertion-response}

The CAI returns a Token Exchange response (Section 2.2.1 of {{RFC8693}})
with the following parameters. This specification adds
`identity_continuation_authorization_server`.

`access_token`:
: REQUIRED. The Identity Continuation Assertion ({{assertion}}).

`issued_token_type`:
: REQUIRED. The value
  `urn:ietf:params:oauth:token-type:identity-continuation`.

`token_type`:
: REQUIRED. The value `N_A`, because the assertion is not an OAuth access
  token.

`expires_in`:
: RECOMMENDED. The lifetime of the assertion in seconds.

`identity_continuation_authorization_server`:
: REQUIRED. A JSON string containing the IdP issuer identifier
  ({{RFC8414}}). The CAI MUST set its value to the assertion's `aud`
  claim. The client uses this parameter to identify the IdP without
  decoding the assertion.

The response does not include `refresh_token`
({{assertion-preconditions}}).

Before using the `access_token` value, the client MUST verify that
`issued_token_type` matches the `requested_token_type` it sent. It then
validates the IdP issuer identifier ({{idp-issuer-validation}}).

The following is an example of a successful response.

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

See {{assertion-claims}} for the decoded assertion and
{{example-gateway-ica}} for the client's use of the issuer identifier.

#### Error Response {#assertion-error-response}

The CAI follows Section 5.2 of {{RFC6749}} and Section 2.2.2 of
{{RFC8693}}.

`invalid_client`:
: Client authentication failed.

`invalid_request`:
: The request, subject token, or authorization evidence is invalid.

  * The request includes a prohibited parameter
    ({{assertion-request}}).
  * The subject token fails {{subject-token-validation}}. For example,
    it is unknown, expired, revoked, invalid for the client's resource,
    or inconsistent with `subject_token_type`.
  * The CAI cannot establish handle integrity or binding to the
    authorization, or the token carries a different handle
    ({{issuance-checks}}).
  * The CAI cannot identify the accepted ID-JAG's issuer or, if the actor
    mapping depends on it, the chain's tenant ({{separate-cai}}).
  * The authorization is inactive.

`access_denied`:
: The subject token is valid but the actor cannot obtain an assertion
  for this authorization. Reissuing the token cannot resolve these
  failures.

  * The CAI lacks authority to attest to the actor's association with
    the authorization or has no trusted mapping to a canonical actor
    identity.
  * No authenticated state designates the actor for a forwarded request
    or scheduled run.
  * Local issuance policy denies the request.

`unauthorized_client`:
: The client is not permitted to use this grant type.

`invalid_dpop_proof`:
: The DPoP proof is missing or invalid ({{RFC9449}}).

DPoP nonce processing and the `use_dpop_nonce` error apply unchanged from
{{RFC9449}}.

If the evidence the CAI needs is temporarily unavailable, the CAI MUST
reject the request with HTTP status code 503 (Service Unavailable)
instead of `invalid_request`. It MAY include a `Retry-After` header
field (Section 15.6.4 of {{RFC9110}}).

### Other Issuance Methods {#other-issuance}

Other issuance methods can replace only Token Exchange parameters,
subject token types, response format, and error codes. For example, a
RAS acting as CAI can use authenticated task state without a subject
token.

All other requirements in {{assertion-issuance}} apply. The method
supplies the IdP issuer identifier matching `aud` for client
verification under {{idp-issuer-validation}}.

### Validating the IdP Issuer Identifier {#idp-issuer-validation}

The client MUST verify, independently of the CAI response, that it trusts
the identified IdP for continuation from the accepting RAS before doing
either of the following.

* Retrieving authorization server metadata using the returned issuer
  identifier.
* Sending the assertion or client credentials to the IdP.

The client can use local configuration or federation policy to establish
trust. Without this check, a compromised CAI could direct the client to a
URL or token endpoint of its choice.

If the IdP publishes metadata, the client retrieves it using the issuer
identifier and the `oauth-authorization-server` well-known URI suffix
(Section 3 of {{RFC8414}}). If that location does not return status code
200 with content type `application/json`, the client MAY use the location
defined in Section 4 of {{OIDC.Discovery}} instead.

Before sending the assertion or client credentials to the metadata's
`token_endpoint`, the client MUST verify that the metadata's `issuer`
exactly matches the issuer identifier. If the document from either
location is malformed or its `issuer` is missing or different, the client
stops and does not try the other location.

If the IdP publishes no metadata, the client uses configuration bound to
the issuer identifier. In either case, it establishes that the IdP
supports continuation before sending the assertion ({{metadata-idp}}).

## Continuation Exchange at the IdP {#token-exchange}

The continuing client exchanges the CAI's assertion for an ID-JAG.
It specifies the target RAS and requested access only in this
exchange. The IdP needs a way to resolve the client's identifier at that
RAS ({{onward-actor}}).

### Continuation Request {#request}

The client sends the Token Exchange request defined in Section 4.3
of {{I-D.ietf-oauth-identity-assertion-authz-grant}} to the IdP's
token endpoint. The `grant_type` (Section 2.1 of {{RFC8693}}),
`requested_token_type`, `audience`, `resource`, `scope`, and
`authorization_details` parameters follow the base profile.
The two subject token parameters have the following values.

`subject_token`:
: REQUIRED. An Identity Continuation Assertion ({{assertion}}).

`subject_token_type`:
: REQUIRED. The value
  `urn:ietf:params:oauth:token-type:identity-continuation`.

Of the parameters above, only `resource` may occur more than once.
The IdP treats its values as an order-independent set.

The client MUST NOT include `actor_token` or `actor_token_type`. The
assertion's `act` claim identifies the actor to which the authenticated
client maps ({{client-identity}}).

In the following example, the client requests an ID-JAG with the scope
`tickets.read`. It presents the assertion as the `subject_token`,
authenticates with a separate `client_assertion`, and signs a fresh proof
with the DPoP key it used at the CAI.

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
&audience=https%3A%2F%2Fras.tracker.example%2F
&resource=https%3A%2F%2Fapi.tracker.example%2F
&scope=tickets.read
&client_assertion_type=
  urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer
&client_assertion=<gateway-client-jwt-for-idp>
~~~

### Authentication and Proof of Possession {#continuation-proof}

Client authentication ({{client-identity}}) can use a separate
credential. The client MUST prove possession of the assertion's `cnf`
key with one DPoP proof {{RFC9449}}. The IdP never accepts the
Identity Continuation Assertion as a bearer token ({{RFC7800}}).

The IdP MUST bind the ID-JAG it issues to the key identified by
`cnf.jkt`. The target RAS verifies that binding
({{onward-redemption}}). To rotate the DPoP key, the client obtains a
new assertion bound to the new key. Rotating a separate client
authentication credential does not require a new assertion
({{idempotent-retry}}).

### Actor Identity {#client-identity}

The actor MUST authenticate as an OAuth client whose credential
resolves to its canonical (`iss`, `sub`) pair. The canonical `iss`
identifies the actor's identity authority for issuer pairing
({{validation}}, {{security-trust-model}}).

The IdP MUST derive the pair from client registration or credential
issuer configuration, regardless of authentication method. It MUST NOT
accept a self-asserted mapping. Unless registered otherwise, `iss` is the
IdP issuer identifier and `sub` is the `client_id`. For example, this
default applies to a client registered without a workload identity that
authenticates with a client secret or mutual TLS.

The IdP MUST resolve the pair using a registration for the chain's tenant
or all tenants. Without either registration, the request fails as an
`act` mismatch even if a registration in another tenant maps the client
to the same canonical actor identity. Whether that client is enabled
for the tenant is a separate authorization decision
({{continuation-authorization}}). An idempotent retry skips that decision
({{idempotent-retry}}).

The IdP MUST match the mapped pair to (`act.iss`, `act.sub`). It MUST
compare case-sensitive strings without transformation or canonicalization
({{RFC7519}}). It never compares `act` directly to a client identifier.

For {{RFC7523}} authentication the IdP MUST authorize the client
assertion's issuer for that client or return `invalid_client`. The
configured mapping still determines actor identity
({{rationale-client-id}}).

A client can have a different client identifier at each server
({{example-gateway-provisioning}}). The CAI and the IdP map their own
registrations to the same actor. When issuing the ID-JAG, the IdP uses
the client's registration, not the actor, to look up its client
identifier at the target RAS ({{onward-actor}}). The following figure
shows an example.

~~~
  Client at the CAI                 Client at the IdP
    gateway-local-42                  idp-gateway-83
           |                          |            |
           | mapped by the CAI        | mapped by  | looked up by
           |                          | the IdP    | the IdP
           v                          v            v
      Actor: iss = https://gateway.example/    Client at the target RAS
             sub = tool-gateway                  tracker-gw-27
~~~

### Request Validation {#validation}

The IdP MUST first authenticate the client. Failure results in
`invalid_client` (Section 5.2 of {{RFC6749}}).

The assertion and issuer checks below replace the subject token
validation in Section 4.3.3 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}.

The IdP MUST reject the request if any of the following checks fails. The
first failure in the listed order, across and within checks, determines
the error, which is `invalid_request` unless the check specifies another.

1. Request and grant type. The request is well formed, and the client is
   permitted to make it.

   1. The request includes every parameter that {{request}} requires,
      including inherited parameters. Of the parameters listed there,
      only `resource` may occur more than once.
   2. `grant_type`, `requested_token_type`, and `subject_token_type` have
      the specified values.
   3. `actor_token` and `actor_token_type` are absent.
   4. Any `authorization_details` value is a JSON array of objects.
   5. Each `resource` value conforms to Section 2 of {{RFC8707}}. Failure
      results in `invalid_target`.
   6. Any `scope` value conforms to Section 3.3 of {{RFC6749}}. Failure
      results in `invalid_scope`.
   7. The client may use the Token Exchange grant type. Failure results
      in `unauthorized_client`.
   {: type="a"}

2. Assertion format and signature. The assertion has the required format
   and a valid signature ({{assertion-validation}}).

3. Hop and issuer trust. The handle identifies a hop issued by this IdP.
   For that hop's recorded tenant and RAS audience (`aud`), the following
   are true.

   * The assertion's issuer (`iss`) is that RAS or a CAI the tenant
     authorizes for that RAS's hops ({{issuer-trust}}).
   * The IdP trusts the issuer and signing key for that tenant and RAS
     ({{issuer-trust}}).
   * The IdP permits the issuer's pairing with the actor's identity
     authority for that tenant ({{client-identity}}).

4. Actor and key. The client is the current actor and possesses the
   bound key.

   1. The `act` claim conforms to {{assertion-claims}} and matches the
      authenticated client's canonical actor identity in the chain's
      tenant ({{client-identity}}).
   2. A valid DPoP proof demonstrates possession of the `cnf` key
      (Section 4.3 of {{RFC9449}}). A missing, invalid, or wrong-key
      proof results in `invalid_dpop_proof` (Section 5 of {{RFC9449}}).
      If the key matches and the only defect is a missing or incorrect
      required nonce, the error is `use_dpop_nonce` (Section 8 of
      {{RFC9449}}). An IdP that validated the proof earlier checks only
      the key here.
   {: type="a"}

5. Validity period and replay. The assertion is within its validity
   period and has not been used.

   * Allowing for clock skew ({{validation-replay}}), `iat` and any `nbf`
     are at or before the current time, and `exp` is after it (Sections
     4.1.4 and 4.1.5 of {{RFC7519}}).
   * `exp` follows `iat`, and the lifetime is within the IdP's maximum
     ({{assertion-claims}}).
   * The pair (`iss`, `jti`) is not reserved, unless {{idempotent-retry}}
     permits a matching retry.

6. Chain state and limits. The chain is active and within its limits.

   1. The chain has neither expired nor ended, the tenant still permits
      its continuation, and neither the hop nor any ancestor is revoked.
      Failure results in `invalid_continuation` ({{lifecycle-ending}}).
      The IdP MUST NOT return this error for any other failure.
   2. The continuation respects all hop-count, fan-out, and rate limits
      ({{lifecycle-limits}}). Failure results in `invalid_grant` and
      leaves the chain active.
   {: type="a"}

7. Authorization. The actor may continue from this hop, and the entire
   grant is authorized ({{continuation-authorization}}).

This order reveals the state of a chain only to an authenticated actor
that possesses the `cnf` key. The IdP can use another order only if the
outcome, including the error, is identical.
{{continuation-authorization}} lets the IdP choose among some grant
errors, and {{idempotent-retry}} defines exceptions for retry.

As an exception, once the IdP establishes that the request is well formed
and that the client is permitted to make it, the IdP MAY validate the
DPoP proof before the assertion. It then returns `use_dpop_nonce` if the
only defect it finds is a missing or incorrect required nonce, and
`invalid_dpop_proof` for a missing proof or any other defect. It still
compares the proof's key with `cnf.jkt` in the listed order.

{{implementation-state}} summarizes the IdP's state and how validation,
issuance, and retries affect it.

#### Assertion Format and Signature {#assertion-validation}

The IdP verifies the following properties of the assertion.

* The format and `typ` conform to {{names}}.
* Each required claim has exactly one value, and prohibited claims are
  absent ({{assertion-claims}}).
* `iss`, `aud`, `identity_continuation_handle`, and `jti` are non-empty
  strings. `aud` exactly matches the IdP issuer identifier.
* `iat`, `exp`, and any `nbf` are NumericDate values.
* `act` and `cnf` are JSON objects without prohibited members, and
  `cnf.jkt` is a base64url-encoded SHA-256 thumbprint.
* `alg` specifies an asymmetric signature algorithm on the IdP's
  allowlist for that issuer ({{security-alg}}, {{RFC8725}}). An RSA
  signing key meets the minimum size in {{names}}.
* The signature verifies with a key from the issuer's trusted
  configuration ({{issuer-trust}}).

The IdP MAY select a configured key by `kid`. It never obtains keys from
`jku`, `x5u`, or embedded `jwk` headers.

The IdP can use any verification key configured for the issuer at this
step. Once the handle identifies the hop, the IdP checks that it trusts
the issuer and key for that hop's tenant and RAS ({{validation}}).

#### Replay Prevention {#validation-replay}

The IdP MUST issue at most one grant per assertion by atomically
reserving (`iss`, `jti`) after successful validation and before issuing
the grant. Including `iss` lets different issuers use the same `jti`
independently.

A concurrent request that loses the reservation fails with
`invalid_request`. A request that fails validation leaves reservations
unchanged. For unavailable reservation state, see {{error-response}}.

The IdP MUST retain reservations through `exp` plus clock skew. The same
skew applies to `iat`, `exp`, and `nbf` and SHOULD NOT exceed 60 seconds.
Without idempotent retry ({{idempotent-retry}}), the IdP needs to retain
only the reserved (`iss`, `jti`) pairs.

Single use establishes neither RAS acceptance nor evidence freshness
({{handle-propagation}}).

#### Authorization of the Continuation {#continuation-authorization}

The IdP MUST issue a grant only if both chain authorization
({{chain-authorization}}) and current policy permit the actor to
continue from this hop and permit the entire grant, including defaults.
It MUST reject the request if it cannot establish both.

The IdP first performs the following checks in order.

1. The user's account at the IdP is enabled, the client is enabled for
   the chain's tenant, and the actor may continue from this hop. Failure
   results in `access_denied`.
2. The IdP trusts the RAS identified by `audience` and confirms through
   `grant_types_supported` or configuration that the RAS supports the
   DPoP-bound JWT grant (Section 7.1 of
   {{I-D.parecki-oauth-jwt-dpop-grant}}). Failure results in
   `invalid_target`.
3. The audience is permitted, and policy allows disclosure of the entire
   proposed `act` to the client and target RAS ({{onward-actor}}).
   Failure results in `access_denied`.

This order hides target policy from unauthorized actors and rejects
unusable targets before grant processing.

The IdP then applies Section 4.3.3 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}} with these additional
rules.

* Failure to resolve the user's subject identifier or the client's
  identifier at the target RAS ({{onward-id-jag}}) results in
  `access_denied`.
* When the client omits `resource`, the IdP can issue a grant without
  resource restrictions only if both chain authorization and current
  policy permit it. If a restriction is necessary, the IdP selects one
  or more permitted default resources or requires an explicit
  `resource`. In the latter case, omission results in `invalid_target`.
* Unsupported detail types or objects violating their type definition
  result in `invalid_authorization_details` (Section 5 of {{RFC9396}}).
  Policy can filter valid details.

The following table gives the minimum grant for each form of request.
The IdP returns the listed error if it cannot meet that minimum or if
the granted values are not permitted in combination. The first row
applies whenever `scope` is present, even with `authorization_details`.

| Request | Minimum grant | Error |
|:--------|:--------------|:------|
| `scope` present | At least one requested scope | `invalid_scope` |
| Details only | At least one detail derived from the request | `invalid_authorization_details` |
| Neither | A policy default scope (Section 3.3 of {{RFC6749}}) | `invalid_scope` |

Details-only requests need no default scope (Section 3.1 of
{{RFC9396}}).

If grant processing fails for several reasons, the IdP returns
`invalid_authorization_details` when any detail has an unsupported type
or violates its type definition (Section 5 of {{RFC9396}}). Otherwise
it MAY return any corresponding error.

If the only reason the IdP cannot permit the audience or issue the
minimum grant is that the chain's authentication context (`auth_time`,
`acr`, `amr`) is missing or insufficient, the IdP MAY return
`insufficient_user_authentication` instead of the error specified above.
Section 9.3 of {{I-D.ietf-oauth-identity-assertion-authz-grant}}
describes this error for the initial token exchange.

### ID-JAG Construction {#onward-id-jag}

The IdP constructs the ID-JAG under Section 3.1 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}. Sections 5.2, 6.2,
and 6.4 of that profile govern subject resolution and target tenant
selection. When present, the following claims take their values from the
sources shown.

| Claim | Source of the value |
|:------|:--------------------|
| `client_id` | Client's identifier at the target RAS ({{onward-actor}}) |
| `tenant` | User's tenant in the chain authorization |
| `auth_time`, `acr`, `amr` | Recorded root authentication context |
| `act` | Current actor and any inherited `act` ({{onward-actor}}) |
| `cnf` | `jkt` from the assertion's `cnf` claim |
| `identity_continuation_handle` | Fresh handle for the child hop |

#### Tenant and Authentication Context {#onward-subject}

A multi-tenant IdP MUST set `tenant` in the ID-JAG to the user's
tenant recorded in the chain authorization ({{chain-authorization}}).
The base profile takes this value from the subject token. The assertion
defines no `tenant` claim.

The IdP MUST include any recorded root `auth_time`, `acr`, and `amr`
unchanged. Continuation MUST NOT extend or strengthen authentication
context.

#### Actor and Client Identifier {#onward-actor}

The outermost `act` identifies the current actor (Section 4.1 of
{{RFC8693}}). The IdP MUST construct the new ID-JAG's `act` from the
`act`, if any, in the ID-JAG it issued for the hop identified by the
handle. The assertion supplies no prior actors.

* Without a prior `act`, the IdP creates an object for the current
  actor.
* If `iss` and `sub` in the outermost inherited `act` object exactly
  match the current actor's canonical pair ({{client-identity}}), the
  IdP retains the entire `act` unchanged.
* Otherwise, the IdP nests the inherited `act` unchanged in the new
  actor object's `act` member. This includes an inherited `act` whose
  `sub` matches but that has no `iss`.

The IdP preserves all inherited JSON values, including nested actors
and extensions. Each new object MUST include the current actor's
canonical `iss` and `sub`. The IdP can add policy-defined members only
to new objects. It MUST NOT copy other assertion `act` members unless
another specification profiles their use.

A grant without a nested `act` can still have earlier hops
({{security-actor-chain}}). Hop counts ({{lifecycle-limits}}) are
independent of visible actor limits under Sections 3.1 and 3.6.1 of
{{I-D.ietf-oauth-actor-profile}}. Implementing these rules does not by
itself require support for that profile.

`client_id` is the target RAS's identifier for the client that
authenticated to the IdP (Section 5.1 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}). It can differ from
that client's identifier at the IdP. The actor alone does not determine
it, because several clients can map to one actor.

#### Example ID-JAG {#onward-example}

The following is an example of an ID-JAG that the IdP returns in a
continuation exchange ({{example-gateway-continue}}).

* The `client_id` is `tracker-gw-27`, the client's identifier at the
  target RAS. The outermost `act` identifies the current actor by its
  canonical `iss` and `sub`, `https://gateway.example/` and
  `tool-gateway`.
* The root ID-JAG has no `act`, so there is no nested `act`.
* The `tenant` claim identifies the user's tenant at the IdP. The target
  RAS uses `acme-tracker` for the same tenant (`aud_tenant`).

~~~ json
{
  "iss": "https://idp.example/",
  "aud": "https://ras.tracker.example/",
  "sub": "tracker-pairwise-subject",
  "tenant": "tenant-123",
  "aud_tenant": "acme-tracker",

  "client_id": "tracker-gw-27",
  "resource": "https://api.tracker.example/",
  "scope": "tickets.read",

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
  "jti": "idjag-tracker-01"
}
~~~

### Successful Response {#success-response}

After reserving the assertion ({{validation-replay}}), the IdP MUST
record a child of the presented hop before returning the ID-JAG with
the resolved target `sub` and fresh child handle. A successful retry
returns the same grant without adding a hop or handle
({{idempotent-retry}}).

The IdP returns the response defined in Section 4.3.4 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}. `access_token`
contains the ID-JAG ({{onward-id-jag}}), and `token_type` is `N_A`. The
following parameters have additional rules.

`scope`:
: The granted scope, reported as the base profile requires. This includes
  any default scope applied when the request omitted `scope`.

`authorization_details`:
: The granted details, reported as the base profile requires. If the
  client requested details and the IdP grants none, the response includes
  this parameter with the value `[]`. The ID-JAG can omit the claim in
  this case.

The IdP MUST NOT include `refresh_token` in the response. A renewable
credential could bypass fresh CAI attestation or start another chain
anchored to the refresh token's grant, bypassing the hop's revocation
dependencies.

No separate parameter conveys the handle or chain expiry. Deployments can
signal expiry through task or authorization state, an optional ID-JAG
claim, or a management API.

Before using the `access_token` value, the client MUST verify that
`issued_token_type` matches the `requested_token_type` it sent.

Before redeeming the ID-JAG, the client can also check whether the
granted access is sufficient for the intended operation
({{example-gateway-checklist}}).

See {{example-gateway-continue}} for an example response,
{{onward-example}} for the decoded ID-JAG, and
{{example-gateway-terminal}} for its redemption.

### Error Response {#error-response}

Except for HTTP 503, errors follow Section 5.2 of {{RFC6749}} and
Section 2.2.2 of {{RFC8693}}. {{validation}} specifies the error for
each failure.

If a step requires information that is temporarily unavailable, the IdP
MUST return HTTP 503 and MAY include `Retry-After` (Section 15.6.4 of
{{RFC9110}}). Earlier failures retain their own errors. Such information
includes the following.

* Reservation, chain, hop, and limit state, and the state of the session
  or grant that anchors the chain. This includes root exchanges that would
  establish a chain ({{chain-establishment}}).
* The CAI's signing keys ({{issuer-trust}}).
* The target RAS's metadata, if the IdP uses it to confirm support for
  the DPoP-bound JWT grant ({{continuation-authorization}}).
* The user's account status, and the user's and client's identifiers at
  the target RAS. A known disabled account or missing identifier results
  in `access_denied` instead ({{continuation-authorization}}).

State can become unavailable after reservation, so a 503 does not tell
the client whether the IdP reserved the assertion. The client can retry
as after a lost response ({{lost-response}}). See {{client-recovery}}
for other errors.

### Idempotent Retry (Optional) {#idempotent-retry}

If the IdP's response is lost, the client can send the same request
again. An IdP MAY offer idempotent retry, which returns the original
grant instead of rejecting the reserved assertion.

For reserved assertions, an IdP offering retry applies {{validation}}
and {{error-response}} with two changes.

* The replay check passes if the request matches the one that produced
  the grant and the grant is unexpired. Without a recorded child hop,
  no grant has been issued and the check fails.
* The IdP skips the authorization check ({{continuation-authorization}})
  and all continuation limits. It still verifies that the chain is
  active, the tenant permits continuation of the chain, and neither the
  presented hop nor any ancestor is revoked. A retry adds no hop and uses
  no limit budget.

A request matches the original only if all of the following conditions
are met.

* It comes from the same OAuth client, identified by its client
  identifier at the IdP. A different client mapped to the same actor
  cannot recover the grant because the IdP authorized the grant and its
  disclosures for the original client.
* `subject_token`, `audience`, and `authorization_details` are each
  identical to the original value after form decoding.
* `resource` and `scope` each contain the same set of values as in the
  original request.
* Both requests omit the same parameters from this list.

Each request uses fresh client authentication and a fresh DPoP proof.
Authentication methods or credentials can change. The proof key stays
the same.

On success the IdP MUST return the original grant unchanged. It reports
the grant's scope and authorization details as specified in
{{success-response}}. Any `expires_in` gives the remaining grant
lifetime.

Revoking only the child hop still allows recovery of the original
ID-JAG. The child remains revoked and cannot support continuation
({{lifecycle-ending}}).

## ID-JAG Redemption at the Target RAS {#onward-redemption}

An onward ID-JAG carries `cnf`. Section 9.11.1.1 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}} recommends that the
client check the binding against its DPoP key. If the client detects
that `cnf.jkt` is missing or does not match that key, it MUST NOT
present the grant to the target RAS.

To redeem the ID-JAG, the client uses the DPoP-bound JWT grant
(`urn:ietf:params:oauth:grant-type:jwt-dpop`) and a fresh proof of
the bound key ({{I-D.parecki-oauth-jwt-dpop-grant}}, Section 9.11.1.2.1
of {{I-D.ietf-oauth-identity-assertion-authz-grant}}). This document
abbreviates the grant type as `jwt-dpop`.

A RAS that does not implement continuation can accept this grant and may
issue a bearer access token under the base profile. A continuation-aware
RAS follows the binding requirements in {{ras-processing}} even if no
further continuation occurs.

## Handling Errors and Lost Responses {#client-recovery}

The same error code can have different meanings at different token
endpoints. The `invalid_client` and `unauthorized_client` error codes
(Section 5.2 of {{RFC6749}}) and the `use_dpop_nonce` error code
(Section 8 of {{RFC9449}}) have the same meaning at every endpoint.

The client handles errors from the CAI ({{assertion-error-response}}) as
follows.

`invalid_request`:
: The client corrects the request or obtains a valid subject token. If
  both are already valid, the client stops, because the authorization
  might not permit continuation.

`access_denied`:
: The client stops this attempt. Another subject token for the same
  authorization does not resolve the error.

The client handles errors from the IdP ({{validation}}) as follows.

`invalid_request`:
: The client corrects a malformed request. Otherwise, it obtains a fresh
  assertion or stops. If a fresh assertion results in the same error,
  the client stops ({{permanent-failure}}). For errors on retry, see
  {{lost-response}}.

`access_denied`:
: The client stops this attempt. Another actor or target might be
  permitted.

`invalid_target`:
: The client checks the audience, the resource requirements, and whether
  the target RAS supports `jwt-dpop` ({{continuation-authorization}}). It
  corrects the request or stops.

`invalid_scope`, `invalid_authorization_details`:
: The client corrects the requested access or requests other access that
  is sufficient for the operation. Otherwise, it stops.

`insufficient_user_authentication`:
: The client stops this attempt. Continuation cannot strengthen or renew
  the user's authentication ({{onward-subject}}). After the user
  authenticates again, a new root exchange can establish a chain with the
  new authentication context ({{root-establishment}}).

`invalid_grant`:
: The request would exceed a continuation limit ({{client-limits}}).

`invalid_continuation`:
: The client stops using this hop ({{permanent-failure}}).

The client handles errors from the target RAS (Section 4.4.3 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}) as follows.

`invalid_grant`:
: The client checks that the DPoP proof uses the key in the ID-JAG's
  `cnf` claim and that any client authentication matches its
  `client_id`. If the ID-JAG has expired or cannot be used again, the
  client exchanges a fresh assertion for a new one ({{lost-response}}).
  If the RAS also rejects the new ID-JAG with `invalid_grant`, the
  client stops. For a valid proof that uses the wrong key, the target
  RAS returns this error (Section 5 of
  {{I-D.parecki-oauth-jwt-dpop-grant}}), while the IdP returns
  `invalid_dpop_proof` ({{validation}}).

`access_denied`:
: The client stops. A new ID-JAG does not resolve the error.

If an endpoint returns `invalid_dpop_proof`, the client corrects the
proof. At the IdP, the proof also has to use the key bound to the
assertion. If the key bound to the assertion or ID-JAG is unavailable,
the client starts again with a fresh assertion.

After an HTTP 503 response from any endpoint, the client retries after
the indicated delay, if any ({{lost-response}}).

### Permanent Failure {#permanent-failure}

Only `invalid_continuation` establishes permanent failure of the
presented hop. An ended chain requires a new, authorized root
exchange with an active anchor ({{root-establishment}}). A client
without a suitable subject token depends on the root client for
that exchange. Old handles remain unusable.

If a well-formed request with a fresh assertion again fails with
`invalid_request`, possible causes include the following.

* The chain has ended and the IdP has discarded its hop records
  ({{implementation-state}}), so the IdP cannot resolve the handle
  ({{validation}}).
* The CAI and the IdP map the client to different actor identities
  ({{validation}}, {{implementation-provisioning}}).

### Exceeded Limits {#client-limits}

The `invalid_grant` error from the IdP does not identify which limit the
request would exceed ({{lifecycle-limits}}). If the client cannot
identify the limit, it can retry with increasing delays for a bounded
number of attempts. The limit determines when continuation is possible
again.

* For a rate limit, the client can wait for the policy window to end.
* Unless policy changes, a fan-out limit requires another eligible hop
  and a per-chain hop-count limit requires another eligible chain.
* An exhausted shared hop-count limit prevents continuation on every
  chain it covers ({{lifecycle-limits}}). If the limit also applies to a
  new root exchange, the new ID-JAG omits the handle
  ({{chain-establishment}}), so a later request to the CAI fails with
  `invalid_request` ({{assertion-error-response}}). If the IdP instead
  returns the original ID-JAG when the root client retries the root
  exchange, that ID-JAG keeps its handle.

After the IdP returns `invalid_grant`, the client can reuse the
assertion only until expiry. A new assertion requires all applicable
issuance checks ({{assertion-issuance}}).

### Lost Responses {#lost-response}

After a lost response, the client can recover as follows. Each new
request uses a fresh DPoP proof and, if the client authenticates, fresh
client authentication. A request that presents the same assertion or
ID-JAG again uses the same key.

* If the response from the CAI is lost, the client requests another
  assertion. This adds no hop.
* If the response from the IdP is lost, the client MAY retry the same
  assertion or obtain a fresh one. The client does not need to know
  whether the IdP offers idempotent retry ({{idempotent-retry}}).

  * To retry the same assertion, the client sends a matching request.
    The two requests add at most one hop. If the IdP issued a grant and
    offers idempotent retry, it can return that grant until the
    assertion or the grant expires, whichever is first.
  * A fresh assertion can yield an equivalent grant and a sibling hop,
    in addition to any hop from the first request. Issuance still
    depends on fresh acceptance evidence and applicable limits
    ({{lifecycle-limits}}). If the original grant consumed the last
    available hop, a fresh assertion cannot replace it while that limit
    applies.

* If the response from the target RAS is lost, the client presents the
  same ID-JAG again before it expires ({{token-reuse}}). This adds no
  hop. If the RAS rejects the repeated ID-JAG with `invalid_grant`, the
  client needs a fresh assertion and a new ID-JAG, which adds a hop.
  Idempotent retry at the IdP does not help because it returns the same
  ID-JAG.

On retry at the IdP, `invalid_request` does not indicate which check
failed or whether the IdP offers idempotent retry. Repeating the
original request can still succeed if the IdP had not finished
processing the first one or the failed retry differed from the original.
Otherwise, the client obtains a fresh assertion.

Retrying the exchange does not make a later API call idempotent.

# Chain Authorization and Lifetime {#lifecycle}

A chain is active only while its lifecycle anchor remains valid
({{lifecycle-anchors}}). Credential and chain lifetimes are independent.

| Expiration | Effect |
|:-----------|:-------|
| Assertion | The IdP no longer accepts it, even for a retry ({{idempotent-retry}}). |
| ID-JAG | The RAS no longer accepts it for redemption. |
| Access token | The client can no longer use it at the resource. |
| Chain | No hop in the chain can continue. |

Revoking a chain or subtree does not invalidate issued ID-JAGs or
access tokens. Access can outlast the chain in several ways.

* A client can redeem an ID-JAG just before it expires and use the
  access token for the lifetime the RAS allows.
* A RAS can issue a refresh token, which the base profile discourages.
* An offline credential can remain usable until it expires
  ({{decision-rule}}).

None of these extends the chain's lifetime.

The following figure shows an example chain in which RAS A and RAS B
permit continuation.

~~~
H0  RAS A
|
+-- H1  RAS B
|   |
|   +-- H3  RAS D
|
+-- H2  RAS C
~~~

The chain has four hops. Root H0 has two children, H1 and H2
({{lifecycle-limits}}). Revoking the H1 subtree stops continuation from
H1 and H3 only ({{lifecycle-ending}}).

## Chain Authorization {#chain-authorization}

When establishing a chain, the IdP MUST record the following.

* The authenticated user and tenant.
* The authenticated root client ({{root-actor}}).
* The authentication context available at the root exchange (`auth_time`,
  `acr`, `amr`).
* The lifecycle anchor.
* Restrictions on which actors may continue and what authority they
  may obtain.
* The maximum chain lifetime, if any ({{lifecycle-ending}}).

The recorded values remain fixed for the chain's lifetime. Their
representation is implementation-specific. For actors, and separately
for targets, the chain authorization takes one of two forms.

* It records which ones are permitted. Current policy can deny any of
  them but cannot add others.
* It records that current policy determines which ones are permitted. A
  policy change can then expand access while the chain is active
  ({{security-authorization}}).

The first form applies unless the chain authorization records the second.

For example, suppose that tenant policy changes to permit RAS E. If the
chain authorization permits only RAS B, RAS C, and RAS D, RAS E remains
excluded from that chain. If the chain authorization leaves the choice
of targets to current policy, RAS E becomes eligible.

Root audience and scope alone neither authorize nor limit later
targets. RAS permissions and CAI attestation confer no onward access.

If several RAS authorizations share a hop and a continuing actor, the
assertion does not identify which authorization supports the request.
Separate chains let the IdP enforce different restrictions for each
authorization ({{example-background}}).

## Lifecycle Anchors {#lifecycle-anchors}

The IdP resolves the root subject token to one of two anchors
({{root-establishment}}).

* Session. The identity assertion resolves to an active IdP session for
  the user and client. The IdP can use the ID Token's `sid`
  {{OIDC.FrontChannelLogout}}, the SAML `SessionIndex` {{SAML2.Core}},
  or its own record of the assertion it issued.
* OAuth grant. Support for this anchor is OPTIONAL. Refresh token
  rotation preserves the OAuth grant. If the IdP does not support
  this anchor, it processes refresh-token subjects under the base
  profile and omits the handle from the ID-JAG ({{chain-establishment}}).

The IdP MUST NOT root a chain from an unresolved anchor or access
token. This specification covers only user-derived authority.

Root `sid` and `SessionIndex` serve only to resolve the anchor. They
MUST NOT appear in assertions, access tokens conveying a handle, or
other handle carriers ({{handle-propagation}}).

## Chain Termination and Revocation {#lifecycle-ending}

A chain MUST NOT outlive its anchor. The IdP MUST bound its lifetime by
the chain authorization. If the chain authorization sets a maximum
lifetime, the IdP measures it from chain establishment. The chain ends
when that period expires.

The IdP MUST support administrative chain revocation and MAY revoke a
subtree. It MUST reject continuation on revoked, expired, or ended
chains.

| Event | Effect |
|:------|:-------|
| Session ends | Chains anchored to that session end. |
| OAuth grant expires or is revoked | Chains anchored to that grant end. |
| User's account at the IdP is disabled | The IdP issues no new ID-JAGs in the user's chains while the account is disabled. This alone does not end the chains. |
| Tenant withdraws permission to continue the chain | The chain ends when the IdP observes it. |
| IdP revokes a chain | No hop in that chain can support further continuation. |
| IdP revokes a subtree | The hop and its descendants cannot continue. |
| RAS withdraws the authorization or its handle binding | The CAI stops issuing assertions when it observes the withdrawal. |

Only grant-anchored chains can survive logout, even when that session
produced the grant ({{example-background}}).

* The IdP observes tenant withdrawal through a policy event or at the
  next continuation. Withdrawal then ends the chain permanently,
  blocking continuation and idempotent retry ({{idempotent-retry}}).
  Changes to root exchange, actor, or target policy alone leave the
  chain active.
* Revoking one chain does not revoke other chains that share its
  lifecycle anchor or limits.
* Revoking a subtree does not prevent an actor from obtaining an
  equivalent ID-JAG through another active hop. For example, a fresh
  assertion for the parent can yield an equivalent ID-JAG on a sibling
  hop if authorization, policy, and limits permit. Revoking the chain
  blocks continuation from all its hops. Blocking equivalent ID-JAGs
  through other chains requires policy.
* RAS withdrawal affects only that authorization. Self-contained tokens
  ({{handle-propagation}}) and cached introspection (Section 4 of
  {{RFC7662}}) can delay detection. Existing assertions remain subject
  to {{validation}}. Other authorizations on the hop and descendants at
  other RASes can still continue unless the IdP revokes the subtree or
  ends the chain.

Each deployment determines how users and administrators review and
revoke chains at the IdP. {{GRANT-MGMT}} describes OAuth grant
management for this purpose.

## Continuation Limits {#lifecycle-limits}

| Limit | Count | Applies to |
|---|---|---|
| Fan-out | Child hops of the presented hop | One hop |
| Hop count | Every hop, including the root | One chain, or several chains that share a limit |
| Rate | New continuations issued in a policy-defined window | One chain, or several chains that share a limit |

In the example chain in {{lifecycle}}, the hop count is four. H0 has a
fan-out of two, and H1 has a fan-out of one.

The IdP MUST enforce a finite hop-count limit per chain using the
tenant's setting or the IdP default. The limit bounds how many ID-JAGs
can result from one root exchange. Without it, a workload could extend a
chain indefinitely by continuing as itself.

Fan-out and rate limits are optional. The IdP MAY share hop-count or
rate limits across chains under tenant policy, for example by grant
or session.

* The IdP counts all branches and siblings regardless of actor or `act`
  depth ({{onward-actor}}). Each root counts toward any shared
  hop-count limit.
* Only successful continuations count toward rate limits.
* Shared counts MUST include every covered chain, including ended
  chains and chains established by a retry or with a rotated refresh
  token.

The IdP MUST enforce every applicable limit even under concurrency.
For a continuation, the IdP enforces the limits and reserves the
assertion ({{validation-replay}}) as a single outcome.

* Limit rejection leaves no reservation.
* Losing the reservation race yields `invalid_request` even if a limit
  would also be exceeded.

# Metadata and Trust Configuration {#metadata}

## IdP Metadata {#metadata-idp}

An IdP that supports this specification SHOULD advertise support with
the following authorization server metadata parameter {{RFC8414}}.

`identity_continuation_supported`:
: OPTIONAL. Boolean, default `false`. Indicates whether the IdP accepts
  the `urn:ietf:params:oauth:token-type:identity-continuation` subject
  token type and issues continuation-capable ID-JAGs. This flag adds
  only the continuation capability, so an IdP that sets it also lists
  the ID-JAG token type `urn:ietf:params:oauth:token-type:id-jag` in
  `identity_chaining_requested_token_types_supported` (Section 7.1 of
  {{I-D.ietf-oauth-identity-assertion-authz-grant}}).

A client can establish that the IdP supports continuation through this
metadata or trusted configuration. If `identity_continuation_supported`
is absent or `false`, the client can proceed only if trusted
configuration establishes support. Support does not establish trust in
the IdP ({{idp-issuer-validation}}).

The following is an excerpt from the metadata of an IdP that supports
continuation.

~~~ json
{
  "issuer": "https://idp.example/",
  "token_endpoint": "https://idp.example/token",
  "grant_types_supported": [
    "authorization_code",
    "urn:ietf:params:oauth:grant-type:token-exchange"
  ],
  "identity_chaining_requested_token_types_supported": [
    "urn:ietf:params:oauth:token-type:id-jag"
  ],
  "identity_continuation_supported": true
}
~~~

## RAS Metadata {#metadata-ras}

A RAS that binds handles MUST list
`urn:ietf:params:oauth:grant-profile:id-jag-continuation` in
`authorization_grant_profiles_supported`
{{I-D.ietf-oauth-identity-assertion-authz-grant}}. This indicates
compliance with {{ras-processing}}. The base profile alone indicates no
binding. Neither identifies the CAI ({{assertion-token-exchange}}).

A RAS listing the continuation profile MUST also advertise the base
`urn:ietf:params:oauth:grant-profile:id-jag` profile, which requires
`jwt-bearer` (Section 7.2 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}). It MUST also
advertise `urn:ietf:params:oauth:grant-type:jwt-dpop` because every
onward ID-JAG it redeems carries the `cnf` claim ({{onward-redemption}}).

The following is an excerpt from the metadata of a continuation-aware
RAS. It lists the Token Exchange grant type because it also acts as the
CAI. The IdP obtains the keys that verify its assertions from `jwks_uri`
({{issuer-trust}}).

~~~ json
{
  "issuer": "https://ras.gateway.example/",
  "token_endpoint": "https://ras.gateway.example/token",
  "jwks_uri": "https://ras.gateway.example/jwks.json",
  "grant_types_supported": [
    "urn:ietf:params:oauth:grant-type:jwt-bearer",
    "urn:ietf:params:oauth:grant-type:jwt-dpop",
    "urn:ietf:params:oauth:grant-type:token-exchange"
  ],
  "authorization_grant_profiles_supported": [
    "urn:ietf:params:oauth:grant-profile:id-jag",
    "urn:ietf:params:oauth:grant-profile:id-jag-continuation"
  ]
}
~~~

A RAS that redeems onward ID-JAGs without implementing continuation
lists `jwt-dpop` but omits the continuation grant profile.

## Issuer Trust Configuration {#issuer-trust}

The IdP configures trust as follows.

* The IdP MUST authorize pairings of CAIs and actor identity authorities
  per tenant. Trusting each separately is insufficient
  ({{security-trust-model}}).
* The IdP MUST scope CAI trust by issuer, keys, tenant, and the RAS
  whose hops the CAI attests.
* The IdP MUST determine the tenant from authenticated material and
  never from requester-supplied input.
* The IdP applies current issuer and key configuration to every
  continuation request, including idempotent retries and requests on
  existing chains.

If the CAI uses the issuer identifier of an OAuth authorization server,
the IdP obtains the CAI's signing keys from the `jwks_uri` in that
server's metadata ({{RFC8414}}). For CAIs without such a `jwks_uri`, the
IdP uses authenticated configuration. The IdP MUST refresh remotely
obtained keys under a bounded cache policy. Once the refresh takes
effect, a key removed from the JWK Set can no longer validate
assertions.

If no cached key matches an assertion's `kid`, the IdP SHOULD refresh
remotely obtained keys before rejecting the assertion. Otherwise, a
client could treat a routine key change at the CAI as a permanent
failure ({{permanent-failure}}). If the refresh fails, the keys are
temporarily unavailable ({{error-response}}). The IdP can limit how
often assertions cause a refresh.

# Security Considerations {#security}

This specification assumes TLS, correct subject mapping and
authorization by the IdP, and the OAuth guidance in {{RFC9700}}.
{{privacy}} covers correlation and disclosure.

This specification addresses the following threats.

* A stolen assertion or access token ({{security-pop}}).
* An exposed handle ({{chain-id}}).
* Compromised or misdirected workloads ({{security-authorization}}).
* Rogue or overly trusted identity authorities
  ({{security-actor-issuers}}, {{security-trust-model}}).
* Compromised RASes or CAIs ({{security-topology}}).
* Impersonation or fabricated delegation ({{security-actor-chain}}).
* Token, algorithm, or key substitution ({{security-alg}}).

## Sender Constraint and Proof of Possession {#security-pop}

The caller proves possession of its key when redeeming a DPoP-bound
ID-JAG. A continuation-aware RAS binds the access token to that key
({{ras-processing}}). The workload proves possession of its own key at
the CAI and IdP ({{assertion-client-auth}}). The CAI binds the
assertion to the workload's key without comparing it to the caller's.

Proof of possession alone cannot establish the workload's association
with the authorization ({{issuance-checks}}).

* For direct requests, the resource server verifies any required caller
  proof ({{handle-propagation}}) without gaining control of the
  caller's key. The CAI cannot tell from the token alone whether a
  valid call occurred. A compromised operator can present any valid
  token for its resource, subject to the remaining checks.
* For forwarded and scheduled requests, authenticated state identifies
  the assigned actor. The workload does not see the caller's proof.

The consequences of theft depend on the credential.

* With a stolen assertion, an attacker still needs client
  authentication and the bound key ({{validation}}).
* With a stolen bearer access token, an attacker can induce an honest
  workload to continue to any permitted target, even beyond the token's
  audience. The legitimate workload's proof succeeds. Binding the token
  to the caller's key prevents this use of a stolen token alone.

A RAS can issue bearer access tokens for root ID-JAGs without `cnf` or
with certificate binding (Section 9.11.2 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}).

After the CAI stops issuance, each outstanding assertion can still
yield one grant before expiry. Single use limits this exposure per
assertion. Idempotent retries return the same grant
({{idempotent-retry}}).

## Authorization Enforcement {#security-authorization}

The IdP applies the authorization for this chain even if the user or
actor has broader access under another chain ({{chain-authorization}}).

The audience and scope of the incoming access token do not limit onward
access. A compromised workload that holds a valid token for its API can
request any access that the chain authorization and current policy permit
it to obtain. Recording narrow restrictions in the chain authorization
limits this exposure.

If the chain authorization leaves the choice of actors or targets to
current policy ({{chain-authorization}}), a later policy change can
expand the access of an existing chain, including one that outlives
logout.

A looping or compromised workload can exhaust the chain's hop count.
Fan-out limits cap children per hop and rate limits slow exhaustion
({{lifecycle-limits}}).

A substituted handle could continue the wrong user's chain. The CAI
guards against this in three ways.

* It checks the handle against the specific authorization and verifies
  its authority to attest to the actor's association with that
  authorization ({{issuance-checks}}). A scheduler-supplied handle
  would bypass active task state ({{handle-propagation}}).
* It addresses the assertion to the issuer of the accepted ID-JAG.
  Otherwise a hostile IdP could insert another IdP's handle into its
  grant and cause continuation from a hop the RAS never accepted
  ({{separate-cai}}).
* A separate CAI confirms that the RAS applied the binding rules before
  relying on a handle. Otherwise a RAS might permit continuation simply
  by copying every handle into its tokens ({{separate-cai}}).

Preserving root `acr` and `amr` prevents an actor from claiming
stronger authentication to bypass step-up ({{onward-subject}}). Targets
should also check `auth_time` because a grant-anchored chain can
outlive logout ({{lifecycle-anchors}}).

## Trust in Actor Identity Authorities {#security-actor-issuers}

A rogue or overly trusted authority could impersonate actors across
domains or tenants. Client registration or trusted credential issuer
configuration determines who can name each actor ({{client-identity}}).

## Pairing CAIs with Actor Identity Authorities {#security-trust-model}

Independent trust in a CAI and an identity authority could let the CAI
name actors outside its domain. The IdP checks the tenant's permitted
pairings and the CAI's authority for the accepting RAS
({{issuer-trust}}).

Default identities share the IdP as their authority, so pairing cannot
separate them by domain. The IdP can assign domain-specific identities
or restrict which clients may continue ({{client-identity}}). Actor
authentication, proof of possession, and authorization still apply
({{validation}}).

## Compromise of a RAS or CAI {#security-topology}

An issuer identifier alone establishes no trust in keys or pairings,
even for a co-located CAI. A separate CAI can isolate signing keys, but
the IdP still receives only one attestation.

* A compromised RAS can fabricate acceptance because the CAI relies on
  RAS evidence.
* A compromised CAI can attest to a refused hop and bind an assertion
  to its own key. Proof of possession then adds no independent
  protection.

In both cases, the IdP still authenticates the client, matches the
actor ({{client-identity}}), and enforces chain authorization and
policy.

The attacker can falsely attest only to a hop whose handle it knows and
for which the IdP trusts the CAI. The IdP still rejects continuation from
revoked hops and ended chains. From any other such hop, an attacker that
also controls a permitted client can reach every target that chain
authorization and current policy permit, within the chain's limits.

This specification gives the IdP no way to detect a false attestation.
In response to a compromise, the tenant can withdraw trust in the CAI
for the affected RASes, which takes effect at the next continuation
request ({{issuer-trust}}), or the IdP can revoke the affected chains
({{lifecycle-ending}}). Neither invalidates ID-JAGs or access tokens
already issued.

Sharing a CAI issuer and key across RASes obscures which RAS supplied
evidence. A compromised RAS could supply another's handle. For
isolation, the CAI can select a key per RAS and the IdP can trust each
key only for that RAS ({{issuer-trust}}). For withdrawal delays see
{{lifecycle-ending}}.

## Actor Chain Integrity {#security-actor-chain}

To prevent impersonation or fabricated delegation, the IdP matches the
assertion's sole actor to the client ({{validation}}). Assertions
exclude nested `act` ({{assertion-claims}}). Only IdP hop records
supply prior actors, ancestry, and revocation state ({{onward-actor}}).

Nested actors are informational (Section 4.1 of {{RFC8693}}).

* `act` can omit the root client, hops, and offline participants. It
  cannot enforce a ban on any past participation by an actor.
* Matching uses only `iss` and `sub`. Unchanged inherited attributes
  such as team names can be stale even for the current actor.

## Token Substitution and Signature Validation {#security-alg}

In {{assertion-validation}}, explicit typing prevents substitution of
another JWT such as an ID-JAG. The algorithm allowlist excludes
unsigned and symmetric alternatives. Trusted issuer configuration
prevents attacker-selected verification keys.

The mandatory-to-implement algorithms ({{names}}) differ from those of the
base profile (Section 3 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}). This specification
selects `PS256` because Section 8 of {{RFC8017}} requires RSASSA-PSS in
new applications, and `ES384` because it has a larger security margin than
`ES256`.

`ES384` and `PS256` rely on different mathematical problems, so an
issuer can change algorithms if only one is weakened. A sufficiently
capable quantum computer could break both, so deployments need to plan a
transition to `ML-DSA-65` or another post-quantum algorithm.

To change algorithms, the CAI and the IdP first agree on the new algorithm
and its verification key ({{implementation-provisioning}}). The IdP can
accept both algorithms until the CAI has stopped using the old one and
outstanding assertions have expired, allowing for clock skew
({{validation-replay}}). Removing the old algorithm from the IdP's
allowlist for that issuer then prevents a downgrade. Removal immediately
blocks any unexpired assertions and idempotent retries that use the old
algorithm ({{issuer-trust}}).

Algorithms for ID-JAGs, DPoP proofs, and client authentication are chosen
separately.

# Privacy Considerations {#privacy}

The ID-JAG client, accepting RAS, CAI, continuing client, IdP, and
carrier recipients (including access token audiences) can see the
handle ({{handle-disclosure}}). Distinct opaque handles avoid a common
user identifier across RASes, but correlation remains possible.

* Observers can link uses of one handle. The IdP sees the entire chain.
* Timing and matching `act` values can link different handles.
* A shared DPoP thumbprint links the three requests at the CAI, IdP,
  and target RAS. Avoid key reuse across unrelated users or sessions
  (Section 8 of {{I-D.parecki-oauth-jwt-dpop-grant}}).

The client and target RAS see inherited actor identifiers and
extensions. The IdP denies new grants when disclosure is prohibited
({{continuation-authorization}}). Idempotent retry returns the original
grant to the same client without rechecking disclosure policy
({{idempotent-retry}}).

Descendants preserve inherited objects unchanged. Including only
members suitable for every later recipient on the branch reduces
disclosure and the risk of later denial.

# IANA Considerations {#iana}

{{I-D.ietf-oauth-identity-assertion-authz-grant}} registers the token
type URI `urn:ietf:params:oauth:token-type:id-jag`. It also defines and
registers the `authorization_grant_profiles_supported` metadata
parameter and its base `urn:ietf:params:oauth:grant-profile:id-jag`
value. This specification registers only the additional
`urn:ietf:params:oauth:grant-profile:id-jag-continuation` value for that
parameter.

## OAuth Extensions Error Registration

IANA is requested to register the following error in the "OAuth Extensions
Error Registry" established by {{RFC6749}}.

Error Name:
: invalid_continuation

Error Usage Location:
: token error response

Related Protocol Extension:
: Identity Continuation Assertion for OAuth 2.0 Token Exchange

Change Controller:
: IETF

Specification Document(s):
: This document, {{validation}}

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
: This document, {{assertion}}

IANA is also requested to register the following grant-profile value in the
same registry.

URN:
: urn:ietf:params:oauth:grant-profile:id-jag-continuation

Common Name:
: Grant profile identifier for a continuation-capable ID-JAG, whose accepting
  Resource Authorization Server can bind the `identity_continuation_handle`
  claim to authorization state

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
: Applications using OAuth 2.0 Token Exchange {{RFC8693}} to perform
  identity continuation across domains.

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
  in an access token ({{handle-disclosure}}).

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
: This document, {{handle-disclosure}}

## OAuth Authorization Server Metadata Registration

IANA is requested to register the following value in the "OAuth Authorization
Server Metadata" registry established by {{RFC8414}}.

Metadata Name:
: identity_continuation_supported

Metadata Description:
: Boolean value indicating support for Identity Continuation Assertions
  and continuation-capable ID-JAGs

Change Controller:
: IETF

Specification Document(s):
: This document, {{metadata-idp}}

--- back

# Implementation Considerations {#implementation}

This appendix is non-normative.

## Minimal Implementation {#minimal-implementation}

The following table lists what each party needs to support in addition
to the base profile.

| Party | Additional support |
|:------|:-------------------|
| Root client | None |
| IdP | Chain and hop state, assertion validation, continuation authorization, replay prevention, and limits ({{root-establishment}}, {{token-exchange}}, {{lifecycle}}) |
| Continuation-aware RAS | Handle and access token binding ({{ras-processing}}), continuation metadata ({{metadata-ras}}), and the `jwt-dpop` grant ({{onward-redemption}}). Assertion issuance if it acts as the CAI ({{assertion-issuance}}). |
| Separate CAI, if used | Assertion issuance ({{assertion-issuance}}) |
| Continuing client | Assertion requests, the continuation exchange, and the `jwt-dpop` grant ({{assertion-request}}, {{request}}, {{onward-redemption}}) |
| RAS that accepts onward ID-JAGs without implementing continuation | The `jwt-dpop` grant ({{onward-redemption}}) |
| RAS that accepts only root ID-JAGs without implementing continuation | None |

The IdP and the RAS each keep their own authorization state and do not
need to synchronize it ({{hop-activation}}). A minimal implementation
provides the following.

* The RAS binds the handle when it permits continuation. It acts as the
  CAI and reads the handle from its own state ({{ras-processing}}).
  See {{deployment-topologies}} for other deployment options.
* The IdP supports session anchors, whole-chain revocation, and a
  hop-count limit for each chain ({{lifecycle}}). It enforces that limit
  and single use even for concurrent requests ({{lifecycle-limits}},
  {{validation-replay}}). {{implementation-state}} summarizes the
  required state and how it changes.
* The continuing client uses the same DPoP key for all three token
  requests in a continuation. It checks the CAI response
  ({{assertion-response}}, {{idp-issuer-validation}}) and the IdP
  response ({{success-response}}) before using each result. If the IdP's
  response is lost, the client can retry with the same assertion or
  obtain a fresh one. Exchanging a fresh assertion can consume another
  hop ({{lost-response}}). For a complete example, including error
  handling ({{client-recovery}}), see {{example-gateway}}.
* The target RAS supports `jwt-dpop` ({{onward-redemption}}).

Grant anchors, subtree revocation, shared limits, idempotent retry, and
a separate CAI can be added later. Without grant anchors, a chain cannot
outlive the user's session.

\[\[ The document repository has informative
[conformance cases](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/blob/main/CONFORMANCE.md)
for validation, concurrent requests, retries, revocation, and response
processing at the gateway. Their section numbers follow the editor's copy.
This paragraph is to be removed before publication as an RFC ]]

## Deployment Topologies {#deployment-topologies}

Both topologies use the same client exchanges.

| Property | Co-located CAI | Separate CAI |
|:---------|:---------------|:-------------|
| Assertion issuer | The accepting RAS | A CAI the tenant authorizes for the RAS's hops |
| Authorization evidence | RAS state | RAS state, introspection, or a short-lived, self-contained RAS token ({{separate-cai}}) |
| How the continuing client locates the CAI | RAS token endpoint, if it issues assertions by Token Exchange | Local configuration |
| Typical use | One operator runs the domain | A shared RAS or isolated signing keys |
| Example | {{example-gateway}} | {{example}} |

Handle binding metadata identifies neither the CAI nor its issuance
methods ({{metadata-ras}}). For prompt withdrawal, the CAI can check
live RAS state or use fresh introspection. A self-contained token such
as a JWT {{RFC9068}} or a cached response can outlast the binding.

Earlier drafts used the same grant profile identifier but recorded
eligibility separately from the handle binding. If a RAS might follow
one of those drafts, its metadata does not show that it follows the
binding rules in {{ras-processing}}. A separate CAI needs configuration
to establish that ({{separate-cai}}).

When a RAS upgrades from one of those drafts, it removes the handle
binding from each authorization that does not permit continuation.
The CAI cannot rely on handles in tokens or cached introspection
responses produced before the upgrade. It can check current RAS state
or obtain a fresh introspection response instead.

When an IdP upgrades from one of those drafts, its existing chains keep
their status, restrictions, and shared limits.

* Several chains could share one chain authorization. If it was revoked
  before the upgrade, all of those chains remain revoked.
* To continue from an existing hop, the IdP needs the `act` it issued for
  that hop, if any ({{onward-actor}}). The hop's ancestry is not a
  substitute because the ID-JAG could omit earlier actors. If the IdP did
  not keep the issued `act`, it can revoke the chain. A root client can
  then start a new one.
* Earlier retry records did not have to identify the OAuth client. If the
  IdP cannot establish which client made the original request, it rejects
  the retry ({{idempotent-retry}}).

\[\[ The text above from "Earlier drafts used" onward and the exception
for earlier versions in {{separate-cai}} are to be removed before
publication as an RFC ]]

## Client Registration and Provisioning {#implementation-provisioning}

Before deployment, check the configuration of each participant
({{example-gateway-provisioning}}).

* The continuing client needs the following.

  * Credentials at the CAI and the IdP, any credentials the target RAS
    requires, and one DPoP key for the three requests in this
    continuation ({{overview-continuation}}, {{privacy}}). At each
    endpoint, the key needs to work with an algorithm the server accepts.
    A server can list these algorithms in its
    `dpop_signing_alg_values_supported` metadata (Section 5.1 of
    {{RFC9449}}).
  * Configuration that identifies the CAI for each RAS and how it issues
    assertions, because RAS metadata shows neither ({{metadata-ras}}). If
    the RAS acts as the CAI and issues assertions by Token Exchange, the
    client can use the `token_endpoint` in the RAS's metadata.
  * A record of which IdPs it trusts for continuation from each RAS,
    independently of the CAI response ({{idp-issuer-validation}}).
  * If the IdP's registrations are tenant-specific, configuration that
    selects the registration for the chain's tenant. This specification
    defines no tenant identifier in the assertion or the CAI response.

* The CAI needs a way to associate the continuing client with the RAS
  authorization ({{issuance-checks}}).

  * For a direct request, its registration or configuration of the
    client identifies the protected resources the client operates.
  * For a forwarded request or a scheduled run, authenticated state
    identifies the assigned workload.

* The IdP needs the following.

  * The continuing client's actor mapping and issuer pairing. The CAI
    and the IdP need to map the client's registrations to the same
    canonical actor identity ({{issuance-checks}}, {{client-identity}}).
    Otherwise every continuation fails the `act` comparison with
    `invalid_request`.
  * The client's identifier at the target RAS ({{onward-actor}}).
  * If its registrations are tenant-specific, a client registration that
    applies to each tenant whose chains the client continues
    ({{client-identity}}).
  * A signing algorithm that it and the CAI both support, allowed for
    that CAI, and the CAI's verification key for that algorithm
    ({{names}}, {{issuer-trust}}). The protocol does not negotiate the
    algorithm, so the IdP and the CAI agree on it before the CAI issues
    assertions. The algorithms the IdP advertises for ID Tokens,
    ID-JAGs, and DPoP proofs do not show which ones it accepts from a
    CAI.
  * For `ML-DSA-65`, a token endpoint that accepts larger requests. The
    signature alone takes 4,412 characters in the assertion.

* Each RAS from which workloads continue lists the continuation grant
  profile in its metadata ({{metadata-ras}}). As with the base profile,
  the listing shows that the RAS implements the processing rules, not
  that it accepts a particular request (Section 7.2 of
  {{I-D.ietf-oauth-identity-assertion-authz-grant}}).

* The target RAS supports `jwt-dpop` ({{onward-redemption}}). Otherwise,
  the IdP returns `invalid_target` ({{continuation-authorization}}).

## Access Token Reuse {#token-reuse}

A continuing client can cache a target access token under the incoming
RAS authorization that led to its issuance. It can reuse the token if it
establishes all of the following. Otherwise, it requests a new token.

* The incoming authorization is the same, and therefore the user, tenant,
  and source hop. For a direct request, receiving the same incoming
  access token establishes this.
* The OAuth client, actor, and DPoP key are the same.
* The token is valid and covers the request.

Each run of a scheduled task requires a fresh assertion
({{handle-propagation}}), so the client can reuse a token only within a
run.

Matching user and target alone could select a sibling hop with different
delegation and revocation dependencies. The incoming authorization
matters because the RAS can permit continuation from only some
authorizations for the same hop ({{hop-activation}}). The client matters
because several clients can map to one actor ({{onward-actor}}), and the
target RAS issued the token to only one of them.

APIs that share a RAS can use the same scope names, and the RAS can grant
access to fewer resources than the ID-JAG lists. The client therefore
reuses a token at an API only if it can establish that the token covers
that API's resource.

Until the ID-JAG expires, the client can present it again to replace the
access token, unless the target RAS accepts each ID-JAG only once
(Section 4.4.4 of {{I-D.ietf-oauth-identity-assertion-authz-grant}}).
After that, replacing the access token requires a new continuation
unless that RAS issued a refresh token.

## Server State {#implementation-state}

The IdP can represent the following state in any storage model.

| Record | Contents |
|:-------|:---------|
| Chain | User, tenant, root client, authentication context, lifecycle anchor, restrictions, maximum lifetime if any, and status ({{chain-authorization}}) |
| Hop | Handle, chain, parent hop, RAS audience, issued `act` if any, and revocation status |
| Reservation | Assertion `iss` and `jti`, kept through `exp` plus clock skew ({{validation-replay}}) |
| Retry, if offered | Issued grant, the client that obtained it, and the request parameters, kept with the reservation ({{idempotent-retry}}) |
| Limits | Hops in each chain, child hops of each hop, continuations in each rate window, and totals for shared limits ({{lifecycle-limits}}) |

Each presentation has the following effects.

| Event | Reservation | Child hop | Response |
|:------|:------------|:----------|:---------|
| A check fails | Unchanged | None added | The error for that check ({{validation}}) |
| The continuation would exceed a limit | None created | None added | `invalid_grant` |
| A concurrent request loses the reservation race | Held by the other request | None added | `invalid_request` |
| The IdP issues a grant | Created | Added | The new ID-JAG |
| A matching retry succeeds, if offered | Unchanged | None added | The original ID-JAG |
| Information required for the current processing step is unavailable | May exist | May exist | HTTP 503 ({{error-response}}) |

If a request loses the reservation race and would also exceed a limit,
the IdP returns `invalid_request` ({{lifecycle-limits}}).

* The IdP retains hops for the chain's lifetime. It can defer
  constructing the tree if handles resolve to the same root and chain
  authorization and reservations remain effective.
* After a chain ends, the IdP keeps that chain's contribution to shared
  hop counts. The chain's contribution to a shared rate limit counts
  until the rate window ends ({{lifecycle-limits}}).
* Storing `act` per hop avoids traversing the tree for delegation.
  Subtree revocation still requires ancestry.
* A keyed one-way function can derive unlinkable handles
  ({{chain-id}}). The RAS can commit the binding and access token
  together.
* For audit, the CAI can log issuance, the IdP can correlate chain
  events, and each RAS can log its local subject.

## Design Considerations {#rationale}

### IdP-Mediated Continuation {#decision-rule}

A workload can narrow a credential offline when the next API accepts
its issuer and subject. This is offline attenuation
({{I-D.li-oauth-delegated-authorization}}). Crossing domains can require
a new subject identifier and a fresh policy decision. Deployments can
use offline attenuation within a domain and return to the IdP when
crossing domains.

Continuation requires an available IdP trusted by both domains and
typically costs three token requests. Reusing a valid access token can
avoid those requests ({{token-reuse}}).

This specification defines no subject token type for attenuated
credentials and does not define how to validate them for continuation.
Another issuance method could support them ({{other-issuance}}), but the
CAI would still need the evidence described in {{handle-propagation}}.

For other trust arrangements, see
{{I-D.fletcher-oauth-txn-token-chaining-profile}}.

### CAI Attestation and ID-JAG Redemption {#rationale-grant-type}

Receiving a caller's access token or ID-JAG conveys no authority to use
it as one's own. The access token authorizes the caller to access the
workload. Validating the caller's proof of possession neither gives the
workload the caller's key nor establishes the workload's authority to
continue at the IdP. Similarly, a RAS that receives an ID-JAG as its
audience is not authorized to present it as another client.

Direct exchange of either token {{RFC8693}} would need rules for
establishing that authority and binding it to the workload and key
({{open-items}}). A handle alone proves neither RAS acceptance nor
workload association.

The CAI supplies that evidence ({{assertion-issuance}}). Asymmetric
signing avoids shared secrets. TLS protects transport, but the workload
can read the assertion. The target RAS redeems the DPoP-bound ID-JAG
without processing the assertion or trusting the CAI
({{onward-redemption}}).

### Per-Hop Handles {#rationale-handles}

A handle per hop lets the IdP revoke a branch independently of its
siblings. Repeated use of a handle is observable ({{privacy}}).

### Actor Identity and Target Client Identity {#rationale-client-id}

Several registrations can identify one actor ({{client-identity}}).
Client authentication alone cannot establish actor identity (Section
9.10 of {{I-D.ietf-oauth-identity-assertion-authz-grant}}). The onward
ID-JAG separates delegation (`act`) from redemption (`client_id`)
({{onward-actor}}).

`may_act` (Section 4.4 of {{RFC8693}}) can inform authorization but
establishes neither RAS acceptance nor the target subject.

### Authorization Boundary {#rationale-boundary}

Scopes are audience-specific. Chain authorization and policy govern
cross-target access ({{chain-authorization}}). Deployment policy
determines purpose. This specification defines no purpose claim or
agent authorization model. Assertion expiry bounds the presentation
window and single use limits issuance to one grant
({{validation-replay}}).

# Examples {#examples}

These examples are non-normative. The gateway example follows one
request from AgentApp to ToolGateway and then to the issue tracker API
({{protocol-overview}}). The other examples show how the source of the
continuation handle and the lifetime of the chain can vary.

The examples label hops H0, H1, and so on. For example, "TT with H0"
means a Transaction Token that carries the handle for hop H0.

## Gateway with a Co-located RAS and CAI {#example-gateway}

AgentApp requests a ticket on Alice's behalf. ToolGateway validates the
request as a resource server, then acts as a client to obtain a token
for the issue tracker API. It makes three token requests on the first
call. Each response carries its result in `access_token`.

| Server | Request parameter | Value sent | Result |
|:-------|:------------------|:-----------|:-------|
| GatewayRAS | `subject_token` | Gateway token | Assertion |
| IdP | `subject_token` | Assertion | ID-JAG |
| TrackerRAS | `assertion` | ID-JAG | Tracker token |

Only the last token authorizes the issue tracker API call. ToolGateway
can use the continuation assertion without decoding it. It never
receives Alice's ID Token.

This example requires an access token, original or refreshed, for an
authorization that GatewayRAS established by accepting an ID-JAG and to
which it bound the ID-JAG's handle. An authorization established another
way, such as through an authorization code grant at GatewayRAS, cannot
support continuation.

### Gateway Configuration {#example-gateway-provisioning}

ToolGateway has client registrations at GatewayRAS, the IdP, and
TrackerRAS, each with its own client identifier.

| Server | ToolGateway's client identifier |
|:-------|:--------------------------------|
| GatewayRAS | `gateway-local-42` |
| IdP | `idp-gateway-83` |
| TrackerRAS | `tracker-gw-27` |

ToolGateway uses a separate JWT client assertion addressed to each
server. Each client assertion's `sub` is ToolGateway's client identifier
at that server (Section 3 of {{RFC7523}}). GatewayRAS and the IdP map
their registrations to the same canonical actor identity,
(`https://gateway.example/`, `tool-gateway`). Its `sub` matches none of
the client identifiers. GatewayRAS uses that pair in the assertion's
`act` ({{issuance-checks}}). The IdP derives it independently when it
authenticates ToolGateway ({{client-identity}}).

ToolGateway also has a DPoP key. It signs a fresh proof with that key
for each token request and each issue tracker API request, using the
method and URI of that request ({{RFC9449}}).

* GatewayRAS protects `https://gateway.example/` and acts as the CAI.
  GatewayRAS registers ToolGateway as the operator of that resource.
  ToolGateway uses the `token_endpoint` in GatewayRAS metadata
  (Section 2 of {{RFC8414}}).
* ToolGateway trusts the IdP `https://idp.example/` for continuation
  from GatewayRAS.
* For `tenant-123`, the IdP trusts GatewayRAS to attest to its hops and
  permits its pairing with ToolGateway's identity authority,
  `https://gateway.example/` ({{issuer-trust}}). The IdP maps
  ToolGateway to client `tracker-gw-27` at TrackerRAS.
* ToolGateway's registration at the IdP applies to every tenant, so
  ToolGateway does not select a registration by tenant. With a separate
  registration for each tenant, it would need trusted local context to
  select one, such as a tenant identifier in the access token from
  GatewayRAS.
* ToolGateway maps the ticket lookup to the audience
  `https://ras.tracker.example/`, resource
  `https://api.tracker.example/`, and scope `tickets.read`.
* TrackerRAS trusts the IdP as an ID-JAG issuer and supports `jwt-dpop`.
  It does not implement continuation. The IdP trusts TrackerRAS as a
  target, and its configuration for TrackerRAS records `jwt-dpop`
  support ({{continuation-authorization}}).

### GatewayRAS Binds H0 and Issues an Access Token {#example-gateway-root}

AgentApp exchanges Alice's ID Token for an ID-JAG addressed to
GatewayRAS ({{overview-root}}). The IdP anchors the chain to Alice's
session and permits ToolGateway to read from eligible APIs. The issue
tracker API is currently eligible.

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

GatewayRAS's policy permits continuation, so it binds H0 to the
authorization when it issues the access token. The following example
shows local state at GatewayRAS. The `cnf` value records the access
token's binding to AgentApp's DPoP key. ToolGateway proves possession of
a different key when it requests an assertion ({{security-pop}}).

~~~ json
{
  "identity_continuation_handle": "Qm7zXu2VtL9pKe4RaW1nHc",
  "status": "ACCEPTED",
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

In this deployment, AgentApp and ToolGateway both support DPoP, so
AgentApp calls ToolGateway with this access token and a fresh proof. The
following excerpt shows the request headers.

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
proof. It neither forwards AgentApp's proof nor sends the handle as a
parameter. The target and scope appear only in the next exchange.
ToolGateway sends the incoming token only to GatewayRAS, which issued it,
and never to the issue tracker API.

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
that the authorization remains active and bound to H0, and binds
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
`issued_token_type` in each response ({{assertion-response}},
{{success-response}}) and stops if the type is missing or differs from
the one it requested.

ToolGateway checks that `identity_continuation_authorization_server`
identifies an IdP it trusts for continuation from GatewayRAS. It
retrieves the IdP's metadata and checks that `issuer` exactly matches
that identifier before using `token_endpoint`
({{idp-issuer-validation}}).
The metadata sets `identity_continuation_supported` to `true`, which
establishes that the IdP supports continuation ({{metadata-idp}}). If any
of these checks fails, ToolGateway stops without sending the assertion or
its credentials.

### ToolGateway Requests an ID-JAG from the IdP {#example-gateway-continue}

ToolGateway uses the `access_token` value from GatewayRAS as the
`subject_token`. It identifies TrackerRAS in `audience` and the issue
tracker API in `resource` ({{request}}). It authenticates to the IdP and
signs a new proof with the same key it used at GatewayRAS.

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
&audience=https%3A%2F%2Fras.tracker.example%2F
&resource=https%3A%2F%2Fapi.tracker.example%2F
&scope=tickets.read
&client_assertion_type=
  urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer
&client_assertion=<gateway-client-jwt-for-idp>
~~~

The IdP verifies the assertion, ToolGateway's identity and key, and the
authorization for `tickets.read` ({{validation}}). The incoming
`tools.invoke` scope alone grants no access to the issue tracker. The
IdP creates a child hop (H1) and returns the ID-JAG shown in
{{onward-example}}.

~~~
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<tracker-id-jag>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:id-jag",
  "token_type": "N_A",
  "expires_in": 300
}
~~~

The IdP omits `scope` because it granted the requested `tickets.read`
scope ({{success-response}}). If the IdP grants less than requested,
ToolGateway checks whether the grant covers the operation before
redeeming the ID-JAG ({{example-gateway-checklist}}).

### ToolGateway Redeems the ID-JAG at TrackerRAS {#example-gateway-terminal}

ToolGateway checks that the ID-JAG's `cnf` claim contains the `jkt`
thumbprint of its DPoP key ({{onward-redemption}}). If the check fails,
it stops before contacting TrackerRAS. Otherwise, it sends the
`access_token` value from the IdP unchanged in `assertion` and uses the
`jwt-dpop` grant at TrackerRAS. The separate `client_assertion`
authenticates ToolGateway to TrackerRAS.

~~~
POST /token HTTP/1.1
Host: ras.tracker.example
Content-Type: application/x-www-form-urlencoded
DPoP: <gateway-proof-for-trackerras>

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Ajwt-dpop
&assertion=<tracker-id-jag>
&client_assertion_type=
  urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer
&client_assertion=<gateway-client-jwt-for-trackerras>
~~~

TrackerRAS checks that `client_id` in the ID-JAG identifies the
authenticated client, `tracker-gw-27`. It verifies the proof against the
ID-JAG's `cnf` claim and ignores the child handle. In this deployment,
TrackerRAS binds the tracker access token to ToolGateway's key.

~~~
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<tracker-access-token>",
  "token_type": "DPoP",
  "expires_in": 600,
  "scope": "tickets.read"
}
~~~

TrackerRAS can narrow the grant, so ToolGateway checks that the access
token's scope covers the lookup. A RAS that does not implement
continuation can return `Bearer` in `token_type` instead
({{onward-redemption}}). If ToolGateway requires DPoP protection, it
discards such a response (Section 5 of {{RFC9449}}). Here `token_type`
is `DPoP`, so ToolGateway signs a fresh proof for the GET request with
`ath` set to the hash of the tracker access token (Section 7 of
{{RFC9449}}).

~~~
GET /tickets/1234 HTTP/1.1
Host: api.tracker.example
Authorization: DPoP <tracker-access-token>
DPoP: <gateway-proof-for-tracker-api>
~~~

ToolGateway returns the ticket to AgentApp, which summarizes it for
Alice.

### Reuse and Error Handling {#example-gateway-checklist}

ToolGateway validates each incoming call before checking its cache. In
this example, it reuses a cached tracker token only when AgentApp
presents the same incoming access token. A second redemption of
AgentApp's ID-JAG at GatewayRAS can create a different authorization for
H0 that does not permit continuation ({{hop-activation}}).

ToolGateway also checks that the OAuth client, actor, and DPoP key match
and that the cached tracker token is valid and covers the lookup
({{token-reuse}}). If no cached token qualifies, ToolGateway starts
again at {{example-gateway-ica}}. It signs a fresh proof for each issue
tracker API call.

ToolGateway handles errors and lost responses as described in
{{client-recovery}}. After `invalid_continuation`, it depends on
AgentApp to establish a new chain ({{permanent-failure}}). Ending the
chain does not invalidate a cached tracker token that still qualifies
for reuse ({{lifecycle}}).

If TrackerRAS returns `use_dpop_nonce`, ToolGateway repeats only the
redemption request. It sends the same ID-JAG and a fresh proof that
contains the nonce from the `DPoP-Nonce` response header (Section 5.1 of
{{I-D.parecki-oauth-jwt-dpop-grant}}). It uses each nonce only at the
server that issued it (Section 9 of {{RFC9449}}).

A later request can receive a partial grant. Suppose AgentApp asks
ToolGateway to close the ticket. With a fresh assertion, ToolGateway
requests `tickets.read tickets.write` and authorization details for the
update. The chain authorization permits only read access
({{example-gateway-root}}), so the IdP grants `tickets.read` and none of
the requested details.

~~~
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<read-only-id-jag>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:id-jag",
  "token_type": "N_A",
  "expires_in": 300,
  "scope": "tickets.read",
  "authorization_details": []
}
~~~

The ID-JAG carries the same scope and can omit `authorization_details`
({{success-response}}). Closing the ticket requires `tickets.write`, so
ToolGateway skips redemption and does not repeat the request. Issuing the
ID-JAG added a hop even though ToolGateway does not redeem it.

AgentApp's access token still authorizes the call to ToolGateway.
ToolGateway therefore reports the missing permission as the result of the
operation, not as insufficient scope for the gateway. A broader gateway
scope would not change the chain authorization.

## A Separate CAI and a Transaction Token {#example}

ExpenseApp calls ExpenseAPI, which forwards the request to
ExpenseService. The IdP trusts a separate Expense CAI for ExpenseRAS in
this tenant ({{separate-cai}}). The chain permits `expenses.read` at
ExpenseRAS, `trips.read` at TravelRAS, and `stays.book` at BookingRAS.

### ExpenseAPI Forwards the Request {#example-context}

ExpenseApp redeems its root ID-JAG using `jwt-bearer` with DPoP.
ExpenseRAS stores the H0 binding locally and issues a DPoP-bound access
token (AT1) without the handle.

ExpenseAPI verifies AT1 and the caller's proof, then requests a
Transaction Token (TT). The Expense Transaction Token Service (TTS)
resolves AT1 at ExpenseRAS to obtain H0. It records that the TT
represents AT1's authorization and that ExpenseService is assigned to it.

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
specification defines no carrier schema.

### ExpenseService Exchanges the Transaction Token {#example-ica}

ExpenseService sends the Transaction Token to its configured Expense CAI
as `subject_token`. It authenticates with its own credential and signs
the DPoP proof with its own key.

~~~
POST /token HTTP/1.1
Host: cai.expenses.example
Content-Type: application/x-www-form-urlencoded
DPoP: <expense-service-proof-for-cai>

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange
&requested_token_type=
  urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aidentity-continuation
&subject_token=<expense-transaction-token>
&subject_token_type=
  urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Atxn_token
&client_assertion_type=
  urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer
&client_assertion=<expense-service-client-jwt-for-cai>
~~~

The CAI verifies the TT and checks TTS routing state for
ExpenseService's assignment to AT1's authorization
({{issuance-checks}}). `req_wl` identifies the requester, ExpenseAPI,
without establishing that assignment.

The CAI confirms with ExpenseRAS that the authorization is active and
bound to H0, and that `https://idp.example/` issued the ID-JAG that
established it ({{separate-cai}}). The CAI issues an assertion that
names `https://cai.expenses.example/` in `iss` and ExpenseService in
`act`.

### ExpenseService and TravelService Continue {#example-third-hop}

On receiving the assertion, the IdP checks trust in the Expense CAI for
H0's tenant and RAS ({{validation}}) and issues a `trips.read` ID-JAG.
At redemption TravelRAS binds H1 and issues DPoP-bound AT2.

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

Alice schedules a daily calendar summary. AssistantApp exchanges the
refresh token it holds under Alice's OAuth grant for a root ID-JAG. It
redeems the ID-JAG at PlatformRAS and uses the access token to create
the task.

Two records govern each run.

* Alice's grant anchors the chain beyond logout
  ({{lifecycle-anchors}}). The IdP records the tenant's restriction to
  `calendar.read` at CalendarRAS ({{chain-authorization}}). Revoking
  the grant ends the chain regardless of task state
  ({{lifecycle-ending}}).
* PlatformRAS binds H0 at redemption, retains the task authorization
  with its own status and expiry, and assigns the task to
  BriefingAgent. Disabling the task stops assertion issuance even while
  the chain remains active ({{issuance-checks}}).

BriefingAgent holds no credential from Alice's grant. Each morning it
continues from H0 using a fresh Transaction Token (TT) from the
Platform Transaction Token Service (TTS).

1. The scheduler holds only the task identifier (`task-123`) and sends
   it to BriefingAgent in an authenticated trigger.
2. BriefingAgent authenticates to the Platform TTS and proves
   possession of its key.
3. The TTS verifies that the task is active and assigned to
   BriefingAgent, derives H0 from task state, and issues a fresh TT. It
   records that the TT represents the authorization for `task-123`.

~~~
Scheduler        BriefingAgent        Platform TTS
    |                   |                   |
    |--- task-123 ----->|                   |
    |                   |-task-123 + proof->|
    |                   |                   | Read H0 from task state
    |                   |<-- TT with H0 ----|
~~~

BriefingAgent exchanges the TT at the Platform CAI ({{example-ica}}).
The CAI identifies the task authorization and verifies assignment from the
TTS record. It confirms with PlatformRAS that the authorization is active
and bound to H0 before issuing a fresh assertion.

BriefingAgent exchanges the assertion at the IdP and redeems the
`calendar.read` ID-JAG at CalendarRAS. Each day's ID-JAG identifies
BriefingAgent (`https://platform.example/`, `briefing-agent`) as
current actor.

* Each day's hop is a child of H0. Siblings never inherit each other's
  `act` ({{onward-actor}}).
* The IdP cannot distinguish tasks sharing a hop and actor. Different
  IdP restrictions require separate chains ({{chain-authorization}}).
* At the hop-count limit an otherwise valid request fails with
  `invalid_grant`. Waiting overnight cannot reset it
  ({{client-limits}}). Further runs need a new chain, which an
  exhausted shared hop-count limit can also prevent
  ({{lifecycle-limits}}).

### A Target Outside the Chain Authorization {#example-dynamic}

Before reaching the limit, BriefingAgent uses a fresh assertion to
request mail access. The IdP trusts MailRAS, which supports `jwt-dpop`.
Tenant policy allows mail, but the calendar chain excludes MailRAS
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

The authors seek feedback on the following questions, in order of
importance.

1. Evidence of acceptance. Is an assertion from a CAI the right way to
   show the IdP the three facts in {{assertion-issuance}}
   ({{rationale-grant-type}})?

   * Could a credential that the IdP binds to the intended recipient
     replace the assertion, including for agent platforms with no RAS of
     their own?
   * If CAIs remain, how can a false attestation be detected?

   See
   [#41](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/41)
   and [#144](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/144).

2. Limits set at the root. What should the root exchange determine about
   the chain?

   * Should it fix which targets a chain can reach, or may tenant policy
     add targets to an active chain ({{security-authorization}})?
   * Should the root client be able to require or prevent continuation?
     Requesting a narrower scope does not limit onward access.

   See
   [#106](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/106).

3. Access token binding. How should the access tokens
   that support continuation be bound?

   * Should a RAS permit continuation from a bearer access token? A
     thief can use one to induce an honest workload to continue
     ({{security-pop}}).
   * When accepting a DPoP-bound ID-JAG, should a continuation-aware RAS
     also be able to issue a certificate-bound access token {{RFC8705}}?

   See
   [#110](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/110)
   and [#139](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/139).

4. Withdrawal at a RAS. After a RAS withdraws an authorization or its
   handle binding, how soon must the CAI stop issuing assertions? A CAI
   that relies on a self-contained token can keep issuing them until
   that token expires ({{lifecycle-ending}}). See
   [#107](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/107).

5. Gateways that are not actors. Should a gateway be able to continue
   access without becoming the actor that the target authorizes
   ({{onward-actor}})? See
   [#138](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/138).

6. Chains without a user. Should this specification support chains that
   begin with a workload acting for itself, and grants other than
   ID-JAG? Or should other specifications define them? See
   [#140](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/140)
   and
   [#141](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/141).

Other questions are in the [issue tracker](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues).

# Acknowledgments
{:numbered="false"}

The authors thank the Working Group participants who developed the OAuth
Identity and Authorization Chaining Across Domains and the Identity Assertion
JWT Authorization Grant specifications, on whose work this document builds.

# Document History
{:numbered="false"}

\[\[ To be removed before publication as an RFC ]]

-03

* Gave each chain its own authorization and left shared limits to IdP
  policy. A new root ID-JAG omits the handle when a shared hop-count
  limit is exhausted.

* Aligned the continuation exchange with ID-JAG -06, including partial
  grants and an omitted `resource`. A multi-tenant IdP takes `tenant`
  from the chain authorization. The IdP verifies that the target RAS
  supports `jwt-dpop` and denies continuation while the user's account is
  disabled.

* Stopped treating root client authentication as delegation, removed the
  actor-depth limit, and required inherited `act` objects to be preserved
  unchanged. If policy forbids disclosing an `act`, the IdP denies the
  request instead of shortening it.

* Simplified optional idempotent retry. A retry comes from the same OAuth
  client and skips only limits and authorization. A direct comparison of
  request parameters replaces the request fingerprint. Removed the
  reservation states and retry window.

* Made a bound handle mean that the RAS permits continuation, replacing
  the eligibility record. An access token supports continuation only from
  the hop of the ID-JAG used to obtain it.

* Required authenticated actor assignment for forwarded and scheduled
  requests and excluded `authorization_details` from CAI requests. A
  separate CAI identifies the issuer of the accepted ID-JAG and verifies
  that the RAS applied the binding rules. Removed the requirement that the
  CAI validate attenuated credentials.

* Required clients to verify trust in the IdP independently of the CAI
  before retrieving its metadata, to check `issued_token_type`, and to
  skip redemption on detecting a missing or mismatched key binding.
  Allowed OpenID Connect Discovery as a fallback for IdP metadata.

* Required `ES384` and `PS256` at the IdP and at least one of them at the
  CAI. Recommended `ML-DSA-65` and `kid`, and set a minimum RSA key size
  of 3072 bits.

* Revised error codes and precedence. The IdP now returns
  `access_denied`, instead of `unauthorized_client` or `invalid_target`,
  when the actor may not continue, the audience is not permitted, or the
  user or client has no known identifier at the target RAS.
  `unauthorized_client` now reports only grant type restrictions. Added
  `access_denied` at the CAI, HTTP 503 for temporarily unavailable
  information, optional `insufficient_user_authentication`, and client
  recovery guidance.

* Rewrote the introduction, reorganized "Multi-Hop Cross-Domain Access"
  by protocol step, and revised the examples and implementation guidance.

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
