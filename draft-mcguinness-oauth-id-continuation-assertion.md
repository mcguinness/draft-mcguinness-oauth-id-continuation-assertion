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
Assertion JWT Authorization Grant (ID-JAG) for multi-hop cross-domain
access. A service acting on a user's behalf can obtain its own ID-JAG
to call another service without the user's presence or identity
assertion.

The Identity Continuation Assertion is a short-lived,
sender-constrained JSON Web Token (JWT). It links the service to
an authorization established by redeeming an earlier ID-JAG. A
trusted issuer attests that the authorization remains active and
permits continuation. The service presents the assertion in
OAuth 2.0 Token Exchange. The identity provider decides whether to
issue the next ID-JAG.

--- middle

# Introduction

An application calls a gateway to retrieve a wiki page on a user's
behalf. The application's access token authorizes the gateway call.
The gateway needs its own token to call the wiki. It typically lacks
the user's identity assertion and refresh token, and may not know
the user's identifier at the wiki.

Under the base Identity Assertion JWT Authorization Grant (ID-JAG)
profile {{I-D.ietf-oauth-identity-assertion-authz-grant}}, a client
obtains an ID-JAG from the IdP Authorization Server (IdP) and redeems
it at a Resource Authorization Server (RAS) for an access token.

Neither the application's ID-JAG nor its access token alone establishes
the three facts the IdP needs to issue an ID-JAG to the gateway.

* The gateway's RAS accepted the application's ID-JAG.
* The resulting authorization is still active, and the RAS permits
  continuation from it.
* The gateway is associated with that authorization.

A Continuation Assertion Issuer (CAI) trusted by the IdP attests to
these facts in an Identity Continuation Assertion ({{assertion}}) and
binds it to the gateway's key. The gateway presents this JSON Web Token
(JWT) {{RFC7519}} as the subject token in OAuth 2.0 Token Exchange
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

The IdP, CAI, continuing client, and each RAS from which workloads
continue implement this profile.

* **Root client.** The application uses the base profile unchanged.
* **Continuing client.** The gateway validates the incoming request
  as a resource server, then acts as a client to obtain access to
  the next service.
* **CAI.** The CAI verifies the three facts above and issues the
  assertion ({{assertion-issuance}}). The RAS can act as the CAI
  ({{deployment-topologies}}).
* **IdP.** The IdP decides whether to start a chain at the root
  exchange ({{chain-establishment}}) and whether to authorize each
  continuation ({{token-exchange}}).
* **RAS.** A continuation-aware RAS binds the handle only if its
  policy permits continuation ({{ras-processing}}). A RAS from which
  no workload continues needs only the base profile and the
  DPoP-bound JWT grant (`urn:ietf:params:oauth:grant-type:jwt-dpop`)
  to redeem onward ID-JAGs ({{onward-redemption}}).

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

The IdP starts a chain by recording the root hop and including an
opaque reference to it, the continuation handle, in AgentApp's ID-JAG.
GatewayRAS binds the handle to the authorization and issues an access
token. The token need not carry the handle ({{handle-disclosure}}).

If the ID-JAG omits the handle, AgentApp can still call ToolGateway,
but ToolGateway cannot continue from that authorization.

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

OAuth terms follow {{RFC6749}}, "subject token" follows {{RFC8693}},
and "JWT" and "Claim" follow {{RFC7519}}. Sections 2.1 and 3 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}} define the IdP and
RAS roles and the ID-JAG, respectively.

All requests use HTTPS. The non-normative HTTP examples omit message
framing and show JWT claims without JOSE headers or signatures. Line
breaks and indentation in form-encoded bodies are for display only.
Angle brackets mark placeholders for complete values. Repeated
placeholders represent the same value.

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

Onward ID-JAG:
: An ID-JAG the IdP issues in a continuation exchange
  ({{token-exchange}}).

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
: A service processing a request or performing an authorized task
  on a user's behalf.

# The Identity Continuation Assertion {#assertion}

The CAI issues the assertion ({{assertion-issuance}}) for the IdP to
validate ({{validation}}). It serves as a Token Exchange `subject_token`
{{RFC8693}}. The JWT profile of {{RFC7523}} does not apply.

## Token Type and Media Type {#names}

The assertion is a JWT {{RFC7519}} in JSON Web Signature (JWS) Compact
Serialization. See {{iana}} for the registration requests.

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

In {{protocol-overview}}, GatewayRAS issues this assertion to
ToolGateway. The `act` claim identifies ToolGateway and `cnf`
identifies its key. The IdP resolves Alice's identity from the
handle. The key thumbprint comes from Section 6.1 of {{RFC9449}}.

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
: REQUIRED. A single actor object (Section 4.1 of {{RFC8693}})
  identifying the workload that will present the assertion to the IdP.
  The CAI attests to the workload's association with the accepted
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

The IdP resolves the user from the hop. The assertion MUST NOT
contain any of the following top-level claims.

* User or authentication context claims (`sub`, `auth_time`, `acr`,
  `amr`, `sid`, `SessionIndex`).
* Token Exchange parameters (`audience`, `resource`, `scope`,
  `authorization_details`, `requested_token_type`). These belong in
  the request.

Other top-level claims MAY appear but MUST be ignored for validation,
authorization, and issuance.

# Multi-Hop Cross-Domain Access {#access}

The exchange and redemption procedures in Sections 4.3 and 4.4 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}} apply at each hop
except where this profile specifies otherwise.

The protocol has the following steps. The IdP records a hop each time
it issues an ID-JAG in a chain.

1. The IdP establishes a chain and issues the root client an ID-JAG
   that contains a handle ({{root-establishment}}).
2. A continuation-aware RAS accepts the ID-JAG. If it permits
   continuation, it binds the handle to the resulting authorization
   ({{ras-processing}}).
3. The CAI uses that binding to issue an assertion to the continuing
   client ({{assertion-issuance}}).
4. The IdP validates the assertion and evaluates the client's request
   under the chain authorization and current policy. If they permit
   the request, the IdP issues an onward ID-JAG that contains a new
   handle ({{token-exchange}}).
5. The client redeems the onward ID-JAG at the target RAS
   ({{onward-redemption}}).

At redemption, a continuation-aware target RAS performs step 2. If it
permits continuation, a workload can repeat steps 3 through 5 from the
new hop.

{{client-recovery}} describes how the client handles errors from the
IdP. {{lifecycle}} specifies the authorization, lifetime and limits of
the chain.

## Root Exchange at the IdP {#root-establishment}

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
  that applies to the root exchange ({{lifecycle-limits}}).

The outcome determines what the IdP returns.

* **All conditions hold.** The IdP records the chain authorization
  ({{chain-authorization}}) and MUST include the root
  handle in the ID-JAG ({{chain-id}}).
* **A condition fails.** The IdP MUST NOT establish a chain or include
  a handle. It issues any otherwise authorized ID-JAG under the base
  profile. Only the absence of the handle indicates that no chain
  was established. The response does not identify the failed condition.
* **Required state is temporarily unavailable.** The IdP rejects the
  root exchange with HTTP 503 ({{error-response}}) if it needs chain,
  hop, or limit state that it cannot access. It needs
  no chain state if policy disallows continuation or the subject token
  resolves to no lifecycle anchor.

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
continuation ({{ras-processing}}). Handles are
non-secret but sensitive to disclosure
({{handle-disclosure}}, {{security-authorization}}, {{privacy}}).

1. The IdP MUST include a fresh `identity_continuation_handle` claim
   in the ID-JAG for each root or child hop ({{chain-establishment}},
   {{token-exchange}}). It MUST NOT reuse a handle across hops.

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

### Root Client {#root-actor}

The IdP records the authenticated root client ({{chain-authorization}}).
Only the root ID-JAG's `act` claim establishes prior delegation at
the root ({{onward-actor}}). Authentication alone does not make the
root client a prior actor. It can become an actor later by continuing
the chain itself ({{token-exchange}}).

An extension can define how the root ID-JAG obtains `act`. For example,
Sections 5.2 and 6.3 of {{I-D.ietf-oauth-actor-profile}} define how
processing an `actor_token` places `act` in an ID-JAG.

The base profile's client authentication considerations apply
(Section 9.1 of {{I-D.ietf-oauth-identity-assertion-authz-grant}}).
This profile adds no proof-of-possession requirement to the root
exchange ({{continuation-proof}}).

## ID-JAG Processing at the RAS {#ras-processing}

A continuation-aware RAS advertises the continuation grant profile
({{metadata-ras}}). Other RASes process the ID-JAG under the
base profile and ignore the handle. A workload cannot continue from
an ID-JAG accepted by such a RAS.

When accepting a continuation-capable ID-JAG, a continuation-aware RAS
MUST do all of the following.

1. Apply Section 4.4 of {{I-D.ietf-oauth-identity-assertion-authz-grant}},
   including local authorization. Verify client authentication,
   proof of possession or both, as that section requires. For a
   multi-tenant IdP, validate `tenant` (Sections 4.4.1 and 6.1 of
   that profile).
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
{{I-D.ietf-oauth-identity-assertion-authz-grant}}. Without `cnf` on
a root ID-JAG, local policy determines access token binding.

### Hop Acceptance {#hop-activation}

The IdP records issuance and the RAS records acceptance. To continue,
the IdP needs evidence that the RAS accepted the ID-JAG and bound the
handle. A valid assertion from a CAI trusted for that RAS supplies
this evidence without a separate acceptance claim or synchronization
between servers ({{security-topology}}).

* If the RAS binds the handle, it MUST do so together with issuing the
  access token.
* The RAS MUST associate all successful redemptions of the same
  continuation-capable ID-JAG, including retries, with the same hop.
  The validated issuer, handle and `tenant` claim, if present, identify
  the grant. If the RAS establishes distinct authorizations for that
  hop, it decides separately for each whether to bind the handle
  ({{ras-processing}}).
* The RAS exposes the binding only within its trust domain. The handle
  can travel in an access token or other carrier ({{handle-disclosure}}).

### Handle Disclosure {#handle-disclosure}

The handle rules in {{chain-id}} also apply to RASes, resource servers,
and CAIs.

A RAS can include the handle in an access token. An introspection
response {{RFC7662}} MAY include the handle in
`identity_continuation_handle`. The RAS MUST NOT include a handle in
either unless the handle is bound to that token's authorization. It
MUST NOT include the introspection response member unless `active` is
`true`.

A resource server that does not participate in continuation need not
recognize or process the handle. A carrier, including an introspection
response, SHOULD NOT expose the handle to a party unless that party
needs to receive, forward, or process the carrier for continuation.

The RAS decides whether an introspection caller needs the handle.

Deployments keep handles out of logs and traces. They exclude handles
from all responses except those that deliver an ID-JAG, an Identity
Continuation Assertion, or a carrier.

## Assertion Issuance at the CAI {#assertion-issuance}

The CAI attests to three facts about its own domain.

* The RAS accepted the ID-JAG.
* The resulting authorization remains active and permits continuation
  under the RAS's own authorization semantics.
* The workload is associated with that authorization.

The IdP decides whether to issue the next ID-JAG ({{validation}}).

### Issuance Requirements {#assertion-preconditions}

For Token Exchange ({{assertion-token-exchange}}) and all other
issuance methods ({{other-issuance}}), the CAI follows these rules.

* The CAI MUST set `aud` to the IdP issuer identifier in the RAS
  binding ({{ras-processing}}). It MUST NOT accept a requester-supplied
  IdP audience.
* The CAI MUST NOT issue a renewable credential, such as a refresh
  token, with the assertion. Renewal could bypass the CAI's check of
  the RAS authorization.

#### Authentication and Proof of Possession {#assertion-client-auth}

The client MUST authenticate to the CAI and prove possession of its
own key. For Token Exchange, it authenticates at the CAI's token
endpoint (Section 2.3 of {{RFC6749}}) and sends a DPoP proof
{{RFC9449}}. How the domain authenticates the actor is
deployment-specific.

The CAI MUST bind the assertion to the proven key in `cnf`. The IdP
checks possession of the same key independently
({{continuation-proof}}).

#### Issuance Checks {#issuance-checks}

For every issuance method, the CAI MUST establish all of the following
before issuing the assertion.

1. **Handle integrity.** The CAI obtained the handle through an
   authenticated, confidential, integrity-protected channel or
   equivalent authenticated state. When the subject token carries the
   handle, its integrity protection and the authenticated request
   satisfy this condition.

2. **Authentication and proof of possession.** The actor has authenticated
   and proved possession of the key in `cnf`
   ({{assertion-client-auth}}).

3. **Actor identity.** The CAI derives `act.iss` and `act.sub` from a
   trusted, deployment-specific mapping to the canonical identity the
   IdP uses for the authenticated actor ({{client-identity}}).

4. **Authorization binding.** The handle is bound to the RAS authorization
   for this request ({{hop-activation}}). The CAI has authority to
   attest to the actor's association with that authorization, and the
   actor is associated with it in one of the following ways.

   * **Direct request.** The actor received the access token for
     that authorization at a protected resource it operates
     ({{subject-token-validation}}). The CAI trusts the authenticated
     actor to have received and validated the call, including any
     required proof of possession ({{security-pop}}).
   * **Forwarded request or scheduled run.** Authenticated state
     in the domain designates the actor for that request or task.
     For example, a Transaction Token Service records the assignment
     when it issues the carrier, or the RAS records it when the task
     is assigned. Holding a carrier is not enough, because a
     Transaction Token passes unmodified to downstream workloads
     (Section 12.2 of {{I-D.ietf-oauth-transaction-tokens}}).

5. **Current authorization.** The authorization for this request remains
   active and the handle remains bound to it. A binding to another
   authorization for the same hop does not satisfy this check. The CAI
   relies on RAS authorization state or the other evidence that
   {{handle-propagation}} and {{separate-cai}} permit.

A domain can further restrict issuance by workload, target or purpose.
These restrictions govern issuance by the CAI. This specification does
not convey them to the IdP as constraints on the exchange. Hints and
propagated context cannot expand the IdP's authority
({{continuation-authorization}}).

### Authorization Evidence {#handle-propagation}

Each request identifies exactly one RAS authorization, and the assertion
carries the handle bound to it ({{issuance-checks}}). The CAI obtains
that handle from RAS state or a carrier and includes it in the
assertion unmodified ({{chain-id}}). The requester can select an
intact context but cannot supply or override its handle separately. A
subject or session alone cannot identify the authorization.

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

A RAS acting as CAI reads its own binding. The following rules govern
how long a CAI can rely on evidence.

* If the tenant requires withdrawal of an authorization or its
  handle binding to stop issuance before token expiry, the CAI
  SHOULD check RAS state or obtain a fresh introspection response.
* When relying on a self-contained token or cached introspection
  response, the CAI stops issuance at token expiry. Without a known
  token expiry, a cached response alone is insufficient.
* The assertion's `exp` SHOULD NOT exceed the token's expiry
  ({{lifecycle-ending}}). Otherwise the workload could start a
  continuation after the supporting evidence expires.

#### Evidence Sources for a Separate CAI {#separate-cai}

A separate CAI MUST obtain the handle and evidence of its continued
binding to the active authorization from an authoritative source in
the RAS's domain. The CAI can use RAS authorization state, an
introspection response, or a short-lived, self-contained token issued
by the RAS. For a Transaction Token, verify its handle against one of
these sources. The Transaction Token alone is insufficient.

* **IdP issuer.** The CAI MUST determine from the evidence which IdP
  issued the accepted ID-JAG. The handle does not identify the IdP.
  Configuration suffices only if one IdP issued every ID-JAG for which
  the CAI could still accept evidence. With multiple IdPs, the RAS
  and CAI agree on how the evidence identifies the issuer.
* **RAS binding rules.** Before relying on a handle in a token or
  introspection response, the CAI MUST establish through RAS metadata
  ({{metadata-ras}}) or configuration that the RAS applied
  {{ras-processing}} when it produced the evidence. Listing the
  continuation grant profile suffices unless the RAS might have used
  an earlier version of this document ({{deployment-topologies}}).
  The handle in a valid token or active response then shows the RAS
  accepted the ID-JAG and permits continuation.

If the handle is missing or the evidence is insufficient, the CAI can
check current RAS state for the same authorization. If it still cannot
establish these facts, it does not issue an assertion.

### Issuance by Token Exchange {#assertion-token-exchange}

A CAI that is an OAuth authorization server MAY issue assertions at its
token endpoint using OAuth 2.0 Token Exchange {{RFC8693}}. A RAS acting
as its own CAI SHOULD support this method so that workloads in its domain
can use a single request format to obtain assertions.

When the RAS acts as CAI, the client uses the `token_endpoint` in
the RAS's authorization server metadata (Section 2 of {{RFC8414}}).
For a separate CAI, the client uses local configuration.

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
: REQUIRED. `urn:ietf:params:oauth:token-type:access_token` or
  `urn:ietf:params:oauth:token-type:txn_token`
  {{I-D.ietf-oauth-transaction-tokens}}, matching the `subject_token`.

The client MUST NOT include `audience`, `resource`, `scope`,
`authorization_details`, `actor_token`, or `actor_token_type`. The client
requests access at the IdP ({{request}}). The CAI identifies the actor
from client authentication ({{assertion-client-auth}}).

For examples using an access token or a Transaction Token as
`subject_token`, see {{example-gateway-ica}} and {{example-ica}},
respectively.

#### Subject Token Validation {#subject-token-validation}

For Token Exchange, the CAI MUST verify that `subject_token` matches
the declared `subject_token_type` and satisfies all conditions for
one of these two types.

Access token:
: The client acts as a resource server (Section 2.3 of {{RFC8693}}).
  A RAS acting as CAI resolves its own token. For a separate CAI,
  see {{separate-cai}}.

  * The accepting RAS issued the token and the CAI attests to that
    RAS's hops.
  * The token is unexpired and valid for a protected resource the
    authenticated client operates, as determined by the CAI's client
    registration or configuration.

Transaction Token:
: The CAI checks the token against {{I-D.ietf-oauth-transaction-tokens}}.

  * The domain's Transaction Token Service issued the token.
  * The token is valid for the CAI's trust domain under Section 12.2
    and has the `typ` value specified in Section 9.1.
  * The token carries the hop's handle in a deployment-specific
    encoding ({{handle-propagation}}, {{separate-cai}}).

Other token types, including ID-JAGs and Identity Continuation
Assertions, fail this check ({{assertion-error-response}}). The CAI does
not copy the token's subject into the assertion.

#### Successful Response {#assertion-response}

The CAI returns the assertion in `access_token` under Section 2.2.1
of {{RFC8693}}. It sets `issued_token_type` to
`urn:ietf:params:oauth:token-type:identity-continuation`,
`token_type` to `N_A` and `expires_in` to the assertion's lifetime.
The value `N_A` indicates that the assertion is not an OAuth access token.
The response omits `refresh_token` ({{assertion-preconditions}}).

Before using the `access_token` value, the client MUST verify that
`issued_token_type` matches the `requested_token_type` it sent.

This document adds one response parameter.

`identity_continuation_authorization_server`:
: REQUIRED. A JSON string containing the IdP issuer identifier
  ({{RFC8414}}). The CAI MUST set its value to the assertion's
  `aud` claim. The client uses this parameter to identify the IdP
  without decoding the assertion.

Before sending the assertion or its credentials, the client performs
two checks.

1. **Verify issuer trust.** The client MUST verify independently of the
   CAI response that it trusts the IdP for continuation from this RAS.
   It can use local configuration or federation policy.
2. **Identify the token endpoint.** If the IdP publishes metadata,
   the client retrieves it using the returned issuer identifier and
   the `oauth-authorization-server` well-known URI suffix (Section 3
   of {{RFC8414}}). Before using `token_endpoint`, the client MUST
   verify that `issuer` exactly matches
   `identity_continuation_authorization_server`. If the IdP publishes
   no metadata, the client uses configuration bound to that identifier.

See {{example-gateway-ica}} for the HTTP response and
{{assertion-claims}} for the decoded assertion.

#### Error Response {#assertion-error-response}

If the Token Exchange request fails, the CAI returns an error response
as specified in Section 5.2 of {{RFC6749}} and Section 2.2.2 of
{{RFC8693}}. The following error codes apply.

`invalid_client`:
: Client authentication failed (Section 5.2 of {{RFC6749}}).

`invalid_request`:
: The request, subject token, or authorization evidence fails one
  of these checks ({{issuance-checks}}).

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

A RAS acting as CAI can, for example, use authenticated task state
without a subject token. An alternative method replaces only the Token
Exchange request parameters, subject token types, response format,
and error codes. All other requirements in {{assertion-issuance}}
apply, including {{assertion-preconditions}} and {{handle-propagation}}.

The method supplies the IdP issuer identifier matching the assertion's
`aud`. The client verifies it as in {{assertion-response}}.

## Continuation Exchange at the IdP {#token-exchange}

The continuing client exchanges the CAI's assertion for an ID-JAG.
It specifies the target RAS and requested access only in this
exchange. The IdP needs to resolve the actor's client identifier
at the target RAS ({{onward-actor}}).

### Continuation Request {#request}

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

See {{example-gateway-continue}} for a request that uses the
continuation assertion as `subject_token` and a separate
`client_assertion` for authentication.

### Authentication and Proof of Possession {#continuation-proof}

The IdP authenticates the client and maps it to a canonical actor
identity ({{client-identity}}). The client can use a separate
credential for authentication.

The client MUST prove possession of the key in `cnf` by sending one
DPoP proof {{RFC9449}}. This profile supports only DPoP confirmation.
The IdP never accepts a bearer assertion ({{RFC7800}}).

The IdP MUST bind the onward ID-JAG to the DPoP key identified by
`cnf.jkt`. The target RAS verifies the binding ({{onward-redemption}}).
To rotate the key, the client obtains a new assertion bound to the
new key.

### Actor Identity {#client-identity}

The current actor MUST authenticate as an OAuth client with a
credential that resolves to its canonical actor identity, the (`iss`, `sub`)
pair the IdP holds for that client.

* **Source.** Regardless of authentication method, the IdP MUST derive
  the pair from the client's registration or the IdP's configuration
  of the credential issuer. It MUST NOT accept a self-asserted mapping.
* **Default.** Unless the registration specifies another identity,
  `iss` is the IdP's issuer identifier and `sub` is the `client_id`.
  This applies, for example, to a client registered without a workload
  identity that authenticates with a client secret or mutual TLS.
* **Issuer pairing.** The canonical `iss` identifies the actor's
  identity authority ({{validation}}, {{security-trust-model}}).
  For {{RFC7523}} client authentication, the IdP MUST authorize the
  client assertion's issuer for that client. Failure results
  in `invalid_client`. The configured mapping
  still determines actor identity ({{rationale-client-id}}).
* **Comparison.** The IdP MUST match the mapped pair to
  (`act.iss`, `act.sub`). It MUST compare both values as case-sensitive
  strings without transformation or canonicalization ({{RFC7519}}).
  It never compares `act` directly with a client identifier.

The IdP MUST resolve the identity within the chain's tenant using a
registration for that tenant or one that applies to every tenant.

Without either registration, the request fails as an `act` mismatch
even if both strings match. Whether a resolved client is enabled for
the tenant is an authorization decision ({{continuation-authorization}}).
An idempotent retry omits this decision ({{idempotent-retry}}).

### Request Validation {#validation}

Assertion validation and issuer trust replace the subject token
validation in Section 4.3.3 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}. The IdP verifies
the issuing CAI's authority for the hop.

The IdP MUST first authenticate the client. Failure results in
`invalid_client` (Section 5.2 of {{RFC6749}}).

The IdP then applies the following checks in the order listed and MUST
reject the request if any of them fails. The first failure determines
the error, both across checks and within a check. The error is
`invalid_request` unless another is specified for that failure. The
authorization check has its own order ({{continuation-authorization}}).
The IdP can evaluate the checks in another order if the outcome,
including any error, is the same. An idempotent retry skips some of the
checks ({{idempotent-retry}}).

1. **Request parameters and grant type.** Check the request against
   {{request}} in this order.

   * All required parameters, including inherited ones, are present.
     Of the listed parameters, only `resource` may repeat.
     `grant_type`, `requested_token_type`, and `subject_token_type`
     have the specified values. Neither `actor_token` nor
     `actor_token_type` is present. If present, `authorization_details`
     is a JSON array of objects.
   * Each `resource` conforms to Section 2 of {{RFC8707}}. Failure
     results in `invalid_target`.
   * Any `scope` conforms to Section 3.3 of {{RFC6749}}. Failure
     results in `invalid_scope`.

   If the parameters are valid but the client may not use the Token
   Exchange grant type, the error is `unauthorized_client`. Check 7
   evaluates the actor, `audience`, `resource`, `scope`, and individual
   authorization details.

2. **Assertion format and signature.** The assertion meets the
   requirements in {{assertion-validation}}.

3. **Issuer trust.** The handle identifies a hop the IdP issued. An
   unknown handle fails because the IdP cannot identify the RAS
   and tenant. For the hop's recorded tenant and ID-JAG audience
   (`aud`), all of the following hold.

   * The issuer (`iss`) is the RAS named in that audience or a CAI
     the tenant authorizes for that RAS's hops ({{issuer-trust}}).
   * The IdP trusts the issuer and signing key for that tenant and
     RAS ({{issuer-trust}}).
   * The IdP permits the issuer's pairing with the actor's identity
     authority for that tenant ({{client-identity}}).

4. **Current actor and binding.** The `act` claim conforms to
   {{assertion-claims}} and matches the authenticated client's
   canonical actor identity in the chain's tenant ({{client-identity}}).
   The client proves possession of the `cnf` key with DPoP ({{RFC9449}}).

   * If the key matches and the only defect is a missing or incorrect
     required nonce, return `use_dpop_nonce` (Section 8 of {{RFC9449}}).
   * For any other invalid proof, including a proof signed with
     another key, or a missing proof, return `invalid_dpop_proof`
     (Sections 4.3 and 5 of {{RFC9449}}).

5. **Freshness and replay.** Verify all three conditions.

   * Allowing for clock skew ({{validation-replay}}), `iat` is not in
     the future, the assertion has not expired, and any `nbf` time
     has passed (Section 4.1.5 of {{RFC7519}}).
   * `exp` follows `iat` and the lifetime is within the IdP's maximum
     ({{assertion-claims}}).
   * The IdP has no reservation for the assertion's (`iss`, `jti`)
     pair ({{validation-replay}}), except for a matching retry at an
     IdP that offers idempotent retry ({{idempotent-retry}}).

6. **Chain state.** Both of the following hold.

   * The chain is active and neither the hop nor any ancestor is
     revoked. The error is `invalid_continuation` if the chain has
     expired or ended, the tenant has withdrawn permission to continue
     the chain, or the hop or an ancestor is revoked
     ({{lifecycle-ending}}).
   * The continuation is within the hop-count limit and any fan-out
     and rate limits ({{lifecycle-limits}}). Failure results in
     `invalid_grant`, not `invalid_continuation`, because exceeding a
     limit prevents a new grant while the chain remains active.

   The IdP MUST NOT return `invalid_continuation` for any other failure.
   It returns this error only after authenticating the actor and
   verifying possession of the `cnf` key.

7. **Authorization.** The actor may continue from this hop and the entire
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
  configuration ({{issuer-trust}}). The issuer trust check in
  {{validation}} then
  determines whether the key is trusted for this tenant and RAS.
  The IdP MAY use `kid` to select a configured key. It does not
  obtain keys from `jku`, `x5u`, or embedded `jwk` headers.

#### Replay Prevention {#validation-replay}

The IdP MUST issue at most one grant per assertion, even for
concurrent requests, by atomically reserving the (`iss`, `jti`) pair
after validation succeeds and before issuing the grant.

* Only the first request can acquire the reservation. A concurrent request
  that loses the reservation fails the freshness and replay check
  ({{validation}}) with `invalid_request`. Failed validation neither
  creates nor changes a reservation.
* The IdP MUST retain the reservation through `exp` plus permitted
  clock skew. It applies the same skew to `iat`, `exp`, and `nbf`
  during validation ({{validation}}). The skew SHOULD NOT exceed
  60 seconds.
* If reservation state is temporarily unavailable, the IdP rejects
  the request ({{error-response}}).

Including `iss` lets different CAIs use the same `jti` without
interfering with each other's replay protection. For replay prevention
alone, the IdP need retain only the reserved pairs. For retries, see
{{idempotent-retry}}.

Single use establishes neither RAS acceptance nor the freshness of
CAI evidence ({{handle-propagation}}).

#### Authorization of the Continuation {#continuation-authorization}

The IdP MUST issue an ID-JAG only if both the chain authorization
({{chain-authorization}}) and current policy permit the actor to
continue from this hop and permit the entire grant, including
defaults. If the IdP cannot establish this, it MUST reject the request.

Before processing the grant, the IdP checks the actor and target
in order.

1. **Actor.** The client is enabled for the chain's tenant and the
   actor may continue from this hop. Failure results in `access_denied`.

2. **Target trust and grant support.** The `audience` identifies a RAS
   the IdP trusts. The IdP establishes support for the DPoP-bound JWT
   grant ({{onward-redemption}}) through the RAS's
   `grant_types_supported` metadata or prior configuration
   (Section 7.1 of {{I-D.parecki-oauth-jwt-dpop-grant}}).
   Failure of either check results in `invalid_target`.

3. **Target authorization.** The requested audience is permitted and
   policy permits disclosure of the entire proposed `act` claim to
   both the client and the target RAS ({{onward-actor}}). Failure
   results in `access_denied`.

This order prevents an unauthorized actor from learning which
targets the IdP trusts or permits. It also resolves target errors
before grant errors.

The IdP then processes the grant under Section 4.3.3 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}, subject to the
chain authorization and current policy.

* **Identifiers.** If the IdP cannot resolve the user's subject
  identifier or the actor's client identifier at the target RAS
  ({{onward-id-jag}}), the error is `access_denied`.
* **Authorization details.** An unsupported type or an object that
  violates its type definition results in `invalid_authorization_details`
  (Section 5 of {{RFC9396}}). Policy can filter valid details.
* **Omitted resource.** If the client omits `resource`, the IdP can
  issue a grant without a resource restriction only if both the chain
  authorization and current policy permit it. If a restriction is
  necessary, the IdP selects one or more permitted default resources
  or returns `invalid_target` to require an explicit `resource`.
* **Minimum grant.** Use the table below. Return the listed error
  if the minimum cannot be met or the granted values are prohibited
  in combination.

A request with both `scope` and `authorization_details` uses the first
row. A details-only request needs no default scope (Section 3.1 of
{{RFC9396}}).

| Request | Minimum grant | Error |
|:--------|:--------------|:------|
| `scope` present | At least one requested scope | `invalid_scope` |
| Details only | At least one detail derived from the request | `invalid_authorization_details` |
| Neither | A policy default scope (Section 3.3 of {{RFC6749}}) | `invalid_scope` |

If several grant errors apply, `invalid_authorization_details` takes
precedence for an unsupported type or a violation of a type definition.
Otherwise, the IdP MAY return any one of the applicable grant errors.

Target or purpose hints reaching the CAI ({{issuance-checks}})
MUST NOT control the IdP's target decision. Propagated context MUST NOT
expand the authority permitted by the chain authorization and current
policy.

### Onward ID-JAG Construction {#onward-id-jag}

The IdP constructs the onward ID-JAG under Section 3.1 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}. Sections 5.2, 6.2,
and 6.4 govern subject resolution and target tenant selection.
The table identifies the source of each claim when present.

| Claim | Source of the value |
|:------|:--------------------|
| `sub` | User's subject identifier at the target RAS |
| `client_id` | Current actor's client identifier at the target RAS |
| `tenant` | User's tenant in the chain authorization |
| `auth_time`, `acr`, `amr` | Recorded root authentication context |
| `act` | Current actor and any inherited `act` ({{onward-actor}}) |
| `cnf` | `jkt` containing the thumbprint of the continuing client's DPoP key |
| `identity_continuation_handle` | Fresh handle for the child hop |

#### Subject, Tenant, and Authentication Context {#onward-subject}

A multi-tenant IdP MUST set `tenant` to the user's tenant recorded in
the chain authorization ({{chain-authorization}}). The base profile
takes this value from the subject token, but the Identity Continuation
Assertion defines no `tenant` claim.

The IdP MUST copy any recorded root `auth_time`, `acr`, and `amr`
values unchanged into the onward ID-JAG. Continuation MUST NOT extend
or strengthen the authentication context by, for example, raising
`acr` or adding authentication methods to `amr`.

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

Hop accounting is independent of `act` ({{lifecycle-limits}}).
These rules do not require conformance to the OAuth Actor Profile
for Delegation. Where that profile applies, its limits on visible
`act` objects apply separately (Sections 3.1 and 3.6.1 of
{{I-D.ietf-oauth-actor-profile}}).

The onward ID-JAG's `client_id` identifies the current actor's OAuth
client at the target RAS. It can differ from the client identifier
at the IdP. Failure to resolve it results in `access_denied`
({{continuation-authorization}}).

#### Example ID-JAG for WikiRAS {#onward-example}

In the ID-JAG returned in {{example-gateway-continue}}, two pairs of
identifiers illustrate the mapping between domains.

* ToolGateway's canonical `act.sub` is `tool-gateway`. Its `client_id`
  at WikiRAS is `wiki-gw-27`. AgentApp's root ID-JAG had no `act`,
  so the onward ID-JAG has no nested `act`.
* Alice's tenant is `tenant-123` at the IdP (`tenant`) and `acme-wiki`
  at WikiRAS (`aud_tenant`).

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

### Successful Response {#success-response}

For a new grant, the IdP reserves the assertion before issuance
({{validation-replay}}). On success, the IdP MUST record a child hop
of the presented hop before returning the ID-JAG with the resolved
target `sub` and the child's fresh handle. A successful idempotent
retry returns the original grant unchanged and creates no hop or
handle ({{idempotent-retry}}).

The response follows Section 4.3.4 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}. The base profile
governs reporting of granted scope and authorization details, with
the following rules.

* `access_token` carries the onward ID-JAG ({{onward-id-jag}}).
* If the client omitted `scope` and the IdP applied a default,
  include that scope.
* If the client requested authorization details and the IdP granted
  none, include `authorization_details` with the value `[]`. The
  ID-JAG can omit the claim in this case.
* The IdP MUST NOT include `refresh_token`. Renewal could bypass
  the hop's revocation dependencies by allowing further grants
  without fresh CAI attestation or a new chain anchored to the
  refresh token's grant.

As in the CAI's response, `token_type` is `N_A`. Before using the
`access_token` value, the client MUST verify that `issued_token_type`
matches the `requested_token_type` it sent.

The response has no separate parameter for the handle or chain
expiry. Deployments can signal expiry through task or authorization
state, an optional ID-JAG claim, or a management API.

For ToolGateway's response, decoded ID-JAG, and redemption, see
{{example-gateway-continue}}, {{onward-example}}, and
{{example-gateway-terminal}}.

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

* **Replay.** The condition passes if the request matches the one
  that produced the grant and the grant has not expired. If no grant has
  been issued yet, the condition fails. A grant is issued only once the
  IdP has recorded its child hop.
* **Limits and authorization.** Skip the hop-count, fan-out, and
  rate limits and the authorization check. A retry adds no hop and
  uses no limit budget.

If the checks pass, the IdP MUST return the original grant unchanged.
The response reports the scope and authorization details of that grant
as specified in {{success-response}}. Any `expires_in` value gives the
grant's remaining lifetime.

Two requests match when all of the following conditions hold.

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
| `invalid_request` | Correct a malformed request. Otherwise, obtain a fresh assertion or stop. Stop if the fresh assertion fails the same way ({{permanent-failure}}). For retries, see {{lost-response}}. |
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

A repeated `invalid_request` on a well-formed request with a fresh
assertion can have several causes.

* The IdP discarded an ended chain's hop records and cannot resolve
  the handle for a new grant (check 3 in {{validation}},
  {{implementation-state}}).
* The CAI and IdP map the client to different actor identities
  (check 4 in {{validation}}, {{implementation-provisioning}}).

### Exceeded Limits {#client-limits}

The `invalid_grant` error does not identify the limit
({{lifecycle-limits}}). If the client cannot identify it, the client
can retry a bounded number of times with increasing delays.
Otherwise, unless policy changes, the limit determines the next step.

* **Rate.** Wait for the policy window to end.
* **Fan-out.** Continue from another eligible hop.
* **Per-chain hop count.** Use another eligible chain.
* **Shared hop count.** No chain covered by the exhausted limit can
  continue. If the limit also applies to a new root exchange, the
  new ID-JAG omits the handle ({{chain-establishment}}). A later CAI
  request fails with `invalid_request` ({{assertion-error-response}}).
  If a retry returns the original ID-JAG, it retains its handle.

After `invalid_grant`, the client can reuse the assertion only until
expiry. A new assertion requires all applicable issuance checks
({{assertion-issuance}}).

### Lost Responses {#lost-response}

After a lost response, the client MAY retry the same assertion or
obtain a fresh one. The client does not need to know whether the IdP
offers idempotent retry ({{idempotent-retry}}).

* **Same assertion.** The client sends a matching request
  ({{idempotent-retry}}), authenticates again, and signs a fresh DPoP
  proof with the same key. If the IdP issued a grant and offers
  idempotent retry, it can return that grant until the assertion or
  the grant expires.
* **Fresh assertion.** The IdP can issue an equivalent grant and
  create a sibling hop.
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

A chain is active only while its anchor remains valid. Credential
and chain lifetimes are independent.

| Expiration | Effect |
|:-----------|:-------|
| Assertion | The IdP no longer accepts it, even for a retry ({{idempotent-retry}}). |
| ID-JAG | The RAS no longer accepts it for redemption. |
| Access token | The client can no longer use it at the resource. |
| Chain | No hop in the chain can continue. |

Revoking a chain or subtree does not invalidate
issued ID-JAGs or access tokens. Access can outlast the chain.

* Redeeming an ID-JAG just before expiry can extend access by the
  token lifetime the RAS selects.
* A refresh token can extend access further, though the base profile
  recommends against issuing one.
* Offline attenuation can leave a credential usable until expiry
  ({{decision-rule}}).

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
access within those bounds ({{validation}}). If a recorded restriction
leaves actor or target selection to current policy, a policy change
can also expand access for an existing chain ({{security-authorization}}).

The root audience and scope alone neither authorize nor limit later
targets. RAS permissions and CAI attestation confer no onward access.

## Lifecycle Anchors {#lifecycle-anchors}

The IdP resolves the root subject token to a lifecycle anchor
({{root-establishment}}). It MUST NOT root a chain from an unresolved
anchor or an access token. This profile covers only authority derived
from a user.

* **Session.** The `sid` of an ID Token {{OIDC.FrontChannelLogout}}
  or a SAML `SessionIndex` {{SAML2.Core}} resolves to an active IdP
  session for that user and client.
* **Grant.** A refresh token's OAuth grant can anchor a chain.
  Refresh token rotation leaves the anchor unchanged. Grant anchor
  support is OPTIONAL. Without it, the IdP processes a refresh-token
  subject under the base profile and omits the handle from any
  otherwise authorized ID-JAG ({{chain-establishment}}).

The IdP uses `sid` and `SessionIndex` only to resolve the anchor.
These identifiers from the root subject token MUST NOT appear in
Identity Continuation Assertions or in access tokens or other
carriers that convey a handle ({{handle-propagation}}).

## Chain Termination and Revocation {#lifecycle-ending}

A chain MUST NOT outlive its anchor. The IdP MUST bound its lifetime
by the chain authorization. If the authorization specifies a maximum
lifetime, the chain ends when that interval elapses from establishment.

The IdP MUST support administrative revocation of an entire chain
and MAY revoke a hop's subtree. It MUST reject continuation on any
revoked, expired, or ended chain.

| Event | Effect |
|:------|:-------|
| Session ends | Chains anchored to that session end. |
| OAuth grant expires or is revoked | Chains anchored to that grant end. |
| Tenant withdraws permission to continue the chain | The chain ends when the IdP observes it. |
| IdP revokes a chain | All hops in that chain become unusable. |
| IdP revokes a subtree | The hop and its descendants cannot continue. |
| RAS withdraws the authorization or its handle binding | The CAI stops issuance on observing it. |

* **Logout.** Only grant-anchored chains can outlive logout, even if
  the session produced the grant ({{example-background}}).
* **Tenant policy.** The IdP observes withdrawal through a policy
  event or at the next continuation. Withdrawing permission to
  continue the chain ends it. Changes to policy on root exchanges,
  actors, or targets do not. Ending a chain blocks continuation and
  idempotent retry ({{idempotent-retry}}). Restoring permission
  cannot revive the chain.
* **RAS withdrawal.** A self-contained token ({{handle-propagation}})
  or cached introspection response (Section 4 of {{RFC7662}}) can
  delay detection. Existing assertions remain subject to {{validation}}.
  Withdrawal affects only that authorization. Other authorizations
  bound to the same hop and descendants accepted at other RASes can
  still continue. Ending the chain or revoking the subtree at the
  IdP stops them.

Each deployment determines how users and administrators review and
revoke chains at the IdP. {{GRANT-MGMT}} describes OAuth grant
management for this purpose.

## Continuation Limits {#lifecycle-limits}

| Limit | Count | Applies to |
|---|---|---|
| Fan-out | Child hops of the presented hop | One hop |
| Hop count | Every hop, including the root | One chain, or several chains that share a limit |
| Rate | New continuations issued in a policy-defined window | One chain, or several chains that share a limit |

The hop count includes all branches and siblings, regardless of
actor identity or `act` nesting depth ({{onward-actor}}).
Only successful continuations count toward the rate limit.

The IdP MAY apply a hop-count or rate limit across several chains
according to tenant policy. For example, a shared limit can cover all
chains established from the same OAuth grant or IdP session. The count
MUST include every chain the limit covers, including chains that have
ended and chains established by a retry or with a rotated refresh token.

The IdP MUST enforce a finite hop-count limit on every chain, using
the tenant's configured value or the IdP's default. This prevents a
workload continuing as itself from extending a chain indefinitely.
A per-chain limit does not bound how many chains a root client can
establish, which a shared limit can do.
Fan-out and rate limits are optional tenant controls.

The IdP MUST enforce all applicable limits, including shared limits,
so even concurrent exchanges cannot exceed them. For a continuation,
the IdP enforces the limits and reserves the assertion
({{validation-replay}}) as a single outcome. A request rejected
because it would exceed a limit leaves no reservation. A
request that fails because another request reserved the assertion gets
`invalid_request`, even if it would also exceed a limit.

# Metadata and Trust Configuration {#metadata}

Metadata describes the capabilities of the IdP and RAS. The IdP
configures which CAIs and actor identity authorities it trusts.

## IdP Metadata {#metadata-idp}

An IdP supporting this profile SHOULD advertise the following
authorization server metadata parameter {{RFC8414}}.

`identity_continuation_supported`:
: OPTIONAL. Boolean, default `false`. Indicates whether the IdP accepts
  `urn:ietf:params:oauth:token-type:identity-continuation` as a subject
  token type and issues continuation-capable ID-JAGs.

An IdP that sets this flag also lists
`urn:ietf:params:oauth:token-type:id-jag` in
`identity_chaining_requested_token_types_supported`
(Section 3 of {{RFC10092}}).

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

A RAS advertising the continuation profile has two additional
metadata requirements.

* It MUST advertise the base `urn:ietf:params:oauth:grant-profile:id-jag`
  profile, which requires the `jwt-bearer` grant type (Section 7.2
  of {{I-D.ietf-oauth-identity-assertion-authz-grant}}).
* It MUST advertise `urn:ietf:params:oauth:grant-type:jwt-dpop` because
  every onward ID-JAG carries `cnf` ({{onward-redemption}}).

## Issuer Trust Configuration {#issuer-trust}

The IdP applies current issuer and key configuration to every
continuation request, including idempotent retries and requests
on existing chains.

* **Tenant.** The IdP MUST determine the tenant from authenticated
  material and never from requester-supplied input.
* **Trust.** The IdP MUST scope CAI trust by issuer, keys, tenant,
  and the RAS whose hops the CAI attests. It MUST authorize pairings
  of CAIs and actor identity authorities per tenant. Trusting each
  separately is insufficient ({{security-trust-model}}).
* **Signing keys.** If the CAI uses an OAuth authorization server's
  issuer identifier, the IdP obtains signing keys from `jwks_uri`
  in that server's metadata ({{RFC8414}}). Without such a `jwks_uri`,
  it uses authenticated configuration.
* **Key refresh.** The IdP MUST refresh remote keys under a bounded
  cache policy. Once the refresh takes effect, a removed key can no
  longer validate assertions.

# Security Considerations {#security}

This profile assumes TLS, correct subject mapping and authorization
by the IdP, and the OAuth guidance in {{RFC9700}}. A handle alone
confers no authority ({{chain-id}}). See {{privacy}} for correlation
and disclosure risks.

## Sender Constraint and Proof of Possession {#security-pop}

The incoming access token belongs to the caller. The assertion belongs
to the workload. The CAI binds the assertion to the workload's key
({{assertion-client-auth}}). It does not compare that key with the
caller's key.

* **Redemption.** For a DPoP-bound ID-JAG, the redeemer proves
  possession of the bound key. The continuation-aware RAS binds
  the access token to that key and the handle to the authorization
  ({{ras-processing}}).
* **Direct request.** For a sender-constrained access token, the
  workload verifies the caller's proof as a resource server
  ({{handle-propagation}}). Verification gives it no control over
  the caller's key.
* **Forwarded request or scheduled run.** The workload does not see
  the caller's proof. Authenticated state designates the actor
  ({{issuance-checks}}).
* **Continuation.** The workload authenticates and proves possession
  of its own key at the CAI and IdP. Its proof alone cannot establish
  its association with the authorization ({{issuance-checks}}).

The protection depends on which credential an attacker obtains.

* **Assertion.** A stolen assertion satisfies neither client
  authentication nor proof of possession. Even with the workload's
  client credential, an attacker still needs the bound key
  ({{validation}}).
* **Bearer access token.** A thief can induce an honest workload to
  continue to any target the chain authorization and current policy
  permit, even beyond the root token's audience. The workload's own
  proof succeeds. Binding the incoming token to the caller's key
  prevents this use of a stolen token alone.
* **Access token held by a compromised resource operator.** For a
  direct request, the token alone cannot prove to the CAI that the
  actor received a valid call. The operator can request continuation
  with any valid token it holds for its resource. The remaining CAI
  and IdP checks still apply.

A RAS can issue a bearer access token if the root ID-JAG omits `cnf`
or is certificate-bound. The base profile does not require a
certificate-bound access token in the latter case (Section 9.11.2 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}).

An assertion can remain usable after the CAI stops issuance for that
authorization. Single use limits exposure to one grant per assertion
({{validation-replay}}). Several outstanding assertions can each
yield a grant. An idempotent retry returns the same grant
({{idempotent-retry}}).

## Authorization Enforcement {#security-authorization}

The IdP applies this chain's authorization even if the user or actor
has broader access under another ({{chain-authorization}}). Broad
permissions increase the damage a compromised workload can cause.

* **Fixed targets.** Adding a service to tenant policy cannot expand
  the list recorded in the chain authorization.
* **Targets selected by current policy.** Adding the service can
  expand access while the chain is active.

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
authorization. A RAS that does not implement this profile might also
copy the claim, so a separate CAI checks for that support before it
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

Even when the RAS acts as CAI, its issuer identifier alone establishes
no trust in its keys or issuer pairings. A separate CAI can isolate
signing keys, but the IdP still receives only one attestation.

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

To prevent impersonation or fabricated delegation, the IdP matches
the assertion's sole actor to the authenticated client ({{validation}}).
The assertion cannot carry a nested `act` ({{assertion-claims}}).
Only the IdP's record of the referenced hop supplies prior actors
({{onward-actor}}).

Two limits apply when interpreting `act`.

* The IdP compares only `iss` and `sub` and preserves inherited
  objects unchanged. A team name, for example, can be stale even
  for the current actor.
* Nested actors are informational (Section 4.1 of {{RFC8693}}).
  `act` can omit the root client, earlier hops, and offline participants.
  It cannot enforce a rule such as "deny if this actor ever
  participated." The IdP's hop records govern ancestry and revocation.

## Token Substitution and Signature Validation {#security-alg}

The checks in {{assertion-validation}} address three attacks.

* Explicit typing prevents substitution of another JWT, such as an
  ID-JAG, for the assertion.
* The algorithm allowlist prevents downgrade to an unsigned assertion
  or a symmetric algorithm.
* Selecting verification keys only from trusted issuer configuration
  prevents an attacker from substituting a key it controls.

# Privacy Considerations {#privacy}

The IdP sees the entire chain. Other parties can correlate requests
using several values.

* **Handle.** The ID-JAG client, accepting RAS, CAI, continuing
  client, and IdP see the handle. So do carrier recipients, including
  audiences of an access token carrying it ({{handle-disclosure}}).
  Each hop has a distinct opaque handle, so handles provide no common
  user identifier across RASes. Parties seeing the same handle can
  link their observations.
* **DPoP key.** The CAI, IdP, and target RAS can link the three
  requests by their common key thumbprint. To limit correlation
  across continuations, clients should avoid reusing keys across
  unrelated users or sessions (Section 8 of
  {{I-D.parecki-oauth-jwt-dpop-grant}}).
* **Actors and timing.** Even with different handles, similar timing
  and matching actors in `act` can reveal a shared transaction. The
  client and target RAS see inherited actor identifiers and extension
  members in the onward ID-JAG.

The IdP denies a new grant if policy forbids disclosure of `act`
({{continuation-authorization}}). A successful idempotent retry returns
the original grant to the same client without rechecking disclosure
policy ({{idempotent-retry}}).

Descendants inherit actor objects unchanged. Including only members
suitable for every later recipient on that branch limits disclosure
and reduces the risk of a later denial.

# IANA Considerations {#iana}

{{I-D.ietf-oauth-identity-assertion-authz-grant}} registers the token
type `urn:ietf:params:oauth:token-type:id-jag`, the metadata parameter
`authorization_grant_profiles_supported`, and its base value
`urn:ietf:params:oauth:grant-profile:id-jag`. This document adds
`urn:ietf:params:oauth:grant-profile:id-jag-continuation` to the
values for that parameter.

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
: binary. The `+jwt` structured syntax suffix {{RFC8417}} registers
  this encoding. An Identity Continuation Assertion is a JWT
  {{RFC7519}} consisting of base64url-encoded values separated by
  periods ('.'). Some values may be empty.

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
: Boolean value indicating support for the Identity Continuation Assertion
  profile

Change Controller:
: IETF

Specification Document(s):
: This document, {{metadata-idp}}

--- back

# Implementation Considerations {#implementation}

This appendix is non-normative.

## Minimal Implementation {#minimal-implementation}

The IdP and the RAS each keep their own authorization state and do not
need to synchronize it ({{hop-activation}}). A minimal implementation
provides the following.

* The RAS binds the handle when it permits continuation. It acts as the
  CAI and reads the handle from its own state ({{ras-processing}}).
* The IdP supports session anchors, whole-chain revocation, and a
  hop-count limit for each chain ({{lifecycle}}). It enforces that limit
  and single use even for concurrent requests ({{lifecycle-limits}},
  {{validation-replay}}).
* The gateway uses the same DPoP key for all three token requests in a
  continuation. If the IdP's response is lost, the gateway obtains a
  fresh assertion, which can consume another hop ({{lost-response}}).
* The target RAS supports the DPoP-bound JWT grant
  ({{onward-redemption}}).

Grant anchors, subtree revocation, shared limits, idempotent retry, and
a separate CAI can be added later. Without grant anchors, a chain cannot
outlive the user's session.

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

Check each participant's configuration before deployment
({{example-gateway-provisioning}}).

* **Gateway**
  * Configure trusted IdPs for each RAS independently of the CAI
    response ({{assertion-response}}).
  * Provision credentials for each token endpoint. Use one DPoP key
    for the three requests in a continuation ({{overview-continuation}},
    {{privacy}}). The key needs to work with an algorithm each
    server accepts. Servers can advertise accepted algorithms in
    `dpop_signing_alg_values_supported` (Section 5.1 of {{RFC9449}}).
  * Select the IdP registration from configuration. The CAI response
    identifies only the IdP and the assertion names no tenant.
* **CAI and IdP**
  * Register the gateway's protected resource at the CAI.
  * Verify issuer pairing at the IdP and map both registrations to
    the same canonical actor identity ({{issuance-checks}},
    {{client-identity}}). A mismatch fails the `act` comparison
    with `invalid_request`.
  * Check that an IdP registration applies to each tenant whose
    chains the gateway continues ({{client-identity}}).
* **RAS**
  * Check the gateway's client identifier and DPoP-bound JWT grant
    support at the target RAS ({{onward-redemption}}). Without grant
    support, the IdP returns `invalid_target`
    ({{continuation-authorization}}).
  * Check the continuation grant profile in the metadata of each RAS
    from which workloads continue ({{metadata-ras}}). The listing
    indicates capability and does not guarantee acceptance of a
    particular request (Section 7.2 of
    {{I-D.ietf-oauth-identity-assertion-authz-grant}}).

## Access Token Reuse {#token-reuse}

A gateway can cache a target access token under the incoming RAS
authorization that led to its issuance. Before reuse, it checks both
conditions.

* The incoming authorization, user, tenant, actor, key, and source
  hop all match.
* The token is valid and covers the requested access.

If either check fails, request a new token. The RAS can permit
continuation from only some authorizations for a hop ({{hop-activation}}).
Matching only user and target could select a sibling hop with different
delegation and revocation dependencies.

After ID-JAG expiry, replacing the access token requires a new
continuation unless the target RAS issued a refresh token.

## Server State {#implementation-state}

* The IdP retains hop records for the life of the chain. It can defer
  building the tree if handles resolve to the same root and chain
  authorization and replay reservations remain in force.
* After a chain ends, the IdP keeps the chain's contribution to any
  shared limit, even if it discards the hop records
  ({{lifecycle-limits}}).
* An IdP that offers idempotent retry stores the issued grant, the
  client that obtained it, and the request parameters with the
  reservation ({{idempotent-retry}}).
* Storing each hop's issued `act` value, if any, lets the IdP carry
  delegation forward without traversing the tree ({{onward-actor}}).
  Subtree revocation still needs each hop's ancestry.
* The IdP can derive unlinkable handles with a keyed one-way function
  subject to {{chain-id}}.
* The RAS can commit the binding and access token in one transaction.
* For audit, the CAI can log issuance, the IdP can correlate chain
  events, and each RAS can log its local subject.

## Deployment Tests {#deployment-tests}

| Test | Expected behavior |
|:-----|:------------------|
| Concurrent redemption of one ID-JAG | All successful redemptions refer to the same hop ({{hop-activation}}). |
| Crash after signing an ID-JAG but before recording its hop | No new grant reaches the client without a recorded hop ({{success-response}}). |
| Policy change between continuations | The next new grant respects both current policy and recorded restrictions ({{chain-authorization}}). |
| Credential from the wrong tenant | A client with no applicable registration fails the actor check ({{client-identity}}). |
| Local revocation after assertion issuance | The CAI stops issuance when it observes withdrawal. Existing assertions follow {{lifecycle-ending}}. |

## Design Considerations {#rationale}

### IdP-Mediated Continuation {#decision-rule}

A workload can narrow a credential offline when the next service
accepts its issuer and subject. This is offline attenuation
({{I-D.li-oauth-delegated-authorization}}). Crossing domains can
require a new subject identifier and a fresh policy decision.
Continuation depends on an available IdP trusted by both domains.
Deployments can use offline attenuation within a domain and return to
the IdP when crossing domains. This specification does not define how
to validate an attenuated credential for continuation. For other trust
arrangements, see
{{I-D.fletcher-oauth-txn-token-chaining-profile}}.

### CAI Attestation and ID-JAG Redemption {#rationale-grant-type}

An ID-JAG authorizes the client named in `client_id` to redeem it
at the RAS named in `aud`. An access token authorizes the caller
that presents it. Receiving either token gives the workload no
authority to use it as its own credential.

Direct exchange of either token
under {{RFC8693}} would require additional rules to establish the
recipient's authority to continue and to bind the exchange to its
identity and key ({{open-items}}). The Identity Continuation
Assertion provides both. The CAI attests to the workload's
association with an accepted authorization that permits continuation
and binds the assertion to the workload's key ({{assertion-issuance}}).

A handle alone would not show that the RAS accepted the ID-JAG or that
the client is associated with the authorization. Any registered client
that saw the handle could try to continue.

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

These non-normative examples cover a direct call, a forwarded
request, and a scheduled task.

## Gateway with a Co-located RAS and CAI {#example-gateway}

AgentApp requests the travel policy for Alice ({{protocol-overview}}).
ToolGateway validates the call as a resource server, then makes
three token requests as a client. Each response carries its result
in `access_token`.

| Server | Request parameter | Value sent | Result |
|:-------|:------------------|:-----------|:-------|
| GatewayRAS | `subject_token` | Gateway token | Assertion |
| IdP | `subject_token` | Assertion | ID-JAG |
| WikiRAS | `assertion` | ID-JAG | Wiki token |

Only the last token authorizes the wiki API call. ToolGateway can
use the continuation assertion without decoding it. It never
receives Alice's ID Token.

### Gateway Configuration {#example-gateway-provisioning}

ToolGateway addresses a separate JWT client assertion to each server.
Each `sub` is ToolGateway's client identifier there (Section 3 of
{{RFC7523}}).

| Server | ToolGateway's client identifier |
|:-------|:--------------------------------|
| GatewayRAS | `gateway-local-42` |
| IdP | `tool-gateway` |
| WikiRAS | `wiki-gw-27` |

GatewayRAS and the IdP independently map ToolGateway's registrations
to (`https://gateway.example/`, `tool-gateway`). GatewayRAS puts that
pair in `act` ({{issuance-checks}}). The IdP derives it from client
authentication ({{client-identity}}).

ToolGateway uses one DPoP key to sign a fresh proof for each token
and wiki API request, using that request's method and URI ({{RFC9449}}).

* **GatewayRAS** protects `https://gateway.example/`, registers
  ToolGateway as its operator, and acts as the CAI. ToolGateway uses
  `token_endpoint` from GatewayRAS metadata (Section 2 of {{RFC8414}}).
* **ToolGateway** trusts `https://idp.example/` for continuation from
  GatewayRAS. It maps the lookup to audience `https://ras.wiki.example/`,
  resource `https://api.wiki.example/`, and scope `wiki.read`.
* **The IdP** trusts GatewayRAS to attest to its hops for `tenant-123`
  and permits pairing with ToolGateway's identity authority,
  `https://gateway.example/` ({{issuer-trust}}). It trusts WikiRAS
  as a target, records its `jwt-dpop` support, and maps ToolGateway
  to `wiki-gw-27` there ({{continuation-authorization}}).
* **WikiRAS** trusts the IdP as an ID-JAG issuer and supports
  `jwt-dpop`. It does not implement continuation.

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

GatewayRAS's policy permits continuation, so it binds H0 to the
authorization when it issues the access token. The following example
shows local state at GatewayRAS.
The `cnf` value records the access token's binding to AgentApp's
DPoP key. ToolGateway proves possession of a different key when it
requests an assertion ({{security-pop}}).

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

AgentApp calls ToolGateway with the access token and a fresh proof.

~~~
POST /mcp HTTP/1.1
Host: gateway.example
Authorization: DPoP <gateway-access-token>
DPoP: <agent-app-proof>
~~~

ToolGateway stops if either check fails.

1. Validate the token, including issuer, audience, and expiration.
   Check that `tools.invoke` permits the call.
2. Verify AgentApp's proof against the request and token, including
   the access token hash (`ath`) and key binding (Section 7 of
   {{RFC9449}}).

If GatewayRAS issues a bearer token, the token omits `cnf` and
AgentApp uses the Bearer scheme without a proof ({{security-pop}}).
ToolGateway uses its own DPoP key in the remaining steps either way.

### ToolGateway Requests an Assertion from GatewayRAS {#example-gateway-ica}

ToolGateway sends the incoming access token as `subject_token` with
its own credentials and proof ({{assertion-token-exchange}}).
It omits AgentApp's proof and sends no separate handle. The wiki
target and scope belong in the next exchange.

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

Here and at the IdP, `token_type` is `N_A`. Neither `access_token`
value authorizes an API call. ToolGateway stops if `issued_token_type`
is missing or differs from the requested type
({{assertion-response}}, {{success-response}}).

Before sending the assertion or credentials, ToolGateway verifies
both conditions ({{assertion-response}}).

* `identity_continuation_authorization_server` identifies an IdP it
  trusts for continuation from GatewayRAS.
* The IdP metadata's `issuer` exactly matches that identifier.
  ToolGateway then uses `token_endpoint` from the same metadata.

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

ToolGateway stops if `cnf.jkt` is missing from the ID-JAG or differs
from its DPoP key thumbprint ({{onward-redemption}}). Otherwise, it
sends the IdP's `access_token` value unchanged in `assertion` using
the DPoP-bound JWT grant. The separate `client_assertion` authenticates
ToolGateway to WikiRAS.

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

WikiRAS can narrow the grant. ToolGateway checks that the scope
covers the lookup and inspects `token_type`.

* `DPoP`. Here ToolGateway signs a fresh proof for the GET request
  with `ath` set to the hash of the wiki access token (Section 7 of
  {{RFC9449}}).
* `Bearer`. A RAS without continuation support can return a bearer
  token ({{onward-redemption}}). ToolGateway discards that response
  if it requires DPoP protection (Section 5 of {{RFC9449}}).

~~~
GET /pages/travel-policy HTTP/1.1
Host: api.wiki.example
Authorization: DPoP <wiki-access-token>
DPoP: <gateway-proof-for-wiki-api>
~~~

ToolGateway returns the travel policy to AgentApp.

### Reuse and Error Handling {#example-gateway-checklist}

ToolGateway validates each call before checking its cache. It
considers a cached wiki token only if AgentApp presents the same
access token. A second redemption can create another authorization
for H0 that does not permit continuation ({{hop-activation}}).

To reuse the wiki token, ToolGateway matches the user, tenant, actor,
key, and source hop and checks token validity and scope ({{token-reuse}}).
If no token qualifies, it restarts at {{example-gateway-ica}}.
Every wiki API call gets a fresh proof.

ToolGateway handles failures according to the endpoint.

* **Any token endpoint.**
  * On HTTP 503, try again later.
  * On `use_dpop_nonce` with a `DPoP-Nonce` header, retry at that
    endpoint with a fresh proof containing the supplied nonce
    (Section 8 of {{RFC9449}}).
* **GatewayRAS.** On `invalid_request`, stop this attempt. The token
  may authorize the gateway call without permitting continuation
  ({{assertion-error-response}}).
* **IdP.**
  * `access_denied` for the wiki audience prevents this lookup.
    Other targets can remain available.
  * `invalid_grant` indicates a continuation limit ({{client-limits}}).
  * `invalid_continuation` ends use of this hop. ToolGateway relies
    on AgentApp to establish a new chain ({{permanent-failure}}).
    A cached wiki token that still qualifies for reuse remains usable
    after the chain ends ({{lifecycle}}). ToolGateway can use it
    without contacting the IdP, but cannot obtain another ID-JAG
    from that chain.
  * After a lost response, repeat the exchange with the original
    assertion, fresh authentication, and a fresh proof from the same
    key ({{lost-response}}). The IdP issues at most one grant per
    assertion ({{validation-replay}}). If it offers idempotent retry,
    a successful retry returns that grant. A fresh assertion can
    consume another hop.
* **WikiRAS.** Here `invalid_grant` means WikiRAS rejected the ID-JAG,
  for example because ToolGateway authenticated as a different
  client from `client_id` (Section 4.4.1 of
  {{I-D.ietf-oauth-identity-assertion-authz-grant}}).

A successful exchange can also leave ToolGateway unable to complete
an operation. Suppose AgentApp asks it to update the travel policy.

1. ToolGateway requests `wiki.read wiki.write` with a fresh assertion.
2. Policy permits only `wiki.read`. The IdP grants that scope and
   includes `"scope": "wiki.read"` in both the response and the ID-JAG
   ({{success-response}}).
3. The update requires `wiki.write`. ToolGateway skips redemption
   and reports the missing permission to AgentApp.

If ToolGateway also requested authorization details, the IdP would
report changes in `authorization_details`, using `[]` if it granted
none.

### What the Gateway Domain Implements {#example-gateway-implements}

* **GatewayRAS** advertises the continuation profile and binds the
  handle at redemption when its policy permits continuation
  ({{metadata-ras}}, {{ras-processing}}). It includes the handle in
  the access token and issues assertions as CAI ({{assertion-issuance}}).
* **ToolGateway** exchanges the incoming token for an assertion,
  presents it to the IdP with its own credentials and proof, and
  redeems the ID-JAG using `jwt-dpop` ({{token-exchange}},
  {{onward-redemption}}).

AgentApp uses the base profile unchanged. WikiRAS needs only the base
profile and the DPoP-bound JWT grant ({{protocol-roles}}).

## A Separate CAI and a Transaction Token {#example}

In a second deployment, ExpenseApp calls ExpenseAPI. ExpenseAPI
routes the request to ExpenseService, which needs access to TravelAPI.
The IdP trusts a separate Expense CAI to attest to hops accepted by
ExpenseRAS in this tenant ({{separate-cai}}). The chain authorization
permits `expenses.read` at ExpenseRAS, `trips.read` at TravelRAS, and
`stays.book` at BookingRAS.

### ExpenseAPI Forwards the Request {#example-context}

1. ExpenseApp redeems its root ID-JAG at ExpenseRAS using `jwt-bearer`
   with a DPoP proof. ExpenseRAS binds H0 to the authorization and
   issues a DPoP-bound access token (AT1). The handle stays in
   ExpenseRAS state.
2. ExpenseAPI verifies AT1 and the incoming proof, then asks the
   Expense Transaction Token Service (TTS) for a Transaction Token
   (TT).
3. The TTS resolves AT1 at ExpenseRAS to obtain H0 and records the
   assignment to ExpenseService.

~~~
ExpenseAPI       Expense TTS        ExpenseRAS        ExpenseService
     |                |                  |                   |
     |------AT1------>|                  |                   |
     |                |---resolve AT1--->|                   |
     |                |<----bound H0-----|                   |
     |<--TT with H0---|                  |                   |
     |-----------------request + TT with H0----------------->|
~~~

These selected claims illustrate a local `tctx.identity_continuation`
encoding. This profile defines no carrier schema ({{handle-propagation}}).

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

The Expense CAI verifies the Transaction Token and checks two records.

* **TTS routing state** links ExpenseService to AT1's authorization
  ({{issuance-checks}}). The `req_wl` claim identifies
  ExpenseAPI as the requester and cannot establish that assignment.
* **ExpenseRAS state** confirms the authorization is active and bound
  to H0, and that `https://idp.example/` issued the ID-JAG that
  established it ({{separate-cai}}).

The CAI issues an assertion naming `https://cai.expenses.example/`
in `iss` and ExpenseService in `act`.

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

The Travel TTS sends H1's handle, `Uc9fB3mHs5LdK7gEnX2wRj`, to
TravelService in a new Transaction Token. TravelService uses its own
credential and key to obtain an assertion from the Travel CAI and
requests `stays.book` at BookingRAS. The IdP authorizes the request
and creates a child of H1.

The root ID-JAG had no `act`, so H1's `act` identifies only
ExpenseService. The ID-JAG for BookingRAS names TravelService as
the current actor and nests H1's `act` unchanged ({{onward-actor}}).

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

Alice schedules a daily calendar summary in AssistantApp.

1. AssistantApp exchanges its refresh token for a root ID-JAG
   addressed to PlatformRAS. The IdP anchors the chain to Alice's
   grant, which outlives her session ({{lifecycle-anchors}}). It
   records the tenant's restriction to `calendar.read` at CalendarRAS
   in the chain authorization ({{chain-authorization}}).
2. When AssistantApp redeems the ID-JAG, PlatformRAS binds H0 to the
   resulting authorization and issues an access token. AssistantApp
   uses the token to create the task. PlatformRAS retains the
   authorization for the task and assigns it to BriefingAgent.
3. BriefingAgent continues from H0 on each run. It holds no refresh
   token or other credential from Alice's grant with which to start
   a chain.

Two independent records govern each run.

* **Alice's grant** anchors the chain. Revoking the grant ends the
  chain regardless of task state ({{lifecycle-ending}}).
* **PlatformRAS's task authorization** has its own status and
  expiry. Disabling the task stops CAI issuance even while the chain
  remains active ({{issuance-checks}}).

The scheduler sends only the task identifier (`task-123`) in an
authenticated trigger. BriefingAgent authenticates to the Platform
TTS and proves possession of its key. The TTS checks that the task
is active and assigned to BriefingAgent, derives H0 from task state,
and issues a fresh Transaction Token (TT).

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
H0 remains bound to the active task authorization. It
issues a fresh assertion.

BriefingAgent exchanges the assertion at the IdP for an ID-JAG with
scope `calendar.read` and redeems it at CalendarRAS. Each successful
continuation creates a child of H0. Each grant identifies BriefingAgent
(`https://platform.example/`, `briefing-agent`) as the current actor.
These grants are siblings. None inherits `act` from a previous day's
grant ({{onward-actor}}).

If two tasks share a hop and a continuing actor, the IdP cannot
distinguish their local permissions from the assertions alone. Separate
chains let it enforce different restrictions for each task
({{chain-authorization}}).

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

1. **Evidence of acceptance.** Is an assertion from a CAI the right way to
   show the IdP that a RAS accepted an ID-JAG, that the resulting
   authorization is active and permits continuation, and that the
   workload is associated with it ({{rationale-grant-type}})? Could a
   credential that the IdP binds to the intended recipient replace the
   assertion, including for agent platforms with no RAS of their own? If
   CAIs remain, how can a false attestation be detected? See
   [#41](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/41)
   and [#144](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/144).

2. **Limits set at the root.** Should the root exchange fix which targets a
   chain can reach, or may tenant policy add targets to an active chain
   ({{security-authorization}})? Should the root client be able to
   require or prevent continuation? Requesting a narrower scope does not
   limit onward access. See
   [#106](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/106).

3. **Access token binding.** Should a RAS permit continuation from a bearer
   access token? A thief can use one to induce an honest gateway to
   continue ({{security-pop}}). When accepting a DPoP-bound ID-JAG,
   should a continuation-aware RAS also be able to issue a
   certificate-bound access token {{RFC8705}}? See
   [#110](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/110)
   and [#139](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/139).

4. **Withdrawal at a RAS.** After a RAS withdraws an authorization or its
   handle binding, how soon must the CAI stop issuing assertions? A CAI
   that relies on a self-contained token can keep issuing them until
   that token expires ({{lifecycle-ending}}). See
   [#107](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/107).

5. **Gateways that are not actors.** Should a gateway be able to continue
   access without becoming the actor that the target authorizes
   ({{onward-actor}})? See
   [#138](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/138).

6. **Chains without a user.** Should this document support chains that begin
   with a workload acting for itself, and grants other than ID-JAG? Or
   should other specifications define them? See
   [#140](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/140)
   and [#141](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/141).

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

* Aligned continuation with ID-JAG -06, including partial grants.
  Defined minimum grants and how to handle an omitted `resource`.
* Each chain now has its own authorization. IdP policy controls shared
  limits. New root ID-JAGs omit the handle when an applicable shared
  hop-count limit is exhausted.
* The RAS binds a handle only when it permits continuation. This
  replaces the separate eligibility record of -02. A separate CAI
  identifies the issuer of the accepted ID-JAG and verifies that the
  RAS applied the binding rules when it produced the evidence.
* Required authenticated actor assignment for forwarded and scheduled
  work. Excluded `authorization_details` from CAI requests.
* Root client authentication no longer implies delegation. Removed
  the actor-depth limit. The IdP preserves inherited `act` objects
  unchanged or denies issuance.
* Required the IdP to verify target support for `jwt-dpop`. Multi-tenant
  IdPs derive `tenant` from the chain authorization. Limited the access
  token binding requirement to ID-JAGs whose `cnf` contains `jkt`.
* Required clients to verify IdP trust independently of the CAI
  response, check `issued_token_type`, and skip redemption on detecting
  a missing or mismatched key binding.
* Optional idempotent retry now requires the same OAuth client and
  follows ordinary validation except for limits and authorization. This
  replaces the request fingerprint, reservation states, and retry
  window of -02.
* Revised error precedence. The CAI and IdP use `access_denied` for
  authorization failures and HTTP 503 when required state or evidence
  is temporarily unavailable. Only grant-type restrictions trigger
  `unauthorized_client`.
* Reorganized Section 4 by protocol step. Added a partial grant example
  and a scheduled example in which the root client and workload differ.

-02

* Replaced the fixed root envelope with chain authorization based on
  recorded root facts and current tenant policy. The CAI attests to
  acceptance, eligibility, and actor association. The IdP authorizes
  onward access.
* Removed `actor_token` processing. Client authentication determines
  canonical actor identity. Distinguished disclosed actor lineage
  from the IdP's hop lineage.
* Defined assertion issuance by Token Exchange at the CAI using an
  access token or Transaction Token and DPoP. Added the
  `identity_continuation_authorization_server` response parameter
  and client validation against the IdP's metadata issuer.
* Simplified hop state to IdP issuance and RAS acceptance. The CAI
  attests to eligibility using live or self-contained evidence.
* Removed the root exchange's proof-of-possession requirement.
  Specified DPoP-bound redemption of onward ID-JAGs and access token
  binding at continuation-aware RASes.
* Clarified chain lifetime, withdrawal, and limits. Made grant
  anchors optional and specified base-profile behavior when no
  anchor resolves.
* Defined optional recovery after a lost response while preserving
  single-use assertions. Clarified error codes and precedence.
* Relaxed assertion lifetime, `jti` entropy, and handle length
  requirements. Permitted `nbf` and recommended capping assertion
  expiry at self-contained evidence expiry. Registered the handle as
  an introspection response member.
* Removed RAS nomination of CAIs through `identity_continuation_issuers`
  and clarified IdP configuration of CAI trust. Lifted the restriction
  on issuance outside the RAS's trust domain. Issuance within that
  domain remains typical.
* Reorganized the protocol description and security considerations.
  Revised the introduction, examples, design rationale, and open items.
* Added Aaron Parecki as an author.

-01

* Renamed Chain Authority to Continuation Assertion Issuer and the
  direct and chained exchanges to root and continuation exchanges.
  Aligned terminology, Token Exchange requests and responses, and
  `resource` cardinality (zero or more, per RFC 8707) with ID-JAG.
* Grouped request validation into seven rules. Split response handling
  into success, onward ID-JAG construction, and errors. Added
  non-normative implementation guidance and moved intra-domain carrier
  and other deployment guidance out of normative text.
* Bound the originating IdP and tenant to the accepted hop. The CAI
  derives the assertion audience from that binding. Restricted CAI
  issuance to the RAS trust domain.
* Limited the RAS `identity_continuation_issuers` advertisement to
  nomination. The IdP establishes issuer trust and keys independently,
  resolving an authorization server CAI's keys from `jwks_uri`.
  Added a Metadata Disclosure security consideration.
* Moved replay fingerprint and authentication context requirements
  into the protocol sections and their rationale into Security.
  Limited `invalid_continuation` to permanently unusable handles and
  made chain revocation testable.
* Distinguished ID-JAG, assertion, and access token lifetimes.
  Clarified why a depth-limited `act` cannot prove complete lineage.
* Rewrote the introduction, corrected examples and cross-references,
  expanded the root chain envelope and design rationale, softened
  the handle correlation claim, trimmed open items, and marked the
  draft as an individual submission.

-00

* Initial revision
