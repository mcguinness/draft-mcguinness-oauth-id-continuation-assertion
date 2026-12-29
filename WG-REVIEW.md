# OAuth working group review

A gateway receives an access token for its own API. How can it obtain
an ID-JAG for another domain without the user's identity assertion?
The same question arises for direct API calls, forwarded requests, and
scheduled tasks. Should the [OAuth WG](https://datatracker.ietf.org/wg/oauth/about/)
take on this problem using the
[individual draft](draft-mcguinness-oauth-id-continuation-assertion.md)
as a starting point?

Read Sections 1.1 and 1.2 for the exchange, Section 7.5 for the trust
assumption, and Appendix A.1 for what each participant would implement.
Appendix C asks three questions about the design.

1. Can the accepting domain attest to acceptance, continued permission,
   and the workload's association with the authorization? The IdP cannot
   independently detect a false attestation. What other evidence would help?
2. The workload becomes the current actor. When would a target need to
   authorize an upstream actor and identify the gateway separately?
3. Which actors and targets should the root exchange fix? When should
   later policy changes be able to expand an existing chain?

## What existing mechanisms provide

| Mechanism | Where continuation fits |
|---|---|
| [OAuth Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html) | Defines the exchange. What ties the new client and its key to the earlier authorization? The draft uses a signed assertion as the subject token. |
| [Cross-domain chaining](https://www.rfc-editor.org/rfc/rfc10092.html) and [ID-JAG Section 9.4](https://datatracker.ietf.org/doc/html/draft-ietf-oauth-identity-assertion-authz-grant-06#section-9.4) | Allow a fresh grant at each hop. A shared IdP evaluates the next request and can identify the user differently in each domain. |
| [Actor Profile](https://datatracker.ietf.org/doc/draft-ietf-oauth-actor-profile/) | Describes actor history. The IdP counts grants from its hop records independently of `act` depth. |
| [Transaction Tokens](https://datatracker.ietf.org/doc/draft-ietf-oauth-transaction-tokens/) | Can carry a handle inside a domain. The issuer still checks the authorization and workload association. Input from WIMSE implementers on forwarded requests would help. |
| [Audience-Bound Token Exchange](https://datatracker.ietf.org/doc/html/draft-zehavi-oauth-audience-bound-token-exchange-00) | Links a client to the subject token's audience. Could this also establish that a RAS accepted the earlier grant and still permits continuation? |

The target RAS needs the [DPoP-bound JWT grant](https://datatracker.ietf.org/doc/draft-parecki-oauth-jwt-dpop-grant/),
a separate proposal, even if it ignores handles. Flag any deployment
where that dependency prevents implementation.

## Scope to test

Start with a user, an accepted ID-JAG, and a shared IdP. Keep proof of
possession, single use, a fresh authorization decision, expiry, whole-chain
revocation, and a finite hop count per chain. A separate assertion issuer,
grant anchors, and subtree revocation can wait for a second experiment.

Two optional features merit separate review. Do shared limits across
chains need common rules? Should [idempotent retry](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/212)
stay in the profile? Recovering the original ID-JAG after a lost response
can avoid consuming a second hop with a fresh assertion.

## Interoperability exercise

Pair independent implementations using Appendix B.1. AgentApp uses the
base profile. GatewayRAS also acts as the assertion issuer. ToolGateway
uses one key and fresh proofs at GatewayRAS, the IdP, and TrackerRAS.
Start each run with a fresh session-anchored chain. The case numbers
refer to [CONFORMANCE.md](CONFORMANCE.md).

| Case | Change to the flow | Expected result |
|---|---|---|
| 37 | TrackerRAS supports `jwt-dpop` and ignores handles. Request `tickets.read`. | ToolGateway redeems the ID-JAG and reads a ticket. One child hop. |
| 41 | GatewayRAS permits API access but declines to bind the handle. | The access token works at ToolGateway. The assertion issuer returns `invalid_request`. No exchange at the IdP. |
| 54 | Ask to close a ticket with only read access permitted. | The IdP returns HTTP 200 with `tickets.read`. One child hop. ToolGateway skips redemption and reports the missing permission without requesting broader gateway scope. |
| 49 | Present a valid assertion with a correctly signed proof using a different key and the required nonce. | The IdP returns `invalid_dpop_proof`. No reservation or child hop. |
| 7 | Withdraw tenant permission after issuance of the assertion. Keep the handle recognizable. | The IdP returns `invalid_continuation`. No child hop. Recovery requires a new root exchange. |

Report the revisions, roles, endpoint responses, hop counts, and any
disagreement about recovery. Omit tokens, handles, keys, and personal data.
Could your client tell when a [hop was too old](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/142)
or [which limit applied](https://github.com/mcguinness/draft-mcguinness-oauth-id-continuation-assertion/issues/145)?
