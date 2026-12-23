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

The continuation profile defines the Identity Continuation Assertion, a
short-lived, sender-constrained JSON Web Token (JWT) that links the
service to an authorization established by redeeming an earlier ID-JAG.
A trusted issuer attests that the authorization is active and permits
continuation. The service presents the assertion in OAuth 2.0 Token
Exchange, and the identity provider decides whether to issue the next
ID-JAG. This process can repeat across services that support
continuation.

--- middle

# Introduction

A service that receives a request on a user's behalf often needs to call
another service. For example, an application such as a coding assistant
calls a gateway to read a ticket from an issue tracker. The
application's access token authorizes the call to the gateway, but the
gateway needs its own access token to call the issue tracker, which
relies on a different authorization server.

The Identity Assertion JWT Authorization Grant (ID-JAG) profile
{{I-D.ietf-oauth-identity-assertion-authz-grant}}, called the base
profile in this document, covers the first call. The application
presents the user's identity assertion, such as an ID Token, to the IdP
Authorization Server (IdP) and receives an ID-JAG. It redeems the ID-JAG
at the gateway's Resource Authorization Server (RAS) for an access
token. The gateway typically cannot do the same for the issue tracker,
because it has neither the user's identity assertion nor a refresh
token. It also cannot redeem the application's ID-JAG, which names the
application as its client.

This specification lets a service such as the gateway obtain its own
ID-JAG for the next service, for the same user. It applies equally to an
API that calls another API, a workload that receives a forwarded
request, and a workload that runs a scheduled task for the user
({{examples}}).

This specification adds two steps to the base profile, shown here for
the gateway.

1. The gateway presents the application's access token to a Continuation
   Assertion Issuer (CAI) that the IdP trusts and receives an Identity
   Continuation Assertion (ICA) bound to the gateway's key
   ({{assertion}}). The gateway's RAS can act as the CAI.
2. The gateway presents this JSON Web Token (JWT) {{RFC7519}} to the IdP
   as the subject token in OAuth 2.0 Token Exchange {{RFC8693}} and
   receives an ID-JAG for the issue tracker.

The gateway then redeems that ID-JAG at the issue tracker's RAS for an
access token. If that RAS permits continuation from the resulting
authorization, the issue tracker can repeat these steps to call another
service.

The IdP's issuance records do not show what happened to an ID-JAG
afterward. The Identity Continuation Assertion attests to three facts
the IdP needs before it issues the next ID-JAG.

* The gateway's RAS accepted the application's ID-JAG.
* The resulting authorization is still active, and the RAS permits
  continuation from it.
* The gateway is associated with that authorization.

The assertion also carries an opaque handle that the IdP placed in the
application's ID-JAG and the gateway's RAS bound to the authorization.
The handle lets the IdP identify the user, the ID-JAG it issued to the
application, and the restrictions on continuing from it.

The IdP enables continuation according to tenant policy and decides
whether to issue each ID-JAG. Each RAS decides what access to grant and,
if it implements continuation, whether to permit continuation from the
resulting authorization.

The application uses the base profile unchanged and need not know which
APIs the gateway will call. A RAS that does not implement continuation
ignores the handle and processes the ID-JAG under the base profile.
{{minimal-implementation}} lists what each party needs to support. This
specification defines no new access token format.

## Relationship to Other Specifications {#relationships}

### Identity Assertion JWT Authorization Grant {#protocol-roles}

This specification defines a profile, called the continuation profile in
this document, that is layered on the base profile. In the base profile,
a client exchanges a user's identity assertion for an ID-JAG and redeems
the ID-JAG for an access token. The continuation profile lets a workload
that has no identity assertion for the user, called the continuing
client, make the same two requests. The continuing client presents an
Identity Continuation Assertion to the IdP instead.

The continuation profile reuses the following parts of the base profile.

* The IdP issues every ID-JAG, and each RAS trusts the IdP.
* The client requests an ID-JAG with Token Exchange and uses the same
  parameters to identify the target and the requested access.
* Every ID-JAG has the same token type and format. The RAS validates it
  and resolves the user in the same way.
* Each RAS applies its own policy and issues its own access tokens.

It adds the following to the base profile.

* The IdP can include a continuation handle in an ID-JAG ({{chain-id}}).
* A RAS that implements continuation, called a continuation-aware RAS,
  binds the handle to the resulting authorization only if its policy
  permits continuation ({{ras-processing}}).
* The CAI issues an Identity Continuation Assertion for that
  authorization, and the IdP accepts the assertion as a subject token
  ({{assertion-issuance}}, {{token-exchange}}).
* The ID-JAG that the IdP issues in return, called an onward ID-JAG, is
  bound to the continuing client's DPoP key. The client redeems it with
  the DPoP-bound JWT grant ({{onward-redemption}}).
* The IdP records each ID-JAG in a chain as a hop, links each onward
  ID-JAG to its parent hop, and enforces the chain authorization and
  continuation limits ({{lifecycle}}).

The client that obtains the first ID-JAG, called the root client, uses
the base profile unchanged. A RAS that does not implement continuation
needs the DPoP-bound JWT grant if it accepts onward ID-JAGs. Otherwise,
it needs no changes. {{minimal-implementation}} lists what each party
needs to support.

### Identity and Authorization Chaining Across Domains {#relationship-chaining}

The base profile is a profile of OAuth Identity and Authorization
Chaining Across Domains {{RFC10092}}, in which the authorization server
in the client's domain issues a grant that the authorization server in
the next domain trusts.

In the continuation profile, the IdP issues every ID-JAG. The target RAS
trusts the IdP and need not trust the preceding RAS or the CAI.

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
signs a fresh Demonstrating Proof of Possession (DPoP) proof {{RFC9449}}
with its own key.

{: start="4"}
4. At GatewayRAS, ToolGateway exchanges the incoming access token for an
   Identity Continuation Assertion bound to its key
   ({{assertion-token-exchange}}). GatewayRAS, acting as the CAI, first
   checks that the authorization is active, permits continuation, and is
   associated with ToolGateway. Before contacting the IdP named in the
   response, ToolGateway verifies that it trusts that IdP for
   continuation from GatewayRAS ({{assertion-response}}).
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
  root. A hop is terminal if no workload continues from it.
  The OAuth Actor Profile for Delegation {{I-D.ietf-oauth-actor-profile}}
  uses "hop" for one `act` object ({{onward-actor}}).

Onward ID-JAG:
: An ID-JAG the IdP issues in a continuation exchange
  ({{token-exchange}}).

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
`subject_token` {{RFC8693}}. The JWT profile of {{RFC7523}} does not
apply.

## Token Type and Media Type {#names}

The Identity Continuation Assertion is a JWT {{RFC7519}} in JSON Web
Signature (JWS) Compact Serialization. {{iana}} registers its token type
and media type.

Token type:
: `urn:ietf:params:oauth:token-type:identity-continuation`

Media type:
: `application/oauth-identity-continuation+jwt`

The CAI MUST set the JSON Object Signing and Encryption (JOSE) `typ`
header parameter to `oauth-identity-continuation+jwt`. The CAI MUST sign
the assertion with an asymmetric algorithm the IdP accepts
({{security-alg}}). The assertion MUST NOT be encrypted with JSON Web
Encryption (JWE) or use nested signing.

## Claims {#assertion-claims}

In {{protocol-overview}}, GatewayRAS issues the following assertion to
ToolGateway. The `act` claim identifies ToolGateway, and `cnf`
identifies its key. The IdP uses the handle to resolve Alice's identity.
This non-normative example uses the key thumbprint from Section 6.1 of
{{RFC9449}}.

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
    MUST NOT affect processing defined by this specification unless
    another specification profiles their use.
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
except where the continuation profile specifies otherwise.

The protocol proceeds as follows. The IdP records a hop each time it
issues an ID-JAG in a chain.

* In the root exchange, the IdP establishes a chain and issues the root
  client an ID-JAG that contains a handle ({{root-establishment}}).
* A continuation-aware RAS accepts the ID-JAG. If it permits
  continuation, it binds the handle to the resulting authorization
  ({{ras-processing}}).
* The CAI uses that binding to issue an assertion to the continuing
  client ({{assertion-issuance}}).
* In the continuation exchange, the IdP validates the assertion and
  evaluates the client's request under the chain authorization and
  current policy. If they permit the request, the IdP issues an onward
  ID-JAG that contains a new handle ({{token-exchange}}).
* The client redeems the onward ID-JAG at the target RAS
  ({{onward-redemption}}).

A continuation-aware target RAS processes the onward ID-JAG under
{{ras-processing}}. If it permits continuation, a workload can obtain an
assertion for the new hop and continue from it.

{{client-recovery}} describes how the client handles errors from the
IdP. {{lifecycle}} specifies the authorization, lifetime, and limits of
the chain.

## Root Exchange at the IdP {#root-establishment}

An ID-JAG is continuation-capable if it contains the
`identity_continuation_handle` claim ({{chain-id}}). A chain begins
when the IdP issues such an ID-JAG in a root exchange.

### Root Exchange Request {#root-request}

The root client follows Section 4.3 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}, presenting an ID
Token, a Security Assertion Markup Language (SAML) assertion, or a
refresh token where supported. The request has no continuation
parameter. Processing an `actor_token` is outside the scope of both
profiles. See {{example-gateway-root}} for AgentApp's ID-JAG.

### Chain Establishment {#chain-establishment}

For a new root ID-JAG, the IdP MUST establish a chain when all of
the following conditions hold.

* Tenant policy permits continuation for the root exchange.
* The root subject token resolves to a lifecycle anchor
  ({{lifecycle-anchors}}).
* Adding the root hop would not exceed any shared hop-count limit
  that applies to the root exchange ({{lifecycle-limits}}).

If all conditions hold, the IdP records the chain authorization
({{chain-authorization}}) and MUST include the root handle in the ID-JAG
({{chain-id}}).

If any condition fails, the IdP MUST NOT establish a chain or include a
handle. It issues any otherwise authorized ID-JAG under the base
profile. The absence of a handle is the only indication that no chain
was established. The response does not identify which condition failed.

If chain, hop, or limit state needed to establish a chain is temporarily
unavailable, the IdP rejects the root exchange with HTTP 503 instead of
issuing an ID-JAG without a handle ({{error-response}}). If tenant
policy does not permit continuation or the subject token resolves to no
lifecycle anchor, the IdP needs no chain state and processes the
exchange under the base profile.

Tenant policy can restrict continuation to particular clients, grants,
or targets. IdP metadata ({{metadata-idp}}) indicates capability only.

For each root or child hop, the IdP MUST record the RAS audience
from the ID-JAG's `aud` claim. At each exchange, the IdP uses current
tenant configuration to determine trusted issuers for that RAS
({{issuer-trust}}).

If the client retries a root exchange after losing the response, the
IdP MAY create a second chain subject to the same conditions. Returning
the original ID-JAG, where supported, adds no hop.

### Continuation Handles {#chain-id}

A handle identifies one hop. The IdP includes one in every onward
ID-JAG because it does not know which hops will be terminal.
The target RAS decides whether the resulting authorization permits
continuation ({{ras-processing}}). Handles are non-secret but sensitive
to disclosure ({{handle-disclosure}}, {{security-authorization}},
{{privacy}}).

1. The IdP MUST include a fresh `identity_continuation_handle` claim in
   the ID-JAG for each root hop ({{chain-establishment}}) and child hop
   ({{token-exchange}}). It MUST NOT reuse a handle across hops.

2. The handle MUST provide at least 128 bits of unpredictability and
   MUST NOT contain user-identifying information. It MUST use only
   characters from the base64url alphabet (`A`-`Z`, `a`-`z`, `0`-`9`,
   `-`, `_`). It SHOULD NOT exceed 256 characters.

3. Across a trust boundary, the RAS accepts the handle only in an
   ID-JAG and the IdP only in an Identity Continuation Assertion.
   Neither accepts a standalone handle. The CAI obtains the handle
   within the RAS's domain ({{handle-propagation}}).

4. RASes, resource servers, and CAIs MUST NOT modify the handle.
   The IdP MUST use it only to resolve hop state, subject, and policy,
   never as authority.

### Root Client {#root-actor}

The IdP records the authenticated root client ({{chain-authorization}}).
Authentication alone does not make that client a prior actor. Only the
root ID-JAG's `act` claim supplies delegation from the root exchange
({{onward-actor}}). The root client can later become an actor by
continuing the chain itself ({{token-exchange}}).

This specification does not define how a root ID-JAG obtains `act`, but
an extension can. For example, the OAuth Actor Profile for Delegation
defines `actor_token` processing that places `act` in an ID-JAG
(Sections 5.2 and 6.3 of {{I-D.ietf-oauth-actor-profile}}).

The base profile's client authentication considerations apply (Section
9.1 of {{I-D.ietf-oauth-identity-assertion-authz-grant}}). The
continuation profile adds no proof-of-possession requirement to the root
exchange ({{continuation-proof}}).

## ID-JAG Processing at the RAS {#ras-processing}

A continuation-aware RAS advertises the continuation grant profile
({{metadata-ras}}). Other RASes process the ID-JAG under the
base profile and ignore the handle. A workload cannot continue from
an ID-JAG accepted by such a RAS.

When accepting a continuation-capable ID-JAG, a continuation-aware RAS
MUST do all of the following.

1. Apply Section 4.4 of
   {{I-D.ietf-oauth-identity-assertion-authz-grant}}, including local
   authorization. Verify client authentication, proof of possession, or
   both, as that section requires. For a multi-tenant IdP, validate
   `tenant` (Sections 4.4.1 and 6.1 of that profile).
2. If the RAS's own policy explicitly permits continuation from the
   resulting authorization, bind the `identity_continuation_handle`
   claim, the ID-JAG's issuer, its `tenant` claim if present, and any
   confirmed key to the authorization state. Otherwise, including when
   the RAS has no such policy, do not bind the handle.
3. If the `cnf` claim contains a `jkt` member, bind the access token to
   that key and issue it with `token_type` set to `DPoP` (Section 5 of
   {{RFC9449}}), never as a bearer token.

A bound handle therefore means that the RAS permits continuation from
that authorization. The RAS can withdraw that permission by removing
the binding, even if the authorization remains active for other uses.

The DPoP-bound JWT grant applies to every onward ID-JAG and to
DPoP-bound root ID-JAGs ({{onward-redemption}}). For certificate-bound
root ID-JAGs, see Section 9.11.2 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}. Without `cnf` on a
root ID-JAG, local policy determines access token binding.

### Hop Acceptance {#hop-activation}

Continuation requires both acceptance and a handle binding. The IdP
records issuance, and the RAS records acceptance. A valid assertion from
a CAI trusted for the hop's RAS attests to acceptance, so the IdP needs
no separate acceptance claim or state synchronization with the RAS. If
the RAS never accepted the ID-JAG, an uncompromised RAS and CAI cannot
supply the evidence that continuation requires ({{security-topology}}),
so continuation from that hop fails closed.

* If the RAS binds the handle, it MUST do so together with issuing the
  access token.
* The RAS MUST associate all successful redemptions of the same
  continuation-capable ID-JAG, including retries, with the same hop. The
  validated issuer, handle, and `tenant` claim, if present, identify the
  grant. If the RAS establishes distinct authorizations for that hop, it
  decides separately for each whether to bind the handle
  ({{ras-processing}}).
* The RAS exposes the binding only within its trust domain. The handle
  can travel in an access token or other carrier ({{handle-disclosure}}).

### Handle Disclosure {#handle-disclosure}

The handle rules in {{chain-id}} also apply to RASes, resource servers,
and CAIs. The following rules govern disclosure.

* A RAS can include the handle in an access token. An introspection
  response {{RFC7662}} MAY include the handle in
  `identity_continuation_handle`.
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

The CAI attests to three facts about its own domain.

* The RAS accepted the ID-JAG.
* The resulting authorization remains active and permits continuation
  under the RAS's own authorization semantics.
* The workload is associated with that authorization.

### Issuance Requirements {#assertion-preconditions}

For Token Exchange ({{assertion-token-exchange}}) and all other
issuance methods ({{other-issuance}}), the CAI MUST set `aud` to
the IdP issuer identifier in the RAS binding ({{ras-processing}}).
It MUST NOT accept a requester-supplied IdP audience.

It MUST NOT issue a renewable credential, such as a refresh token,
with the assertion. Renewal could let the workload obtain another
assertion without the CAI rechecking the RAS authorization.

#### Authentication and Proof of Possession {#assertion-client-auth}

The client MUST authenticate to the CAI and prove possession of its
own key. For Token Exchange, it authenticates at the CAI's token
endpoint (Section 2.3 of {{RFC6749}}) and sends a DPoP proof
{{RFC9449}}. How the domain authenticates the actor is
deployment-specific.

The CAI MUST bind the assertion to the proven key in `cnf`.

#### Issuance Checks {#issuance-checks}

For every issuance method, the CAI MUST establish all of the following
before issuing the assertion.

1. Handle integrity. The CAI obtained the handle through an
   authenticated, confidential, integrity-protected channel or
   equivalent authenticated state. When the subject token carries the
   handle, its integrity protection and the authenticated request
   satisfy this condition.

2. Authentication and proof of possession. The actor has authenticated
   and proved possession of the key in `cnf`
   ({{assertion-client-auth}}).

3. Actor identity. The `act` claim carries the canonical actor identity
   that the IdP uses for the authenticated actor ({{client-identity}}).
   The CAI derives `act.iss` and `act.sub` from its trusted,
   deployment-specific mapping of the actor to that identity.

4. Authorization binding. The handle is bound to the RAS authorization
   for this request ({{hop-activation}}). The CAI has authority to
   attest to the actor's association with that authorization, and the
   actor is associated with it in one of the following ways.

   * For a direct request, the actor received the access token for
     that authorization at a protected resource it operates
     ({{subject-token-validation}}). The CAI trusts the authenticated
     actor to have received and validated the call, including any
     required proof of possession ({{security-pop}}).
   * For a forwarded request or a scheduled run, authenticated state
     in the domain designates the actor for that request or task.
     For example, a Transaction Token Service records the assignment
     when it issues the carrier, or the RAS records it when the task
     is assigned. Holding a carrier is not enough, because a
     Transaction Token passes unmodified to downstream workloads
     (Section 12.2 of {{I-D.ietf-oauth-transaction-tokens}}).

5. Current authorization. The authorization for this request remains
   active and the handle remains bound to it, as shown by RAS
   authorization state or the other evidence that {{handle-propagation}}
   and {{separate-cai}} permit. A binding to another authorization for
   the same hop does not satisfy this check.

A domain can further restrict issuance by workload, target, or purpose.
These restrictions apply only to issuance by the CAI. The assertion's
`aud` identifies the IdP, and the assertion carries no target
restriction. A workload that obtains an assertion for one intended
target can therefore present it in a request for another. The IdP
enforces target restrictions through the chain authorization and current
policy. Hints and propagated context cannot expand the IdP's authority
({{continuation-authorization}}).

### Authorization Evidence {#handle-propagation}

Each request identifies exactly one RAS authorization, and the assertion
carries the handle bound to it ({{issuance-checks}}). The CAI obtains
that handle from RAS state or a carrier and includes it in the assertion
unmodified ({{chain-id}}). Carriers are accepted only within the RAS's
trust domain. The requester can select an intact context but cannot
supply or override its handle separately. A subject or session alone
cannot identify the authorization.

| Request | Source of the authorization context |
|:--------|:------------------------------------|
| Direct | Incoming access token ({{example-gateway}}) |
| Forwarded | Carrier derived from the incoming call ({{example-context}}) |
| Scheduled | Durable RAS task authorization ({{example-background}}) |

The source of the context determines what the resource server and the
CAI check.

* For a sender-constrained access token, the resource server first
  verifies the caller's proof of possession.
* A forwarded request can use a Transaction Token
  {{I-D.ietf-oauth-transaction-tokens}}.
* For each scheduled run, the authenticated actor names its assigned
  task. The CAI MUST resolve the handle afresh from the active, durable
  RAS authorization for that task. A handle supplied by the scheduler
  cannot establish this binding ({{security-authorization}}). Each run
  requires a fresh assertion.

A RAS acting as the CAI reads its own binding. The CAI SHOULD check RAS
state or obtain a fresh introspection response if the tenant requires
that withdrawing an authorization or its handle binding stop issuance
before the RAS token expires.

When relying on a self-contained token or a cached introspection
response, the CAI stops issuing assertions when the token expires. If
the CAI cannot determine the token's expiry, it cannot rely on a cached
introspection response alone. The assertion's `exp` SHOULD NOT exceed
the token's expiry ({{lifecycle-ending}}). Otherwise, the workload could
start a new continuation after the supporting evidence expires.

#### Evidence Sources for a Separate CAI {#separate-cai}

A separate CAI MUST obtain the handle, and evidence that it remains
bound to the active authorization, from a source authoritative for the
RAS within its domain. The sources are as follows.

* RAS authorization state.
* An introspection response.
* A self-contained, short-lived token issued by the RAS.

A Transaction Token alone is not sufficient. The CAI verifies its handle
against one of these sources.

The CAI MUST determine from this evidence which IdP issued the accepted
ID-JAG. The handle does not identify that IdP.

* Configuration is sufficient only if the same IdP issued every ID-JAG
  for which the CAI could still accept evidence.
* If the RAS accepts ID-JAGs from several IdPs, the RAS and CAI agree on
  how the evidence identifies the issuer.

Before relying on a handle in a token or introspection response, the
CAI MUST establish through the RAS's metadata ({{metadata-ras}}) or
configuration that the RAS applied the binding rules in
{{ras-processing}} when it produced that token or response. Listing the
continuation grant profile establishes this, unless the RAS might have
been using an earlier version of this document
({{deployment-topologies}}). The handle in a valid token or active
response then shows that the RAS accepted the ID-JAG and permits
continuation.

If a token or response lacks the handle or does not establish these
facts, the CAI can check current RAS state for the same authorization.
If the CAI still cannot establish them, it does not issue an assertion.

### Issuance by Token Exchange {#assertion-token-exchange}

A CAI that is an OAuth authorization server MAY issue assertions at its
token endpoint using OAuth 2.0 Token Exchange {{RFC8693}}. A RAS acting
as its own CAI SHOULD support this method so that workloads in its domain
can use a single request format to obtain assertions.

When the RAS acts as the CAI, the client uses the `token_endpoint` in
the RAS's authorization server metadata (Section 2 of {{RFC8414}}). For
a separate CAI, the client uses local configuration.

#### Assertion Request {#assertion-request}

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

#### Subject Token Validation {#subject-token-validation}

For Token Exchange, the CAI MUST verify that the `subject_token` is one
of the following types, matches the declared `subject_token_type`, and
satisfies the conditions for its type.

Access token:
: All of the following hold.

  * The accepting RAS issued the token and the CAI attests that RAS's
    hops.
  * The token is unexpired.
  * The token is valid for a protected resource that the authenticated
    client operates, as determined by the CAI's registration or
    configuration of that client.

  The client acts as a resource server (Section 2.3 of {{RFC8693}}). A
  RAS acting as the CAI resolves its own token. For a separate CAI, see
  {{separate-cai}}.

Transaction Token:
: All of the following hold.

  * The domain's Transaction Token Service issued the token.
  * The token is valid for the CAI's trust domain under Section 12.2 of
    {{I-D.ietf-oauth-transaction-tokens}} and has the `typ` value
    specified in Section 9.1 of that specification.
  * The token carries the hop's handle in a deployment-specific
    encoding ({{handle-propagation}}, {{separate-cai}}).

Other token types, including ID-JAGs and Identity Continuation
Assertions, fail this check ({{assertion-error-response}}). The CAI does
not copy the token's subject into the assertion.

#### Successful Response {#assertion-response}

The CAI returns a response under Section 2.2.1 of {{RFC8693}} with the
following contents.

* `access_token` contains the assertion.
* `issued_token_type` is
  `urn:ietf:params:oauth:token-type:identity-continuation`.
* `token_type` is `N_A`, which indicates that the assertion is not an
  OAuth access token.
* `expires_in` is the assertion's lifetime.
* The response omits `refresh_token` ({{assertion-preconditions}}).

This specification adds one response parameter.

`identity_continuation_authorization_server`:
: REQUIRED. A JSON string containing the IdP issuer identifier
  ({{RFC8414}}). The CAI MUST set its value to the assertion's `aud`
  claim. The client uses this parameter to identify the IdP without
  decoding the assertion.

The client checks the response as follows.

* Before using the `access_token` value, the client MUST verify that
  `issued_token_type` matches the `requested_token_type` it sent.
* Before retrieving authorization server metadata using the returned
  issuer identifier, or sending the assertion or its credentials to the
  IdP, the client MUST verify, independently of the CAI response, that
  it trusts that IdP for continuation from this RAS. The client can use
  local configuration or federation policy. Without this check, a
  compromised CAI could direct the client to a URL or token endpoint of
  its choice.
* If the IdP publishes metadata, the client retrieves it using the
  returned issuer identifier and the `oauth-authorization-server`
  well-known URI suffix (Section 3 of {{RFC8414}}). Before sending the
  assertion or its credentials to `token_endpoint`, the client MUST
  verify that the metadata's `issuer` exactly matches
  `identity_continuation_authorization_server`.
* If the IdP publishes no metadata, the client uses configuration bound
  to that identifier.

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

#### Error Response {#assertion-error-response}

If the Token Exchange request fails, the CAI returns an error response
as specified in Section 5.2 of {{RFC6749}} and Section 2.2.2 of
{{RFC8693}}. The following error codes apply.

`invalid_client`:
: Client authentication failed (Section 5.2 of {{RFC6749}}).

`invalid_request`:
: The request or the subject token is invalid, or one of the checks in
  {{issuance-checks}} fails, in one of the following ways.

  * The request includes a prohibited parameter ({{assertion-request}}).
  * The subject token fails {{subject-token-validation}}. This
    includes an unknown, expired, or revoked token, a token invalid
    for the resource the client operates, or a mismatch with
    `subject_token_type`.
  * The CAI cannot establish the handle's integrity.
  * The CAI cannot establish that the handle is bound to the
    authorization, or the token carries a different handle.
  * The CAI cannot determine the issuer of the ID-JAG that established
    the authorization ({{separate-cai}}).
  * The authorization is no longer active.

`access_denied`:
: The subject token is valid, but the actor may not obtain an assertion
  for that authorization ({{issuance-checks}}), for one of the following
  reasons. Reissuing the subject token does not resolve this error.

  * The CAI lacks authority to attest to the actor's association with
    the RAS authorization.
  * The CAI has no trusted mapping of the authenticated actor to a
    canonical actor identity.
  * No authenticated state designates the actor for a forwarded
    request or scheduled run.
  * A restriction the domain adds on issuance applies.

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

A deployment can use another issuance method. For example, a RAS acting
as the CAI can use authenticated task state without a subject token.

The method replaces only the Token Exchange request parameters, subject
token types, response format, and error codes. All other requirements in
{{assertion-issuance}} apply, including {{assertion-preconditions}} and
{{handle-propagation}}. The method supplies the client with the IdP
issuer identifier matching the assertion's `aud`, and the client
verifies it as in {{assertion-response}}.

## Continuation Exchange at the IdP {#token-exchange}

The continuing client exchanges the CAI's assertion for an ID-JAG.
It specifies the target RAS and requested access only in this
exchange and needs a resolvable client identity at the target RAS
({{onward-actor}}).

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
assertion's `act` claim identifies the authenticated client as the actor
({{client-identity}}).

ToolGateway requests `tickets.read` at the IdP. It presents the assertion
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
&audience=https%3A%2F%2Fras.tracker.example%2F
&resource=https%3A%2F%2Fapi.tracker.example%2F
&scope=tickets.read
&client_assertion_type=
  urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer
&client_assertion=<gateway-client-jwt-for-idp>
~~~

### Authentication and Proof of Possession {#continuation-proof}

The IdP authenticates the client and determines its canonical actor
identity ({{client-identity}}). The client can authenticate with a
credential separate from the key bound to the assertion.

The continuing client MUST prove possession of the key identified by
`cnf`. The IdP never accepts the assertion as a bearer token
({{RFC7800}}).

* The client sends one DPoP proof {{RFC9449}}. This specification
  defines only DPoP confirmation.
* The IdP MUST bind the onward ID-JAG to the DPoP key identified by the
  assertion's `cnf.jkt`. The target RAS verifies the binding
  ({{onward-redemption}}).
* To rotate the key, the client obtains an assertion bound to the new
  key.

### Actor Identity {#client-identity}

The current actor MUST authenticate as an OAuth client with a credential
that resolves to its canonical actor identity, the (`iss`, `sub`) pair
the IdP holds for that client.

* The IdP MUST derive the pair from its registration of the client or
  its configuration of the client's credential issuer, independently of
  the client authentication method. The IdP MUST NOT accept a
  self-asserted mapping.
* Unless the registration specifies another identity, `iss` is the IdP's
  issuer identifier and `sub` is the `client_id`. For example, this
  default applies to a client registered without a workload identity
  that authenticates with a client secret or mutual TLS.
* The IdP MUST resolve the identity within the chain's tenant using a
  registration for that tenant or one that applies to every tenant.
  Without either registration, the request fails as an `act` mismatch
  even if both strings match. Whether a resolved client is enabled for
  the tenant is an authorization decision
  ({{continuation-authorization}}). An idempotent retry omits this
  decision ({{idempotent-retry}}).
* On continuation, the IdP MUST match the mapped pair to (`act.iss`,
  `act.sub`). The IdP MUST compare both values as case-sensitive strings
  without transformation or canonicalization ({{RFC7519}}). It never
  compares `act` directly with a client identifier.
* The IdP uses the canonical `iss` to identify the actor's identity
  authority for issuer pairing ({{validation}},
  {{security-trust-model}}).

For {{RFC7523}} client authentication on continuation, the IdP MUST
authorize the client assertion's issuer for the authenticated client.
Failure results in `invalid_client`. The configured mapping still
determines the actor identity ({{rationale-client-id}}).

### Request Validation {#validation}

Assertion validation and issuer trust replace the subject token
validation in Section 4.3.3 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}.

The IdP MUST first authenticate the client. Failure results in
`invalid_client` (Section 5.2 of {{RFC6749}}).

The IdP then applies the following checks in the order listed and MUST
reject the request if any of them fails. The first failure determines
the error, both across checks and within a check, except where
{{continuation-authorization}} lets the IdP choose among grant errors.
The error is `invalid_request` unless another is specified for that
failure. The IdP can evaluate the checks in another order if the
outcome, including any error, is the same.

The authorization check has its own order
({{continuation-authorization}}). An idempotent retry skips some of the
checks ({{idempotent-retry}}).

1. Request parameters and grant type. All of the following hold, in this
   order.

   1. The request includes every required parameter in {{request}},
      including inherited parameters. Only `resource` may repeat among
      those listed.
   2. The three type parameters (`grant_type`, `requested_token_type`,
      and `subject_token_type`) have the specified values.
   3. Neither `actor_token` nor `actor_token_type` is present.
   4. If present, `authorization_details` is a JSON array of objects.
   5. Each `resource` value conforms to Section 2 of {{RFC8707}}. Failure
      results in `invalid_target`.
   6. Any `scope` value conforms to Section 3.3 of {{RFC6749}}. Failure
      results in `invalid_scope`.
   7. The client may use the Token Exchange grant type. Failure results
      in `unauthorized_client`.
   {: type="a"}

   The authorization check evaluates `audience`, `resource`, `scope`,
   and individual authorization details. It also determines whether the
   actor may continue from this hop.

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

4. Current actor and binding. Both of the following hold, in this order.

   1. The `act` claim conforms to {{assertion-claims}} and matches the
      authenticated client's canonical actor identity in the chain's
      tenant ({{client-identity}}).
   2. A valid DPoP proof demonstrates possession of the `cnf` key
      ({{RFC9449}}). A missing or invalid proof results in
      `invalid_dpop_proof` (Sections 4.3 and 5 of {{RFC9449}}), as does
      a proof signed with another key. If the key matches `cnf` and the
      only defect is a missing or incorrect required nonce, the error is
      `use_dpop_nonce` (Section 8 of {{RFC9449}}).
   {: type="a"}

5. Freshness and replay. All of the following hold.

   * Allowing for the clock skew in {{validation-replay}}, `iat` is not
     in the future, the assertion has not expired, and any `nbf` time
     has passed (Section 4.1.5 of {{RFC7519}}).
   * The `exp` value follows `iat`, and the assertion's lifetime does
     not exceed the IdP's maximum ({{assertion-claims}}).
   * The IdP has no reservation for the assertion's (`iss`, `jti`) pair
     ({{validation-replay}}), except for a matching retry at an IdP that
     offers idempotent retry ({{idempotent-retry}}).

6. Chain state. Both of the following hold, in this order.

   1. The chain is active, the tenant has not withdrawn permission to
      continue the chain, and neither the hop nor any ancestor is
      revoked. Failure, including because the chain has expired or
      ended, results in `invalid_continuation` ({{lifecycle-ending}}).
   2. The continuation is within the hop-count limit and any fan-out and
      rate limits ({{lifecycle-limits}}). Failure results in
      `invalid_grant`, not `invalid_continuation`, because exceeding a
      limit prevents a new grant while the chain remains active.
   {: type="a"}

   The IdP MUST NOT return `invalid_continuation` for any other failure.
   It returns this error only after authenticating the actor and
   verifying possession of the `cnf` key.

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
  configuration ({{issuer-trust}}), whatever tenant or RAS that key is
  trusted for. The issuer trust check applies that scope once the handle
  identifies the hop ({{validation}}). The IdP MAY use `kid` to select a
  configured key. It does not obtain the key from a `jku`, `x5u`, or
  embedded `jwk` header parameter.

#### Replay Prevention {#validation-replay}

The IdP MUST issue at most one grant per assertion, even if requests
arrive concurrently, by atomically reserving the assertion's (`iss`,
`jti`) pair after validation succeeds and before issuing the grant.
Including `iss` in the reservation key prevents one issuer's assertion
identifiers from interfering with another issuer's replay protection,
even if two CAIs trusted in one tenant use the same `jti` value.

* Only the first request can acquire the reservation. A concurrent
  request that loses the reservation fails the freshness and replay
  check ({{validation}}) with `invalid_request`.
* Failed validation neither creates a reservation nor modifies an
  existing one.
* The IdP applies the same clock skew to `iat`, `exp`, and `nbf` during
  validation ({{validation}}) and to reservation retention. The skew
  SHOULD NOT exceed 60 seconds.
* The IdP MUST retain the reservation through `exp` plus the permitted
  clock skew. An IdP that does not offer idempotent retry
  ({{idempotent-retry}}) need retain only the reserved pairs.
* If reservation state is temporarily unavailable to the IdP, the IdP
  rejects the request ({{error-response}}).

Single use establishes neither RAS acceptance nor the freshness of the
CAI's evidence ({{handle-propagation}}).

#### Authorization of the Continuation {#continuation-authorization}

For the authorization check, the IdP MUST issue an ID-JAG only if both
the chain authorization ({{chain-authorization}}) and current policy
permit the actor to continue from the hop and permit the entire grant,
including defaults. The IdP MUST reject the request if it cannot
establish that authorization.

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
authorization for the referenced hop and current policy. The following
rules also apply.

* If the IdP cannot resolve the user's subject identifier or the actor's
  client identifier at the target RAS ({{onward-id-jag}}), the error is
  `access_denied`.
* When the client omits `resource`, the IdP can issue a grant without a
  resource restriction only if both the chain authorization and current
  policy permit it. If a restriction is necessary, the IdP either
  selects one or more permitted default resources or requires an
  explicit `resource`. In the latter case, the omission results in
  `invalid_target` (Section 4.3.3 of
  {{I-D.ietf-oauth-identity-assertion-authz-grant}}).
* An unsupported detail type or an object that violates its type
  definition results in `invalid_authorization_details` (Section 5 of
  {{RFC9396}}). Policy can filter valid details.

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

If grant processing fails for more than one reason and an
authorization detail has an unsupported type or violates its type
definition, the error is `invalid_authorization_details`
(Section 5 of {{RFC9396}}). Otherwise, the IdP MAY return any one of
the corresponding errors.

A request with `authorization_details` can omit `scope` even
when no default exists. This lets an API use a single form of
authorization requirement, as Section 3.1 of {{RFC9396}} recommends.

Target or purpose hints reaching the CAI ({{issuance-checks}})
MUST NOT control the IdP's target decision. Propagated context MUST NOT
expand the authority permitted by the chain authorization and current
policy.

### Onward ID-JAG Construction {#onward-id-jag}

The IdP constructs the onward ID-JAG under Section 3.1 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}. Sections 5.2, 6.2,
and 6.4 of that profile govern subject resolution and target tenant
selection. When present, the following claims take their values from the
sources shown.

| Claim | Source of the value |
|:------|:--------------------|
| `client_id` | Current actor's client identifier at the target RAS |
| `tenant` | User's tenant in the chain authorization |
| `auth_time`, `acr`, `amr` | Recorded root authentication context |
| `act` | Current actor and any inherited `act` ({{onward-actor}}) |
| `cnf` | `jkt` containing the thumbprint of the continuing client's DPoP key |
| `identity_continuation_handle` | Fresh handle for the child hop |

#### Subject, Tenant, and Authentication Context {#onward-subject}

A multi-tenant IdP MUST set `tenant` to the user's tenant recorded in
the chain authorization ({{chain-authorization}}). The base profile
takes this value from the subject token. The Identity Continuation
Assertion defines no `tenant` claim.

Where the recorded root authentication context contains `auth_time`,
`acr`, or `amr`, the IdP MUST include them in the onward ID-JAG
unchanged. Continuation MUST NOT extend or strengthen the authentication
context, for example by raising `acr` or adding `amr` beyond the user's
root authentication.

#### Actor and Client Identifier {#onward-actor}

The outermost `act` identifies the authenticated current actor
(Section 4.1 of {{RFC8693}}). The assertion supplies no prior actors.
The IdP MUST construct the onward ID-JAG's `act` from the `act` claim,
if any, of the ID-JAG it issued for the hop identified by the handle.

* If that ID-JAG has no `act`, create an object for the current actor.
* If the outermost object of that `act` contains both `iss` and `sub`
  and they exactly match the current actor's canonical (`iss`, `sub`)
  pair ({{client-identity}}), retain the entire `act` unchanged.
* Otherwise, create an object for the current actor and nest the
  inherited `act` unchanged in its `act` member. This applies even if
  `sub` matches and `iss` is absent.

Each new object MUST include the current actor's canonical `iss` and
`sub`. It can carry other members defined by IdP policy. The IdP
MUST NOT copy other members from the assertion's `act` unless another
specification profiles their use.

An unchanged object preserves all member values as JSON values,
including nested actors and extension members. A missing nested
`act` does not mean the chain has no earlier hop
({{security-actor-chain}}).

Hop accounting does not depend on `act` ({{lifecycle-limits}}). These
construction rules alone do not require the exchanges to conform to the
OAuth Actor Profile for Delegation. Where that profile applies, its
limits on visible `act` objects apply independently of the hop count
(Sections 3.1 and 3.6.1 of {{I-D.ietf-oauth-actor-profile}}).

The onward ID-JAG's `client_id` identifies the current actor's OAuth
client at the target RAS. It can differ from the client identifier at
the IdP.

#### Example ID-JAG for TrackerRAS {#onward-example}

The following ID-JAG is returned in {{example-gateway-continue}}.

* The `client_id` is `tracker-gw-27`, ToolGateway's client identifier at
  TrackerRAS. It differs from the `sub` in the outer `act`, which keeps
  ToolGateway's canonical identity, `tool-gateway`.
* AgentApp's root ID-JAG has no `act`, so there is no nested `act`.
* The `tenant` claim identifies Alice's tenant at the IdP. TrackerRAS
  uses `acme-tracker` for the same tenant (`aud_tenant`).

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

Before issuing a new grant, the IdP reserves the assertion
({{validation-replay}}). On success, the IdP MUST record a child hop of
the presented hop before returning an ID-JAG carrying the resolved
target `sub` and the child hop's fresh handle. A successful idempotent
retry returns the previously issued grant unchanged and creates no new
hop or handle ({{idempotent-retry}}).

The IdP returns the onward ID-JAG ({{onward-id-jag}}) in the
`access_token` parameter of the response defined in Section 4.3.4 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}.

* The `token_type` value is `N_A`.
* The base profile governs reporting of the granted scope and
  authorization details. If the client omitted `scope` and the IdP
  applied a default, the response includes that scope.
* If the client requested authorization details and the IdP grants none,
  the continuation profile requires the response to include
  `authorization_details` with the value `[]`. In this case the ID-JAG
  can omit the claim.
* The IdP MUST NOT include a `refresh_token`. A renewable credential
  could let the workload obtain further grants without fresh CAI
  attestation or start a new chain anchored to the refresh token's
  grant. Either would bypass the hop's revocation dependencies.
* The response has no separate parameter for the handle or chain expiry.
  Deployments can signal expiry through task or authorization state, an
  optional ID-JAG claim, or a management API.

Before using the `access_token` value, the client MUST verify that
`issued_token_type` matches the `requested_token_type` it sent.

For the response to ToolGateway, see {{example-gateway-continue}}.
For the decoded ID-JAG and its redemption, see {{onward-example}}
and {{example-gateway-terminal}}.

### Error Response {#error-response}

Except for HTTP 503, errors follow Section 5.2 of {{RFC6749}} and
Section 2.2.2 of {{RFC8693}}. {{validation}} specifies the error for
each failure.

If processing reaches a step that needs reservation, chain, hop, or
limit state and that state is temporarily unavailable to the IdP, the
IdP MUST reject the request with HTTP status code 503 (Service
Unavailable) and MAY include a `Retry-After` header field
(Section 15.6.4 of {{RFC9110}}). The same applies to a root exchange
that would establish a chain ({{chain-establishment}}). A request that
fails before reaching such a step gets the error for that failure.

A 503 does not tell the client whether the IdP reserved the assertion,
because state can become unavailable after the reservation. The client
can retry as it does after a lost response ({{lost-response}}).

For client error handling, see {{client-recovery}}.

### Idempotent Retry (Optional) {#idempotent-retry}

If the IdP's response is lost, the client can send the same request
again. An IdP MAY offer idempotent retry, which returns the original
grant instead of rejecting the reserved assertion.

When the assertion is already reserved, the IdP processes the request
like any other ({{validation}}, {{error-response}}), with two changes.

* The replay condition passes if the request matches the one that
  produced the grant and the grant has not expired. If no grant has
  been issued yet, the condition fails. A grant is issued only once the
  IdP has recorded its child hop.
* The IdP skips the authorization check and all continuation limits. A
  retry adds no hop and uses no limit budget.

Two requests match if all of the following hold.

* The same OAuth client makes both requests, as identified by its
  client identifier at the IdP. A different client does not match,
  even if it maps to the same canonical actor, because the IdP
  authorized the grant and its disclosures for the original client.
* The `subject_token`, `audience`, and `authorization_details` values
  are identical after form decoding.
* The `resource` and `scope` values are the same sets.
* Any of these parameters omitted from one request is omitted from the
  other.

Client authentication and the DPoP proof are fresh on each request.
The client can authenticate with a different method or credential, but
it signs the proof with the same key.

If the checks pass, the IdP MUST return the original grant unchanged.
The response reports the scope and authorization details of that grant
as specified in {{success-response}}. Any `expires_in` value gives the
grant's remaining lifetime.

Revoking only the child hop does not block a matching retry. The IdP
returns the original ID-JAG, and the child hop stays revoked, so no
workload can continue from it ({{lifecycle-ending}}).

## Onward ID-JAG Redemption {#onward-redemption}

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

## Handling Errors from the IdP {#client-recovery}

For common IdP errors ({{validation}}), the client can take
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
| HTTP 503 | Retry after the indicated delay, if any ({{lost-response}}). |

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

The `invalid_grant` error does not identify which limit the request
would exceed ({{lifecycle-limits}}). If the client cannot identify the
limit, it can retry with increasing delays for a bounded number of
attempts. The limit determines when continuation is possible again.

* For a rate limit, the client can wait for the policy window to end.
* Unless policy changes, a fan-out limit requires another eligible hop
  and a per-chain hop-count limit requires another eligible chain.
* An exhausted shared hop-count limit prevents continuation on every
  chain it covers ({{lifecycle-limits}}). If the limit also applies to a
  new root exchange, the new ID-JAG omits the handle
  ({{chain-establishment}}), so a later request to the CAI fails with
  `invalid_request` ({{assertion-error-response}}). If the IdP instead
  returns the original ID-JAG when the client retries the root exchange,
  that ID-JAG keeps its handle.

After `invalid_grant`, the client can reuse the assertion only until
expiry. A new assertion requires all applicable issuance checks
({{assertion-issuance}}).

### Lost Responses {#lost-response}

After a lost response, the client MAY retry the same assertion or
obtain a fresh one. The client does not need to know whether the IdP
offers idempotent retry ({{idempotent-retry}}).

* To retry, the client sends a matching request
  ({{idempotent-retry}}), authenticates again, and signs a fresh DPoP
  proof with the same key. If the IdP issued a grant and offers
  idempotent retry, it can return that grant until the assertion or
  the grant expires.
* A fresh assertion can yield an equivalent grant and a sibling hop.
  Issuance still depends on fresh acceptance evidence and applicable
  limits ({{lifecycle-limits}}). If the original grant consumed the
  last available hop, a fresh assertion cannot replace it while that
  limit applies.

On retry, `invalid_request` does not indicate which check failed or
whether the IdP offers idempotent retry. Repeating the original request
can still succeed if the IdP had not finished processing the first one
or the failed retry differed from the original. Otherwise, the client
obtains a fresh assertion.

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

Revoking a chain or subtree does not invalidate issued ID-JAGs or access
tokens. Access can continue in the following ways, none of which extends
the chain.

* Redemption just before expiry can extend access by the token lifetime
  the RAS selects.
* A refresh token can extend access further, though the base profile
  recommends against issuing one.
* Offline attenuation can also leave a credential usable until expiry
  ({{decision-rule}}).

The following example chain has four hops, one for each ID-JAG the IdP
issued. ExpenseRAS and TravelRAS permit continuation.

~~~
H0  ExpenseRAS
|
+-- H1  TravelRAS
|   |
|   +-- H3  BookingRAS
|
+-- H2  ReceiptsRAS
~~~

H0 is the root hop. H1 and H2 are siblings, so the fan-out of H0 is two.
The hop count is four, including the root ({{lifecycle-limits}}).
Revoking the subtree at H1 stops continuation from H1 and H3, but not
from H0 or H2. Revoking the chain stops continuation from every hop
({{lifecycle-ending}}).

## Chain Authorization {#chain-authorization}

When establishing a chain, the IdP MUST record the authorization
under which the chain can continue. The chain authorization includes
the following values.

* The authenticated user and tenant.
* The authenticated root client ({{root-actor}}).
* The authentication context (`auth_time`, `acr`, `amr`).
* The lifecycle anchor.
* Restrictions on which actors may continue and what authority they
  may obtain.
* The maximum chain lifetime, if any ({{lifecycle-ending}}).

The recorded values remain fixed for the chain's lifetime. Their
representation is implementation-specific. Current policy can narrow
access within those bounds ({{validation}}). A restriction can leave
the selection of actors or targets to current policy, allowing access
to expand during the chain's lifetime ({{security-authorization}}).

The root audience and scope alone neither authorize nor limit later
targets. RAS permissions and CAI attestation confer no onward access.

If several RAS authorizations share a hop and a continuing actor, the
assertion does not identify which authorization supports the request.
Separate chains let the IdP enforce different restrictions for each
authorization ({{example-background}}).

## Lifecycle Anchors {#lifecycle-anchors}

The IdP resolves the root subject token to a lifecycle anchor
({{root-establishment}}).

* The `sid` claim of an ID Token {{OIDC.FrontChannelLogout}} or a SAML
  `SessionIndex` {{SAML2.Core}} resolves to an active IdP session for
  that user and client.
* A refresh token's OAuth grant can serve as a lifecycle anchor. Refresh
  token rotation does not affect the grant anchor.

Support for grant anchors is OPTIONAL. Session anchors alone suffice.
Without grant anchors, the IdP processes a refresh-token subject under
the base profile and omits the continuation handle from any otherwise
authorized ID-JAG ({{chain-establishment}}).

The IdP MUST NOT root a chain from an unresolved anchor or an access
token. Authority that does not derive from a user is outside the scope
of this specification.

The IdP uses `sid` and `SessionIndex` only to resolve the lifecycle
anchor. These identifiers from the root subject token MUST NOT appear in
Identity Continuation Assertions or in access tokens or other carriers
that convey a handle ({{handle-propagation}}).

## Chain Termination and Revocation {#lifecycle-ending}

A chain MUST NOT outlive its anchor.

* The IdP MUST bound chain lifetime by the chain authorization. If the
  chain authorization specifies a maximum lifetime, the chain expires
  when that interval has elapsed since the IdP established the chain.
  Expiry ends the chain.
* The IdP MUST support administrative revocation of an entire chain and
  MAY revoke a hop's subtree.
* The IdP MUST reject continuation on a revoked, expired, or ended
  chain.

| Event | Effect |
|:------|:-------|
| Session ends | Chains anchored to that session end. |
| OAuth grant expires or is revoked | Chains anchored to that grant end. |
| Tenant withdraws permission to continue the chain | The chain ends when the IdP observes it. |
| IdP revokes a chain | All hops in that chain become unusable. |
| IdP revokes a subtree | The hop and its descendants cannot continue. |
| RAS withdraws the authorization or its handle binding | The CAI stops issuance on observing it. |

Only grant-anchored chains can outlive logout ({{example-background}}),
even if the session produced the grant.

If the tenant withdraws permission to continue a chain, the IdP observes
this through a policy event or at the next continuation. Once observed,
the withdrawal ends the chain permanently, even if the tenant later
restores permission. Changes to policy on root exchanges, actors, or
targets do not end a chain. Ending a chain blocks both continuation and
idempotent retry ({{idempotent-retry}}).

Revoking a subtree does not stop an actor from obtaining an equivalent
grant through another active hop, if the chain authorization, current
policy, and continuation limits permit it. For example, a fresh
assertion for the revoked hop's parent can yield a sibling hop. Revoking
the entire chain stops further grants through that chain. Preventing
equivalent grants through other chains requires a policy restriction.

RAS withdrawal can take effect later if the CAI relies on a
self-contained token ({{handle-propagation}}) or a cached introspection
response (Section 4 of {{RFC7662}}). Existing assertions remain subject
to {{validation}}.

RAS withdrawal affects only that authorization. Other authorizations
bound to the same hop, and descendants accepted at other RASes, can
still continue. Ending the chain or revoking the subtree at the IdP
stops them.

Each deployment determines how users and administrators review and
revoke chains at the IdP. {{GRANT-MGMT}} describes OAuth grant
management for this purpose.

## Continuation Limits {#lifecycle-limits}

| Limit | Count | Applies to |
|---|---|---|
| Fan-out | Child hops of the presented hop | One hop |
| Hop count | Every hop, including the root | One chain, or several chains that share a limit |
| Rate | New continuations issued in a policy-defined window | One chain, or several chains that share a limit |

The IdP MUST enforce a finite hop-count limit on every chain, using the
tenant's configured value or the IdP's default. This prevents a workload
continuing as itself from extending a chain indefinitely. Fan-out and
rate limits are optional tenant controls.

The IdP MAY apply a hop-count or rate limit across several chains
according to tenant policy. For example, a shared limit can cover all
chains established from the same OAuth grant or IdP session. A shared
hop-count limit also bounds how many chains a root client can establish
under it, because each root counts as a hop.

The following rules determine what counts toward each limit.

* The hop count includes all branches and siblings, regardless of actor
  identity or `act` nesting depth ({{onward-actor}}).
* Only successful continuations count toward the rate limit.
* The count for a shared limit MUST include every chain the limit
  covers, including chains that have ended and chains established by a
  retry or with a rotated refresh token.

The IdP MUST enforce all applicable limits, including shared limits, so
that even concurrent exchanges cannot exceed them. For a continuation,
the IdP enforces the limits and reserves the assertion
({{validation-replay}}) as a single outcome.

* A request rejected because it would exceed a limit leaves no
  reservation.
* A request that fails because another request reserved the assertion
  gets `invalid_request`, even if it would also exceed a limit.

# Metadata and Trust Configuration {#metadata}

Metadata describes the capabilities of the IdP and RAS. The IdP
configures which CAIs and actor identity authorities it trusts.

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

## RAS Metadata {#metadata-ras}

A RAS that binds the `identity_continuation_handle` claim to
authorization state MUST list
`urn:ietf:params:oauth:grant-profile:id-jag-continuation` in its
`authorization_grant_profiles_supported` metadata parameter
{{I-D.ietf-oauth-identity-assertion-authz-grant}}. Listing it indicates
that the RAS processes continuation-capable ID-JAGs as specified in
{{ras-processing}}, including its rules for binding handles. The base
profile alone indicates ordinary grant processing without handle
binding. Advertising the continuation grant profile does not identify
the CAI ({{assertion-token-exchange}}).

A RAS advertising `urn:ietf:params:oauth:grant-profile:id-jag-continuation`
MUST also advertise the base `urn:ietf:params:oauth:grant-profile:id-jag`
profile, which requires the `jwt-bearer` grant type (Section 7.2 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}). It MUST also
advertise `urn:ietf:params:oauth:grant-type:jwt-dpop` because every
onward ID-JAG it redeems carries the `cnf` claim ({{onward-redemption}}).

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

# Security Considerations {#security}

This specification assumes TLS, correct subject mapping and
authorization by the IdP, and the OAuth guidance in {{RFC9700}}.
{{privacy}} covers correlation and disclosure.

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

The workload proves possession of its own key at the CAI and IdP. The
CAI binds the assertion to that key ({{assertion-client-auth}}). The
access token is the caller's credential and the assertion is the
workload's, so the CAI does not compare the caller's key with the
workload's key. Verifying the caller's proof gives the workload no
control over the caller's key. The workload's proof alone cannot
establish its association with the authorization ({{issuance-checks}}).

A chain of proofs links each onward grant to the ID-JAG the RAS
accepted. If that ID-JAG is DPoP-bound, its redeemer proves possession
of the bound key. A continuation-aware RAS binds the access token to
that key, and binds the handle to the resulting authorization only if
its policy permits continuation ({{ras-processing}}). The next step
depends on the request.

* For a direct request with a sender-constrained access token, the
  workload verifies the caller's proof as a resource server
  ({{handle-propagation}}). It then authenticates to the CAI and proves
  its own key, which the CAI places in `cnf`.
* For a forwarded request or a scheduled run, the workload does not see
  the caller's proof. Authenticated state that designates the actor
  takes the place of that verification ({{issuance-checks}}).

For a direct request, the access token alone cannot prove to the CAI
that the actor received a valid call. A compromised resource operator
can request continuation with any valid token it holds for its
resource. The remaining CAI and IdP checks still apply.

A stolen assertion alone satisfies neither client authentication nor
proof of possession. Even an attacker with the workload's client
credential still needs the key bound to the assertion ({{validation}}).

A RAS can issue a bearer access token if the root ID-JAG omits `cnf` or
is bound to a certificate. The base profile does not require a
certificate-bound access token in the latter case (Section 9.11.2 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}). An attacker can use
a stolen bearer token to induce an honest workload to continue. The
workload's proof succeeds because it is the legitimate actor. Access can
reach any target the chain authorization and current policy permit, even
beyond the root token's audience. Binding the incoming token to the
caller's key prevents this use of a stolen token alone.

A previously issued assertion can remain usable after the CAI stops
issuing assertions for that authorization. Without single use, an
actor whose RAS authorization had lapsed could reuse a consumed
assertion until it expires, for any target the chain authorization
and current policy permit. Single use bounds that exposure to one
grant per assertion, so several assertions issued before the CAI stopped
can each still yield one. An idempotent retry returns the same grant
({{idempotent-retry}}).

## Authorization Enforcement {#security-authorization}

The IdP applies the authorization for this chain even if the user or
actor has broader access under another ({{chain-authorization}}).

Broad permissions increase the damage a compromised workload can cause.

* If the chain authorization fixes the permitted targets, adding a
  target to tenant policy cannot expand that list.
* If it leaves targets to current policy, adding the target can expand
  access while the chain is active.

The same distinction applies to actors ({{validation}}).

A looping or compromised workload can use up a chain's hop count, which
stops every workload from continuing that chain. A fan-out limit caps
how many hops it can add to one hop, and a rate limit slows it down
({{lifecycle-limits}}).

A substituted handle could continue the wrong user's chain. The CAI
issues assertions only for actors it has authority to associate with
the RAS authorization, and it checks the handle against that
authorization for the workload's request ({{issuance-checks}}). For a
scheduled run, taking a handle from the scheduler would bypass the
check against active task state ({{handle-propagation}}).

If a RAS trusts several IdPs, a hostile one could place another IdP's
handle in its own ID-JAG. An assertion addressed to that other IdP could
continue from a hop the RAS never accepted. The CAI therefore addresses
the assertion to the issuer of the accepted ID-JAG ({{separate-cai}}).

A RAS that copies the handle from every ID-JAG into its tokens, instead
of applying its policy, would permit continuation from every
authorization. A RAS that does not implement this specification might
also copy the claim, so a separate CAI checks for that support before it
relies on the handle ({{separate-cai}}).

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

## Pairing CAIs with Actor Identity Authorities {#security-trust-model}

A tenant might trust a CAI for one domain and an actor identity
authority for another. Trusting both independently could allow the
CAI to attest to an actor outside its domain. The IdP checks that
the tenant permits the pairing and that the CAI can attest to hops
for the accepting RAS ({{issuer-trust}}).

Clients that use the default actor identity ({{client-identity}}) all
have the IdP as their identity authority, so pairing does not separate
them by domain. The IdP can assign them domain-specific identities or
restrict which of them may continue.

Even an authorized pairing cannot substitute for authenticating the
actor, verifying possession of the key, or authorizing the request
({{validation}}).

## Compromise of a RAS or CAI {#security-topology}

Even when the RAS acts as the CAI, its issuer identifier alone
establishes no trust in its keys or issuer pairings. A separate CAI can
isolate signing keys, but the IdP still receives only one attestation.

* A compromised RAS can fabricate acceptance because even a separate
  CAI relies on the RAS for authoritative evidence.
* A compromised separate CAI can attest to a hop the RAS refused.

In either case, the IdP authenticates the requesting client and
verifies that its identity matches the actor named in the assertion
({{client-identity}}). A compromised CAI can bind the assertion
to a key it controls. Proof of possession of that key provides no
independent protection against CAI compromise. Chain authorization
and current policy bound the effects of compromise in either topology.

If the IdP trusts one CAI issuer and signing key for several RASes, the
assertion does not show which RAS supplied the evidence. A compromised
RAS could then supply evidence for a handle bound at another RAS. To
isolate the RASes, the CAI can select a signing key for the RAS that
supplied the evidence, and the IdP can trust each key only for that RAS
({{issuer-trust}}).

{{lifecycle-ending}} covers delays in observing RAS withdrawal.

## Actor Chain Integrity {#security-actor-chain}

An actor could try to hide itself, impersonate a prior actor, or
fabricate a delegation. Two rules address this.

* The IdP matches the assertion's sole actor to the authenticated client
  ({{validation}}).
* The assertion cannot carry a nested `act` ({{assertion-claims}}), so
  only the IdP's state for the referenced hop supplies prior actors
  ({{onward-actor}}).

Nested actors are informational (Section 4.1 of {{RFC8693}}). The IdP's
hop records are authoritative for ancestry and revocation.

* The `act` claim can omit a root client and does not record every hop
  or offline participant. A rule such as "deny if a given actor ever
  participated" therefore cannot be enforced from `act` alone.
* The IdP matches actors by `iss` and `sub` alone and preserves
  inherited objects unchanged ({{onward-actor}}). Even for the current
  actor, an inherited value such as a team name can be out of date.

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
the audiences of an access token carrying it ({{handle-disclosure}}).

Each hop has a distinct opaque handle, so handles provide no common user
identifier across RASes. Parties can still link activity in the
following ways.

* Parties that see the same handle can link their observations, and the
  IdP sees the entire chain.
* Even with different handles, similar timing and matching actors in the
  `act` claim can reveal a shared transaction.
* The CAI, IdP, and target RAS can link the three requests in a
  continuation by their common DPoP key thumbprint. To limit correlation
  across continuations, clients should avoid reusing a key across
  unrelated users or sessions (Section 8 of
  {{I-D.parecki-oauth-jwt-dpop-grant}}).

The client and target RAS can see inherited actor identifiers and
extension members in the onward ID-JAG.

* The IdP denies a new grant if policy forbids disclosure
  ({{continuation-authorization}}). A successful idempotent retry
  returns the original grant to the same client without rechecking
  disclosure policy ({{idempotent-retry}}).
* Descendant grants preserve inherited actor objects unchanged. When
  creating an actor object, the IdP can minimize disclosure by including
  only members suitable for every later recipient on that branch. This
  reduces the risk of a later denial under disclosure policy.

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
: token endpoint response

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
: This document, {{names}}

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
| Continuation-aware RAS | Handle and access token binding ({{ras-processing}}), continuation metadata ({{metadata-ras}}), and the DPoP-bound JWT grant ({{onward-redemption}}). Assertion issuance if it acts as the CAI ({{assertion-issuance}}). |
| Separate CAI, if used | Assertion issuance ({{assertion-issuance}}) |
| Continuing client | Assertion requests, the continuation exchange, and the DPoP-bound JWT grant ({{assertion-request}}, {{request}}, {{onward-redemption}}) |
| RAS that accepts onward ID-JAGs without implementing continuation | The DPoP-bound JWT grant ({{onward-redemption}}) |
| RAS that accepts only root ID-JAGs without implementing continuation | None |

The IdP and the RAS each keep their own authorization state and do not
need to synchronize it ({{hop-activation}}). A minimal implementation
provides the following.

* The RAS binds the handle when it permits continuation. It acts as the
  CAI and reads the handle from its own state ({{ras-processing}}).
* The IdP supports session anchors, whole-chain revocation, and a
  hop-count limit for each chain ({{lifecycle}}). It enforces that limit
  and single use even for concurrent requests ({{lifecycle-limits}},
  {{validation-replay}}).
* The continuing client uses the same DPoP key for all three token
  requests in a continuation. If the IdP's response is lost, the client
  obtains a fresh assertion, which can consume another hop
  ({{lost-response}}).
* The target RAS supports the DPoP-bound JWT grant
  ({{onward-redemption}}).

Grant anchors, subtree revocation, shared limits, idempotent retry, and
a separate CAI can be added later. Without grant anchors, a chain cannot
outlive the user's session.

## Deployment Topologies {#deployment-topologies}

The RAS can act as the CAI, or a separate CAI can attest to the RAS's
hops. Both arrangements use the same client exchanges.

| Property | Co-located CAI | Separate CAI |
|:---------|:---------------|:-------------|
| Assertion issuer | The accepting RAS | A CAI the tenant authorizes for the RAS's hops |
| Authorization evidence | RAS state | RAS state, introspection, or a short-lived, self-contained RAS token ({{separate-cai}}) |
| How the continuing client locates the CAI | RAS token endpoint, if it issues assertions by Token Exchange | Local configuration |
| Typical use | One operator runs the domain | A shared RAS or isolated signing keys |
| Example | {{example-gateway}} | {{example}} |

Advertising handle binding alone neither identifies the CAI nor
indicates support for assertion issuance by Token Exchange
({{metadata-ras}}).

Choose the evidence source ({{separate-cai}}) according to how soon
withdrawal needs to take effect. A self-contained access token, such
as a JWT {{RFC9068}}, or a cached introspection response can carry a
handle after the RAS removes the binding. A live check of RAS state or
a fresh introspection response reflects the removal.

Earlier versions of this document used the same grant profile identifier
but recorded eligibility separately from the handle binding. If a RAS
might implement one of those versions, its metadata does not show that
it follows the binding rules in {{ras-processing}}, and a separate CAI
needs configuration to establish that ({{separate-cai}}).

When a RAS upgrades from one of those versions, it removes the handle
binding from each authorization that does not permit continuation.
A CAI cannot rely on handles in tokens or cached introspection responses
produced before the upgrade. It can check current RAS state or obtain a
fresh introspection response instead.

\[\[ The two preceding paragraphs and the exception for earlier versions
in {{separate-cai}} are to be removed before publication as an RFC ]]

## Client Registration and Provisioning {#implementation-provisioning}

Before deployment, check the configuration of each participant
({{example-gateway-provisioning}}).

* The continuing client needs all of the following.

  * Credentials at each token endpoint and one DPoP key for the three
    requests in this continuation ({{overview-continuation}},
    {{privacy}}). At each endpoint, the key needs to work with an
    algorithm the server accepts. A server can list these algorithms in
    its `dpop_signing_alg_values_supported` metadata (Section 5.1 of
    {{RFC9449}}).
  * A record of which IdPs it trusts for continuation from each RAS,
    independently of the CAI response ({{assertion-response}}).
  * If the IdP's registrations are tenant-specific, configuration that
    selects the registration for the chain's tenant. The CAI response
    identifies only the IdP, and the assertion names no tenant.

* The CAI needs a way to associate the continuing client with the RAS
  authorization ({{issuance-checks}}).

  * For a direct request, its registration or configuration of the
    client identifies the protected resources the client operates.
  * For a forwarded request or a scheduled run, authenticated state
    identifies the assigned workload.

* The IdP needs all of the following.

  * The continuing client's actor mapping and issuer pairing. The CAI
    and the IdP need to map the client's registrations to the same
    canonical actor identity ({{issuance-checks}}, {{client-identity}}).
    Otherwise every continuation fails the `act` comparison with
    `invalid_request`.
  * The continuing client's identifier at the target RAS
    ({{onward-actor}}).
  * If its registrations are tenant-specific, a client registration that
    applies to each tenant whose chains the client continues
    ({{client-identity}}).

* Each RAS from which workloads continue lists the continuation grant
  profile in its metadata ({{metadata-ras}}). As with the base profile,
  the listing shows that the RAS implements the processing rules, not
  that it accepts a particular request (Section 7.2 of
  {{I-D.ietf-oauth-identity-assertion-authz-grant}}).

* The target RAS supports the DPoP-bound JWT grant
  ({{onward-redemption}}). For a target without it, the IdP returns
  `invalid_target` ({{continuation-authorization}}).

## Access Token Reuse {#token-reuse}

A continuing client can cache a target access token under the incoming
RAS authorization that led to its issuance. It can reuse the token if it
establishes both of the following. Otherwise, it requests a new token.

* The incoming authorization, user, tenant, actor, key, and source hop
  are the same.
* The token is valid and covers the request.

Each run of a scheduled task requires a fresh assertion
({{handle-propagation}}), so the client can reuse a token only within a
run.

Matching user and target alone could select a sibling hop with different
delegation and revocation dependencies. The incoming authorization
matters because the RAS can permit continuation from only some
authorizations for the same hop ({{hop-activation}}).

Until the ID-JAG expires, the client can present it again to replace the
access token, unless the target RAS accepts each ID-JAG only once
(Section 4.4.4 of {{I-D.ietf-oauth-identity-assertion-authz-grant}}).
After that, replacing the access token requires a new continuation
unless the target RAS issued a refresh token.

## Server State {#implementation-state}

The following table lists the state an IdP keeps, as logical records.
How an IdP stores them is implementation-specific.

| Record | Contents |
|:-------|:---------|
| Chain | User, tenant, root client, authentication context, lifecycle anchor, restrictions, maximum lifetime if any, and status ({{chain-authorization}}) |
| Hop | Handle, chain, parent hop, RAS audience, issued `act` if any, and revocation status |
| Reservation | Assertion `iss` and `jti`, kept through `exp` plus clock skew ({{validation-replay}}) |
| Retry, if offered | Issued grant, the client that obtained it, and the request parameters, kept with the reservation ({{idempotent-retry}}) |
| Limits | Hops in each chain, child hops of each hop, continuations in each rate window, and totals for shared limits ({{lifecycle-limits}}) |

The following table shows how the presentation of an assertion affects
this state.

| Event | Reservation | Child hop | Response |
|:------|:------------|:----------|:---------|
| A check fails | Unchanged | None added | The error for that check ({{validation}}) |
| The continuation would exceed a limit | None created | None added | `invalid_grant` |
| A concurrent request loses the reservation race | Held by the other request | None added | `invalid_request` |
| The IdP issues a grant | Created | Added | The new ID-JAG |
| A matching retry succeeds, if offered | Unchanged | None added | The original ID-JAG |
| State required for the current processing step is unavailable | May exist | May exist | HTTP 503 ({{error-response}}) |

* The IdP retains hop records for the life of the chain. It can defer
  building the tree if handles resolve to the same root and chain
  authorization and replay reservations remain in force.
* After a chain ends, the IdP keeps the chain's contribution to any
  shared limit, even if it discards the hop records
  ({{lifecycle-limits}}).
* Storing each hop's issued `act` value, if any, lets the IdP carry
  delegation forward without traversing the tree ({{onward-actor}}).
  Subtree revocation still needs each hop's ancestry.
* The IdP can derive unlinkable handles with a keyed one-way function
  subject to {{chain-id}}.
* The RAS can commit the binding and access token in one transaction.
* For audit, the CAI can log issuance, the IdP can correlate chain
  events, and each RAS can log its local subject.

## Deployment Tests {#deployment-tests}

Testing before deployment can cover the following cases.

| Case | Expected result |
|:-----|:----------------|
| Concurrent redemption of one ID-JAG | Every successful redemption refers to the same hop ({{hop-activation}}). |
| A crash between signing an ID-JAG and recording its hop | The IdP does not return that ID-JAG, even for a retry ({{idempotent-retry}}). |
| A policy change between continuations | The next continuation follows the new policy within the chain authorization ({{chain-authorization}}). |
| An authenticated client that may use Token Exchange but is registered only in another tenant | The IdP returns `invalid_request`, because the client does not map to the actor in the chain's tenant ({{validation}}). |
| RAS withdrawal after assertion issuance | The CAI stops issuing assertions when it observes the withdrawal. An issued assertion can still yield one grant ({{lifecycle-ending}}). |

## Design Considerations {#rationale}

### IdP-Mediated Continuation {#decision-rule}

A workload can narrow a credential offline when the next API accepts its
issuer and subject. This is offline attenuation
({{I-D.li-oauth-delegated-authorization}}). Crossing domains can require
a new subject identifier and a fresh policy decision. Deployments can
use offline attenuation within a domain and return to the IdP when
crossing domains. This specification does not define how to validate an
attenuated credential for continuation. For other trust arrangements,
see {{I-D.fletcher-oauth-txn-token-chaining-profile}}.

Continuation depends on an available IdP trusted by both domains. Each
new continuation typically requires three token requests, including one
to the IdP, and adds one hop. A continuing client can avoid additional
continuations by reusing a valid access token that covers subsequent
requests under the same incoming authorization ({{token-reuse}}).

### CAI Attestation and ID-JAG Redemption {#rationale-grant-type}

An ID-JAG authorizes the client named in `client_id` to redeem it at
the RAS named in `aud`. An access token authorizes the caller that
presents it. Receiving either token does not authorize the recipient
to present it as its own credential. Direct exchange of either token
under {{RFC8693}} would require additional rules to establish the
recipient's authority to continue and to bind the exchange to its
identity and key ({{open-items}}). The Identity Continuation
Assertion provides both. The CAI attests to the workload's
association with an accepted authorization that permits continuation
and binds the assertion to the workload's key ({{assertion-issuance}}).

A handle alone would not show that the RAS accepted the ID-JAG or that
the client is associated with the authorization. Any registered client
that saw the handle could try to continue.

The target RAS can use its existing ID-JAG redemption interface without
processing the assertion or establishing trust in the CAI.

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
action serves the user's or tenant's purpose. This specification defines
no purpose claim or agent authorization model.

Single use limits each assertion to one issued grant. The assertion's
lifetime limits how long the actor can present it for a new grant
({{validation-replay}}).

# Examples {#examples}

These examples are non-normative. The gateway example follows one
request from AgentApp to ToolGateway and then to the issue tracker API
({{protocol-overview}}). The other examples show how the source of the
continuation handle and the lifetime of the chain can vary.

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
  GatewayRAS. Neither the assertion nor the CAI response identifies the
  tenant.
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
proof. It neither forwards AgentApp's proof nor sends the handle as a
parameter. The target and scope appear only in the next exchange.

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
that identifier before using `token_endpoint` ({{assertion-response}}).
If either check fails, ToolGateway stops without sending the assertion
or its credentials.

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
DPoP-bound JWT grant at TrackerRAS. The separate `client_assertion`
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
this example, it matches the incoming authorization by considering a
cached tracker token only if AgentApp presents the same incoming access
token. A second redemption of AgentApp's ID-JAG at GatewayRAS can create
a different authorization for H0 that does not permit continuation
({{hop-activation}}).

ToolGateway checks that the user, tenant, actor, key, and source hop
match and that the cached tracker token is valid and covers the lookup
({{token-reuse}}). If no cached token qualifies, ToolGateway starts
again at {{example-gateway-ica}}. It signs a fresh proof for each issue
tracker API call.

ToolGateway responds to errors as follows.

* After HTTP 503 from any token endpoint, ToolGateway tries again later.
* After `use_dpop_nonce` with a `DPoP-Nonce` header field, ToolGateway
  retries at that endpoint with a fresh proof containing the supplied
  nonce (Section 8 of {{RFC9449}}).
* If GatewayRAS returns `invalid_request`, ToolGateway stops this
  attempt. The access token might authorize the gateway call without
  permitting continuation ({{assertion-error-response}}).
* ToolGateway handles failures at the IdP as follows.

  * If the IdP denies the TrackerRAS audience with `access_denied`,
    ToolGateway cannot complete the lookup. Other targets can remain
    available.
  * The error `invalid_grant` indicates a continuation limit
    ({{client-limits}}).
  * After `invalid_continuation`, ToolGateway stops using this hop for
    continuation. In this example it depends on AgentApp to establish a
    new chain ({{permanent-failure}}). Ending the chain does not
    invalidate a cached tracker token that still qualifies for reuse
    ({{lifecycle}}). ToolGateway can use it without contacting the IdP,
    but cannot obtain another ID-JAG from that chain.
  * If the response is lost, ToolGateway can obtain a fresh assertion,
    which can consume another hop. It can instead repeat the same
    exchange with the original assertion, renewed client authentication,
    and a fresh proof from the same key ({{lost-response}}). The IdP
    issues at most one grant per assertion ({{validation-replay}}). If
    it offers idempotent retry, a successful retry returns that grant.

* ToolGateway handles failures at TrackerRAS as follows.

  * The error `invalid_grant` means TrackerRAS rejected the ID-JAG
    (Section 4.4.1 of
    {{I-D.ietf-oauth-identity-assertion-authz-grant}}), for example
    because ToolGateway authenticated as a client other than the one in
    `client_id`.
  * If the response is lost, ToolGateway can present the same ID-JAG
    again before it expires, with renewed client authentication and a
    fresh proof. If TrackerRAS accepts each ID-JAG only once, it returns
    `invalid_grant`. ToolGateway then needs a fresh assertion and a new
    ID-JAG, which consumes another hop ({{token-reuse}}). An idempotent
    retry at the IdP does not help, because it returns the same ID-JAG.

A later request can receive a partial grant. Suppose AgentApp asks
ToolGateway to close the ticket, and ToolGateway requests `tickets.read
tickets.write` with a fresh assertion. If current policy permits only
`tickets.read`, the IdP can grant that scope alone. The response and the
ID-JAG then carry `"scope": "tickets.read"` ({{success-response}}).
ToolGateway checks the granted scope before redeeming the ID-JAG. Since
closing the ticket requires `tickets.write`, ToolGateway skips redemption
and reports the missing permission to AgentApp instead of repeating the
request. If ToolGateway had also requested authorization details, the
IdP would report any changes in `authorization_details`, using `[]` if
it granted none.

### What the Gateway Domain Implements {#example-gateway-implements}

Compared with an ordinary ID-JAG deployment, the gateway domain adds
the following.

* When GatewayRAS redeems a continuation-capable ID-JAG and permits
  continuation, it binds the handle to the authorization and places it
  in the access token ({{ras-processing}}). It advertises the
  continuation grant profile ({{metadata-ras}}). As the CAI, it issues
  assertions at its token endpoint ({{assertion-issuance}}).
* ToolGateway exchanges the incoming access token for an assertion,
  presents the assertion to the IdP with its own credentials and DPoP
  proof, and redeems the onward ID-JAG with the DPoP-bound JWT grant
  ({{token-exchange}}, {{onward-redemption}}).

AgentApp uses the base profile unchanged. TrackerRAS needs only the base
profile and the DPoP-bound JWT grant ({{protocol-roles}}).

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
specification defines no carrier schema.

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
the TTS routing state ({{issuance-checks}}). The assignment
links ExpenseService to the specific ExpenseRAS authorization for AT1.
The `req_wl` claim identifies ExpenseAPI, which requested the token.
It does not establish the assignment to ExpenseService.

The CAI confirms with ExpenseRAS that this authorization is active and
bound to H0, and that `https://idp.example/` issued the ID-JAG that
established it ({{separate-cai}}). It issues an assertion identifying
the Expense CAI in `iss` (`https://cai.expenses.example/`) and
ExpenseService in `act`.

### ExpenseService and TravelService Continue {#example-third-hop}

ExpenseService presents the assertion to the IdP. The IdP checks
that it trusts the Expense CAI for ExpenseRAS, the RAS recorded for
H0 in this tenant ({{validation}}). The IdP issues an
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
Alice's session ({{lifecycle-anchors}}). Tenant policy limits onward
access to `calendar.read` at CalendarRAS. At the root exchange, the
IdP records this restriction in the chain authorization
({{chain-authorization}}).

When AssistantApp redeems the ID-JAG, PlatformRAS binds H0 to the
resulting authorization and issues an access token. AssistantApp uses
that token to create the task. PlatformRAS retains the authorization
for the durable task and assigns the task to BriefingAgent, a platform
workload.

BriefingAgent holds no refresh token or other credential from Alice's
grant, so it cannot make a root exchange of its own. Each run
continues the chain from H0 instead.

Two records govern each run.

* Alice's grant anchors the chain, so revoking the grant ends the chain
  whatever the task state says ({{lifecycle-ending}}).
* PlatformRAS's task authorization is local state with its own status
  and expiry. Disabling the task stops the CAI from issuing assertions,
  even while the chain remains active ({{issuance-checks}}).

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
The CAI verifies the assignment and confirms with PlatformRAS that H0
remains bound to the active task authorization. It issues a fresh
assertion.

BriefingAgent exchanges the assertion at the IdP for an ID-JAG with
scope `calendar.read` and redeems it at CalendarRAS. Each successful
continuation creates a child of H0. Each grant identifies BriefingAgent
(`https://platform.example/`, `briefing-agent`) as the current actor.
These grants are siblings. None inherits `act` from a previous day's
grant ({{onward-actor}}).

Two tasks that share a hop and a continuing actor look the same to the
IdP. If each task needs different restrictions at the IdP, the
deployment uses a separate chain for each ({{chain-authorization}}).

At the hop-count limit, an otherwise valid request fails with
`invalid_grant`. Waiting for the next run does not reset the limit
({{client-limits}}). Further runs require a new chain. Even a new
root exchange by AssistantApp cannot start one if an exhausted
shared hop-count limit applies to it ({{lifecycle-limits}}).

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

* Chains and grants at the IdP:

  * Each chain now has its own authorization. IdP policy controls shared
    limits. New root ID-JAGs omit the handle when an applicable shared
    hop-count limit is exhausted.
  * Aligned continuation with ID-JAG -06, including partial grants.
    Defined minimum grants and how to handle an omitted `resource`.
  * Root client authentication no longer implies delegation. Removed the
    actor-depth limit. The IdP preserves inherited `act` objects
    unchanged or denies issuance.
  * Required the IdP to verify target support for `jwt-dpop`.
    Multi-tenant IdPs derive `tenant` from the chain authorization.
  * Optional idempotent retry now requires the same OAuth client and
    follows ordinary validation except for limits and authorization.
    This replaces the request fingerprint, reservation states, and retry
    window of -02.

* RAS and CAI:

  * The RAS binds a handle only when it permits continuation. This
    replaces the separate eligibility record of -02.
  * A separate CAI identifies the issuer of the accepted ID-JAG and
    verifies that the RAS applied the binding rules when it produced the
    evidence.
  * Required authenticated actor assignment for forwarded and scheduled
    work. Excluded `authorization_details` from CAI requests.
  * Limited the access token binding requirement to ID-JAGs whose `cnf`
    contains `jkt`.

* Clients: Required clients to verify IdP trust independently of the CAI
  response and before retrieving IdP metadata, check
  `issued_token_type`, and skip redemption on detecting a missing or
  mismatched key binding.

* Errors: Revised error precedence. The CAI and IdP use `access_denied`
  for authorization failures and HTTP 503 when required state or
  evidence is temporarily unavailable. Only grant-type restrictions
  trigger `unauthorized_client`.

* Document: Rewrote the introduction, added a comparison with RFC 10092,
  reorganized Section 4 by protocol step, and changed the gateway
  example to an issue tracker. Added guidance for a minimal
  implementation and IdP state, a partial grant example, and a scheduled
  example in which the root client and workload differ.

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
