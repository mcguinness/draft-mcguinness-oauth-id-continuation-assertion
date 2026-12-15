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

A service handling a request on a user's behalf may need to call another
service that does not accept the incoming access token. This document
defines the Identity Continuation Assertion, a short-lived, sender-constrained
JSON Web Token (JWT). A trusted issuer attests that a resource authorization
server accepted an earlier Identity Assertion JWT Authorization Grant
(ID-JAG) and that the service is acting under the resulting authorization,
which remains active and eligible for continuation.

The service exchanges the assertion at a common identity provider using
OAuth 2.0 Token Exchange. The identity provider checks the requested access
against the authorization established at the start of the chain and current
policy. If permitted, it issues an ID-JAG for the next service. This process
can repeat across domains, including when the user is no longer present.

--- middle

# Introduction

Alice asks an application to look up a wiki page. The application calls a
tool gateway, which chooses the wiki at run time. The access token that
lets the application call the gateway is valid only at the gateway. How
can the gateway call the wiki on Alice's behalf?

The Identity Assertion JWT Authorization Grant (ID-JAG) profile
{{I-D.ietf-oauth-identity-assertion-authz-grant}}, called the base profile
here, covers the first call. The application exchanges Alice's identity
assertion at the identity provider's authorization server (IdP) for an
ID-JAG. It redeems that grant at the gateway's resource authorization
server (RAS) for an access token.

The gateway receives the access token. It may have neither Alice's
identity assertion nor a credential the wiki accepts. If the two RASes
use pairwise subject identifiers, the gateway may not even know how the
wiki identifies Alice.

This profile lets the gateway, now acting as an OAuth client, obtain its
own ID-JAG for the wiki. Two parties make distinct decisions.

* A Continuation Assertion Issuer (CAI) checks that the gateway is handling
  a request under an authorization its RAS established by accepting the
  earlier ID-JAG. If the authorization is still active and eligible for
  continuation, the CAI can issue an **Identity Continuation Assertion**
  bound to the gateway's key. The RAS itself can act as the CAI.
* The IdP decides whether the gateway may obtain the requested wiki access.
  It authenticates the gateway, verifies possession of the key, and resolves
  Alice's subject identifier for the wiki. Both RASes trust this IdP.

The gateway is the **continuing workload**. The assertion identifies that
workload and the earlier authorization. The workload names the target and
requested permissions in its exchange with the IdP. The assertion grants
no access on its own.

## Protocol Overview {#protocol-overview}

Each ID-JAG the IdP issues in a chain represents one **hop**. An opaque
**handle** identifies that hop. In the figure, H0 identifies the root hop
and H1 identifies its child. The application is AgentApp, the gateway is
ToolGateway, and GatewayRAS also acts as the CAI. The figure marks
additions to the base profile as "new".

~~~
AgentApp     IdP       GatewayRAS    ToolGateway         WikiRAS
  |           |             |             |                 |
  | (1) exchange ID Token for ID-JAG      |                 |
  |---------->|             |             |                 |
  | ID-JAG with handle H0  [new claim]    |                 |
  |<----------|             |             |                 |
  | (2) present ID-JAG (jwt-bearer grant) |                 |
  |------------------------>|             |                 |
  | access token; RAS binds H0 to it  [new]                 |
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

1. AgentApp exchanges Alice's ID Token at the IdP for an ID-JAG addressed
   to GatewayRAS. The IdP records H0 and the authorization that governs
   the chain. It includes H0's handle in the grant.
2. AgentApp redeems the grant at GatewayRAS for an access token. GatewayRAS
   binds H0 to the authorization it establishes.
3. AgentApp calls ToolGateway with the access token.
4. ToolGateway exchanges that token at GatewayRAS for an Identity
   Continuation Assertion. GatewayRAS checks the authorization and its
   association with ToolGateway, then binds the assertion to ToolGateway's
   key.
5. ToolGateway exchanges the assertion at the IdP for an ID-JAG addressed
   to WikiRAS. It authenticates and proves possession of the same key. The
   IdP checks the requested access against the authorization recorded in
   step 1 and current policy. It issues the grant with Alice's wiki subject
   and a fresh handle for H1.
6. ToolGateway redeems the grant at WikiRAS and uses the resulting access
   token to call the wiki. WikiRAS implements only the base ID-JAG profile,
   so it ignores H1. A RAS that binds H1 as in step 2 can support another
   continuation.

Steps 4 and 5 use OAuth 2.0 Token Exchange {{RFC8693}}. The output of the
first exchange becomes the input to the second.

| In this example | Step 4 at the CAI | Step 5 at the IdP |
|---|---|---|
| `subject_token` | Incoming access token | Continuation assertion |
| Requested access | No target or scope | WikiRAS, WikiAPI, `wiki.read` |
| Result in `access_token` | Assertion for the IdP | ID-JAG for WikiRAS |

ToolGateway authenticates as a client and uses Demonstrating Proof of
Possession (DPoP) {{RFC9449}} in both exchanges. Only step 6 returns the
access token for the wiki. ToolGateway can reuse that token as described
in {{implementation}}. {{example-gateway}} shows the messages and state
for all six steps.

## Who Implements This Profile? {#access}

* **Root client and terminal RAS.** AgentApp uses the base ID-JAG exchange.
  WikiRAS needs only the base profile's support for redeeming a DPoP-bound
  ID-JAG ({{onward-id-jag}}). This profile defines no new access-token format.
* **Continuing workload.** ToolGateway makes two requests
  ({{assertion-token-exchange}}, {{request}}). It uses the CAI response to
  find the IdP ({{assertion-response}}) and handles failures as described
  in {{assertion-error-response}} and {{error-response}}.
* **Accepting RAS.** GatewayRAS binds the handle ({{ras-processing}}),
  makes it available within the domain ({{handle-propagation}}), and
  advertises support ({{metadata-ras}}).
* **CAI.** The issuer checks the workload and the accepted authorization
  before issuing the assertion ({{assertion-issuance}}). A separate issuer
  needs access to the RAS's evidence ({{separate-cai}}).
* **IdP.** The IdP establishes the chain ({{root-establishment}}), evaluates
  each continuation ({{token-exchange}}), and enforces the chain's lifetime
  and limits ({{lifecycle}}). {{metadata}} covers discovery and trust.

This extension to ID-JAG complements OAuth Identity Chaining
{{I-D.ietf-oauth-identity-chaining}}. It applies when the next service
trusts the same IdP, even if the path is unknown in advance, as at a
Model Context Protocol (MCP) gateway. {{decision-rule}} discusses when a
service can instead narrow a credential within a domain.

# Conventions and Definitions {#terms}

{::boilerplate bcp14-tagged}

## Participants and Trust

Workload:
: A service that handles a request or scheduled task on a user's behalf
  and may call another service to complete it.

Identity provider authorization server (IdP):
: The authority that authenticates the user, resolves the user's subject
  identifier for each target RAS, and issues ID-JAGs.

Resource Authorization Server (RAS):
: An authorization server that trusts the IdP for subject resolution and
  issues access tokens for its protected resources. The base profile calls
  this role the authorization server (AS).

Continuation Assertion Issuer (CAI):
: An issuer the IdP trusts to attest to hops accepted by a particular RAS
  for a particular tenant ({{issuer-trust}}).

Current actor:
: The workload presenting the assertion to the IdP. Its canonical identity
  is the (`iss`, `sub`) pair to which the IdP maps the authenticated client
  ({{client-identity}}).

Pairwise subject:
: A subject identifier specific to a RAS or group of RASes. The same user
  can have different identifiers at different audiences.

Tenant:
: The administrative boundary for the chain and CAI trust. The deployment
  determines the tenant from authenticated material ({{issuer-trust}}).

Trust domain:
: A boundary within which workloads can be authenticated directly, as in
  Workload Identity in Multi System Environments (WIMSE)
  {{I-D.ietf-wimse-arch}}.
  Its identifier is deployment-specific.

## Grants, Assertions, and Chains

ID-JAG:
: An Identity Assertion JWT Authorization Grant issued for a target RAS
  under the base profile {{I-D.ietf-oauth-identity-assertion-authz-grant}}.

Identity Continuation Assertion:
: A short-lived, sender-constrained JWT {{RFC7519}} that a workload
  obtains from a CAI and presents to the IdP as a Token Exchange
  `subject_token` ({{assertion}}).

Hop:
: The IdP's record of one ID-JAG in a chain. Each hop except the root has
  an immutable parent. A hop from which no workload continues is terminal.

Continuation handle:
: An opaque, unguessable reference to a hop. An ID-JAG carrying the
  `identity_continuation_handle` claim is **continuation-capable**
  ({{chain-id}}).

Chain:
: The tree of hops descending from one root, including the root itself.
  The path from a hop back to the root is its hop lineage.

Chain authorization:
: The tenant's authorization decision recorded at the root exchange. It
  bounds which actors may continue and what access they may obtain,
  subject to current policy ({{chain-authorization}}).

Durable chain:
: A chain anchored to a refresh token's OAuth grant. It can outlive the
  user's session ({{lifecycle-anchors}}).

Actor-lineage depth:
: The number of actors along a branch after merging consecutive identical
  actors and before limiting disclosure in `act` ({{onward-id-jag}}).
  Tenant policy bounds this depth per branch ({{lifecycle-limits}}).

# Establishing and Accepting a Hop {#root-establishment}

In steps 1 through 3 of {{protocol-overview}}, AgentApp obtains access
to ToolGateway. The IdP starts a chain when it issues the root grant.
The RAS binds the handle when the client redeems that grant. The same
RAS processing applies at every subsequent hop ({{ras-processing}}).

## Root Exchange {#root-request}

The client uses the base ID-JAG exchange. It presents a subject token
supported by the base profile, such as an ID Token, SAML assertion, or
refresh token. No request parameter asks the IdP to start a chain.
{{example-gateway-root}} shows the request and resulting grant.

Processing an `actor_token` on the root exchange is outside the scope of
both this document and the base profile
({{I-D.ietf-oauth-identity-assertion-authz-grant}}, Section 4.3.3).

### Root Actor {#root-actor}

The IdP identifies the root actor from the authenticated OAuth client
({{client-identity}}). The base profile recommends a confidential client
for this exchange.

This document places no proof-of-possession requirement on the root exchange.
The root client's obligations are those of the base profile, and sender
constraint becomes a requirement for an actor that continues
({{client-identity}}).

## When the IdP Establishes a Chain {#chain-establishment}

The IdP checks tenant policy and looks for a lifecycle anchor. Policy can
restrict continuation by client, grant, or target. The root subject token
can resolve to an active IdP session or, optionally, a refresh token's
OAuth grant ({{lifecycle-anchors}}). Advertising support alone gives no
permission to establish a chain ({{metadata-idp}}).

* **Policy permits continuation and an anchor resolves.** The IdP MUST
  establish a chain and MUST include the root handle in the ID-JAG
  ({{chain-id}}).
* **Policy denies continuation.** The IdP MUST NOT establish a chain or
  include an `identity_continuation_handle`.
* **No anchor resolves.** The IdP issues any otherwise authorized ID-JAG
  without a handle, as in the base profile.

For every hop it creates, root or child, the IdP MUST record the RAS
audience it places in the ID-JAG. At each continuation it consults current
tenant configuration for the issuers trusted to attest hops at that RAS
({{issuer-trust}}).

Retrying a root exchange after a lost response MAY create a second chain.
The limits in {{lifecycle-limits}} apply across chains rooted in the same
chain authorization.

## Chain Authorization {#chain-authorization}

The IdP MUST associate each chain with the authorization under which it
was established. The IdP records the following facts at the root exchange.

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

## Continuation Handles {#chain-id}

The IdP assigns one handle to each hop. Even an ID-JAG for a terminal RAS
carries a handle because the IdP cannot know whether that RAS will support
another continuation. The handle alone grants no authority. Sharing it
allows correlation ({{privacy}}).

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
   acceptance and binding ({{hop-activation}}). RASes, Resource Servers, and
   CAIs MUST NOT modify the value. The IdP MUST use the handle only to resolve
   hop state, subject, and policy, never as authority.

## Accepting an ID-JAG at the RAS {#ras-processing}

A continuation-aware RAS implements this extension and advertises the
continuation grant profile ({{metadata-ras}}). A RAS that implements
only the base profile ignores the handle. No workload can continue from
a grant accepted by that RAS.

When a continuation-aware RAS accepts a continuation-capable ID-JAG,
it MUST perform all three steps below.

1. **Apply the base profile.** Validate the grant, authenticate the client,
   and apply local authorization policy as specified in
   {{I-D.ietf-oauth-identity-assertion-authz-grant}}. For a grant carrying
   `cnf`, verify the sender constraint using the DPoP-bound JWT grant
   ({{onward-id-jag}}).
2. **Bind the handle.** Record the `identity_continuation_handle`, the
   ID-JAG issuer, any tenant the deployment conveys, and any confirmed
   key with the resulting authorization. Record whether local policy
   permits continuation. This document defines no tenant claim.
3. **Issue the access token.** If the grant carries `cnf`, bind the token
   to that key and use `token_type` `DPoP` ({{RFC9449}}, Section 5).
   A bearer token is never valid in this case. Every onward grant carries
   `cnf`. For a root grant without `cnf`, local policy determines whether
   to bind the access token.

The following rules apply even if the client retries redemption.

* **One outcome.** The RAS MUST bind the handle and issue the access token
  as one outcome. Neither can succeed without the other.
* **One binding.** All successful redemptions of the same grant MUST resolve
  to the same hop binding. Identify the grant by its validated issuer and
  handle, qualified by tenant where the RAS records one. The same handle
  under another issuer identifies a different grant.
* **Local state.** The binding stays within the RAS's trust domain. The
  handle itself can travel in an access token or another carrier
  ({{handle-propagation}}).

### What the IdP Knows About Acceptance {#hop-activation}

The IdP and the RAS record different events for the same hop.

| Event | Recorded by | What the record establishes |
|---|---|---|
| Issuance | IdP | The IdP issued the ID-JAG for this RAS. |
| Acceptance | RAS | The RAS accepted the grant and bound its handle. |

Issuance alone cannot establish acceptance. The IdP learns of acceptance
from a trusted CAI's signed assertion. It keeps no synchronized copy of the
RAS's acceptance state. The assertion needs no separate acceptance claim.

If the RAS rejects a grant, an honest CAI has no acceptance to attest
({{security-topology}}). Even with an attestation, the IdP checks the
hop, its ancestors, and the proposed access ({{validation}}).

# Obtaining an Assertion from the CAI {#assertion-issuance}

In step 4 of {{protocol-overview}}, ToolGateway needs evidence that it
can present to the IdP. It authenticates to GatewayRAS as a client and
presents the access token it received as a resource server. The target
wiki plays no part in this exchange.

The CAI attests to three facts about its domain.

* The RAS accepted the ID-JAG.
* The resulting authorization remains active and eligible for continuation.
* The authenticated workload received or was assigned the request that
  the RAS authorized.

The IdP decides what access the workload can obtain ({{token-exchange}}).

## Request to the CAI {#assertion-token-exchange}

A CAI that is an OAuth authorization server, including a RAS acting as its
own CAI, MAY issue assertions at its token endpoint using Token Exchange
{{RFC8693}} as specified here. Such a RAS SHOULD support this method.
Other issuance methods are deployment-specific.

When the RAS acts as CAI, the workload can discover the token endpoint
in the RAS's metadata ({{metadata-ras}}). The deployment configures a
separate CAI within the trust domain.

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

The `audience`, `resource`, `scope`, `actor_token`, and `actor_token_type`
parameters MUST NOT be included: targets and scope are chosen at the IdP
exchange ({{assertion-claims}}), and the authenticated client is the actor
named in `act`.

The access token in {{example-gateway-ica}} and the Transaction Token in
{{example-ica}} illustrate the two choices for `subject_token`.

## Authenticating the Workload at the CAI {#assertion-client-auth}

The client MUST authenticate to the CAI's token endpoint ({{RFC6749}}, Section
2.3). The client MUST include in the request a DPoP proof {{RFC9449}} of the
client's own key. The CAI MUST verify that proof and bind the assertion to the
proven key in `cnf`. The CAI's verification is defense in depth: the actor
proves possession of that key again to the IdP at the continuation exchange,
which is the security boundary for continuation ({{client-identity}}).

The CAI MUST issue only for an actor it is authoritative to associate with the
RAS-accepted authorization, typically one in the RAS's trust domain; actor
authentication is deployment-specific.

## How the CAI Finds the Hop {#handle-propagation}

Each call includes a credential or context that identifies exactly one
RAS-bound authorization. The CAI MUST use the handle bound to that
authorization. It can read RAS state directly or receive a carrier derived
from it. The requester can choose a credential but cannot supply or change
its handle separately. Selecting by session or subject alone could attach
the wrong authorization to the call.

When the RAS also acts as CAI, it reads the handle from its authorization
state. It may also include the handle in its access token
({{example-gateway}}). A separate CAI receives the handle through a carrier
derived from the RAS binding ({{ras-processing}}). A Transaction Token
{{I-D.ietf-oauth-transaction-tokens}} is one such carrier, an optional
intra-domain choice and not a dependency of this profile. The carrier is
accepted only within that trust domain ({{assertion-issuance}}).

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

The CAI checks that its evidence of acceptance is fresh for every carrier
({{assertion-preconditions}}).

A Resource Server has no obligations under this document. A carrier SHOULD NOT
expose the handle to a party with no role in continuation. Deployments keep
this non-secret but security-sensitive correlation state ({{chain-id}}) out
of logs, traces, and responses.

## CAI Validation {#assertion-preconditions}

### Checking the Subject Token

The CAI MUST verify that the `subject_token` matches the declared
`subject_token_type` and meets one of the following conditions.

* **Access token.** The accepting RAS issued the token, and the CAI
  attests hops for that RAS. The token is unexpired and valid for a
  resource the authenticated client operates, as determined from the
  CAI's client registration or configuration ({{RFC8693}}, Section 2.3).
* **Transaction Token.** The token is valid for the CAI's trust domain
  under {{I-D.ietf-oauth-transaction-tokens}}, Section 12.2. It has the
  specified `typ` header and issuer and carries the hop's handle as
  chain context.

The CAI rejects any other token type, including an ID-JAG or an Identity
Continuation Assertion ({{assertion-error-response}}). It uses the token
to identify the authorization. It does not copy the user subject into the
assertion.

### Checking the Workload and Authorization

For either token type, the CAI MUST authenticate the actor and issue an
assertion only after establishing all five facts below.

1. **Handle integrity.** The handle arrived over an authenticated,
   confidential, integrity-protected channel or through equivalent
   authenticated state. The authenticated request and integrity protection
   of the subject token establish this.
2. **Key possession.** The actor proved control of the key that the CAI
   places in `cnf` ({{assertion-client-auth}}).
3. **Actor identity.** The assertion's `act` names the authenticated actor.
   If a credential reached the actor through offline attenuation, the CAI
   validates the attenuated credential it received, whether the subject
   token or the carrier that conveyed it ({{decision-rule}}).
4. **Association with the request.** The handle matches the authorization
   bound to the presented token or carrier. The actor is a party to whom
   that context was issued or forwarded ({{handle-propagation}}).
5. **Continuing eligibility.** The CAI confirms under the RAS's own rules
   that the authorization remains active and its binding still records
   eligibility for continuation. It either rechecks RAS authorization
   state or, when the authorization itself is a self-contained short-lived
   token issued by the RAS, verifies that token's validity.

### Checking Freshness

A live recheck SHOULD be used where the tenant requires withdrawal of a hop's
authorization to stop fresh assertions before the RAS's token would expire.
With self-contained evidence, the CAI stops issuing when that token expires,
as for any OAuth access token. Where the evidence is a self-contained token,
the assertion's `exp` SHOULD NOT exceed that token's expiry, so that an
assertion is not presentable after the evidence that supported it has lapsed
({{lifecycle-ending}}).

A domain may add its own conditions for issuing, for example limiting which of
its workloads may obtain assertions, but such conditions narrow issuance only.
Target or purpose hints can narrow CAI issuance, but neither they nor
propagated context expand the authority the IdP may issue ({{validation}}).

### Evidence for a Separate CAI {#separate-cai}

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
activity, not continuation eligibility ({{RFC7662}}, Section 2.2). A separate
CAI relying on introspection therefore obtains the eligibility and the
originating IdP and tenant from deployment-defined evidence or configuration,
as required above.

With a Transaction Token, the handle arrives through the carrier of
{{handle-propagation}}. Validating that token alone does not establish RAS
acceptance or eligibility for continuation.

The IdP checks tenant configuration to determine whether it trusts this
CAI to attest hops for the accepting RAS ({{issuer-trust}}).

## Successful CAI Response {#assertion-response}

The CAI returns a Token Exchange response ({{RFC8693}}, Section 2.2.1).
The `access_token` field carries the signed assertion. The `token_type`
value `N_A` indicates that the assertion cannot be used as an access token.
The `issued_token_type` is
`urn:ietf:params:oauth:token-type:identity-continuation`, and `expires_in`
gives the assertion's lifetime.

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

The CAI MUST NOT include a `refresh_token` in the response, which would let a
client obtain further assertions without presenting a token or passing the
acceptance check.

## CAI Errors {#assertion-error-response}

The CAI returns errors under {{RFC6749}}, Section 5.2, and {{RFC8693}},
Section 2.2.2.

* `invalid_request` applies to a prohibited parameter or an invalid or
  unacceptable subject token. Examples include an unknown, expired, or
  revoked token, a type mismatch, a token for a resource the client does
  not operate, a missing handle binding, or a binding that does not record
  eligibility for continuation.
* `unauthorized_client` applies when the client lacks permission to use
  this grant type.
* `invalid_dpop_proof` applies when the proof fails ({{RFC9449}}).

DPoP nonce processing and the `use_dpop_nonce` error apply unchanged from
{{RFC9449}}.

## Identity Continuation Assertion Format {#assertion}

The CAI signs the assertion for the IdP. The workload can forward the
compact JWT without decoding it ({{assertion-response}}). A decoded example
appears in {{example-gateway-ica}}.

The CAI MUST set the assertion's `aud` to the IdP recorded in the hop's RAS
binding ({{ras-processing}}). The CAI MUST NOT accept an IdP audience
supplied by the requester.

### Token Type and Media Type {#names}

The Identity Continuation Assertion has token type
`urn:ietf:params:oauth:token-type:identity-continuation` and media type
`application/oauth-identity-continuation+jwt` ({{iana}}). It is a JWT
{{RFC7519}} in JWS Compact Serialization.

The CAI MUST set the JOSE `typ` header to `oauth-identity-continuation+jwt`.
The CAI MUST sign the assertion with an asymmetric algorithm the IdP accepts
({{security-alg}}). The assertion MUST NOT be encrypted (JWE) or use nested
signing.

### Claims {#assertion-claims}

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
  the current actor proves. `cnf` MUST contain exactly one confirmation
  method: `jkt`, the JWK SHA-256 thumbprint {{RFC7638}} of the DPoP key
  {{RFC9449}} ({{security-pop}}).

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

# Exchanging the Assertion at the IdP {#token-exchange}

In step 5 of {{protocol-overview}}, ToolGateway specifies the wiki as
the target. It sends the assertion to the IdP identified in the CAI
response and requests an ID-JAG addressed to WikiRAS. ToolGateway needs
a client registration or a resolvable client identity at WikiRAS
({{onward-id-jag}}).

## Request to the IdP {#request}

The workload uses OAuth 2.0 Token Exchange {{RFC8693}}. Three parts of the
request establish different facts ({{example-gateway-continue}}).

* The Identity Continuation Assertion in `subject_token` identifies the
  accepted hop and the actor the CAI associates with it.
* Client authentication identifies the workload to the IdP. For example,
  the workload can authenticate with a separate `client_assertion`.
* The DPoP proof shows that the workload controls the key in the
  continuation assertion's `cnf` claim.

The workload names the target RAS in `audience` and can request specific
resources, scopes, and authorization details {{RFC9396}}. These parameters
travel in the request. The CAI leaves them out of the assertion.

The request parameters follow {{RFC8693}}, Section 2.1, with the following
constraints.

* Exactly one `grant_type` with value
  `urn:ietf:params:oauth:grant-type:token-exchange`.
* Exactly one `subject_token` and one `subject_token_type`. The type is
  `urn:ietf:params:oauth:token-type:identity-continuation`.
* Exactly one `requested_token_type` with value
  `urn:ietf:params:oauth:token-type:id-jag`.
* Exactly one `audience`.
* The `resource`, `scope`, and `authorization_details` parameters are
  OPTIONAL. Each of the last two can appear at most once. The IdP treats
  multiple `resource` values as an order-independent set ({{RFC8707}}).
* The request omits `actor_token` and `actor_token_type`. The authenticated
  client is the actor ({{client-identity}}).

## Authenticating the Workload at the IdP {#client-identity}

### Mapping the Client to an Actor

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
root actor; this profile adds no proof-of-possession requirement to the root
exchange ({{root-establishment}}). On a continuation exchange ({{request}}),
the IdP MUST also match the canonical actor identity to the assertion's `act`.

The IdP MUST compare the actor `iss` and `sub` as case-sensitive strings with
no transformation or canonicalization ({{RFC7519}}): the assertion's `act` is
compared with the canonical actor identity, and identities in different tenants
never compare equal.

### Binding the Grant to the Key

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

## IdP Validation {#validation}

The IdP uses the assertion's (`iss`, `jti`) pair to detect reuse
({{validation-replay}}). If it offers idempotent retry and the pair
matches an ISSUED reservation, the IdP applies the recovery rules
in {{idempotent-retry}}.

For a first presentation the IdP MUST reject the request unless all seven
checks below succeed. {{error-response}} specifies which error to return
if more than one check fails.

1. **Request parameters.** The values and number of occurrences match
   {{request}}. The request contains neither `actor_token` nor
   `actor_token_type`.

2. **Assertion well-formedness.**
   * The assertion is a JWT in JWS Compact Serialization. Its JOSE `typ`
     is `oauth-identity-continuation+jwt`. Encrypted and nested JWTs fail
     this check ({{names}}).
   * Each required claim in {{assertion-claims}} appears exactly once.
     No prohibited claim or prohibited member of `act` is present.
   * The `iss`, `aud`, `identity_continuation_handle`, and `jti` claims are
     non-empty strings. The `aud` value exactly matches the IdP's issuer
     identifier.
   * Both `act` and `cnf` are JSON objects. The latter names exactly one
     confirmation method. The `iat`, `exp`, and any `nbf` values are
     NumericDate numbers.
   * The signature validates with a trusted signing key for the issuer
     ({{issuer-trust}}). The algorithm is on the IdP's allowlist and is
     neither `none` nor symmetric ({{security-alg}}, {{RFC8725}}).
   * The key comes from trusted issuer configuration. A `kid` MAY select
     among those keys. The IdP never takes the key from a `jku`, `x5u`,
     or embedded `jwk` header.

3. **Issuer trust.** The assertion's `iss` identifies either the accepting
   RAS or another issuer the IdP trusts to attest that RAS's hops. The IdP
   identifies the RAS by the ID-JAG `aud` recorded for the hop, a string or
   one-element array. In either case, current configuration for the tenant
   recorded at chain establishment trusts the issuer and permits its pairing
   with the actor's identity authority ({{issuer-trust}}).

4. **Chain state.**
   * The handle identifies a hop the IdP issued on an active chain. A
     valid assertion from a CAI trusted for the hop's RAS attests acceptance
     ({{hop-activation}}).
   * Neither the hop nor any ancestor is revoked.
   * The resulting actor lineage fits the branch's depth bound after
     merging consecutive identical actors and before limiting disclosure
     ({{onward-id-jag}}).
   * The continuation is within the applicable fan-out, rate, and hop-count
     limits ({{lifecycle-limits}}).

5. **Current actor and binding.**
   * The assertion's `act` is present, conforms to {{assertion-claims}}, and
     matches the authenticated client's canonical identity
     ({{client-identity}}).
   * A matching DPoP proof demonstrates possession of the `cnf` key
     ({{RFC9449}}). The IdP never accepts a bearer assertion ({{RFC7800}}).
   * The IdP can resolve both the user's subject and the actor's client
     identifier for the requested audience ({{onward-id-jag}}).

6. **Freshness and replay.**
   * The assertion's `iat` is no further in the future than the permitted
     clock skew. Its `exp` follows `iat`. The assertion has not expired and
     any `nbf` has passed, allowing the same skew ({{RFC7519}}, Section 4.1.5).
   * The IdP uses one skew value for these checks and for reservation
     retention ({{validation-replay}}). It SHOULD NOT exceed 60 seconds.
   * The lifetime is within the IdP's accepted maximum ({{assertion-claims}}).
   * The assertion's (`iss`, `jti`) pair has no reservation. The IdP rejects
     a reserved pair unless it can recover the original grant
     ({{idempotent-retry}}).

7. **Authorization.** The IdP MUST issue an ID-JAG only if both the
   recorded chain authorization and current policy permit the authenticated
   actor to continue from this hop and obtain the access the grant conveys.
   The IdP MUST reject the request if it cannot establish that authorization.

   * Evaluate the audience, resources, scopes, and authorization details,
     including any defaults the IdP applies. An omitted `scope` uses a policy
     default or yields `invalid_scope` ({{RFC6749}}, Section 3.3). Omitting
     `resource` does not by itself require a default.
   * Evaluate each authorization detail according to its type ({{RFC9396}}).
     Reject a type whose authorization semantics the IdP does not implement.
   * Target or purpose hints reaching the CAI MUST NOT control the IdP's
     target decision. Propagated context MUST NOT expand the access
     permitted by the chain authorization and current policy.

   The issued ID-JAG expresses the granted authority in `scope`, `resource`,
   and `authorization_details`.

## Successful IdP Response {#success-response}

The response to a continuation exchange follows the base ID-JAG profile: the
IdP returns the ID-JAG in `access_token`, with `token_type` `N_A` (not
applicable; {{RFC8693}}, Section 2.2.1). The IdP MUST NOT include a
`refresh_token`: a renewable credential would let the workload obtain further
grants without fresh CAI attestation, or root a new chain through the
refresh-token anchor, outside the hop's revocation dependencies.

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
and the child hop's fresh handle. Successful recovery returns the previously
issued grant unchanged and creates no hop or handle ({{idempotent-retry}}).

The child handle travels inside the ID-JAG in the
`identity_continuation_handle` claim ({{chain-id}}). The response has no
separate handle or chain-expiry parameter. The IdP controls chain lifetime
({{lifecycle}}). A deployment can convey advance warning through task or
authorization state, an optional ID-JAG claim, or a management API.

## Constructing and Redeeming the Onward ID-JAG {#onward-id-jag}

The IdP issues a new grant for the requested audience and resolves the
user and client identities for that audience. See {{example-gateway-continue}}.

### User and Client Identity

The onward ID-JAG conforms to the base ID-JAG profile
({{I-D.ietf-oauth-identity-assertion-authz-grant}}) except where this document
extends it: its `sub` is the IdP-issued subject identifier for the target
audience, and `aud_sub` remains available under the base profile where the
target's native subject namespace differs.

The onward ID-JAG's `client_id` identifies the current actor's OAuth client
at the target RAS and may differ from its client identifier at the IdP.
If the IdP cannot resolve that target client identity, the request fails
with `invalid_target` ({{error-response}}).

Where the recorded root authentication context contains `auth_time`, `acr`, or
`amr`, the IdP MUST include them in the onward ID-JAG unchanged. Continuation
MUST NOT extend or strengthen the authentication context, for example by
raising `acr` or adding `amr` beyond the user's root authentication.

### Actor Lineage

The root actor is the authenticated client that started the chain, even
when the root ID-JAG has no `act` ({{root-actor}}). The IdP builds the
onward `act` from its own records.

1. **Trace the branch.** Parent references are immutable. The IdP MUST
   derive lineage from the presented hop's ancestry to the root, excluding
   siblings. Storage and traversal are implementation-specific.
2. **Add the actor.** Place the authenticated current actor above the
   presented hop's lineage. Never copy lineage from the assertion.
3. **Merge consecutive matches.** Adjacent actors with the same canonical
   identity become one entry. Compare both `iss` and `sub` under
   {{client-identity}}. All hop records remain.
4. **Limit disclosure.** Policy MAY limit the depth disclosed to the RAS.
   The depth check in {{validation}} uses the full merged lineage.

A RAS MUST NOT interpret the absence of a further nested `act` as proof
that no earlier actor exists. Only the IdP holds the authoritative hop
history.

### Redemption at the Target RAS

Because the onward ID-JAG carries `cnf`, the actor redeems it with the
DPoP-bound JWT grant, `urn:ietf:params:oauth:grant-type:jwt-dpop`
({{I-D.parecki-oauth-jwt-dpop-grant}}), and a DPoP proof of the bound key, as
the base profile specifies for a key-bound ID-JAG
({{I-D.ietf-oauth-identity-assertion-authz-grant}}, Section 9.8.1.2.1). The
target RAS needs no continuation support to redeem this grant. A RAS that
does not implement this profile may issue a bearer access token under the
base profile. A continuation-aware RAS follows the binding requirements of
{{ras-processing}}, even if no further continuation occurs.

## IdP Errors and Client Recovery {#error-response}

### Selecting an Error

On failure, the IdP returns an error response under {{RFC6749}}, Section 5.2,
and {{RFC8693}}, Section 2.2.2. When multiple checks fail on a first
presentation, the IdP MUST return the code for the earliest failure in
{{validation}}, subject to these precedence rules.

* Check request parameters and assertion well-formedness, including the
  signature, first. Unverified assertion contents never determine the error.
* Before returning a chain-state error, establish issuer trust for the
  hop's RAS, authenticate the client as the current actor, and verify
  possession of the `cnf` key. An unknown handle yields `invalid_request`.
* Among chain-state failures, a permanently unusable hop takes precedence
  over a limit.

For recovery, client authentication, key proof, and fingerprint matching
precede chain-state checks ({{idempotent-retry}}).

### Error Codes

On a first presentation or matching ISSUED recovery, the IdP MUST return
`invalid_continuation` ({{iana}}) when the handle identifies an issued
hop that is permanently unusable. This occurs if the chain expired or
ended, the hop or an ancestor was revoked, or the tenant withdrew the
chain's permission to continue ({{lifecycle-ending}}). The IdP MUST NOT
return `invalid_continuation` in any other case.

For other failures, the IdP MUST use the following codes.

* `invalid_request` applies to any of these failures.
  * A token is malformed, inconsistent, or unacceptable. This includes
    failures of assertion well-formedness, signature verification, or
    issuer trust ({{validation}}).
  * The assertion's `act` differs from the authenticated client's canonical
    identity, the handle is unknown, or the assertion lifetime exceeds
    the accepted maximum.
  * The request includes `actor_token` or `actor_token_type`.
  * The assertion is reserved and cannot be processed as idempotent
    recovery ({{idempotent-retry}}), except for the permanently unusable
    hop case above.
* `invalid_dpop_proof`: a DPoP failure.
* `unauthorized_client`: the chain authorization or current policy does
  not permit this actor to continue from the hop. Other actors may still
  continue; withdrawal of the chain's permission is `invalid_continuation`.
* `invalid_grant`: continuation would exceed actor-lineage depth, fan-out,
  hop-count, or rate limits ({{lifecycle-limits}}). A rate-limited request can
  be retried after the policy-defined window; other limit failures require a
  different request.
* `invalid_target`: the requested `audience` or a requested `resource` is not
  permitted by the chain authorization or current policy, or the IdP cannot
  resolve the user's subject identifier or the actor's client identifier at
  the target.
* `invalid_scope`: a requested scope is not permitted by the chain
  authorization or current policy, or `scope` is omitted and no policy
  default exists ({{RFC6749}}, Section 3.3).
* `invalid_authorization_details`: a requested authorization detail is not
  permitted by the chain authorization or current policy, or its type is one
  the IdP does not implement.

DPoP nonce processing and the `use_dpop_nonce` error apply unchanged from
{{RFC9449}}.

### When to Start a New Chain

Recovery from `invalid_continuation` requires a new root exchange, authorized
under current policy and resolving to an active anchor
({{root-establishment}}). Establishing a new chain does not reactivate the old
chain's handles.

Other errors apply to the request and do not establish that the chain is
permanently unusable. An actor-lineage depth rejection
concerns the particular continuation whose resulting lineage would exceed the
bound, not the hop itself; a continuation that merges into an existing lineage
entry, or a later policy raising the bound, may still succeed.

### After a Lost Response

The client MAY retry the same assertion if the IdP offers idempotent
retry ({{idempotent-retry}}), or obtain a fresh assertion.

* **Retry the original request.** Recovery returns the original grant.
  A pending issuance, a failed issuance, and a request that differs from
  the original all produce `invalid_request`. The client cannot distinguish
  them from the response. Retrying the original request within the retry
  window can succeed if a pending issuance completes.
* **Obtain a fresh assertion.** The new request can create an equivalent
  grant and a sibling hop but no additional authority. Expired acceptance
  evidence can prevent issuance of the assertion. Fan-out or hop-count
  limits can block the continuation ({{lifecycle-limits}}).

For other causes of `invalid_request`, such as malformed requests or
prohibited parameters, correct or abandon the request.

## Preventing Replay {#validation-replay}

The IdP MUST issue at most one grant per assertion, even if requests
arrive concurrently. It uses the assertion's (`iss`, `jti`) pair so that
two issuers in one tenant can use the same `jti` without colliding.

* **Validation fails.** The request creates no reservation and changes
  no existing reservation.
* **Validation succeeds.** Before issuing the grant, the IdP atomically
  reserves the pair. Only the first writer succeeds. The IdP MUST retain
  the reservation through `exp` plus the permitted skew ({{validation}}).
* **The pair is reserved.** The IdP MUST reject a second presentation of
  a reserved assertion unless it offers idempotent retry.

The reservation MUST be visible to every IdP instance accepting assertions
from that issuer. An instance that cannot reach the shared state MUST
reject the request. Without recovery, the set of reserved pairs suffices.

### Optional Idempotent Retry {#idempotent-retry}

An IdP MAY offer idempotent retry by binding the reservation to a fingerprint
of the request first authorized and recording the reservation as RESERVED,
ISSUED, or FAILED (distinct from the hop facts of {{hop-activation}}). These
names describe the states an IdP distinguishes, not a required representation.
The IdP MUST reject a presentation whose (`iss`, `jti`) matches a reservation
but whose request does not match that reservation's fingerprint. A presentation
matching the fingerprint of an ISSUED reservation within the IdP's retry window
is processed as recovery, defined below.

**Matching a retry.** The fingerprint MUST cover:

* `audience` as an exact string;
* the `resource` values as an order-independent set;
* `scope` as an order-independent set;
* the exact `authorization_details` JSON after form decoding (a different
  serialization is a different request);
* the actor's `iss` and `sub`;
* the confirmation key in `cnf` (its `jkt` thumbprint in this version); and
* a SHA-256 hash of the exact `subject_token` after form decoding, which binds
  the fingerprint to the specific assertion and its handle.

An IdP that offers idempotent retry MUST retain the ISSUED reservation, its
fingerprint, and its result for a retry window it defines, alongside the
reservation retention of {{validation-replay}}; recovery is available only
within that window and only while the issued grant is unexpired. The window is a
deployment choice and MAY be advertised or documented.

**Recovering an issued grant.** For recovery, the IdP MUST verify:

* the requester's client authentication and canonical actor identity;
* the DPoP proof of the `cnf` key;
* the request fingerprint; and
* that the presented hop and every ancestor remain unrevoked and the chain
  has not ended, including through anchor expiry or withdrawal of the chain's
  permission to continue ({{lifecycle-ending}}).

If these checks succeed and the issued grant is unexpired, the IdP MUST return
that grant unchanged. Otherwise, it MUST reject the request under
{{error-response}}. The IdP never extends or reissues the grant; after its
`exp`, the client obtains a fresh assertion.

Recovery applies no other validation or policy checks. Changes to actor or
target authorization, or to issuer trust, do not prevent recovery of an
already-issued grant. Recovery creates no hop and consumes no fan-out,
hop-count, or rate budget. Throttling repeated requests is a deployment choice.

**Pending or failed issuance.** A presentation matching a RESERVED
reservation, whose first presentation has not completed, MUST be rejected
with `invalid_request`. The client can retry once that presentation
completes ({{error-response}}).

A reservation that does not reach ISSUED before the assertion's `exp`
plus the permitted skew becomes FAILED. This state is final. A presentation
matching a FAILED reservation MUST be rejected with `invalid_request`.
The client obtains a fresh assertion.

Application idempotency is outside the scope of this document.
{{implementation}} provides implementation guidance; discovery of optional
recovery support remains an open question ({{open-items}}).

# Chain Lifetime and Revocation {#lifecycle}

A workload can lose permission to continue while it still holds a usable
access token. Three decisions have independent lifetimes.

| Decision | Who controls it | When it matters |
|---|---|---|
| May the chain continue? | IdP | Each continuation |
| May the client redeem the grant? | Target RAS | Redemption |
| May the client use the access token? | Resource domain | Each API call |

## What Keeps a Chain Active? {#lifecycle-anchors}

A deployment can implement this profile with session anchors alone.
Grant anchors let a deployment support continuation after logout
({{example-background}}).

The root subject token resolves to one of these anchors
({{root-establishment}}):

* an ID Token `sid` {{OIDC.FrontChannelLogout}} resolving to an active IdP
  session for that user and client;
* a SAML `SessionIndex` {{SAML2.Core}} resolving to an active IdP session
  for that user and client; or
* for a durable chain, a refresh token's OAuth grant.

The IdP MUST NOT root a chain from an unresolved anchor or an access token;
non-user-rooted authority is out of scope. `sid` and `SessionIndex` are used
only for resolution and MUST NOT enter assertions or chain context.

Support for grant anchors is OPTIONAL. Without that support, the IdP
processes a refresh token as in the base profile and omits the handle
from any otherwise authorized ID-JAG ({{chain-establishment}}). Refresh
token rotation leaves the grant anchor unchanged.

## Ending a Chain or Revoking a Branch {#lifecycle-ending}

A chain MUST NOT outlive its anchor. Ending a session ends chains anchored
to that session. A chain anchored to a grant can survive logout, even if
the grant originated in that session. It ends when the grant expires or
is revoked.

The IdP has these duties over chain lifetime:

* it MUST bound chain lifetime by the chain authorization;
* it MUST support administrative revocation of an entire chain and MAY
  revoke an individual hop's subtree; and
* it MUST reject continuation on a revoked, expired, or ended chain.

When tenant policy withdraws permission to continue a chain, the IdP ends
it as soon as it observes the withdrawal, either through a policy event or
at the next continuation. Restoring permission cannot revive the chain.
Its handles remain permanently unusable ({{error-response}}).

Revoking a hop stops continuation from that hop and all its descendants.
Revoking the chain authorization affects every chain rooted in it.

How an IdP surfaces chains to users and administrators for review and
revocation is deployment-specific; {{GRANT-MGMT}} describes OAuth grant
management for that purpose.

### Withdrawal at One RAS

RAS-local withdrawal stops fresh assertions once the CAI observes it;
self-contained acceptance evidence may remain usable until its expiry
({{assertion-preconditions}}). Previously issued assertions remain subject to
the IdP's current chain, trust, and authorization checks ({{validation}}).
RAS-local withdrawal does not revoke descendants accepted at other RASes;
stopping their continuation requires IdP revocation of the chain or affected
subtree.

### Grants and Tokens Already Issued

Ending a chain does not invalidate an issued ID-JAG or shorten an access
token's lifetime. A client may still redeem the ID-JAG just before it
expires. Access can therefore last for the remaining redemption window
plus the lifetime of the resulting access token, which the RAS sets.
A refresh token can extend that period further. The base profile recommends
against issuing one.

An access token that outlives the chain cannot extend it. A credential
narrowed offline may remain usable for its lifetime without another IdP
check ({{decision-rule}}).

## Limits {#lifecycle-limits}

| Limit | What counts | Where it applies |
|---|---|---|
| Hop count | All hops across all branches | Chain |
| Fan-out | Direct children of one hop | Parent hop |
| Rate | Newly issued continuations in a policy window | Chain |
| Actor-lineage depth | Entries after merging, before disclosure | Branch |

Tenant policy sets the actor-lineage depth bound. Repeated continuations
by the same actor add hops even when they add no actor entries. The IdP
MUST enforce a finite hop-count limit on every chain, using the tenant's
configured value or the IdP's default. Fan-out and rate limits are
optional. Whether to specify a default remains open ({{open-items}}).

When a tenant sets one budget for a chain authorization, the IdP aggregates
hop count and rate across all chains rooted in it. A retried root exchange
MUST NOT evade that budget ({{chain-establishment}}). Recovering an issued
grant creates no hop and uses no budget ({{idempotent-retry}}).

# Authorization Server Metadata and Trust Configuration {#metadata}

An IdP and a Resource Authorization Server advertise support in their
metadata; the IdP configures the CAIs and actor identity authorities it trusts.

## IdP Authorization Server Metadata {#metadata-idp}

An IdP that supports this profile SHOULD signal it in its authorization server
metadata {{RFC8414}} with the following parameter:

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

This section gives non-normative guidance for deploying the profile.

## Reusing an Access Token

Once ToolGateway has a wiki access token, another wiki call need not repeat
the two exchanges and grant redemption. The token has to remain valid and
cover the requested access. Reuse it only for the same target, user,
tenant, actor, key, and source hop. Using a sibling's token would associate
the call with the wrong lineage and revocation history.

To renew access through continuation, obtain a fresh assertion. Expiry of
the old token says nothing about whether the CAI can issue another assertion
({{assertion-preconditions}}).

## Choosing an Issuer and Carrier {#deployment-topologies}

The workload makes the same two exchanges in either deployment. Each
continuation depends on the IdP being available.

* **The RAS acts as CAI.** The workload can exchange the access token
  directly at the issuing RAS, which reads its own authorization state
  ({{example-gateway}}). This minimizes configuration for a single operator.
* **A separate CAI issues assertions.** A separate service can isolate
  signing keys and audit records or work with shared RAS infrastructure
  ({{example}}). It needs a carrier for the handle and access to evidence
  of acceptance and eligibility ({{separate-cai}}).

A Transaction Token can carry the handle as request context. A signed JWT
access token {{RFC9068}} can also carry it, but records only issuance-time
state. For an opaque access token, introspection {{RFC7662}} can return the
handle while the token is active. {{handle-propagation}} limits exposure
in all three cases.

## Recording State and Handling Failures

**RAS.** A local transaction can commit the handle binding and access token
together. A deployment using compensating actions can revoke a token whose
binding failed, provided it preserves the single outcome in {{ras-processing}}.

**IdP.** Keep hop records for the life of the chain. Ancestry caches can
speed up revocation checks. An IdP can defer building the tree until the
first continuation if the handle still resolves to the same root and
authorization. A keyed one-way function can derive unlinkable handles
subject to {{chain-id}}.

Use the same clock for reservation expiry and assertion validation.
Implementations offering recovery also need the request fingerprint and
issued grant for the retry window ({{idempotent-retry}}).

**Audit.** The CAI can track issuance and limits separately from retries.
The IdP can correlate events across the chain while each RAS logs its
local subject.

Test concurrent redemptions of one grant, a crash between grant issuance
and hop recording, credentials from another tenant, policy changes between
continuations, and withdrawal at the RAS after assertion issuance.

# Security Considerations {#security}

This profile assumes TLS, correct IdP subject mapping and authorization
checks, and the OAuth security guidance in {{RFC9700}}. The risks below
include stolen credentials, misdirected or compromised workloads, and
misconfigured or compromised authorities. {{privacy}} addresses disclosure.

## Stolen Tokens and Proof of Possession {#security-pop}

When a client redeems a key-bound ID-JAG at a continuation-aware RAS, the
access token is bound to the same key. The workload verifies the caller's
DPoP proof on the API call as an {{RFC9449}} resource server.

The key changes when the workload becomes a client. It proves possession
of its own key to the CAI, which binds the assertion to that key. Comparing
this proof to the caller's access-token key would prevent this transition.
For forwarded requests and scheduled tasks, the CAI verifies the workload's
association with the context or task ({{assertion-preconditions}}).

A thief who captures the assertion would need both the actor's credentials
and the key in `cnf` to use it at the IdP. The onward ID-JAG is bound to
that key. A terminal RAS following only the base profile can issue a bearer
access token ({{onward-id-jag}}).

### Bearer Access Tokens at the Root

A root ID-JAG can omit `cnf`, and its RAS can choose a bearer access token.
Someone who steals that token can call an honest workload and induce it to
continue. The workload's proof succeeds because the workload itself makes
the exchange. The consequences can extend to any target the chain
authorization and current policy permit. Binding the incoming token to the
caller's key prevents this use of the stolen token alone.

### Replay After Local Withdrawal

An unexpired assertion may remain usable after the RAS has withdrawn the
authorization and the CAI would refuse a new assertion. Without single-use,
the actor could obtain several grants during this interval. The reservation
limits each assertion to one grant, including under concurrent requests.
Optional recovery returns that same grant ({{validation-replay}}).

## Authorization Enforcement {#security-authorization}

A compromised workload can request any target. The IdP checks the
authorization recorded for this chain even if the actor or user could
obtain access under another authorization. The CAI checks any offline
attenuation it received ({{assertion-preconditions}}).

If a chain authorization fixes the permitted targets, adding a service to
tenant policy cannot expand the list. If it leaves the choice to current
policy, adding that service can expand access for every active chain
governed by that authorization. The same distinction applies to actors
({{example-dynamic}}).

A substituted handle could attach a request to the wrong user's chain.
Someone who only knows the handle lacks the evidence linking an
authenticated actor to the RAS authorization. For a scheduled run, deriving
the handle from active task state prevents the scheduler from choosing
the authorization ({{handle-propagation}}).

The IdP copies the root authentication context unchanged so the workload
cannot claim stronger authentication to bypass a target's step-up policy.
A grant can outlive the user's session. A target relying on `acr` or `amr`
should also check `auth_time` ({{onward-id-jag}}).

## Trust in Actor Identity Authorities {#security-actor-issuers}

An identity authority trusted too broadly could impersonate actors in
another domain or tenant. The IdP determines which authority can name an
actor from its own registration or credential issuer configuration
({{client-identity}}).

### Why Issuer Pairing Matters {#security-trust-model}

Two issuers trusted separately for one tenant may serve unrelated domains.
The IdP checks that the tenant permits the CAI to attest this RAS's hops
in combination with the actor's identity authority ({{issuer-trust}}).
No single check suffices. The IdP needs the trusted attestation, independent
authentication of the actor, proof of the bound key, and permission under
the chain authorization and current policy ({{validation}}).

### Compromise of a RAS or CAI {#security-topology}

Even when the RAS acts as its own CAI, its issuer identifier alone cannot
establish trust in its keys or issuer pairings. Separating the CAI can
isolate keys, but the IdP still receives just one attestation. Exchanging
a token the workload already holds adds that attestation without granting
any onward permissions.

A compromised RAS can fabricate acceptance state in either deployment.
A compromised separate CAI can also attest a grant the RAS refused. The
IdP's authorization checks still limit the resulting access.
{{lifecycle-ending}} describes delays in observing withdrawal at a RAS.

## Actor Chain Integrity {#security-actor-chain}

A workload might try to hide its identity or invent a delegation. The IdP
matches the assertion's single actor to the authenticated client and builds
lineage from its own hop records ({{onward-id-jag}}).

The IdP may limit the lineage it discloses, and it cannot record offline
steps it never observes. A target therefore cannot use `act` alone to
enforce a rule such as "deny if a particular actor ever participated."

## Token, Type, and Algorithm Confusion {#security-alg}

The well-formedness checks in {{validation}} prevent substitution of other
token types, signature algorithm downgrade, and attacker-directed key
selection.

# Privacy Considerations {#privacy}

The IdP, ID-JAG client, accepting RAS, CAI, and continuing workload see the
hop's handle. Putting it in a carrier also exposes it to recipients, including
audiences of an access token that carries it ({{handle-propagation}}).

Distinct opaque handles avoid a common cross-RAS user identifier. The IdP
can still correlate the entire chain, and parties that see the same handle
can link their observations. Even with different handles, similar timing
and matching actor lineage can reveal a shared transaction.

The onward ID-JAG's `act` directly identifies prior actors to the target RAS.
Policy can limit how much lineage each audience sees ({{onward-id-jag}}).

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
  continuation across SaaS boundaries.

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
: An opaque, IdP-generated reference to one hop of a
  continuation chain, used to resolve the referenced hop and its chain state.
  This claim appears in an Identity Continuation Assertion and in a
  continuation-capable ID-JAG, and its value may also travel in intra-domain
  chain context, including an access token the accepting Resource
  Authorization Server issues ({{handle-propagation}}).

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
  present only when `active` is `true`; {{handle-propagation}} constrains its
  exposure within the issuing server's trust domain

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

# Examples {#examples}

These non-normative examples build on one another.

* {{example-gateway}} follows the messages in {{protocol-overview}}.
  The gateway's RAS also issues assertions.
* {{example}} separates the CAI from the RAS and follows the request
  across two continuing domains.
* {{example-background}} shows how a task can continue after logout and
  why the IdP might reject a new target.

The examples use H0 for the root hop and H1 and H2 for later hops. JWTs
show decoded payloads without JOSE headers or signatures. Client
authentication is omitted except where shown. Key proofs use DPoP.
Server-side state stays with the named party. Intra-domain context stays
within the domain. The authorization decisions illustrate deployment policy.

## A Gateway Calls a Wiki {#example-gateway}

AgentApp knows only the gateway when it makes the call. ToolGateway
chooses WikiAPI while handling the request. The parties trust the same
IdP, `https://idp.example/`, for tenant `tenant-123`. The IdP maps Alice's
pairwise subjects at GatewayRAS and WikiRAS.

* AgentApp is the confidential client `agent-app`.
* GatewayRAS at `https://ras.gateway.example/` protects ToolGateway at
  `https://gateway.example/` and acts as its CAI.
* WikiRAS at `https://ras.wiki.example/` protects WikiAPI at
  `https://api.wiki.example/` and supports only the base profile.

### Provisioning {#example-gateway-provisioning}

The parties start with ordinary OAuth and ID-JAG registrations. For
continuation, the IdP adds policy and trust in GatewayRAS as a CAI.
Both authorization servers advertise their continuation capabilities.

**IdP** ({{issuer-trust}}, {{client-identity}})

* Register `agent-app` and `tool-gateway` as confidential clients in
  `tenant-123`. Their canonical identities are (`https://agent.example/`,
  `agent-app`) and (`https://gateway.example/`, `tool-gateway`).
* Authorize `https://gateway.example/` to issue ToolGateway's client
  credential. Record ToolGateway's client identifier at WikiRAS.
* Trust GatewayRAS and its signing keys to attest its own hops. Pair it
  with the actor identity authority `https://gateway.example/` for this
  tenant.
* Permit ToolGateway to continue with read access to productivity tools.
* Advertise `identity_continuation_supported` ({{metadata-idp}}).

**GatewayRAS** ({{metadata-ras}}, {{assertion-preconditions}})

* Trust the IdP as an ID-JAG issuer and advertise the continuation profile.
* Register `tool-gateway` as the client operating `https://gateway.example/`.
  This lets GatewayRAS check the access token's audience in step 4.

**WikiRAS** trusts the IdP, registers ToolGateway, and supports the
DPoP-bound JWT grant ({{onward-id-jag}}).

**ToolGateway** has a DPoP key and a client credential from the gateway
domain. The following client assertion authenticates it to the IdP in
step 5 ({{RFC7523}}). In step 4 it uses a different client assertion
addressed to GatewayRAS.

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

### Step 1. AgentApp Starts the Chain {#example-gateway-root}

AgentApp exchanges Alice's ID Token for an ID-JAG addressed to GatewayRAS.
The IdP resolves the ID Token's `sid` to her active session, which anchors
the chain ({{lifecycle-anchors}}).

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

The IdP records a chain authorization that permits ToolGateway to read
services currently classified as productivity tools. Adding the wiki to
that class can enable a later continuation without a new chain. Removing
it prevents new continuations to the wiki.

The ID-JAG names AgentApp as the redeeming client and carries the handle
for H0. Its `tools.invoke` scope governs the gateway call.

~~~ json
{
  "iss": "https://idp.example/",
  "aud": "https://ras.gateway.example/",
  "sub": "gateway-pairwise-subject",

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

### Steps 2 and 3. AgentApp Calls ToolGateway {#example-gateway-bind}

AgentApp redeems the ID-JAG at GatewayRAS. The grant has no `cnf`, and
GatewayRAS chooses to issue a bearer access token ({{security-pop}}).

~~~
POST /token HTTP/1.1
Host: ras.gateway.example
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:jwt-bearer
&assertion=<the ID-JAG above>
&client_assertion_type=urn:ietf:params:oauth:client-assertion-type:jwt-bearer
&client_assertion=<agent-app JWT>
~~~

GatewayRAS binds H0 to the authorization as it issues the token. Its
server-side record includes the issuing IdP, tenant, and eligibility for
continuation ({{ras-processing}}).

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

AgentApp sends the following access token to ToolGateway. It can choose
which token to present but cannot change the handle in the signed JWT.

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

### Step 4. ToolGateway Obtains an Assertion {#example-gateway-ica}

ToolGateway validates the incoming access token and selects WikiAPI. It
now acts as a client of GatewayRAS. It presents the token it just received,
authenticates as `tool-gateway`, and proves possession of its own key.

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

GatewayRAS checks that the token is valid for the resource ToolGateway
operates. It looks up H0 and confirms that the authorization is still
active and eligible. The response names the IdP for the next exchange.

~~~ json
{
  "issued_token_type": "urn:ietf:params:oauth:token-type:identity-continuation",
  "access_token": "<the assertion below, compact JWS>",
  "token_type": "N_A",
  "identity_continuation_authorization_server": "https://idp.example/",
  "expires_in": 120
}
~~~

The `access_token` field contains the following signed assertion. It
identifies H0 and ToolGateway, binds ToolGateway's key in `cnf`, and
contains neither Alice's subject nor the requested wiki permissions.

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

### Step 5. ToolGateway Requests Wiki Access {#example-gateway-continue}

ToolGateway finds the IdP's token endpoint and checks the metadata issuer
({{assertion-response}}). It presents the assertion from step 4 as
`subject_token`. A separate `client_assertion` authenticates ToolGateway.
The DPoP proof demonstrates control of the key in `cnf`.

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

Four checks illustrate how the IdP applies {{validation}}.

* **Issuer.** GatewayRAS is the RAS recorded for H0. The IdP trusts its
  signature and its pairing with ToolGateway's identity authority.
* **Hop.** H0 belongs to an active chain. GatewayRAS's assertion attests
  acceptance, so the IdP need not call GatewayRAS.
* **Actor and key.** The authenticated client maps to the identity in
  `act`, and the DPoP proof matches `cnf`.
* **Access.** The recorded authorization permits read access to
  productivity tools, and the wiki currently belongs to that class.
  The root `tools.invoke` scope alone grants no wiki access.

The IdP issues an ID-JAG for H1, a child of H0. Alice's subject changes
to her wiki identifier. The client is now ToolGateway, and the nested
`act` records AgentApp as the earlier actor.

~~~ json
{
  "iss": "https://idp.example/",
  "aud": "https://ras.wiki.example/",
  "sub": "wiki-pairwise-subject",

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

### Step 6. ToolGateway Redeems the Grant at WikiRAS {#example-gateway-terminal}

ToolGateway redeems the grant using `jwt-dpop` and the key it proved in
step 5. WikiRAS issues an access token and ignores H1. ToolGateway calls
WikiAPI and returns the result to AgentApp.

### Further Calls {#example-gateway-checklist}

ToolGateway can reuse the access token for another wiki call under
{{implementation}}. For another target, it repeats steps 4 and 5 from H0.
If the IdP approves, the new hop is a sibling of H1. If the target is
excluded, the IdP returns `invalid_target` and the chain remains available
for other requests ({{example-dynamic}}).

## Two Continuations with Separate Issuers {#example}

ExpenseApp calls ExpenseAPI, which passes the request to ExpenseService.
ExpenseService needs to call TravelAPI, and TravelService in turn needs
BookingAPI. All three domains trust `https://idp.example/` to map the
user's pairwise subjects. Each domain identifies its own workloads.

### How This Differs from the Gateway {#example-differences}

* ExpenseRAS and TravelRAS each have a separate CAI. A Transaction Token
  Service (TTS) in each domain carries the handle from the RAS binding
  to the continuing workload in a Transaction Token (TT).
* The access tokens (AT1, AT2, and AT3) carry no handles. ExpenseRAS
  chooses to bind AT1 to ExpenseApp's key, so ExpenseApp proves possession
  at redemption and on its API call.
* BookingRAS implements the base profile. The chain ends there after two
  continuations.

The first diagram follows H0 from the root exchange to ExpenseService.

~~~
ExpenseApp       IdP        ExpenseRAS      Expense TTS  ExpenseService
     |            |              |               |              |
     |-ID Token-->|              |               |              |
     |<-ID-JAG H0-|              |               |              |
     |-jwt-bearer: ID-JAG, DPoP->| bind H0       |              |
     |<-----------AT1------------|               |              |
     |---------------call ExpenseAPI: AT1 + DPoP--------------->|
     |            |              |               |<-----AT1-----|
     |            |              |<-resolve AT1--|              |
     |            |              |---bound H0--->|              |
     |            |              |               |-TT with H0-->|
~~~

### Establishing H0 at ExpenseRAS {#example-first-hop}

ExpenseApp exchanges an ID Token whose `sid` resolves to the user's active
session. The IdP records the following permissions for the chain. Current
policy permits the requested access at all three services.

~~~
(https://ras.expenses.example/, https://api.expenses.example/)
    permitted scopes: expenses.read

(https://ras.travel.example/, https://api.travel.example/)
    permitted scopes: trips.read

(https://ras.booking.example/, https://api.booking.example/)
    permitted scopes: stays.book
~~~

The root ID-JAG covers only the first call.

~~~ json
{
  "iss": "https://idp.example/",
  "aud": "https://ras.expenses.example/",
  "sub": "expense-pairwise-subject",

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

### Carrying H0 to ExpenseService {#example-context}

ExpenseApp redeems the ID-JAG at ExpenseRAS for AT1. ExpenseRAS creates
the following binding in its own state.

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

When ExpenseApp calls ExpenseAPI, ExpenseAPI requests a Transaction Token
from Expense TTS. The TTS resolves AT1 at ExpenseRAS and records the
assignment to ExpenseService in authenticated routing state.

In the token below, `req_wl` identifies ExpenseAPI, the requester. The
routing state establishes that ExpenseService handles the request.
The `tctx.identity_continuation` object illustrates one local way to carry
H0. This profile defines no Transaction Token schema for it.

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

### Exchanging the Transaction Token {#example-ica}

ExpenseService presents the Transaction Token to Expense CAI. The token
stays within the expense domain.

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

Expense CAI verifies the Transaction Token and checks the routing
assignment. It separately confirms with ExpenseRAS that H0's authorization
is active and eligible. The assertion names Expense CAI as issuer even
though ExpenseRAS accepted the original grant.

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

### Continuing to TravelRAS (H1) {#example-chained}

ExpenseService exchanges this assertion at the IdP, authenticates with
its own client credential, and proves possession of its key.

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

The IdP trusts Expense CAI to attest ExpenseRAS hops in this tenant
({{issuer-trust}}). After validating the request, the IdP resolves the
Travel subject and creates H1 under H0. The ID-JAG names ExpenseService
as the client at TravelRAS.

~~~ json
{
  "iss": "https://idp.example/",
  "aud": "https://ras.travel.example/",
  "sub": "travel-pairwise-subject",

  "client_id": "expense-service",
  "resource": "https://api.travel.example/",
  "scope": "trips.read",

  "auth_time": 1710000000,
  "acr": "urn:example:loa:2",
  "amr": ["pwd", "mfa"],

  "identity_continuation_handle": "Uc9fB3mHs5LdK7gEnX2wRj",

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

### Continuing to BookingRAS (H2) {#example-third-hop}

ExpenseService redeems the grant at TravelRAS for AT2 and calls TravelAPI.
TravelRAS binds H1. Travel TTS puts H1 in a new Transaction Token for
TravelService. Only the handle changes in this excerpt.

~~~ json
"tctx": {
  "identity_continuation": {
    "iss": "https://idp.example/",
    "tenant": "tenant-123",
    "handle": "Uc9fB3mHs5LdK7gEnX2wRj"
  }
}
~~~

TravelService obtains an assertion from Travel CAI and requests
`stays.book` at BookingRAS with its own credential and key. The IdP issues
H2 under H1. The following claims show how the lineage grows.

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

TravelService redeems the ID-JAG at BookingRAS for AT3 and calls
BookingAPI. BookingRAS ignores H2.

## A Scheduled Task After Logout {#example-background}

Alice authorizes BriefingAgent to summarize her calendar every morning.
Because the task needs to run after logout, the IdP anchors the chain to
a grant that can outlive her session.

* PlatformRAS holds the task authorization. Platform TTS issues a
  Transaction Token for each run, and Platform CAI issues the assertion.
* The Scheduler holds only the task identifier and triggers each run.
* BriefingAgent, identified by (`https://platform.example/`,
  `briefing-agent`), calls CalendarAPI through a grant for CalendarRAS.
* MailRAS protects MailAPI, a service Alice's grant excludes.

### Setup While Alice Is Present {#example-background-setup}

BriefingAgent exchanges a refresh token at the IdP for an ID-JAG addressed
to PlatformRAS. The refresh token's grant permits continuation and anchors
H0 ({{lifecycle-anchors}}). Both that grant and current policy permit the
following access.

~~~
(https://ras.platform.example/, https://api.platform.example/tasks)
    permitted scopes: task.manage

(https://ras.calendar.example/, https://api.calendar.example/)
    permitted scopes: calendar.read
~~~

When BriefingAgent redeems the grant, PlatformRAS binds H0 to the task.
The task record contains no bearer credential.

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

The Scheduler's entire record for the task is the local identifier.

~~~
task_id: task-123
~~~

### Finding H0 for Each Run {#example-background-run}

~~~
 Scheduler   BriefingAgent      Platform TTS
     |              |                 |
     |---trigger--->|                 | task-123
     |              |-task-123+proof->|
     |              |                 | verify proof + task; derive H0
     |              |<-fresh TT(H0)---|
~~~

The Scheduler sends an authenticated trigger. The identifier `task-123`
locates the task but grants no authority. BriefingAgent authenticates to
Platform TTS and proves possession of its key. The TTS verifies that the
task is active and assigned to BriefingAgent, then derives H0 from the
task record ({{handle-propagation}}).

### Continuing to CalendarRAS {#example-background-continue}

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

Platform CAI checks the agent, its proof, and the active task authorization
before issuing a fresh assertion ({{assertion-preconditions}}).
BriefingAgent exchanges the assertion at the IdP and redeems the resulting
ID-JAG at CalendarRAS with the same key. CalendarRAS ignores the handle.

### How Repeated Runs Affect the Chain {#example-background-differences}

Each run creates a new child of H0. Today's hop and yesterday's hop are
siblings. Both count toward the hop limit, but each grant shows
BriefingAgent only once in `act` because it is both the root actor and the
current actor ({{onward-id-jag}}).

Stealing the task record exposes H0 but does not provide the agent's key.
Each run still requires an active task and a fresh assertion. Administrative
policy alone cannot supply the anchor for a new root ({{root-establishment}}).

### Adding Mail to the Briefing {#example-dynamic}

Suppose the platform adds an unread mail summary. Even if tenant policy
permits mail access, the grant recorded at setup excludes MailRAS.
The IdP rejects the request to continue from H0.

~~~
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_target"
}
~~~

The gateway example leaves the list of productivity tools to current
policy ({{example-gateway-root}}). Under that authorization, adding Mail to
the list could permit `mail.read` without a new chain. A request for an
excluded `mail.send` scope would still fail with `invalid_scope`. Neither
failure prevents another authorized continuation.

# Design Rationale {#rationale}

This non-normative appendix explains the main design choices.

## Why Return to the IdP? {#decision-rule}

The IdP can map the user to a different subject at each target and check
current policy and chain state. This requires an online exchange. Withdrawal
at a RAS still depends on how quickly the CAI observes it
({{lifecycle-ending}}).

Where the existing subject and issuer are accepted, a service can narrow
and forward a credential without contacting the IdP. This is offline
attenuation ({{I-D.li-oauth-delegated-authorization}}). A deployment can
use it within a domain and return to the IdP when crossing domains.

A target that does not trust the common IdP needs another trust agreement
and profile, such as {{I-D.fletcher-transaction-token-chaining-profile}}.

## Why Issue an Assertion and Then a Grant? {#rationale-grant-type}

The ID-JAG authorizes its named client to redeem the grant at the RAS.
Being the audience gives the RAS no right to substitute a different client
or key. Similarly, a workload that verifies a caller's proof on an API
request gains no control over the caller's key ({{security-pop}}).

The CAI links the receiving workload to the accepted authorization and
binds a new assertion to the workload's key. A Transaction Token can carry
the context but cannot by itself establish RAS acceptance. Direct exchange
of either incoming credential would need rules establishing both the
workload's authority to continue and the new key binding.

The IdP resolves the user's subject and returns an ID-JAG so the target can
use its existing redemption interface. Having the target resolve a
reference or binding a credential to a recipient at issuance remain open
alternatives ({{open-items}}).

Asymmetric signatures avoid distributing signing secrets between issuers
and IdPs. A single compact JWS format reduces implementation choices.
TLS protects the assertion in transit. The workload carrying it can still
read its contents.

## Why Give Each Hop Its Own Handle? {#rationale-handles}

Two children of H0 share a chain but can have different actors and
revocation histories. A chain identifier alone would leave the IdP unable
to tell which branch a workload wants to continue. A per-hop handle lets
the IdP trace the ancestry without putting it in the handle.

The cost is state retained for the lifetime of the chain. Stateless
alternatives remain open ({{open-items}}).

## Why Carry Both `act` and `client_id`? {#rationale-client-id}

In {{RFC8693}}, `act` normally identifies a party acting for the subject
of the token. An Identity Continuation Assertion has no user subject.
Its `act` identifies the workload associated with the accepted
authorization. It conveys no downstream authority.

A workload can have different client identifiers at different RASes.
In the onward grant, the canonical identities in `act` preserve lineage
across registrations. The `client_id` tells the target RAS which local
client can redeem the grant ({{onward-id-jag}}).

The `may_act` claim ({{RFC8693}}, Section 4.4) can inform an authorization
decision but supplies neither acceptance evidence nor subject resolution.

## Why Can Scopes Change Between Hops? {#rationale-boundary}

A gateway can understand `tools.invoke` while a wiki understands
`wiki.read`. Comparing those strings cannot determine whether the user
authorized the wiki call. Cross-target restrictions belong in the chain
authorization and IdP policy ({{chain-authorization}}).

Deployment policy determines whether the requested work serves the user's
or tenant's purpose. This profile defines no purpose claim or agent
authorization model.

# Open Items for Working Group Discussion {#open-items}

This non-normative appendix identifies questions for Working Group review.

\[\[ To be removed before publication as an RFC ]]

1. **Acceptance attestation.** Could a recipient-bound design, in which the IdP
   binds a continuation credential to an intended actor, actor class, trust
   domain, or key, or a target-resolved design replace the CAI assertion while
   still supplying evidence of RAS acceptance and of the actor's association
   with that context, which today only a party in the RAS's domain can provide
   ({{rationale-grant-type}})?

2. **Sender constraint.** Should mutual-TLS confirmation be defined jointly
   with ID-JAG? Should the assertion and ID-JAG permit different proven keys,
   and how should supported methods be advertised ({{client-identity}})?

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
   Should the 300-second recommendations become requirements, should the
   profile fix a hop-count default, and should the accepted maximum be
   advertised in metadata?

The project issue tracker also records WG questions on authorization bounds
(#106), acceptance freshness (#107), actor identity evidence (#108), CAI
discovery (#109), bearer ingress (#110), and acceptance accountability (#41):
https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues

Further extension topics include client-requested limits or permitted actors,
intra-domain actor lineage and audit ({{I-D.mcguinness-oauth-actor-receipts}},
{{I-D.mcguinness-oauth-actor-proofs}}), non-user roots, and RAS-derived
narrowing ({{hop-activation}}).

# Acknowledgments
{:numbered="false"}

The authors thank the Working Group participants who developed the OAuth
Identity and Authorization Chaining Across Domains and the Identity Assertion
JWT Authorization Grant specifications, on whose work this profile builds.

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
