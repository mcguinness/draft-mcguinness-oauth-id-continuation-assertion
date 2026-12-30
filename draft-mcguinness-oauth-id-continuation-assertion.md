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
  RFC9700:
  RFC10092:
  I-D.fletcher-oauth-txn-token-chaining-profile:
  I-D.ietf-oauth-actor-profile:
  I-D.ietf-wimse-arch:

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
an API in another domain. It applies to an API that calls another API, a
workload that receives a forwarded request, and a workload that runs a
scheduled task for the user ({{examples}}).

Under the ID-JAG profile
{{I-D.ietf-oauth-identity-assertion-authz-grant}} (the base profile),
a client exchanges the user's identity assertion or, where supported,
a refresh token at the IdP Authorization Server (IdP) for an ID-JAG.
It redeems that grant at the first API's Resource Authorization Server
(RAS) for an access token.

This specification assumes that each API's RAS trusts the same IdP and
that the IdP can identify the user to each RAS, even when the APIs use
different subject identifiers.

The workload that makes the next call cannot redeem a grant issued to
another client, and may have neither the user's identity assertion nor a
refresh token. Exchanging its caller's access token at the IdP is also
insufficient by itself. That token authorizes the caller to use the
workload, but gives the IdP no evidence that the workload may continue
the caller's access to another domain.

This specification adds two steps that let the workload obtain its own
grant for the same user.

1. The workload requests an Identity Continuation Assertion (ICA) from
   a Continuation Assertion Issuer (CAI) trusted by the IdP. The CAI
   binds the assertion to the workload's key. The RAS that accepted
   the earlier ID-JAG can act as the CAI.
2. The workload presents the assertion to the IdP in OAuth 2.0 Token
   Exchange {{RFC8693}} for an ID-JAG addressed to the next API's RAS.

The IdP binds the new ID-JAG to the workload's Demonstrating Proof of
Possession (DPoP) key {{RFC9449}}. The workload uses the DPoP-bound JWT
grant ({{id-jag-redemption-at-the-target-ras}}) to redeem the ID-JAG at
the next API's RAS for an access token. If that RAS permits
continuation, the same workload or another one can repeat these steps
from the new authorization.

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

The IdP relies on the CAI for these facts and cannot independently detect
a false attestation ({{compromise-of-a-ras-or-cai}}). It therefore
trusts each CAI only for particular tenants and RASes
({{cai-trust-configuration}}). The IdP also keeps state for each chain
to enforce limits and revocation ({{chain-authorization-and-lifetime}}).

Continuation preserves the user's identity across domains. Permissions
granted at one API do not determine access at the next. Continuation does
not establish that the user approved a particular operation.

The IdP enables continuation according to tenant policy. Before issuing
the next ID-JAG, it evaluates the requested access against the chain's
restrictions and current policy ({{chain-authorization}}). Each RAS
decides what access to grant and, if it implements continuation, whether
to permit continuation from the resulting authorization.

The evidence linking a workload to an authorization depends on the
request or task ({{authorization-evidence}}). For example, a gateway called
by a coding assistant presents the assistant's access token to the CAI.
The assistant need not know which APIs the gateway calls.
{{protocol-overview}} shows the three token requests the gateway makes to
access an issue tracker.

## Relationship to Other Specifications {#relationship-to-other-specifications}

### Identity Assertion JWT Authorization Grant {#identity-assertion-jwt-authorization-grant}

This specification defines a continuation profile that builds on the base
profile. The base profile does not allow an ID-JAG to be reused at a
different downstream RAS, but allows the IdP to issue a new one for each
subsequent hop (Section 9.4 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}). The continuation
profile defines how the workload making the next call obtains it.

The client that obtains the first ID-JAG (the root client) uses the base
profile unchanged. The workload requesting the next ID-JAG (the
continuing client) uses the base profile's parameters to identify the
next RAS and the requested access, but presents a different subject token.

Each RAS still trusts the IdP, validates ID-JAGs, resolves users, and
applies local policy. The ID-JAG format and token type remain
unchanged. This specification defines no new access token format.

The continuation profile adds the following capabilities.

* The IdP can include a handle in an ID-JAG. A RAS that implements
  continuation (a continuation-aware RAS) binds it to the authorization
  only when policy permits continuation
  ({{id-jag-processing-at-the-ras}}). Other RASes ignore it.
* The CAI issues a signed assertion for the authorization. The
  continuing client presents it as the subject token
  ({{continuation-exchange-at-the-idp}}).
* The IdP binds the resulting ID-JAG (the onward ID-JAG) to the
  client's DPoP key. Any RAS accepting it needs the DPoP-bound JWT
  grant ({{id-jag-redemption-at-the-target-ras}}).
* The IdP links each onward ID-JAG to its parent and enforces chain
  authorization and limits ({{chain-authorization-and-lifetime}}).

### Identity and Authorization Chaining Across Domains {#identity-and-authorization-chaining-across-domains}

The ID-JAG specification profiles OAuth Identity and Authorization
Chaining Across Domains {{RFC10092}}, in which the authorization server
in the client's domain issues a grant trusted in the next domain.

In the continuation profile, the IdP issues every ID-JAG. It can identify
the user differently in each domain and makes a fresh authorization
decision for each grant. The target RAS trusts the IdP and need not trust
the preceding RAS or CAI. This requires the IdP to be available for every
new grant.

Section 2.5 of {{RFC10092}} compares the requested scopes with those of
the subject token. The assertion carries no scope, so the IdP checks the
request against the chain authorization and current policy instead
({{chain-authorization}}).

### Transaction Tokens {#transaction-tokens}

A Transaction Token {{I-D.ietf-oauth-transaction-tokens}} carries the
context of a request between workloads in one trust domain. In the
continuation profile, it can carry the handle to a workload that receives
a forwarded request or runs a scheduled task ({{authorization-evidence}}). The
workload still needs an ID-JAG to reach another domain.

For domains that do not share a trusted IdP,
{{I-D.fletcher-oauth-txn-token-chaining-profile}} describes an
alternative based on Transaction Tokens.

## Protocol Overview {#protocol-overview}

In this example, Alice asks AgentApp, a coding assistant, to summarize a
ticket. AgentApp asks ToolGateway, a Model Context Protocol (MCP)
gateway, to read the ticket from an issue tracker. GatewayRAS acts as
the Continuation Assertion Issuer (CAI). GatewayRAS and TrackerRAS both
trust Alice's IdP. TrackerRAS does not implement continuation.

Steps 4 and 5 in the figure are the two steps this specification adds.
{{gateway-with-a-co-located-ras-and-cai}} shows the HTTP messages,
decoded tokens, and a partial grant.
{{handling-errors-and-lost-responses}} covers errors and lost responses.

~~~
  AgentApp        IdP    GatewayRAS        ToolGateway       TrackerRAS
(root client)               (RAS)       (resource server)   (target RAS)
(1)   |   Refresh  |          |                 |                 |
      |    token   |          |                 |                 |
      |----------->|          |                 |                 |
      |    Root    |          |                 |                 |
      |   ID-JAG   |          |                 |                 |
      |<-----------|          |                 |                 |
(2)   |      Root ID-JAG      |                 |                 |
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
      |            |       Onward ID-JAG        |                 |
      |            |--------------------------->|                 |
(6)   |            |          |                 |  Onward ID-JAG  |
      |            |          |                 |---------------->|
      |            |          |                 |   Access token  |
      |            |          |                 |<----------------|
~~~

Each ID-JAG the IdP issues in a chain is one hop. A RAS can establish a
separate authorization each time it accepts that ID-JAG. If the RAS
permits continuation, the handle in the ID-JAG links that authorization
to the hop.

### AgentApp calls ToolGateway {#overview-agentapp-calls-toolgateway}

AgentApp uses the base profile unchanged. Here the IdP supports
refresh tokens in Token Exchange and chains anchored to an OAuth
grant. An ID Token can instead start a chain anchored to Alice's
session ({{chain-anchor}}).

1. AgentApp exchanges its refresh token at the IdP for an ID-JAG
   addressed to GatewayRAS (the root ID-JAG). If tenant policy permits
   continuation and the other conditions in {{chain-establishment}} hold,
   the IdP starts a chain with the ID-JAG as its root hop and includes a
   continuation handle, an opaque reference to that hop.
2. AgentApp redeems the root ID-JAG at GatewayRAS for an access token.
   If GatewayRAS permits continuation, it binds the handle to the resulting
   authorization. The access token need not carry the handle
   ({{handle-disclosure}}).
3. AgentApp calls ToolGateway with the access token, and ToolGateway
   validates the call as a resource server.

If the root ID-JAG has no handle or GatewayRAS does not bind it, AgentApp
can still make this call, but ToolGateway cannot continue from the
authorization.

### ToolGateway calls the issue tracker API {#toolgateway-calls-the-issue-tracker-api}

ToolGateway now acts as a client. For each of the following requests, it
signs a fresh DPoP proof {{RFC9449}} with its own key.

{: start="4"}
4. At GatewayRAS, ToolGateway exchanges the incoming access token for an
   Identity Continuation Assertion bound to its key
   ({{issuance-by-token-exchange}}). GatewayRAS, acting as the CAI, first
   checks that the authorization is active, permits continuation, and is
   associated with ToolGateway. Before contacting the IdP named in the
   response, ToolGateway verifies that it trusts that IdP for
   continuation from GatewayRAS ({{validating-the-idp-issuer-identifier}}).
5. At the IdP, ToolGateway presents the assertion to obtain an onward
   ID-JAG for TrackerRAS with the scope `tickets.read`
   ({{continuation-request}}). The IdP uses the handle to identify Alice
   and the chain. The chain authorization and current policy determine
   what ToolGateway can obtain. The incoming access token's scope,
   `tools.invoke`, does not.
6. At TrackerRAS, ToolGateway redeems the onward ID-JAG with the
   DPoP-bound JWT grant ({{id-jag-redemption-at-the-target-ras}}).
   TrackerRAS decides what access to grant and issues an access token.
   It ignores the handle in the ID-JAG.

Only the access token from step 6 authorizes calls to the issue tracker
API. ToolGateway can avoid all three token requests by reusing that token
when the conditions in {{access-token-reuse}} are met.

In this example, only the IdP, GatewayRAS, and ToolGateway implement
continuation. GatewayRAS issues assertions from its own state, so the
example needs neither a separate CAI nor a Transaction Token. AgentApp
needs no changes. TrackerRAS needs only the base profile and the DPoP-bound
JWT grant. {{minimal-implementation}} lists each party's responsibilities.

Support for the following features is optional.

* A separate CAI ({{evidence-sources-for-a-separate-cai}}).
* Chains anchored to an OAuth grant, as in this example. They can
  continue after the user logs out ({{chain-anchor}}).
* Revocation of part of a chain ({{chain-termination-and-revocation}}).
* Limits other than the required hop-count limit for each chain
  ({{continuation-limits}}).
* Idempotent retry ({{replay-prevention}}).

# Conventions and Definitions {#conventions-and-definitions}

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
: A tree of hops under one chain authorization.

Chain authorization:
: The facts and restrictions the IdP fixes at the root exchange.
  Together with current policy, they determine who may continue
  and what authority they may obtain ({{chain-authorization}}).

Continuation Assertion Issuer (CAI):
: An issuer the IdP trusts to issue Identity Continuation Assertions for
  authorizations at a RAS. The RAS can act as the CAI, or the CAI can be
  separate ({{evidence-sources-for-a-separate-cai}}).

Continuation handle (`identity_continuation_handle`):
: An opaque, unguessable reference the IdP generates for one hop
  ({{continuation-handles}}).

Continuation-aware RAS:
: A RAS that implements continuation. It decides whether to permit
  continuation from each authorization ({{id-jag-processing-at-the-ras}}).

Continuing client:
: A workload acting as the OAuth client that requests an assertion and
  an onward ID-JAG.

Current actor:
: The workload identified by `act` that presents the assertion.

Hop:
: A node in a chain representing one issued ID-JAG. Each hop except the
  root has an immutable parent. Its ancestry is the path to the root.
  The OAuth Actor Profile for Delegation {{I-D.ietf-oauth-actor-profile}}
  uses "hop" for one `act` object ({{actor-and-client-identifier}}).

Onward ID-JAG:
: An ID-JAG the IdP issues in a continuation exchange
  ({{continuation-exchange-at-the-idp}}).

RAS authorization:
: The authorization a RAS establishes when it accepts an ID-JAG, or a
  task authorization derived from it. If a RAS accepts the same ID-JAG
  more than once, it can establish several authorizations for one hop and
  decides separately whether each permits continuation
  ({{ras-authorizations}}).

Root client:
: The client that makes a root exchange ({{root-client}}).

Root exchange:
: A Token Exchange under the base profile in which a client presents an
  identity assertion, or a refresh token where supported, to obtain an
  ID-JAG ({{root-exchange-request}}).

Root ID-JAG:
: An ID-JAG the IdP issues in a root exchange ({{root-exchange-at-the-idp}}).

Target RAS:
: The RAS identified by `audience` in a continuation request.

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

# The Identity Continuation Assertion {#the-identity-continuation-assertion}

The CAI issues the assertion ({{assertion-issuance-at-the-cai}}), and the IdP
validates it ({{request-validation}}). The assertion serves as a Token Exchange
`subject_token` {{RFC8693}} with the token type
`urn:ietf:params:oauth:token-type:identity-continuation`. The JWT
profile of {{RFC7523}} does not apply.

The examples in this section and {{multi-hop-cross-domain-access}} use
the scenario in {{protocol-overview}}.

## JWT Header {#jwt-header}

The assertion is a JWT {{RFC7519}} in JSON Web Signature (JWS) Compact
Serialization. Its media type is
`application/oauth-identity-continuation+jwt` ({{iana-considerations}}).

The CAI MUST set the JSON Object Signing and Encryption (JOSE) `typ`
header parameter to `oauth-identity-continuation+jwt`. The CAI MUST sign
the assertion with an asymmetric algorithm the IdP accepts
({{token-substitution-and-signature-validation}}). The assertion MUST
NOT be encrypted with JSON Web Encryption (JWE) or use nested signing.
The CAI SHOULD identify the signing key in the `kid` header parameter.

The IdP MUST support both `ES384` and `PS256` {{RFC7518}}, and the CAI
MUST support at least one of them. The CAI and the IdP SHOULD also
support `ML-DSA-65` {{RFC9964}}. An RSA key used to sign assertions MUST
be at least 3072 bits. The IdP decides which supported algorithms it
allows for each CAI ({{assertion-format-and-signature}}).

## Claims {#claims}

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
: REQUIRED. The handle of the hop being continued ({{continuation-handles}}).

`act`:
: REQUIRED. One actor object (Section 4.1 of {{RFC8693}}) identifying
  the presenting workload. The CAI attests to that workload's
  association with the accepted authorization ({{issuance-checks}}).
  The assertion grants no downstream authority
  ({{authorization-of-the-continuation}}).

  * The `iss` and `sub` members are REQUIRED non-empty strings. These two
    members alone form the canonical actor identity
    ({{client-to-actor-mapping}}).
  * Additional members MAY describe the actor but MUST NOT affect
    processing defined by this specification unless another
    specification profiles their use.
  * Recipients MUST ignore unknown members.
  * `act` MUST NOT contain `exp`, `nbf`, `aud`, `scope`, `cnf`, or a
    nested `act` ({{assertion-format-and-signature}}).

`cnf`:
: REQUIRED. A confirmation claim {{RFC7800}} binding the assertion to
  the actor's proven key. This specification uses only `jkt`.

  * The `cnf` claim MUST contain the `jkt` member, the JSON Web Key (JWK)
    SHA-256 thumbprint {{RFC7638}} of the DPoP key {{RFC9449}}
    ({{sender-constraint-and-proof-of-possession}}).
  * The `cnf` claim MUST NOT contain `jwk`, `jwe`, `kid`, `jku`,
    `x5t#S256`, or `osc`.
  * The IdP MUST ignore other members it does not understand.

`iat`, `exp`:
: REQUIRED. `exp` MUST follow `iat`. The CAI SHOULD NOT issue an
  assertion with a lifetime (`exp - iat`) longer than 300 seconds.
  The IdP SHOULD accept lifetimes up to 300 seconds. It rejects
  lifetimes above the maximum it accepts ({{request-validation}}).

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

# Multi-Hop Cross-Domain Access {#multi-hop-cross-domain-access}

The exchange and redemption procedures in Sections 4.3 and 4.4 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}} apply at each hop
unless the continuation profile specifies otherwise.

1. In the root exchange, the IdP establishes a chain and issues a root
   ID-JAG containing a continuation handle ({{root-exchange-at-the-idp}}).
2. A continuation-aware RAS accepts the ID-JAG. If it permits
   continuation, it binds the handle to the resulting authorization
   ({{id-jag-processing-at-the-ras}}).
3. The CAI uses that binding to issue an assertion to the continuing
   client ({{assertion-issuance-at-the-cai}}).
4. In the continuation exchange, the IdP validates the assertion and
   evaluates the client's request under the chain authorization and
   current policy. If both permit the request, the IdP issues an onward
   ID-JAG containing a new handle ({{continuation-exchange-at-the-idp}}).
5. The client redeems that ID-JAG at the target RAS
   ({{id-jag-redemption-at-the-target-ras}}).

If the target RAS permits continuation, it binds the new handle to
the resulting authorization. A workload can then obtain an assertion
for the new hop and continue from it.

{{handling-errors-and-lost-responses}} covers errors and lost responses.
{{chain-authorization-and-lifetime}} defines chain authorization,
lifetime, and limits.

## Root Exchange at the IdP {#root-exchange-at-the-idp}

A chain starts with a root ID-JAG containing
`identity_continuation_handle`. Any ID-JAG with that claim is
continuation-capable.

### Root Exchange Request {#root-exchange-request}

The root client sends the Token Exchange request defined in Section 4.3
of {{I-D.ietf-oauth-identity-assertion-authz-grant}}. The subject token
is an ID Token, a Security Assertion Markup Language (SAML) assertion, or
a refresh token where supported. This specification adds no request
parameter. Processing an `actor_token` is outside the scope of both
profiles. See {{agentapp-requests-a-root-id-jag-from-the-idp}} for a
refresh token exchange and the decoded root ID-JAG.

### Chain Establishment {#chain-establishment}

For a new root ID-JAG, the IdP MUST establish a chain if all of the
following conditions are met.

* Tenant policy explicitly permits continuation for the root exchange.
  Policy can restrict continuation to particular clients, grants, or
  targets. IdP metadata indicates capability only ({{idp-metadata}}).
* The root subject token resolves to an anchor ({{chain-anchor}}).
* The new chain would respect every applicable limit
  ({{continuation-limits}}).

When establishing the chain, the IdP fixes the chain authorization
({{chain-authorization}}) and MUST include the root handle
({{continuation-handles}}).

If any condition fails, the IdP MUST NOT establish a chain or include a
handle. It issues any otherwise authorized ID-JAG under the base
profile. The missing handle signals the outcome without identifying the
failed condition.

If the IdP determines that the root subject token resolves to no active
session or grant, there is no anchor.

If information needed only to establish the chain is temporarily
unavailable, the IdP MAY issue any otherwise authorized ID-JAG without a
handle or return HTTP 503. Issuing the ID-JAG prevents an outage from
blocking access that does not depend on continuation. An ID-JAG issued
without a handle cannot support continuation after the outage ends.

If the root client repeats the exchange after a lost response, the IdP
MAY establish another chain under the same conditions. If the IdP instead
returns the original ID-JAG, it adds no hop.

### Continuation Handles {#continuation-handles}

Every onward ID-JAG carries a handle because the target RAS decides
whether to permit continuation ({{id-jag-processing-at-the-ras}}). Handles are
non-secret but sensitive ({{handle-disclosure}}, {{privacy-considerations}}).

The IdP MUST include a fresh `identity_continuation_handle` claim in the
ID-JAG for each root hop ({{chain-establishment}}) and child hop
({{continuation-exchange-at-the-idp}}). It MUST NOT reuse a handle
across hops. A separate handle for each hop lets the IdP revoke one
branch without affecting its siblings.

The handle MUST provide at least 128 bits of unpredictability and MUST
NOT contain user-identifying information. It MUST use only characters
from the base64url alphabet (`A`-`Z`, `a`-`z`, `0`-`9`, `-`, `_`). It
SHOULD NOT exceed 256 characters.

Across a trust boundary, the RAS accepts the handle only in an ID-JAG and
the IdP only in an Identity Continuation Assertion. Neither accepts a
standalone handle. The CAI obtains the handle within the RAS's domain
({{authorization-evidence}}).

RASes, resource servers, and CAIs MUST NOT modify the handle. The IdP
MUST NOT treat possession of a handle as authorization.

### Root Client {#root-client}

Authentication alone does not make the root client a prior actor. Only the
root ID-JAG's `act` claim supplies delegation from the root exchange
({{actor-and-client-identifier}}). The root client can later become an actor by
continuing the chain itself ({{continuation-exchange-at-the-idp}}), but
only if it meets the same issuance checks as any other client
({{issuance-checks}}).

The base profile's client authentication rules apply (Section 9.1 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}). The continuation
profile adds no proof-of-possession requirement to the root exchange.

## ID-JAG Processing at the RAS {#id-jag-processing-at-the-ras}

A continuation-aware RAS advertises the continuation grant profile
({{ras-metadata}}). Other RASes ignore handles and process ID-JAGs
under the base profile. Continuation ends there.

When accepting a continuation-capable ID-JAG, a continuation-aware RAS
MUST process it as follows.

1. Apply Section 4.4 of {{I-D.ietf-oauth-identity-assertion-authz-grant}},
   including local authorization. Verify client authentication, proof of
   possession, or both, as that section requires. For a multi-tenant
   IdP, validate `tenant` (Sections 4.4.1 and 6.1 of that profile).
2. If local policy explicitly permits continuation from the resulting
   authorization, bind `identity_continuation_handle` to it, together
   with the ID-JAG's issuer, any `tenant` claim, and any confirmed key.
   Otherwise, leave the handle unbound.
3. If the ID-JAG contains `cnf.jkt`, bind the access token to that key
   and set `token_type` to `DPoP` (Section 5 of {{RFC9449}}). Never issue
   a bearer token in this case, even if the handle remains unbound.

A bound handle means the RAS permits continuation from that
authorization. The RAS can remove the binding without ending the
authorization.

The DPoP-bound JWT grant applies to every onward ID-JAG and to
DPoP-bound root ID-JAGs ({{id-jag-redemption-at-the-target-ras}}). For
certificate-bound root ID-JAGs, see Section 9.11.2 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}. Without `cnf` on a
root ID-JAG, local policy determines access token binding.

### RAS Authorizations {#ras-authorizations}

The IdP learns that a RAS accepted an ID-JAG and permits continuation only
from the CAI's assertion. If the RAS never accepted the ID-JAG, an
uncompromised RAS and CAI cannot supply the required evidence
({{compromise-of-a-ras-or-cai}}), so continuation from that hop fails.

If the RAS binds the handle, the access token supports continuation from
the time the RAS issues it.

When a client uses the bound authorization to create a task, the RAS can
create a durable authorization for the task with the same binding. The
task authorization has its own status and lifetime, so it can remain
active after the access token expires. The RAS decides whether withdrawing
the original authorization also ends the task authorization.


Access tokens obtained with one ID-JAG, including by refresh, MUST NOT
support continuation from the hop of a different ID-JAG. Otherwise, a
token could be used to avoid the revocation and restrictions of its own
chain.

If the RAS accepts the same continuation-capable ID-JAG more than once,
every resulting authorization belongs to the same hop. The RAS decides
separately for each authorization whether to bind the handle.

In the following figure, RAS A accepts the same ID-JAG twice and permits
continuation only from the first authorization and its task.

~~~
IdP                     RAS A

H0 (root hop) -----+--> Authorization 1: handle bound
                   |      |
                   |      +--> Task authorization: handle bound
                   |
                   +--> Authorization 2: handle not bound
~~~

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
* Only responses that deliver an ID-JAG, an Identity Continuation
  Assertion, or a carrier contain the handle.

## Assertion Issuance at the CAI {#assertion-issuance-at-the-cai}

Every issuance method requires evidence of RAS acceptance, active
permission to continue, and the workload's association with the
authorization.

### Issuance Requirements {#issuance-requirements}

The CAI MUST set `aud` to the IdP issuer identifier in the RAS binding
({{id-jag-processing-at-the-ras}}). It MUST NOT accept a requester-supplied IdP
audience. It MUST NOT issue a renewable credential such as a refresh
token with the assertion. Renewal could bypass a fresh check of the RAS
authorization.

#### Authentication and Proof of Possession {#cai-authentication-and-proof-of-possession}

The client MUST authenticate to the CAI and prove possession of its
own key. For Token Exchange, it authenticates at the CAI's token
endpoint (Section 2.3 of {{RFC6749}}) and sends a DPoP proof
{{RFC9449}}. How the domain authenticates the client is
deployment-specific.

The CAI MUST bind the assertion to the proven key in `cnf`. If the
incoming access token is bound to the caller's key, the client can
use a different key ({{sender-constraint-and-proof-of-possession}}).

For a direct request, in which the client itself received the access
token from its caller, the client MUST verify that the caller is
authorized to request the operation before requesting an assertion or
using an ID-JAG, access token, or refresh token obtained for an earlier
call.

#### Issuance Checks {#issuance-checks}

Before issuing an assertion, the CAI MUST establish that all of the
following conditions are met.

1. Handle integrity. The CAI obtained the handle over an authenticated,
   confidential, integrity-protected channel or from equivalent
   authenticated state. For a handle in a subject token, the token's
   integrity protection and the authenticated request suffice.

2. Authentication and proof of possession. The actor authenticated to
   the CAI and proved possession of the key identified by `cnf`
   ({{cai-authentication-and-proof-of-possession}}).

3. Actor identity. The CAI sets `act.iss` and `act.sub` from a trusted
   mapping of the authenticated actor to the IdP's canonical actor
   identity ({{client-to-actor-mapping}}). For tenant-specific identities,
   it uses the mapping for the tenant in the RAS binding
   ({{id-jag-processing-at-the-ras}}, {{evidence-sources-for-a-separate-cai}}).

4. Authorization binding. The handle is bound to this request's RAS
   authorization ({{ras-authorizations}}). The CAI has authority to attest
   to the actor's association with that authorization and establishes
   the association as follows.

   * For a direct request, the actor received the access token at a
     resource it operates ({{subject-token-validation}}). The CAI trusts
     the actor to have received and validated the call, including any
     required proof of possession
     ({{sender-constraint-and-proof-of-possession}}).
   * For assigned work, meaning a forwarded request or a scheduled run,
     authenticated domain state assigns the request or task to the actor.
     A carrier alone cannot establish assignment because a Transaction
     Token passes unchanged to downstream workloads (Section 12.2 of
     {{I-D.ietf-oauth-transaction-tokens}}).

5. Current authorization. Permitted evidence ({{authorization-evidence}},
   {{evidence-sources-for-a-separate-cai}}) shows that this
   authorization is active and the handle remains bound to it. Another
   authorization for the same hop cannot substitute.

Local restrictions on workload, target, or purpose govern issuance only.
The assertion names the IdP in `aud` and carries no target restriction.
The IdP applies chain authorization and current policy to the target
the workload requests ({{authorization-of-the-continuation}}).

### Authorization Evidence {#authorization-evidence}

Each request identifies exactly one RAS authorization. A subject or
session alone is insufficient. The CAI obtains the bound handle from the
RAS or a carrier and copies it unchanged ({{continuation-handles}}). It accepts
carriers only within the RAS's trust domain. The requester can select
which authorization to continue but cannot supply or override its handle
separately. The following table lists the evidence for a direct request
and for the two kinds of assigned work.

| Request | Evidence | Processing |
|:--------|:---------|:-----------|
| Direct ({{gateway-with-a-co-located-ras-and-cai}}) | Incoming access token | If the token is sender-constrained, the resource server first verifies the caller's proof of possession. |
| Forwarded ({{toolgateway-forwards-the-request}}) | Carrier derived from the call | The CAI verifies the actor's assignment to the request ({{issuance-checks}}). |
| Scheduled ({{scheduled-ticket-summary}}) | Durable RAS task authorization | The authenticated actor names the task. The CAI verifies the assignment ({{issuance-checks}}). |

The carrier for a forwarded request can be a Transaction Token
{{I-D.ietf-oauth-transaction-tokens}}. For a scheduled run using Token
Exchange, the authenticated actor names the task to the domain's
Transaction Token Service and presents the resulting Transaction Token to
the CAI. With another issuance method, the actor can name the task to the
CAI directly ({{other-issuance-methods}}).

Each scheduled run requires a fresh assertion. The client MUST NOT use an
ID-JAG, or an access token or refresh token from a target RAS, that it
obtained for an earlier run. For each run, the CAI MUST confirm that the
task's RAS authorization is active and use the handle bound to it. A
scheduler-supplied handle cannot establish the binding
({{authorization-enforcement}}).

The RAS can withdraw an authorization or remove its handle binding after
it produced evidence such as a self-contained token or an introspection
response. The CAI can rely on earlier evidence only until the token
expires, and only if it knows when that is. If the tenant requires
issuance to stop on withdrawal, the CAI confirms with the RAS before
issuing each assertion that the authorization is active and the handle is
still bound to it.

The assertion's `exp` SHOULD NOT exceed the expiry of the token that
supports it. Otherwise, the workload could start a continuation after the
supporting evidence expires ({{chain-termination-and-revocation}}).

#### Evidence Sources for a Separate CAI {#evidence-sources-for-a-separate-cai}

A separate CAI MUST obtain the handle, and evidence that it remains bound
to the active authorization, from one of the following sources in the
RAS's domain.

* RAS authorization state.
* An introspection response.
* A short-lived, self-contained token from the RAS.

A Transaction Token alone is insufficient, so the CAI verifies its handle
against one of these sources.

The CAI MUST determine the accepted ID-JAG's issuer from the evidence.
The handle alone cannot identify it. The CAI can rely on a configured
issuer only if the same IdP issued every ID-JAG for which the CAI
could still accept evidence. If actor mapping depends on the chain's
tenant, the evidence also identifies the tenant ({{issuance-checks}}). The
RAS and the CAI agree how the evidence conveys these values.

Before relying on a handle in a token or introspection response, the
CAI MUST establish through metadata ({{ras-metadata}}) or configuration
that the RAS followed {{id-jag-processing-at-the-ras}} when producing
that evidence. A handle in a valid token or active response then shows
that the RAS accepted the ID-JAG and permits continuation, for as long
as {{authorization-evidence}} allows the CAI to rely on that evidence.
Without sufficient evidence, the CAI issues no assertion.

### Issuance by Token Exchange {#issuance-by-token-exchange}

An OAuth authorization server acting as CAI MAY issue assertions by
Token Exchange {{RFC8693}} at its token endpoint. A RAS acting as CAI
SHOULD support this method. Clients use the RAS's `token_endpoint`
(Section 2 of {{RFC8414}}) or, for a separate CAI, local configuration.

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
requests access at the IdP ({{continuation-request}}). The CAI
identifies the actor from client authentication
({{cai-authentication-and-proof-of-possession}}).

In the following example, the client presents the access token it received
from its caller as the subject token. It authenticates with its own
client assertion and signs the DPoP proof with its own key. For a
Transaction Token, see {{continuation-assertion-request-to-the-gateway-cai}}.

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
: The accepting RAS issued the token and the CAI attests to that RAS's
  hops. The token is unexpired and valid for a resource the authenticated
  client operates according to CAI registration or configuration.

  The client acts as a resource server (Section 2.3 of {{RFC8693}}).
  A RAS acting as CAI resolves its own token. For a separate CAI,
  see {{evidence-sources-for-a-separate-cai}}.

Transaction Token:
: The domain's Transaction Token Service issued the token. It is valid
  for the CAI's trust domain under Section 12.2 of
  {{I-D.ietf-oauth-transaction-tokens}} and uses the `typ` value
  specified in Section 9.1 of that specification.

  * The token carries the hop's handle in a deployment-specific encoding
    ({{authorization-evidence}}, {{evidence-sources-for-a-separate-cai}}).
  * The token or associated authenticated state identifies the RAS
    authorization being continued. The handle alone is insufficient
    because several authorizations can share a hop ({{ras-authorizations}}).

Other token types, including ID-JAGs and Identity Continuation
Assertions, fail this check ({{cai-error-response}}). The CAI does
not copy the token's subject into the assertion.

#### Successful Response {#cai-successful-response}

The CAI returns a Token Exchange response (Section 2.2.1 of {{RFC8693}})
with the following parameters. This specification adds
`identity_continuation_authorization_server`.

`access_token`:
: REQUIRED. The Identity Continuation Assertion
  ({{the-identity-continuation-assertion}}).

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
({{issuance-requirements}}).

Before using the `access_token` value, the client MUST verify that
`issued_token_type` matches the `requested_token_type` it sent. It then
validates the IdP issuer identifier ({{validating-the-idp-issuer-identifier}}).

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

See {{claims}} for the decoded assertion and
{{toolgateway-requests-an-assertion-from-gatewayras}} for the client's
use of the issuer identifier.

#### Error Response {#cai-error-response}

The CAI follows Section 5.2 of {{RFC6749}} and Section 2.2.2 of
{{RFC8693}}. The following error codes apply.

`invalid_client`:
: Client authentication failed.

`invalid_request`:
: The request, subject token, or authorization evidence is invalid.
  This includes the following cases.

  * The request contains a prohibited parameter ({{assertion-request}}).
  * The subject token fails validation ({{subject-token-validation}}).
    For example, it is unknown, expired, revoked, or invalid for the
    client's resource.
  * The CAI cannot verify handle integrity or binding to the
    authorization, or the token carries a different handle
    ({{issuance-checks}}).
  * The CAI cannot identify the accepted ID-JAG's issuer or, when
    needed for actor mapping, the chain's tenant
    ({{evidence-sources-for-a-separate-cai}}).
  * The authorization is inactive or has no bound handle.

`access_denied`:
: The subject token is valid, but one of the following applies.

  * The CAI lacks authority to attest to the actor's association with
    the authorization or lacks a trusted mapping to a canonical actor
    identity.
  * No authenticated state assigns the forwarded request or scheduled
    task to the actor. The CAI MUST return this error even if the
    authorization is inactive or has no bound handle.
  * Local issuance policy denies the request.

`unauthorized_client`:
: The client is not authorized to use this grant type.

`invalid_dpop_proof`:
: The DPoP proof is missing or invalid ({{RFC9449}}).

{{RFC9449}} governs nonce processing and `use_dpop_nonce`.

If required evidence is temporarily unavailable, the CAI MUST return
HTTP 503 (Service Unavailable) instead of `invalid_request`. It MAY
include a `Retry-After` header field (Section 15.6.4 of {{RFC9110}}).

### Other Issuance Methods {#other-issuance-methods}

Other issuance methods can replace only Token Exchange parameters,
subject token types, response format, and error codes. For example, a
RAS acting as CAI can use authenticated task state without a subject
token.

All other requirements in {{assertion-issuance-at-the-cai}} apply. The method
supplies the IdP issuer identifier matching `aud` for client
verification under {{validating-the-idp-issuer-identifier}}.

### Validating the IdP Issuer Identifier {#validating-the-idp-issuer-identifier}

The client MUST verify, independently of the CAI response, that it trusts
the identified IdP for continuation before doing either of the following.

* Retrieving authorization server metadata using the returned issuer
  identifier.
* Sending the assertion or client credentials to the IdP.

The client uses local configuration or federation policy to check
whether it trusts the IdP for continuation from the accepting RAS.
If the client cannot identify that RAS, it checks whether it trusts
the IdP for continuation through the CAI. Trust for one RAS alone
does not extend to a shared CAI.

Without this check, a compromised CAI could direct the client to a URL
or token endpoint of its choice.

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
supports continuation before sending the assertion ({{idp-metadata}}).

## Continuation Exchange at the IdP {#continuation-exchange-at-the-idp}

The continuing client exchanges the CAI's assertion for an ID-JAG.
It specifies the target RAS and requested access only in this
exchange. The IdP needs a way to resolve the client's identifier at that
RAS ({{actor-and-client-identifier}}).

### Continuation Request {#continuation-request}

The client sends the Token Exchange request defined in Section 4.3
of {{I-D.ietf-oauth-identity-assertion-authz-grant}} to the IdP's
token endpoint. The `grant_type` (Section 2.1 of {{RFC8693}}),
`requested_token_type`, `audience`, `resource`, `scope`, and
`authorization_details` parameters follow the base profile.
The two subject token parameters have the following values.

`subject_token`:
: REQUIRED. An Identity Continuation Assertion
  ({{the-identity-continuation-assertion}}).

`subject_token_type`:
: REQUIRED. The value
  `urn:ietf:params:oauth:token-type:identity-continuation`.

Of the parameters above, only `resource` may occur more than once.
The IdP treats its values as an order-independent set.

The client MUST NOT include `actor_token` or `actor_token_type`. The
assertion's `act` claim identifies the actor to which the authenticated
client maps ({{client-to-actor-mapping}}).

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

### Authentication and Proof of Possession {#idp-authentication-and-proof-of-possession}

Client authentication ({{client-to-actor-mapping}}) can use a separate
credential. The client MUST prove possession of the assertion's `cnf`
key with one DPoP proof {{RFC9449}}. The IdP never accepts the
Identity Continuation Assertion as a bearer token ({{RFC7800}}).

The IdP MUST bind the ID-JAG it issues to the key identified by
`cnf.jkt`. The target RAS verifies that binding
({{id-jag-redemption-at-the-target-ras}}). To rotate the DPoP key, the
client obtains a new assertion bound to the new key. Rotating a separate
client authentication credential does not require a new assertion.

### Client-to-Actor Mapping {#client-to-actor-mapping}

The actor MUST authenticate as an OAuth client whose credential
resolves to its canonical (`iss`, `sub`) pair. The canonical `iss`
identifies the actor's identity authority for issuer pairing
({{request-validation}}, {{pairing-cais-with-actor-identity-authorities}}).

For every authentication method, the IdP applies these rules.

* The IdP MUST derive the pair from client registration or credential
  issuer configuration. It MUST NOT accept a self-asserted mapping.
  Unless registered otherwise, `iss` is the IdP issuer identifier and
  `sub` is the `client_id`. For example, this default applies to a client
  registered without a workload identity that authenticates with a
  client secret or mutual TLS.
* The IdP MUST resolve the pair using a registration for the chain's
  tenant or all tenants. Otherwise, the request fails as an `act`
  mismatch even if another tenant maps the client to the same actor.
* The IdP MUST match the pair to (`act.iss`, `act.sub`). It MUST compare
  case-sensitive strings without transformation or canonicalization
  ({{RFC7519}}). It never compares `act` directly to a client identifier.

The IdP separately checks whether the client is enabled for the tenant
({{authorization-of-the-continuation}}).

For {{RFC7523}} authentication the IdP MUST authorize the client
assertion's issuer for that client or return `invalid_client`. The
configured mapping still determines actor identity, which client
authentication alone does not establish (Section 9.10 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}).

In the following example, the CAI and IdP map different client
identifiers to the same actor
({{toolgateway-requests-an-onward-id-jag-from-the-idp}}). Several
clients can map to one actor, so the authenticated client, not the
actor, determines the `client_id` in the ID-JAG
({{actor-and-client-identifier}}).

~~~
  Client at the CAI                 Client at the IdP
    gateway-local-42                  idp-gateway-83
           |                          |            |
           | mapped by the CAI        | mapped by  | mapped by
           |                          | the IdP    | the IdP
           v                          v            v
      Actor: iss = https://gateway.example/    Client at the target RAS
             sub = tool-gateway                  tracker-gw-27
~~~

### Request Validation {#request-validation}

The IdP MUST first authenticate the client. If authentication fails,
it returns `invalid_client` (Section 5.2 of {{RFC6749}}).

The assertion and issuer checks below replace subject token validation
in Section 4.3.3 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}.

The IdP MUST reject the request if any check fails. The first failure
in the order below, including within each check, determines the error.
Unless otherwise specified, the error is `invalid_request`.
{{authorization-of-the-continuation}} allows a choice among some grant errors.
{{replay-prevention}} specifies an exception for repeated requests.

1. Validate the request and grant type ({{continuation-request}}).

   1. All required parameters, including inherited ones, are present.
      Of the listed parameters, only `resource` can occur more than once.
   2. `grant_type`, `requested_token_type`, and `subject_token_type`
      have the specified values.
   3. Neither `actor_token` nor `actor_token_type` is present.
   4. Any `authorization_details` value is a JSON array of objects.
   5. Each `resource` conforms to Section 2 of {{RFC8707}}.
      Otherwise, return `invalid_target`.
   6. Any `scope` conforms to Section 3.3 of {{RFC6749}}.
      Otherwise, return `invalid_scope`.
   7. The client is authorized to use Token Exchange.
      Otherwise, return `unauthorized_client`.
   {: type="a"}

   As an exception to the order, once these checks pass, the IdP MAY
   validate the DPoP proof before the assertion. It then returns
   `use_dpop_nonce` if the only defect it finds is a missing or
   incorrect required nonce, and `invalid_dpop_proof` for a missing
   proof or any other defect. It still compares the proof's key with
   `cnf.jkt` in check 4.

2. Validate the assertion's format and signature
   ({{assertion-format-and-signature}}).

3. Verify that the handle identifies a hop issued by this IdP.
   For the chain's tenant and the RAS audience (`aud`) of the hop's
   ID-JAG, verify the following.

   1. The assertion's issuer (`iss`) is that RAS or a CAI the tenant
      authorizes for that RAS's hops ({{cai-trust-configuration}}).
   2. The IdP trusts the issuer and signing key for that tenant and RAS
      ({{cai-trust-configuration}}).
   3. The IdP permits the pairing of the issuer and the actor's identity
      authority for that tenant ({{client-to-actor-mapping}},
      {{cai-trust-configuration}}).
   {: type="a"}

4. Verify the actor and proof of possession.

   1. The `act` claim conforms to {{claims}} and matches
      the authenticated client's canonical actor identity in the
      chain's tenant ({{client-to-actor-mapping}}).
   2. The DPoP proof is valid (Section 4.3 of {{RFC9449}}) and its key
      matches `cnf.jkt`. If the IdP validated the proof earlier, it
      checks only the key here. A missing, invalid, or wrong-key proof
      results in `invalid_dpop_proof` (Section 5 of {{RFC9449}}).
      If the key matches and the only defect is a missing or incorrect
      required nonce, return `use_dpop_nonce` (Section 8 of {{RFC9449}}).
   {: type="a"}

5. Check the assertion's validity period and replay status.

   1. Allowing for clock skew ({{replay-prevention}}), `iat` and any
      `nbf` are at or before the current time, and `exp` is after it
      (Sections 4.1.4 and 4.1.5 of {{RFC7519}}).
   2. `exp` follows `iat` and the lifetime does not exceed the IdP's
      maximum ({{claims}}).
   3. The pair (`iss`, `jti`) is unreserved unless the request qualifies
      for idempotent retry ({{replay-prevention}}).
   {: type="a"}

6. Check chain state and limits.

   1. The chain has neither expired nor ended, the tenant still permits
      continuation of the chain, and neither the hop nor any ancestor
      is revoked.
      Otherwise, return `invalid_continuation`
      ({{chain-termination-and-revocation}}). The IdP MUST NOT return
      this error for any other failure.
   2. The continuation respects all applicable limits
      ({{continuation-limits}}). Otherwise, return `invalid_grant` and
      leave the chain active.
   {: type="a"}

7. Verify that the actor may continue from this hop and that the
   entire grant is authorized ({{authorization-of-the-continuation}}).

This order discloses chain state only to an authenticated actor that
possesses the `cnf` key. Apart from the early DPoP validation in check 1,
the IdP can perform checks in another order only if the outcome,
including the error, is identical.

#### Assertion Format and Signature {#assertion-format-and-signature}

The IdP verifies all of the following.

* The JWT format and `typ` conform to {{jwt-header}}.
* Each required claim has exactly one value. Prohibited claims are
  absent ({{claims}}).
* `iss`, `aud`, `identity_continuation_handle`, and `jti` are non-empty
  strings. `aud` exactly matches the IdP issuer identifier.
* `iat`, `exp`, and any `nbf` are NumericDate values.
* `act` and `cnf` are JSON objects without prohibited members.
  `cnf.jkt` is a base64url-encoded SHA-256 thumbprint.
* `alg` identifies an asymmetric signature algorithm the IdP allows
  for this issuer ({{token-substitution-and-signature-validation}},
  {{RFC8725}}). Any RSA signing key meets the minimum size in
  {{jwt-header}}.
* The signature verifies with a key from the issuer's trusted
  configuration ({{cai-trust-configuration}}).

The IdP MAY select a configured key by `kid`. It never obtains keys
from `jku`, `x5u`, or embedded `jwk` headers.

At this step, the IdP can use any verification key configured for the
issuer. After resolving the handle, it checks that it trusts the issuer
and key for the hop's tenant and RAS ({{request-validation}}).

#### Replay Prevention {#replay-prevention}

The IdP MUST issue at most one grant per assertion, even for concurrent
requests. The pair (`iss`, `jti`) identifies the assertion, so different
issuers can use the same `jti`.

The first request that passes validation reserves the assertion. After
that, no other request can obtain a new grant with the assertion, even if
issuance fails. A concurrent request that loses the reservation fails with
`invalid_request`. A request that fails validation leaves reservations
unchanged. For unavailable reservation state, see {{idp-error-response}}.

A reservation lasts through `exp` plus clock skew. The same skew applies
to `iat`, `exp`, and `nbf` and SHOULD NOT exceed 60 seconds.

An IdP MAY offer idempotent retry, which lets a client recover from a lost
response by sending the same request again. For a reserved assertion, the
replay check then passes if the grant issued for the assertion is
unexpired and the request matches the original. If no child hop was added
for the assertion, the IdP issued no grant and the replay check fails.

A request matches only if both of the following conditions are met.

* It comes from the same OAuth client. Another client mapped to the same
  actor does not match.
* It has the same recognized parameters and values after form decoding,
  apart from client authentication. The IdP compares `scope` and
  `resource` as sets. For `authorization_details`, it compares the
  form-decoded strings without JSON normalization.

The IdP then continues validation, skipping only the limits and
{{authorization-of-the-continuation}}. It still checks the status of the chain,
the presented hop (the one the assertion's handle identifies), and its
ancestors. On success, the IdP MUST return the original grant unchanged,
which adds no hop. Any `expires_in` gives the grant's remaining lifetime.

A matching retry can therefore recover the original ID-JAG even when
current policy would deny a new grant. Revoking only the child hop
does not prevent recovery. The child remains revoked.

Single use establishes neither RAS acceptance nor evidence freshness
({{authorization-evidence}}).

#### Authorization of the Continuation {#authorization-of-the-continuation}

The IdP MUST issue a grant only if both chain authorization
({{chain-authorization}}) and current policy permit the actor to
continue from this hop and permit the entire grant, including defaults.
It MUST reject the request if it cannot establish both.

The IdP checks the following in order.

1. Verify that the user's account at the IdP is enabled, the client
   is enabled for the chain's tenant, and the actor may continue from
   this hop. Otherwise, return `access_denied`.
2. Verify that the IdP trusts the RAS identified by `audience` and
   confirm its support for the DPoP-bound JWT grant through
   `grant_types_supported` or configuration (Section 7.1 of
   {{I-D.parecki-oauth-jwt-dpop-grant}}). Otherwise, return
   `invalid_target`.
3. Verify that the audience is permitted and policy allows disclosure of
   the entire proposed `act` to the client and target RAS
   ({{actor-and-client-identifier}}). Otherwise, return `access_denied`.

This order hides target policy from unauthorized actors and rejects
unusable targets before grant processing.

The IdP then applies Section 4.3.3 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}} with these additional
rules.

* If the IdP cannot resolve the user's subject identifier or the client's
  identifier at the target RAS ({{id-jag-construction}}), the error is
  `access_denied`.
* If the client omits `resource`, the IdP can omit resource restrictions
  only if both chain authorization and current policy permit it.
  Otherwise, the IdP selects one or more permitted default resources
  or returns `invalid_target` to require an explicit `resource`.
* An unsupported detail type or an object that violates its type
  definition results in `invalid_authorization_details` (Section 5 of
  {{RFC9396}}). Policy can filter valid details.

The table gives the minimum grant for each request. The IdP returns
the listed error if it cannot meet the minimum or if the granted values
are not permitted in combination. The first row applies whenever `scope`
is present, even with `authorization_details`.

| Request | Minimum grant | Error |
|:--------|:--------------|:------|
| `scope` present | At least one requested scope | `invalid_scope` |
| Details only | At least one detail derived from the request | `invalid_authorization_details` |
| Neither | A policy default scope (Section 3.3 of {{RFC6749}}) | `invalid_scope` |

Details-only requests need no default scope.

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

### ID-JAG Construction {#id-jag-construction}

The IdP constructs the ID-JAG under Section 3.1 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}. Sections 5.2, 6.2,
and 6.4 of that profile govern the subject identifier and target tenant.
The following claims take their values from the sources shown.
{{tenant-and-authentication-context}} specifies when `tenant` and the
authentication context are present.

| Claim | Source of the value |
|:------|:--------------------|
| `client_id` | Client's identifier at the target RAS ({{actor-and-client-identifier}}) |
| `tenant` | User's tenant in the chain authorization |
| `auth_time`, `acr`, `amr` | Authentication context available at the root exchange |
| `act` | Current actor and any inherited `act` ({{actor-and-client-identifier}}) |
| `cnf` | `jkt` from the assertion's `cnf` claim ({{idp-authentication-and-proof-of-possession}}) |
| `identity_continuation_handle` | Fresh handle for the child hop ({{idp-successful-response}}) |

#### Tenant and Authentication Context {#tenant-and-authentication-context}

A multi-tenant IdP MUST set `tenant` in the ID-JAG to the user's
tenant in the chain authorization ({{chain-authorization}}).
The base profile takes this value from the subject token. The assertion
defines no `tenant` claim.

The IdP MUST include, unchanged, each of `auth_time`, `acr`, and `amr`
that was available at the root exchange. Continuation MUST NOT extend or
strengthen authentication context.

#### Actor and Client Identifier {#actor-and-client-identifier}

The outermost `act` identifies the current actor (Section 4.1 of
{{RFC8693}}). The IdP MUST construct the new ID-JAG's `act` from the
`act`, if any, in the ID-JAG it issued for the hop identified by the
handle. The assertion supplies no prior actors.

* Without a prior `act`, the IdP creates an object for the current
  actor.
* If `iss` and `sub` in the outermost inherited `act` object exactly
  match the current actor's canonical pair ({{client-to-actor-mapping}}), the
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
({{actor-chain-integrity}}). Hop counts ({{continuation-limits}}) are
independent of visible actor limits under Section 3.6.1 of
{{I-D.ietf-oauth-actor-profile}}. Implementing these rules does not by
itself require support for that profile.

`client_id` is the target RAS's identifier for the client that
authenticated to the IdP (Section 5.1 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}). It can differ from
that client's identifier at the IdP. The actor alone does not determine
it, because several clients can map to one actor.

#### Example ID-JAG {#example-id-jag}

The following is an example of an ID-JAG that the IdP returns in a
continuation exchange ({{toolgateway-requests-an-onward-id-jag-from-the-idp}}).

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

### Successful Response {#idp-successful-response}

When the IdP returns the ID-JAG, the new handle MUST resolve to a child of
the presented hop.

The IdP returns the response defined in Section 4.3.4 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}. `access_token`
contains the ID-JAG ({{id-jag-construction}}), and `token_type` is `N_A`. The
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

No separate parameter conveys the handle or chain expiry.

Before using the `access_token` value, the client MUST verify that
`issued_token_type` matches the `requested_token_type` it sent.

Before redeeming the ID-JAG, the client can also check whether the
granted access is sufficient for the intended operation
({{partial-grant}}).

See {{toolgateway-requests-an-onward-id-jag-from-the-idp}} for an
example response, {{example-id-jag}} for the decoded ID-JAG, and
{{toolgateway-redeems-the-onward-id-jag-at-trackerras}} for its
redemption.

### Error Response {#idp-error-response}

Except for HTTP 503, errors follow Section 5.2 of {{RFC6749}} and
Section 2.2.2 of {{RFC8693}}. {{request-validation}} specifies the error for
each failure.

If a continuation exchange requires information that is temporarily
unavailable, the IdP MUST return HTTP 503 and MAY include `Retry-After`
(Section 15.6.4 of {{RFC9110}}). Earlier failures retain their own
errors. Such information includes the following.

* Reservation, chain, hop, and limit state, and the state of the session
  or grant that anchors the chain.
* The CAI's signing keys ({{cai-trust-configuration}}).
* The target RAS's metadata, if the IdP uses it to confirm support for
  the DPoP-bound JWT grant ({{authorization-of-the-continuation}}).
* The user's account status, and the user's and client's identifiers at
  the target RAS. A known disabled account or missing identifier results
  in `access_denied` instead ({{authorization-of-the-continuation}}).

State can become unavailable after reservation, so a 503 does not tell
the client whether the IdP reserved the assertion. The client can retry
as after a lost response ({{lost-responses}}). See
{{handling-errors-and-lost-responses}} for other errors.

## ID-JAG Redemption at the Target RAS {#id-jag-redemption-at-the-target-ras}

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

For `jwt-dpop`, Section 5 of {{I-D.parecki-oauth-jwt-dpop-grant}}
governs DPoP proof errors. For a missing proof, the RAS returns
`invalid_dpop_proof` or, if it requires a nonce, `use_dpop_nonce`.
This rule takes precedence over Section 9.11.1.2.2 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}. A RAS that does not
implement this specification might return `invalid_grant` instead, as
that section requires.

A RAS that does not implement continuation can accept this grant and may
issue a bearer access token under the base profile. A continuation-aware
RAS follows the binding requirements in {{id-jag-processing-at-the-ras}}
even if no further continuation occurs.

## Handling Errors and Lost Responses {#handling-errors-and-lost-responses}

The same error code can require different actions at different token
endpoints. The following guidance applies at every endpoint.

* `invalid_client` and `unauthorized_client` have the meanings defined in
  Section 5.2 of {{RFC6749}}.
* The client handles `use_dpop_nonce` as described in Section 8 of
  {{RFC9449}}.
* After `invalid_dpop_proof`, the client corrects the proof. At the IdP,
  the proof also has to use the key bound to the assertion. If the key
  bound to the assertion or ID-JAG is unavailable, the client starts
  again with a fresh assertion.
* After an HTTP 503 response, the client retries after the indicated
  delay, if any ({{lost-responses}}).

### Errors from the CAI {#errors-from-the-cai}

The client handles errors from the CAI ({{cai-error-response}}) as
follows.

`invalid_request`:
: The client corrects the request or obtains a valid subject token. If
  both are already valid, the client stops, because the authorization
  might not permit continuation.

`access_denied`:
: The client stops this attempt. Another subject token for the same
  authorization does not resolve the error.

### Errors from the IdP {#errors-from-the-idp}

The client handles errors from the IdP ({{request-validation}}) as follows.

`invalid_request`:
: The client corrects a malformed request. Otherwise, it obtains a fresh
  assertion or stops. If a fresh assertion results in the same error,
  the client stops ({{permanent-failure}}). For errors on retry, see
  {{lost-responses}}.

`access_denied`:
: The client stops this attempt. A fresh assertion for the same request
  does not resolve the error. Another actor or target might be permitted.

`invalid_target`:
: The client checks the audience, the resource requirements, and whether
  the target RAS supports `jwt-dpop`. If the IdP cannot confirm that
  support ({{authorization-of-the-continuation}}), the client stops for that
  RAS. Otherwise, it corrects the request or stops.

`invalid_scope`, `invalid_authorization_details`:
: The client corrects the requested access or requests other access that
  is sufficient for the operation. Otherwise, it stops.

`insufficient_user_authentication`:
: The client stops this attempt. Continuation cannot strengthen or renew
  the user's authentication ({{tenant-and-authentication-context}}).
  After the user authenticates again, a new root exchange can establish
  a chain with the new authentication context
  ({{root-exchange-at-the-idp}}).

`invalid_grant`:
: The request would exceed a continuation limit ({{exceeded-limits}}).

`invalid_continuation`:
: The client stops using this hop ({{permanent-failure}}).

### Errors from the Target RAS {#errors-from-the-target-ras}

The client handles errors from the target RAS (Section 4.4.3 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}) as follows.

`invalid_dpop_proof`:
: If the bound key is available and the ID-JAG is still valid, the
  client retries redemption with the same ID-JAG and a fresh, corrected
  proof (Section 5.1 of {{I-D.parecki-oauth-jwt-dpop-grant}}).

`invalid_grant`:
: The client checks that it sent a DPoP proof using the key in the
  ID-JAG's `cnf` claim and that any client authentication matches the
  ID-JAG's `client_id`. If the client omitted the proof, it retries with
  the same unexpired ID-JAG and a fresh proof of the bound key.

  If the ID-JAG has expired or cannot be used again, the client
  exchanges a fresh assertion for a new ID-JAG ({{lost-responses}}).
  If the RAS also rejects the new ID-JAG with `invalid_grant`, the
  client stops.

  For a valid proof that uses the wrong key, the target RAS returns this
  error (Section 5 of {{I-D.parecki-oauth-jwt-dpop-grant}}), while the
  IdP returns `invalid_dpop_proof` ({{request-validation}}).

`access_denied`:
: The client stops. A new ID-JAG for the same access does not resolve the
  error.

### Permanent Failure {#permanent-failure}

Only `invalid_continuation` establishes permanent failure of the
presented hop. An ended chain requires a new, authorized root
exchange with an active anchor ({{root-exchange-at-the-idp}}). A client
without a suitable subject token depends on the root client for
that exchange. Old handles remain unusable, even if the caller redeems
the same ID-JAG again. A scheduled task also needs a new task
authorization.

If a well-formed request with a fresh assertion again fails with
`invalid_request`, possible causes include the following.

* The chain has ended and the IdP can no longer resolve the handle
  ({{chain-authorization-and-lifetime}}, {{request-validation}}).
* The CAI and the IdP map the client to different actor identities
  ({{request-validation}}, {{client-registration-and-provisioning}}).

### Exceeded Limits {#exceeded-limits}

The `invalid_grant` error from the IdP does not identify which limit the
request would exceed ({{continuation-limits}}). The client can retry with
increasing delays for a bounded number of attempts, because some limits,
such as rate limits, recover over time. Once a chain has reached its
hop-count limit, the client needs another eligible chain unless policy
changes.

If a limit also prevents a new chain, the new root ID-JAG omits the handle
({{chain-establishment}}), so a later request to the CAI fails with
`invalid_request` ({{cai-error-response}}).

After the IdP returns `invalid_grant`, the client can reuse the
assertion only until expiry. A new assertion requires all applicable
issuance checks ({{assertion-issuance-at-the-cai}}).

### Lost Responses {#lost-responses}

After a lost response, the client can recover as follows. Each new
request uses a fresh DPoP proof and, if the client authenticates, fresh
client authentication. A request that presents the same assertion or
ID-JAG again uses the same key.

* If the response from the CAI is lost, the client requests another
  assertion. This adds no hop.
* If the response from the IdP is lost, the client MAY send the same
  request again before the assertion expires. It does not need to know
  whether the IdP offers idempotent retry ({{replay-prevention}}). The two
  requests add at most one hop. If the repeated request fails with
  `invalid_request`, the client obtains a fresh assertion.

  The client can also obtain a fresh assertion immediately. That exchange
  can add a second hop, so it fails if the first request used the last
  one available ({{continuation-limits}}).

* If the response from the target RAS is lost, the client presents the
  same ID-JAG again before it expires ({{access-token-reuse}}). This adds no
  hop. For `invalid_grant`, the client follows {{errors-from-the-target-ras}}.
  If the RAS has already accepted a single-use ID-JAG, the client
  needs a fresh assertion and a new ID-JAG, which adds a hop.

Retrying the exchange does not make a later API call idempotent.

# Chain Authorization and Lifetime {#chain-authorization-and-lifetime}

While a chain is active, the IdP can resolve the handle of every hop in
it. After the chain ends, no hop can continue, and its handles might no
longer resolve.

Ending a chain or revoking part of it does not invalidate previously
issued ID-JAGs or access tokens. An unexpired ID-JAG can still be redeemed
subject to RAS policy. Access tokens and refresh tokens can outlast the
chain.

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

Revoking the subtree at H1 revokes H1 and H3 and leaves H0 and H2 active
({{chain-termination-and-revocation}}).

## Chain Authorization {#chain-authorization}

The chain authorization is fixed when the IdP establishes the chain. It
identifies the user, the tenant, the root client ({{root-client}}), the
authentication context available at the root exchange (`auth_time`,
`acr`, `amr`), the anchor ({{chain-anchor}}), and any maximum chain
lifetime ({{chain-termination-and-revocation}}). It also determines what
the chain permits: which actors may continue, to which targets, and with
what access (resources, scopes, and authorization details).

Current policy can always deny what the chain permits. A policy change
MUST NOT expand what an active chain permits, unless the chain
authorization leaves that choice to current policy
({{authorization-enforcement}}). The chain authorization can leave actors,
targets, and the access at each target to current policy independently.

For example, a chain permits only RAS B, and tenant policy later also
permits RAS E. The chain still excludes RAS E. If current policy
determines the targets, RAS E becomes eligible, subject to the chain's
access restrictions.

Root audience and scope alone neither authorize nor limit later
targets. RAS permissions and CAI attestation confer no onward access.

If several RAS authorizations share a hop and a continuing actor, the
assertion does not identify which authorization supports the request.
Separate chains let the IdP enforce different restrictions for each
authorization.

This specification defines no purpose claim or agent authorization model.

## Chain Anchor {#chain-anchor}

The anchor of a chain is the session or OAuth grant at the IdP to which
the root subject token resolves ({{root-exchange-at-the-idp}}). A chain keeps
the same anchor until it ends.

* An identity assertion resolves to an active IdP session for the user
  and client. The chain ends at logout, even if the root client also
  holds a refresh token.
* A refresh token resolves to its OAuth grant, which refresh token
  rotation preserves. The chain can continue after logout while the grant
  remains valid. Support for grant anchors is OPTIONAL. An IdP that does
  not support them omits the handle from the ID-JAG
  ({{chain-establishment}}).

The IdP MUST NOT establish a chain from an access token.

Session identifiers from the root subject token, such as `sid`
{{OIDC.FrontChannelLogout}} and the SAML `SessionIndex` {{SAML2.Core}},
MUST NOT appear in assertions, access tokens conveying a handle, or other
handle carriers ({{authorization-evidence}}).

## Chain Termination and Revocation {#chain-termination-and-revocation}

A chain MUST NOT outlive its anchor or any maximum lifetime in the chain
authorization ({{chain-authorization}}), measured from chain
establishment.

The IdP MUST support administrative chain revocation and MAY revoke a
subtree. It MUST reject continuation on revoked, expired, or ended
chains.

A chain ends permanently when any of the following occurs.

* It reaches its maximum lifetime.
* Its anchor ends, expires, or is revoked ({{chain-anchor}}). This
  ends every chain with that anchor.
* The IdP observes that the tenant has withdrawn permission to continue
  the chain.
* The IdP revokes the chain. Other chains are unaffected, even with the
  same anchor.

Revoking a subtree stops continuation from the selected hop and its
descendants. An actor can still obtain an equivalent ID-JAG through
another active hop, such as the parent.

The following changes alone do not end the chain.

* Changes to root exchange, actor, or target policy, including which
  clients can establish chains.
* Disabling the user's account at the IdP. While the account is disabled,
  the IdP issues no new ID-JAGs in the user's chains.
* Withdrawal of a RAS authorization or its handle binding. The CAI stops
  issuing assertions for that authorization once it observes the change
  ({{authorization-evidence}}). Withdrawal does not by itself invalidate
  existing assertions or affect other authorizations on the hop or its
  descendants. The RAS determines whether a derived task authorization
  also ends ({{ras-authorizations}}).

## Continuation Limits {#continuation-limits}

The IdP MUST enforce a finite hop-count limit per chain. The limit bounds
how many ID-JAGs can result from one root exchange. It also prevents a
workload from extending a chain indefinitely by continuing as itself.

Hop count includes the root and every hop on every branch, regardless
of actor or `act` depth ({{actor-and-client-identifier}}). The chain in
{{chain-authorization-and-lifetime}} has four hops. Only issuing a new
ID-JAG uses a hop. An idempotent retry ({{replay-prevention}}) does not
count again toward any limit.

The IdP MAY apply other limits under tenant policy, such as a limit on the
rate of continuations or on hops across several chains. A shared limit
can also prevent a root exchange from establishing a chain
({{chain-establishment}}).

The IdP MUST enforce every applicable limit even under concurrency. A
request rejected for a limit leaves the assertion unreserved. A request
that loses the reservation race ({{replay-prevention}}) fails with
`invalid_request`, even if it would also exceed a limit.

# Metadata and Trust Configuration {#metadata-and-trust-configuration}

## IdP Metadata {#idp-metadata}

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
the IdP ({{validating-the-idp-issuer-identifier}}).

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

## RAS Metadata {#ras-metadata}

A RAS that binds handles MUST list
`urn:ietf:params:oauth:grant-profile:id-jag-continuation` in
`authorization_grant_profiles_supported`
{{I-D.ietf-oauth-identity-assertion-authz-grant}}. This indicates
compliance with {{id-jag-processing-at-the-ras}}. The base profile alone
indicates no binding. Neither identifies the CAI
({{issuance-by-token-exchange}}).

A RAS listing the continuation grant profile MUST also advertise the base
`urn:ietf:params:oauth:grant-profile:id-jag` profile, which requires
`jwt-bearer` (Section 7.2 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}). It MUST also
advertise `urn:ietf:params:oauth:grant-type:jwt-dpop` because every
onward ID-JAG it accepts carries the `cnf` claim
({{id-jag-redemption-at-the-target-ras}}).

The following is an excerpt from the metadata of a continuation-aware
RAS. It lists the Token Exchange grant type because it also acts as the
CAI. The IdP obtains the keys that verify its assertions from `jwks_uri`
({{cai-trust-configuration}}).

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

A RAS that supports `jwt-dpop` but does not implement continuation
omits the continuation grant profile from any metadata it publishes.

## CAI Trust Configuration {#cai-trust-configuration}

The IdP configures trust as follows.

* The IdP MUST authorize pairings of CAIs and actor identity authorities
  per tenant. Trusting each separately is insufficient
  ({{pairing-cais-with-actor-identity-authorities}}).
* The IdP MUST scope CAI trust by issuer, keys, tenant, and the RAS
  whose hops the CAI attests.
* The IdP MUST determine the tenant from authenticated material and
  never from requester-supplied input.
* The IdP applies current issuer and key configuration to every
  continuation request, including retries and requests on existing
  chains.

If the CAI uses the issuer identifier of an OAuth authorization server,
the IdP obtains the CAI's signing keys from the `jwks_uri` in that
server's metadata ({{RFC8414}}). For CAIs without such a `jwks_uri`, the
IdP uses authenticated configuration. After the CAI removes a key from
its JWK Set, the IdP MUST stop accepting that key within a bounded time.
Once the IdP observes the removal, it no longer accepts assertions signed
with that key.

If no cached key matches an assertion's `kid`, or if the assertion has no
`kid` and no cached key verifies its signature, the IdP SHOULD refresh
remotely obtained keys before rejecting the assertion. Otherwise, a
client could treat a routine key change at the CAI as a permanent
failure ({{permanent-failure}}). If the refresh fails, the keys are
temporarily unavailable ({{idp-error-response}}).

The IdP can limit how often assertions cause a refresh. If the limit
prevents a refresh and the cached JWK Set is still usable, the IdP
validates the assertion against that set and returns `invalid_request` if
verification fails. Without a usable cached JWK Set, it returns HTTP 503.

# Security Considerations {#security-considerations}

This specification assumes TLS, correct subject mapping and
authorization by the IdP, and the OAuth guidance in {{RFC9700}}.
{{privacy-considerations}} covers correlation and disclosure.

This specification addresses the following threats.

* A stolen assertion or access token
  ({{sender-constraint-and-proof-of-possession}}).
* An exposed handle ({{continuation-handles}}).
* Compromised or misdirected workloads ({{authorization-enforcement}}).
* Rogue or overly trusted identity authorities
  ({{trust-in-actor-identity-authorities}},
  {{pairing-cais-with-actor-identity-authorities}}).
* Compromised RASes or CAIs ({{compromise-of-a-ras-or-cai}}).
* Impersonation or fabricated delegation ({{actor-chain-integrity}}).
* Token, algorithm, or key substitution
  ({{token-substitution-and-signature-validation}}).

## Sender Constraint and Proof of Possession {#sender-constraint-and-proof-of-possession}

The caller proves possession of its key when redeeming a DPoP-bound
ID-JAG. A continuation-aware RAS binds the access token to that key
({{id-jag-processing-at-the-ras}}). The workload proves possession of
its own key at the CAI and IdP
({{cai-authentication-and-proof-of-possession}}). The CAI binds the
assertion to the workload's key, which need not match the caller's.

Proof of possession alone cannot establish the workload's association
with the authorization ({{issuance-checks}}).

* For direct requests, the resource server verifies any required caller
  proof ({{authorization-evidence}}) without gaining control of the
  caller's key. The CAI cannot tell from the token alone whether a
  valid call occurred. A compromised operator can present any valid
  token for its resource, subject to the remaining checks.
* For forwarded and scheduled requests, authenticated state identifies
  the assigned actor. The workload does not see the caller's proof.

The consequences of theft depend on the credential.

* With a stolen assertion, an attacker still needs client
  authentication and the bound key ({{request-validation}}).
* With a stolen bearer access token, an attacker can induce an honest
  workload to continue to any permitted target, even beyond the token's
  audience. The legitimate workload's proof succeeds. Binding the token
  to the caller's key prevents this use of a stolen token alone.

After the CAI stops issuance, each outstanding assertion can still
yield one grant before expiry. Single use limits this exposure per
assertion.

## Authorization Enforcement {#authorization-enforcement}

The IdP applies the authorization for this chain even if the user or
actor has broader access under another chain ({{chain-authorization}}).

The audience and scope of the incoming access token do not limit onward
access. A caller can therefore misuse even an uncompromised workload
that does not check the caller's authorization
({{cai-authentication-and-proof-of-possession}}). For a forwarded
request, the workload that receives the original call checks the
caller's authorization before assigning the work.

A compromised workload that holds a valid token for its API can request
any access that the chain authorization and current policy permit it to
obtain. Recording narrow restrictions in the chain authorization limits
this exposure.

If the chain authorization leaves actors, targets, or access to
current policy ({{chain-authorization}}), a later policy change can
expand the access of an existing chain, including one that outlives
logout.

A looping or compromised workload can exhaust the chain's hop count. A
rate limit slows exhaustion ({{continuation-limits}}). If ended chains do not
count toward a limit shared across chains, repeatedly establishing new
chains can bypass that limit.

A substituted handle could continue the wrong user's chain. The CAI
guards against this in three ways.

* It checks the handle against the specific authorization and verifies
  its authority to attest to the actor's association with that
  authorization ({{issuance-checks}}). A scheduler-supplied handle
  would bypass active task state ({{authorization-evidence}}).
* It addresses the assertion to the issuer of the accepted ID-JAG.
  Otherwise a hostile IdP could insert another IdP's handle into its
  grant and cause continuation from a hop the RAS never accepted
  ({{evidence-sources-for-a-separate-cai}}).
* A separate CAI confirms that the RAS applied the binding rules before
  relying on a handle. Otherwise a RAS might permit continuation simply
  by copying every handle into its tokens
  ({{evidence-sources-for-a-separate-cai}}).

Preserving root `acr` and `amr` prevents an actor from claiming
stronger authentication to bypass step-up
({{tenant-and-authentication-context}}). Targets should also check
`auth_time` because a grant-anchored chain can outlive logout
({{chain-anchor}}).

## Trust in Actor Identity Authorities {#trust-in-actor-identity-authorities}

A rogue or overly trusted authority could impersonate actors across
domains or tenants. Client registration or trusted credential issuer
configuration determines who can name each actor ({{client-to-actor-mapping}}).

## Pairing CAIs with Actor Identity Authorities {#pairing-cais-with-actor-identity-authorities}

Independent trust in a CAI and an identity authority could let the CAI
name actors outside its domain. The IdP checks the tenant's permitted
pairings and the CAI's authority for the accepting RAS
({{cai-trust-configuration}}).

Default identities share the IdP as their authority, so pairing cannot
separate them by domain. The IdP can assign domain-specific identities
or restrict which clients may continue ({{client-to-actor-mapping}}). Actor
authentication, proof of possession, and authorization still apply
({{request-validation}}).

## Compromise of a RAS or CAI {#compromise-of-a-ras-or-cai}

An issuer identifier alone establishes no trust in keys or pairings,
even for a co-located CAI. A separate CAI can isolate signing keys, but
the IdP still receives only one attestation.

* A compromised RAS can fabricate acceptance because the CAI relies on
  RAS evidence.
* A compromised CAI can attest to a refused hop and bind an assertion
  to its own key. Proof of possession then adds no independent
  protection.

In both cases, the IdP still authenticates the client, matches the
actor ({{client-to-actor-mapping}}), and enforces chain authorization and
policy.

The attacker can falsely attest only to a hop whose handle it knows and
for which the IdP trusts the CAI. The IdP still rejects continuation from
revoked hops and ended chains. From any other such hop, an attacker that
also controls a permitted client can reach every target that chain
authorization and current policy permit, within the chain's limits.

This specification gives the IdP no way to detect a false attestation.
In response to a compromise, the tenant can withdraw trust in the CAI
for the affected RASes, which takes effect at the next continuation
request ({{cai-trust-configuration}}), or the IdP can revoke the affected chains
({{chain-termination-and-revocation}}). Neither invalidates ID-JAGs or
access tokens already issued.

Sharing a CAI issuer and key across RASes obscures which RAS supplied
evidence. A compromised RAS could supply another's handle. For
isolation, the CAI can select a key per RAS and the IdP can trust each
key only for that RAS ({{cai-trust-configuration}}). For withdrawal delays, see
{{authorization-evidence}}.

## Actor Chain Integrity {#actor-chain-integrity}

To prevent impersonation or fabricated delegation, the IdP matches the
assertion's sole actor to the client ({{request-validation}}). Assertions
exclude nested `act` ({{claims}}). The IdP determines prior
actors, ancestry, and revocation status from the hop identified by the
handle ({{actor-and-client-identifier}}).

Nested actors are informational (Section 4.1 of {{RFC8693}}).

* `act` can omit the root client, hops, and participants unknown to the
  IdP. A recipient therefore cannot use it to enforce a ban on any past
  participation by an actor.
* Matching uses only `iss` and `sub`. Unchanged inherited attributes
  such as team names can be stale even for the current actor.

## Token Substitution and Signature Validation {#token-substitution-and-signature-validation}

In {{assertion-format-and-signature}}, explicit typing prevents substitution of
another JWT such as an ID-JAG. The algorithm allowlist excludes
unsigned and symmetric alternatives. Trusted issuer configuration
prevents attacker-selected verification keys.

The mandatory-to-implement algorithms ({{jwt-header}}) differ from those of the
base profile (Section 3 of
{{I-D.ietf-oauth-identity-assertion-authz-grant}}). This specification
selects `PS256` because Section 8 of {{RFC8017}} requires RSASSA-PSS in
new applications, and `ES384` because it has a larger security margin than
`ES256`.

`ES384` and `PS256` rely on different mathematical problems, so an
issuer can change algorithms if only one is weakened. A sufficiently
capable quantum computer could break both, so this specification also
recommends `ML-DSA-65`.

To change algorithms, the CAI and the IdP first agree on the new algorithm
and its verification key ({{client-registration-and-provisioning}}). The IdP can
accept both algorithms until the CAI has stopped using the old one and
outstanding assertions have expired, allowing for clock skew
({{replay-prevention}}). Removing the old algorithm from the IdP's
allowlist for that issuer then prevents a downgrade. Removal immediately
blocks any unexpired assertions that use the old algorithm
({{cai-trust-configuration}}).

Algorithms for ID-JAGs, DPoP proofs, and client authentication are chosen
separately.

# Privacy Considerations {#privacy-considerations}

The ID-JAG client, accepting RAS, CAI, continuing client, IdP, and
carrier recipients (including access token audiences) can see the
handle ({{handle-disclosure}}). Distinct opaque handles avoid a common
user identifier across RASes, but correlation remains possible.

* Observers can link uses of one handle, so avoid recording handles in
  logs and traces. The IdP sees the entire chain.
* Timing and matching `act` values can link different handles.
* A shared DPoP thumbprint links the three requests at the CAI, IdP,
  and target RAS. Avoid key reuse across unrelated users or sessions
  (Section 8 of {{I-D.parecki-oauth-jwt-dpop-grant}}).

The client and target RAS see the root authentication context and any
inherited actor identifiers and extensions. The IdP denies new grants when
disclosure of `act` is prohibited
({{authorization-of-the-continuation}}). Idempotent retry can return the
original grant to the same client without rechecking disclosure policy
({{replay-prevention}}).

Descendants preserve inherited objects unchanged. Including only
members suitable for every later recipient on the branch reduces
disclosure and the risk of later denial.

# IANA Considerations {#iana-considerations}

{{I-D.ietf-oauth-identity-assertion-authz-grant}} registers the token
type URI `urn:ietf:params:oauth:token-type:id-jag`. It also defines and
registers the `authorization_grant_profiles_supported` metadata
parameter and its base `urn:ietf:params:oauth:grant-profile:id-jag`
value. For that parameter, this specification registers only the
additional `urn:ietf:params:oauth:grant-profile:id-jag-continuation`
value.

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
: This document, {{request-validation}}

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
: This document, {{cai-successful-response}}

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
: This document, {{the-identity-continuation-assertion}}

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
: This document, {{ras-metadata}}, {{id-jag-processing-at-the-ras}}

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
: See {{security-considerations}} of this document.

Interoperability considerations:
: N/A

Published specification:
: This document, {{jwt-header}}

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
: This document, {{continuation-handles}}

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
: This document, {{idp-metadata}}

--- back

# Implementation Considerations {#implementation-considerations}

This appendix is non-normative.

## Minimal Implementation {#minimal-implementation}

The root client needs no changes. Neither does a RAS that accepts
only root ID-JAGs and ignores handles. Other participants add the
following capabilities to the base profile.

| Party | Additional support |
|:------|:-------------------|
| IdP | Establish session-anchored chains ({{root-exchange-at-the-idp}}), validate assertions and authorize continuations ({{continuation-exchange-at-the-idp}}), and support whole-chain revocation ({{chain-authorization-and-lifetime}}). |
| Continuation-aware RAS | Advertise support ({{ras-metadata}}), bind handles and access tokens ({{id-jag-processing-at-the-ras}}), and support `jwt-dpop` ({{id-jag-redemption-at-the-target-ras}}). |
| CAI | Issue assertions ({{assertion-issuance-at-the-cai}}). The RAS can do this from its own state. A separate CAI uses evidence from the RAS ({{evidence-sources-for-a-separate-cai}}). |
| Continuing client | Make the three requests below and handle errors and lost responses ({{handling-errors-and-lost-responses}}). |
| Target RAS | Support `jwt-dpop` even if it ignores handles ({{id-jag-redemption-at-the-target-ras}}). |

The continuing client signs a fresh DPoP proof with the same key for each
request.

1. Request an assertion ({{assertion-request}}) and check the response
   ({{cai-successful-response}}).
2. Verify trust in the IdP ({{validating-the-idp-issuer-identifier}}),
   exchange the assertion ({{continuation-request}}), and check the
   response ({{idp-successful-response}}).
3. Redeem the ID-JAG ({{id-jag-redemption-at-the-target-ras}}).

The IdP and the RAS each keep their own authorization state and do not
need to synchronize it ({{ras-authorizations}}). The IdP enforces single use
and the hop-count limit for each chain, even for concurrent requests
({{replay-prevention}}, {{continuation-limits}}).

{{gateway-with-a-co-located-ras-and-cai}} shows the requests and
responses, starting from a refresh token. If the IdP supports only
session-anchored chains, the root client presents an identity assertion
instead.

## Client Registration and Provisioning {#client-registration-and-provisioning}

The participants need the following configuration before deployment.
{{toolgateway-requests-an-assertion-from-gatewayras}} and
{{toolgateway-requests-an-onward-id-jag-from-the-idp}} give examples.

* The continuing client needs the following.

  * Credentials at the CAI and the IdP, and any that the target RAS
    requires.
  * A DPoP key whose algorithm the CAI, the IdP, and the target RAS all
    accept.
  * The CAI for each RAS and how that CAI issues assertions. RAS
    metadata shows neither ({{ras-metadata}}).
  * The IdPs it trusts for continuation from each RAS or through each CAI
    ({{validating-the-idp-issuer-identifier}}).
  * If its registrations at the IdP are tenant-specific, trusted context
    for selecting the one for the chain's tenant, such as a tenant
    identifier in a validated access token. This specification defines no
    tenant identifier in the assertion or the CAI response.

* The CAI needs a mapping from the client to its canonical actor identity
  ({{client-to-actor-mapping}}). For direct requests, it needs to know which
  protected resources the client operates. For forwarded requests and
  scheduled runs, it needs authenticated evidence that the work is
  assigned to the client ({{issuance-checks}}).

* The IdP needs the following.

  * A mapping from the client to the same canonical actor identity that
    the CAI uses, for each tenant whose chains the client continues
    ({{client-to-actor-mapping}}). Otherwise, continuation fails with
    `invalid_request`.
  * The client's identifier at the target RAS ({{actor-and-client-identifier}}).
  * The permitted pairings of CAIs and actor identity authorities for
    each tenant ({{cai-trust-configuration}}).
  * The CAI's verification key and an algorithm agreed with the CAI
    ({{jwt-header}}, {{cai-trust-configuration}}). The protocol does not
    negotiate this algorithm. The algorithms the IdP advertises for ID
    Tokens, ID-JAGs, and DPoP proofs do not show which ones it accepts
    from a CAI.
  * For `ML-DSA-65`, a token endpoint that accepts larger requests. The
    signature alone takes 4,412 characters in the assertion.

## Access Token Reuse {#access-token-reuse}

A continuing client can reuse a target access token if it can establish
all three of the following conditions. Otherwise, it requests a new token.

* The incoming authorization is the same, including the user, tenant,
  and source hop. For direct requests, the same incoming access token
  establishes this. For a scheduled task, the run also has to be the same
  because each run requires a fresh assertion ({{authorization-evidence}}).
  Matching user and target alone can select a sibling hop with different
  delegation or revocation dependencies. Even on one hop, only some
  authorizations might permit continuation ({{ras-authorizations}}).
* The OAuth client, actor, and DPoP key match. Several clients can map
  to one actor ({{actor-and-client-identifier}}), but the target RAS issued the
  token to only one of them.
* The token is valid and covers the request, including the API's
  resource. APIs can share scope names, and the RAS can grant access
  to fewer resources than the ID-JAG lists. If the client cannot
  establish that a cached token covers another resource, it requests
  a new token for that resource.

Until the ID-JAG expires, the client can present it again to replace the
access token, unless the target RAS accepts each ID-JAG only once
(Section 4.4.4 of {{I-D.ietf-oauth-identity-assertion-authz-grant}}).
After that, replacing the access token requires a new continuation
unless that RAS issued a refresh token. Presenting the ID-JAG again or
using a refresh token also requires the same incoming authorization and,
for a scheduled task, the same run.

# Examples {#examples}

These non-normative examples follow Alice's request for a summary of
ticket 1234 ({{protocol-overview}}). Each starts a new chain at H0.

* {{gateway-with-a-co-located-ras-and-cai}} shows the full exchange for
  a direct call.
* {{forwarded-request-with-a-separate-cai}} shows what changes when
  ToolGateway forwards the call.
* {{scheduled-ticket-summary}} shows how to run the same task after logout.

## Gateway with a Co-located RAS and CAI {#gateway-with-a-co-located-ras-and-cai}

AgentApp asks ToolGateway to read ticket 1234 for Alice. In steps 1
through 3 of {{protocol-overview}}, AgentApp obtains an access token
and calls ToolGateway. In steps 4 through 6, ToolGateway obtains its
own access token to call the issue tracker.
{{agentapp-requests-a-root-id-jag-from-the-idp}} through
{{toolgateway-redeems-the-onward-id-jag-at-trackerras}} show these steps
in order.

Each token endpoint returns its result in `access_token`. For an
ID-JAG or a continuation assertion, `token_type` is `N_A`. Only the
access token from step 6 authorizes the issue tracker API call.

### AgentApp requests a root ID-JAG from the IdP {#agentapp-requests-a-root-id-jag-from-the-idp}

AgentApp holds a refresh token the IdP issued under Alice's OAuth
grant. The IdP supports refresh tokens in Token Exchange and can
anchor a chain to that grant ({{chain-anchor}}).

AgentApp presents the refresh token as `subject_token` and requests
`tools.invoke` for ToolGateway (`resource`) at GatewayRAS (`audience`)
({{root-exchange-request}}). It authenticates with a JWT client assertion.

~~~
POST /token HTTP/1.1
Host: idp.example
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange
&requested_token_type=
  urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aid-jag
&subject_token=<agent-app-refresh-token>
&subject_token_type=
  urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Arefresh_token
&audience=https%3A%2F%2Fras.gateway.example%2F
&resource=https%3A%2F%2Fgateway.example%2F
&scope=tools.invoke
&client_assertion_type=
  urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer
&client_assertion=<agent-app-client-jwt-for-idp>
~~~

The IdP validates the refresh token, authorizes the request, and
anchors the chain to Alice's grant. The chain can continue after Alice
logs out, but it ends if the grant is revoked. The chain permits
ToolGateway to read tickets but not to update them
({{chain-authorization}}). The IdP records the root hop (H0) and
returns the root ID-JAG.

~~~
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<gateway-id-jag>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:id-jag",
  "token_type": "N_A",
  "expires_in": 300
}
~~~

The decoded root ID-JAG carries the handle for H0 in
`identity_continuation_handle`.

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

### AgentApp redeems the root ID-JAG at GatewayRAS {#agentapp-redeems-the-root-id-jag-at-gatewayras}

AgentApp checks that `issued_token_type` matches the requested ID-JAG
type. It passes the `access_token` value from the IdP unchanged in
`assertion`. The separate `client_assertion` authenticates AgentApp.

AgentApp sent no DPoP proof to the IdP. The root ID-JAG has no `cnf`
claim, so AgentApp uses `jwt-bearer`. It sends a DPoP proof to
GatewayRAS to request a key-bound access token
({{id-jag-processing-at-the-ras}}).

~~~
POST /token HTTP/1.1
Host: ras.gateway.example
Content-Type: application/x-www-form-urlencoded
DPoP: <agent-app-proof-for-gatewayras>

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Ajwt-bearer
&assertion=<gateway-id-jag>
&client_assertion_type=
  urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer
&client_assertion=<agent-app-client-jwt-for-gatewayras>
~~~

GatewayRAS authenticates AgentApp as `agent-app` and validates the
root ID-JAG. It permits continuation, so it binds the handle for H0, the
ID-JAG's issuer, and its `tenant` to the authorization. It issues a
DPoP-bound access token for ToolGateway.

~~~
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<gateway-access-token>",
  "token_type": "DPoP",
  "expires_in": 600,
  "scope": "tools.invoke"
}
~~~

In this example, GatewayRAS includes the handle for H0 in the access
token. The decoded token also identifies AgentApp's DPoP key in
`cnf.jkt`.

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

### AgentApp calls ToolGateway {#example-agentapp-calls-toolgateway}

AgentApp presents the gateway access token with a fresh DPoP proof
signed with the key it used at GatewayRAS. ToolGateway receives
neither the refresh token nor the root ID-JAG. The following excerpt
shows the request headers.

~~~
POST /mcp HTTP/1.1
Host: gateway.example
Authorization: DPoP <gateway-access-token>
DPoP: <agent-app-proof>
~~~

ToolGateway validates the call before checking its cache.

* It verifies the JWT access token's signature, issuer, audience, and
  expiration and checks that `tools.invoke` permits the call.
* It verifies AgentApp's DPoP proof for this request, including the
  access token hash (`ath`) and the binding to AgentApp's key
  (Section 7 of {{RFC9449}}).

If validation fails, ToolGateway rejects the call. Here the call
is valid and ToolGateway has no cached tracker token it can reuse
({{access-token-reuse}}).

### ToolGateway requests an assertion from GatewayRAS {#toolgateway-requests-an-assertion-from-gatewayras}

ToolGateway now makes three token requests with its own credentials and
DPoP key. It authenticates to each server with a JWT client assertion
addressed to that server. The `sub` claim of the client assertion is
ToolGateway's client identifier there (Section 3 of {{RFC7523}}).

| Server | ToolGateway's client identifier |
|:-------|:--------------------------------|
| GatewayRAS | `gateway-local-42` |
| IdP | `idp-gateway-83` |
| TrackerRAS | `tracker-gw-27` |

ToolGateway signs a fresh DPoP proof with the same key for each token
request and each issue tracker API call ({{RFC9449}}). It would use its
own key even if the incoming token were a bearer token
({{sender-constraint-and-proof-of-possession}}).

GatewayRAS also acts as the CAI. ToolGateway sends the incoming access
token as `subject_token` to the `token_endpoint` in GatewayRAS metadata
({{issuance-by-token-exchange}}). It never sends that token to the IdP or
issue tracker. It sends neither AgentApp's proof nor a separate handle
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

GatewayRAS has registered ToolGateway as the operator of
`https://gateway.example/`, the access token's audience. It checks that
the authorization is active and bound to H0 ({{issuance-checks}}). A
refreshed token for the same authorization would also qualify. A token
from an authorization code grant at GatewayRAS would not.

In the assertion, GatewayRAS sets `act.iss` to `https://gateway.example/`
and `act.sub` to `tool-gateway`. It binds the assertion to ToolGateway's
key. See {{claims}} for the decoded assertion.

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

Before sending the assertion or its credentials to the IdP's
`token_endpoint`, ToolGateway makes the following checks in order and
stops at the first failure ({{cai-successful-response}},
{{validating-the-idp-issuer-identifier}}).

1. Check that `issued_token_type` is present and matches
   `requested_token_type`. ToolGateway need not decode the assertion.
2. Before retrieving authorization server metadata, verify that
   `identity_continuation_authorization_server` identifies an IdP
   trusted for continuation from GatewayRAS. ToolGateway is configured to
   trust `https://idp.example/`.
3. Retrieve the metadata. Verify that `issuer` exactly matches the
   returned identifier and confirm support for continuation. Here
   `identity_continuation_supported` is `true` ({{idp-metadata}}).

### ToolGateway requests an onward ID-JAG from the IdP {#toolgateway-requests-an-onward-id-jag-from-the-idp}

ToolGateway presents the continuation assertion as `subject_token`.
GatewayRAS returned it in the `access_token` field in
{{toolgateway-requests-an-assertion-from-gatewayras}}. ToolGateway
requests `tickets.read` for the issue tracker API (`resource`) at
TrackerRAS (`audience`). It signs a fresh proof with the key it used at
GatewayRAS ({{continuation-request}}).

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

The IdP verifies the assertion, ToolGateway's identity and key, and
the requested access ({{request-validation}}). It uses the following
configuration.

* For `tenant-123`, the IdP trusts GatewayRAS as the CAI for
  GatewayRAS's own hops. It permits GatewayRAS's pairing with
  ToolGateway's identity authority, `https://gateway.example/`
  ({{cai-trust-configuration}}).
* From ToolGateway's registration, the IdP independently maps
  `idp-gateway-83` to the pair (`https://gateway.example/`,
  `tool-gateway`) and verifies that it matches `act`
  ({{client-to-actor-mapping}}). The registration covers all tenants. See
  {{client-registration-and-provisioning}} for tenant-specific registrations.
* The IdP trusts TrackerRAS as a target and knows that it supports
  `jwt-dpop` ({{authorization-of-the-continuation}}). It maps ToolGateway to
  `tracker-gw-27` there.

The chain and current policy permit `tickets.read`. The IdP records a
child hop (H1) and returns the onward ID-JAG. It carries a new handle for
H1, names ToolGateway in `act`, and is bound to ToolGateway's key in
`cnf`. See {{example-id-jag}} for the decoded ID-JAG.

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

ToolGateway stops if `issued_token_type` is missing or differs from
the requested ID-JAG type. The IdP omits `scope` because it granted
`tickets.read` as requested ({{idp-successful-response}}). For a partial
grant, see {{partial-grant}}.

### ToolGateway redeems the onward ID-JAG at TrackerRAS {#toolgateway-redeems-the-onward-id-jag-at-trackerras}

Before contacting TrackerRAS, ToolGateway checks that the onward ID-JAG's
`cnf.jkt` matches the thumbprint of its DPoP key. It stops if the
claim is missing or different ({{id-jag-redemption-at-the-target-ras}}).

ToolGateway uses the `jwt-dpop` grant. It passes the `access_token`
value from the IdP unchanged in `assertion`. The separate
`client_assertion` authenticates ToolGateway.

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

If TrackerRAS returns `use_dpop_nonce`, ToolGateway retries with the same
ID-JAG, fresh client authentication, and a fresh proof containing the
nonce. It uses that nonce only at TrackerRAS (Section 9 of {{RFC9449}}).

TrackerRAS verifies the DPoP proof against the ID-JAG's `cnf` claim
and checks that `client_id` identifies the authenticated client,
`tracker-gw-27`. It ignores the handle and issues a DPoP-bound access
token.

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

TrackerRAS can narrow access, so ToolGateway checks that the token
covers the API and grants `tickets.read`. TrackerRAS can also issue
a bearer token because it does not implement continuation
({{id-jag-redemption-at-the-target-ras}}). If ToolGateway requires DPoP
protection, it discards a bearer token response (Section 5 of
{{RFC9449}}).

Here `token_type` is `DPoP`. ToolGateway signs a fresh proof for the
GET request with `ath` set to the hash of the tracker access token
(Section 7 of {{RFC9449}}).

~~~
GET /tickets/1234 HTTP/1.1
Host: api.tracker.example
Authorization: DPoP <tracker-access-token>
DPoP: <gateway-proof-for-tracker-api>
~~~

ToolGateway returns the ticket to AgentApp, which summarizes it for
Alice. If AgentApp makes another call with the same gateway access token,
ToolGateway can reuse the tracker token under the conditions in
{{access-token-reuse}}.

### Partial Grant {#partial-grant}

AgentApp then asks ToolGateway to close the ticket. The cached tracker
token does not cover the update, so ToolGateway obtains a fresh
assertion. It requests `tickets.read tickets.write` and authorization
details for the update. The chain permits only read access
({{agentapp-requests-a-root-id-jag-from-the-idp}}). The IdP returns the
following response.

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

The ID-JAG grants `tickets.read` and can omit `authorization_details`
({{idp-successful-response}}). Closing the ticket requires `tickets.write`.
ToolGateway skips redemption and does not retry. Issuing the ID-JAG added
a hop even though ToolGateway did not redeem it.

The incoming token still authorizes the call to ToolGateway. ToolGateway
therefore reports the missing permission as the result of the operation,
not as insufficient scope for the gateway. A broader gateway scope would
not change the chain authorization.

See {{handling-errors-and-lost-responses}} for other errors and lost responses.

## Forwarded Request with a Separate CAI {#forwarded-request-with-a-separate-cai}

ToolGateway forwards the request for ticket 1234 to TicketWorker.
TicketWorker uses its own credentials and DPoP key. It first presents
a Transaction Token to its configured CAI. The IdP trusts this separate
Gateway CAI for GatewayRAS in `tenant-123`. TicketWorker then exchanges
the assertion and redeems the ID-JAG as in
{{toolgateway-requests-an-onward-id-jag-from-the-idp}} and
{{toolgateway-redeems-the-onward-id-jag-at-trackerras}}.

### ToolGateway forwards the request {#toolgateway-forwards-the-request}

GatewayRAS stores the H0 binding locally and omits the handle from
the access token. ToolGateway validates AgentApp's call
({{example-agentapp-calls-toolgateway}}) and requests a Transaction Token (TT)
from the Gateway Transaction Token Service (TTS).

~~~
ToolGateway         Gateway TTS         GatewayRAS       TicketWorker
     |                   |                   |                |
     |---access token--->|                   |                |
     |                   |--resolve token--->|                |
     |                   |<--bound handle H0-|                |
     |<----TT with H0----|                   |                |
     |----------------request + TT with H0------------------->|
~~~

The TTS records the authorization the TT represents and TicketWorker's
assignment to the request. These selected claims show a local encoding
of the handle. This specification defines no carrier schema
({{authorization-evidence}}).

~~~ json
{
  "req_wl": "tool-gateway",
  "tctx": {
    "identity_continuation": {
      "iss": "https://idp.example/",
      "tenant": "tenant-123",
      "handle": "kW4uJ8pTe2NxA6rQvD1zYs"
    }
  }
}
~~~

### Continuation Assertion Request to the Gateway CAI {#continuation-assertion-request-to-the-gateway-cai}

TicketWorker presents the Transaction Token as `subject_token`.
It never receives AgentApp's access token.

~~~
POST /token HTTP/1.1
Host: cai.gateway.example
Content-Type: application/x-www-form-urlencoded
DPoP: <ticket-worker-proof-for-cai>

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange
&requested_token_type=
  urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aidentity-continuation
&subject_token=<gateway-transaction-token>
&subject_token_type=
  urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Atxn_token
&client_assertion_type=
  urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer
&client_assertion=<ticket-worker-client-jwt-for-cai>
~~~

The Gateway CAI validates the Transaction Token and checks two sources.

* It verifies TicketWorker's assignment in the TTS record. The
  `req_wl` claim identifies only the requester, ToolGateway
  ({{issuance-checks}}).
* It confirms with GatewayRAS that the authorization is active,
  the handle matches its H0 binding, and `https://idp.example/` issued
  the root ID-JAG ({{evidence-sources-for-a-separate-cai}}).

The CAI binds the assertion to TicketWorker's key. The assertion names
`https://cai.gateway.example/` in `iss` and TicketWorker in `act`.

TicketWorker checks the response
({{toolgateway-requests-an-assertion-from-gatewayras}}) and requests
`tickets.read` ({{toolgateway-requests-an-onward-id-jag-from-the-idp}}).
The IdP verifies that it trusts the CAI for H0's tenant and RAS
({{request-validation}}) and issues the onward ID-JAG for TrackerRAS.

### Continuation to the File Service {#continuation-to-the-file-service}

In this example, TrackerRAS permits continuation. The chain allows the
issue tracker API (TrackerAPI) to fetch the ticket's attachment.

1. TicketWorker redeems the ID-JAG at TrackerRAS, which binds H1 and
   issues a DPoP-bound access token ({{id-jag-processing-at-the-ras}}).
   TicketWorker calls TrackerAPI with that token and a fresh DPoP proof.
2. TrackerAPI validates the call and exchanges the incoming access
   token for an assertion at TrackerRAS, which acts as the CAI.
   TrackerAPI uses its own credentials and DPoP key.
3. TrackerAPI exchanges the assertion at the IdP for a `files.read`
   ID-JAG addressed to FilesRAS. The IdP records a child of H1.

The root ID-JAG has no `act`. The ID-JAG for H1 names only TicketWorker.
The new ID-JAG names TrackerAPI and nests H1's `act` unchanged
({{actor-and-client-identifier}}).

~~~ json
{
  "act": {
    "iss": "https://tracker.example/",
    "sub": "tracker-api",
    "act": {
      "iss": "https://gateway.example/",
      "sub": "ticket-worker"
    }
  }
}
~~~

FilesRAS accepts nested actors, so TrackerAPI can redeem the ID-JAG
and fetch the attachment. A server that applies the OAuth Actor Profile
for Delegation and refuses pre-chained assertions returns `invalid_grant`
at redemption even if it supports `jwt-dpop` (Section 4.2 of
{{I-D.ietf-oauth-actor-profile}}).

## Scheduled Ticket Summary {#scheduled-ticket-summary}

Alice asks AgentApp to summarize ticket 1234 every morning. Each run
starts from a durable task authorization at GatewayRAS
({{authorization-evidence}}).

### Task Creation {#task-creation}

AgentApp exchanges its refresh token for a new root ID-JAG
({{agentapp-requests-a-root-id-jag-from-the-idp}}), redeems it at GatewayRAS
({{agentapp-redeems-the-root-id-jag-at-gatewayras}}), and uses the
access token to create `task-123` at ToolGateway. TicketWorker receives
no credential from Alice's grant.

* The IdP anchors the chain to Alice's OAuth grant and limits it to
  `tickets.read` at TrackerRAS. Logout leaves the chain active.
  Revoking the grant ends it ({{chain-anchor}}).
* GatewayRAS binds H0 at redemption. It keeps a durable task
  authorization bound to H0, with its own status and expiry, and
  records the assignment to TicketWorker. Disabling the task stops
  assertion issuance even while the chain is active
  ({{issuance-checks}}).

### Scheduled Run {#scheduled-run}

1. The scheduler sends TicketWorker only `task-123` in an
   authenticated trigger.
2. TicketWorker authenticates to the Gateway Transaction Token Service
   (TTS), proves possession of its key, and names the task.
3. The TTS checks that the task is active and assigned to TicketWorker.
   It reads H0 from task state and issues a fresh Transaction Token.
   It records the task authorization the token represents and
   TicketWorker's assignment.
4. TicketWorker exchanges the token for a fresh assertion
   ({{continuation-assertion-request-to-the-gateway-cai}}). The CAI
   checks the assignment in the TTS record and confirms with GatewayRAS
   that the task authorization is active and bound to H0.
5. TicketWorker obtains and redeems a `tickets.read` ID-JAG and reads
   the ticket. It cannot reuse a tracker token from a previous run
   ({{access-token-reuse}}).

Each new ID-JAG adds a child of H0. At the hop-count limit, further
runs need another eligible chain unless policy changes
({{exceeded-limits}}).

### A Target Outside the Chain Authorization {#a-target-outside-the-chain-authorization}

Before reaching the limit, TicketWorker tries to add the ticket's
attachment to a summary. It uses a fresh assertion to request
`files.read` at FilesRAS. The IdP trusts FilesRAS, which
supports `jwt-dpop`. Tenant policy permits the request, but this chain
excludes FilesRAS ({{authorization-of-the-continuation}}).

~~~
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "access_denied"
}
~~~

TicketWorker omits the attachment from the summary. The denial leaves
access to the ticket unchanged.

# Open Items for Working Group Discussion {#open-items-for-working-group-discussion}

\[\[ To be removed before publication as an RFC ]]

The authors seek feedback on the following questions.

## Questions for Adoption {#questions-for-adoption}

1. What evidence should the IdP accept? The CAI
   attests to acceptance, permission to continue, and the workload's
   association with the authorization ({{issuance-checks}}). The IdP
   cannot independently detect a false attestation
   ({{compromise-of-a-ras-or-cai}}). Other approaches may suit different
   deployments.

   * Direct Token Exchange avoids a separate assertion when the IdP
     already has enough evidence to authorize the workload.
   * A credential bound to an intended recipient avoids a separate
     issuance request when the recipient, or a class of recipients, is
     known in advance. The credential alone does not show that the RAS
     accepted the ID-JAG.
   * Offline attenuation narrows an existing credential without
     contacting the IdP. It suits targets that accept the existing issuer
     and subject identifier.

   Is the trust model sufficient, or could one of these approaches
   establish the same facts? If independent confirmation is needed, who
   could supply it? See
   [#41](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/41).

2. Which actor should the next service authorize? The
   workload that presents the assertion becomes the current actor
   ({{actor-and-client-identifier}}). In
   {{gateway-with-a-co-located-ras-and-cai}}, the root ID-JAG has no
   `act`, so the onward ID-JAG identifies ToolGateway and not AgentApp.
   When would a target need to authorize the root client or an earlier
   actor, and identify the gateway separately? See
   [#138](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/138).

3. What should the root exchange fix? The chain authorization determines
   the permitted actors, targets, and access, or leaves each of them to
   current policy ({{chain-authorization}}).

   * Should a policy change be able to expand an active chain?
   * Should the root client be able to require or prevent continuation?
   * Should the IdP be able to apply different restrictions to RAS
     authorizations that share a hop?

   See
   [#106](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/106)
   and [#255](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/255).

4. Is the state and availability required of the IdP acceptable? The
   IdP keeps state for each chain and has to be available for every new
   grant ({{chain-authorization-and-lifetime}}). Could it keep less
   state and still enforce limits, single use, and revocation? See
   [#256](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/256).

## Questions for Technical Review {#questions-for-technical-review}

* Access token binding. Should a RAS permit continuation from a bearer
  access token ({{sender-constraint-and-proof-of-possession}})? When
  accepting a DPoP-bound ID-JAG, should it also be able to issue a
  certificate-bound access token {{RFC8705}}? See
  [#110](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/110)
  and
  [#139](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/139).

* DPoP-bound JWT grant. Should redemption of an onward ID-JAG
  ({{id-jag-redemption-at-the-target-ras}}) depend on the grant type defined in
  {{I-D.parecki-oauth-jwt-dpop-grant}}, an individual draft?

* Withdrawal at a RAS. After a RAS withdraws an authorization or its
  handle binding, how soon must the CAI stop issuing assertions
  ({{chain-termination-and-revocation}})? See
  [#107](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/107).

* Continuation limits. Each new ID-JAG issued for a recurring task uses a
  hop, so the task can exhaust its chain ({{continuation-limits}}).

  * Should limits treat such tasks differently, for example by bounding
    the age of the hop being continued?
  * Should this specification define how limits are shared across chains?
  * Should the IdP identify the limit that prevented continuation?

  See
  [#142](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/142)
  and [#145](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/145).

* Idempotent retry. Should this optional feature ({{replay-prevention}})
  stay in this specification or move to one that covers other single-use
  grants? See
  [#212](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/212).

## Possible Extensions {#possible-extensions}

This specification requires a user, an accepted ID-JAG, and an IdP that
both domains trust. Possible extensions include the following.

* Continuation where no RAS has accepted an earlier ID-JAG. See
  [#144](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/144).
* Chains that begin with a workload acting for itself. See
  [#140](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/140).
* Grants other than ID-JAG. See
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

* Chains no longer share an authorization. A bound handle now means the
  RAS permits continuation.

* Aligned with ID-JAG -06 on partial grants and default resources.
  Required the IdP to verify target support for `jwt-dpop` and to
  deny new grants for disabled users.

* Separated root client authentication from delegation. Removed the
  actor-depth limit and required preservation of inherited `act` objects.

* Required authenticated assignment for forwarded work. Tightened the
  evidence requirements for a separate CAI. Prohibited
  `authorization_details` in requests to the CAI.

* Required clients to verify IdP trust before metadata retrieval,
  check `issued_token_type`, and stop redemption on detecting a missing
  or mismatched key binding.

* For assertion signatures, required support for `ES384` and `PS256` at
  the IdP and at least one of them at the CAI. Set a minimum RSA key size
  of 3072 bits.

* Simplified idempotent retry, revised error codes and precedence, and
  expanded recovery guidance. Specified DPoP proof errors at redemption.

* Reorganized the protocol by processing step and revised the examples
  and implementation guidance.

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
