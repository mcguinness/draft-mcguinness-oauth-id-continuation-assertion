# Conformance Cases

These cases are informative. The draft governs; if a case disagrees with it,
the case is wrong. Each case gives the initial state, the request, the
expected response, and the resulting state, and cites the sections that
decide it. Section numbers refer to the editor's copy.

Unless a case says otherwise, assume:

* The chain is active, its anchor is live, and the presented hop and its
  ancestors are unrevoked.
* The CAI is trusted for the hop's RAS, and the tenant pairs it with the
  actor's identity authority. The assertion is well-formed and unexpired,
  and its lifetime is within the maximum the IdP accepts. On a first
  presentation, the assertion is unreserved.
* The request conforms to 4.5.1. Unless the case says otherwise, it carries
  neither `scope` nor `authorization_details`, and a policy default scope
  exists.
* The client authenticates afresh on each request, its canonical actor
  identity resolves within the chain's tenant and matches `act`, and its
  DPoP proof is valid for the `cnf` key.
* An invalid DPoP proof has a defect other than its nonce, so
  `use_dpop_nonce` does not apply (4.5.5).
* The client may use this grant type. The IdP trusts the RAS identified
  by `audience` and has established its support for the DPoP-bound JWT
  grant. The IdP can resolve the user's subject identifier and the
  actor's client identifier there.
* The chain authorization and current policy permit the actor, the
  `audience`, the requested `resource`, and the granted scope or
  authorization details, alone and in combination, and the continuation is
  within every limit.
* The IdP can access reservation, hop, and limit state for the request.
* For assertion issuance cases, the IdP trusts the CAI for the RAS, the
  actor authenticates to the CAI and proves possession of its key, and the
  RAS authorization is active and eligible for continuation.
* For recovery cases, the IdP offers idempotent retry; the reservation is
  ISSUED, the retry window has not ended, and the grant is unexpired. The
  request is the first request again, with fresh client authentication and
  a new DPoP proof for the same key.

## Authorization

### 1. Some requested scopes permitted

* State: policy permits `mail.read` but not `mail.send` at the audience.
  The IdP grants the permitted subset rather than refusing the request.
* Request: continuation exchange with `scope=mail.read mail.send`.
* Response: success. The response and the ID-JAG carry the granted
  `scope`, `mail.read`.
* Resulting state: the assertion is reserved; one child hop is recorded.
* Sections: 4.5.3 (check 7), 4.5.3.2, 4.5.4, 4.7, B.3.1.

### 2. Details-only request, no detail granted

* State: policy permits no authorization detail that the IdP could derive
  from the request.
* Request: `authorization_details` with one detail and no `scope`.
* Response: `invalid_authorization_details`.
* Resulting state: no reservation and no hop. The assertion can be
  presented again until it expires.
* Sections: 4.5.3 (check 7), 4.5.3.2, 4.5.5, 4.7.

### 3. Mixed request, every detail omitted

* State: policy permits the requested scope and no requested detail. The
  detail conforms to its type's definition, and the IdP implements that
  type's authorization semantics. The IdP filters details rather than
  refusing them, and derives none from `scope`.
* Request: `scope=mail.read` and `authorization_details` with one detail.
* Response: success. The response carries `"authorization_details": []`.
  The ID-JAG carries `scope` and can omit `authorization_details`.
* Resulting state: the assertion is reserved; one child hop is recorded.
* Contrast: an IdP that refuses the detail instead returns
  `invalid_authorization_details`.
* Contrast: if the requested detail has an unknown type, the IdP
  returns `invalid_authorization_details` even though `mail.read`
  is permitted. It issues no grant and records no reservation or hop.
* Sections: 4.5.3 (check 7), 4.5.3.2, 4.5.4, 4.5.5, 4.7.

### 4. Values permitted alone, not in combination

* State: each requested value is permitted, but policy does not permit the
  granted resource, scope, and authorization detail values together. The
  grant the IdP selects contains every requested value, and the IdP does
  not narrow it to a combination that policy permits.
* Request and response, by request shape:

  | Request carries | Response |
  |---|---|
  | `scope` and `authorization_details` | `invalid_scope` |
  | `scope` only | `invalid_scope` |
  | `authorization_details` only | `invalid_authorization_details` |
  | Neither (policy default scope) | `invalid_scope` |

* Resulting state: no reservation and no hop.
* Sections: 4.5.3 (check 7), 4.5.3.2, 4.5.5, 4.7.

### 5. No requested resource granted

* State: the chain authorization and current policy permit none of the
  requested resources, so the IdP grants none of them.
* Request: continuation exchange with one `resource` value.
* Response: `invalid_target`.
* Variant: the request carries two `resource` values and a `scope`, and
  the RAS governs only the first resource. The IdP grants that resource
  and omits the other instead of rejecting the request, then grants none
  of the requested scopes. The IdP does not reject the request because
  of `resource`, so the response is `invalid_scope`.
* Resulting state: no reservation and no hop. The assertion can be
  presented again until it expires.
* Sections: 4.5.3 (check 7), 4.5.3.2, 4.5.5, 4.7.

## Tenant and Trust Changes

### 6. Tenant disables the actor after issuance

* State: after the grant is issued, the tenant disables the client for
  the chain's tenant. Its registration remains.
* Request: the first request again.
* Response: the original grant, unchanged.
* Resulting state: unchanged; no hop and no budget consumed.
* Contrast: the table compares disabling the client with removing its
  registration in the chain's tenant. When the registration in the chain's
  tenant is removed, the client still authenticates, and may still use this
  grant type, through a registration in another tenant only. Without that
  permission, a fresh assertion returns `unauthorized_client`, which
  precedes check 4 (4.5.5). Recovery omits that permission check (7.2).

  | Request | Client disabled, registration kept | Registration in the chain's tenant removed |
  |---|---|---|
  | Fresh assertion | `access_denied` (check 7) | `invalid_request` (check 4) |
  | Recovery of the issued grant | the original grant, unchanged | `invalid_request` (actor identity) |
  | Fresh assertion, chain also revoked | `invalid_continuation` (check 6 precedes check 7) | `invalid_request` (check 4 precedes check 6) |

* Sections: 4.5.3 (checks 4, 6 and 7), 4.5.3.2, 4.5.5, 4.5.6.2, 7.2.

### 7. Tenant withdraws permission to continue the chain

* State: tenant policy withdraws the chain's permission to continue. The
  IdP still recognizes the presented handle as identifying a hop on that
  chain.
* Request: a first presentation of an assertion for a hop on the chain, or
  the first request again for an ISSUED reservation.
* Response: `invalid_continuation` in both cases.
* Resulting state: the chain has ended. The client recovers only through a
  new root exchange.
* Contrast: the chain remains active. The IdP issues an ID-JAG for H1
  from an assertion identifying H0. The response is lost and the
  administrator revokes only H1. On a matching retry within the
  retry window, the IdP returns the same unexpired ID-JAG because
  the revocation check covers H0 and its ancestors. H1 remains revoked.
  An otherwise valid first presentation of an assertion identifying
  H1 returns `invalid_continuation`.
* Variant: instead of a policy withdrawal, the chain reaches the
  maximum lifetime set by its chain authorization. Both requests
  return `invalid_continuation`, including recovery of an issued
  grant that has not expired. The chain has ended.
* Two-chain variant: two chains share a chain authorization whose
  maximum lifetime is 24 hours. The IdP established the first at 09:00
  and the second at 15:00. At 10:00 the next day, a first presentation
  for a hop on the first chain returns `invalid_continuation`. An
  otherwise valid first presentation for a hop on the second chain
  succeeds. Every hop on both chains, including the roots, still
  counts toward the shared hop-count limit. The shared rate limit
  counts new continuations from either chain within its window.
* Sections: 4.5.3 (check 6), 4.5.5, 4.8, 5, 5.1, 5.3, 5.4, 7, 7.2.

### 8. Tenant withdraws trust in the CAI after issuance

* State: after the grant is issued, the tenant withdraws its trust in the
  CAI that issued the assertion.
* Request: the first request again.
* Response: the original grant, unchanged.
* Resulting state: unchanged; no hop and no budget consumed.
* Contrast: a first presentation of another assertion from that CAI fails
  the format and signature or issuer trust check with `invalid_request`.
* Sections: 4.5.3 (checks 2 and 3), 4.5.3.1, 4.5.5, 6.3, 7, 7.2.

## Recovery and Lifetimes

### 9. Assertion expired, grant and retry window live

* State: the reservation is ISSUED; the retry window has not ended; the
  grant is unexpired; the current time is at or after the assertion's
  `exp` plus the IdP's permitted clock skew.
* Request: the first request again.
* Response: the original grant, unchanged. If the response includes
  `expires_in`, it gives the grant's remaining lifetime.
* Resulting state: unchanged; no hop and no budget consumed.
* Sections: 4.5.3 (check 5), 4.5.5, 4.7, 7, 7.2.

### 10. Grant expired, retry window live

* State: the reservation is ISSUED; the retry window has not ended; the
  grant has expired.
* Request: the first request again.
* Response: `invalid_request`.
* Resulting state: unchanged. The client obtains a fresh assertion.
* Sections: 4.5.5, 4.8, 7, 7.2.

### 11. Retry after `invalid_grant`

* State: the first presentation failed with `invalid_grant` on a rate
  limit, so no reservation exists.
* Request: the same assertion with fresh client authentication and a new
  DPoP proof, after the policy-defined window.
* Response: success while the current time is before the assertion's `exp`
  plus the IdP's permitted clock skew; `invalid_request` at or after that
  time.
* Resulting state: on success, the assertion is reserved and one child hop
  is recorded.
* Sections: 4.5.3 (checks 5 and 6), 4.5.5, 4.7, 4.8, 5.4.

### 12. Request changed during recovery

* Request: the first request again, except with a different set of
  scopes.
* Response: `invalid_request`.
* Resulting state: the reservation and the issued grant are unchanged. The
  first request again, unchanged, then returns the original grant.
* Contrast: if only the client registration differs, and the new
  registration maps to the same canonical actor in the chain's tenant
  and proves the `cnf` key, the response is the original grant. The
  fingerprint covers the canonical actor identity, not the
  registration. A proof with a different key results in
  `invalid_dpop_proof`.
* Redemption after recovery: the recovered ID-JAG still names
  `wiki-gw-27` at WikiRAS. If the client authenticates there as
  `wiki-gw-28`, a different client, WikiRAS returns `invalid_grant`
  even with a valid proof for the bound key.
* Variant: after recovery through another IdP registration, the
  client presents the unredeemed ID-JAG and a fresh proof of the
  bound key. WikiRAS accepts the proof without client authentication,
  uses `wiki-gw-27` from the grant and issues an access token.
* Sections: 4.5.5, 4.5.6.1, 4.5.6.2, 4.6.4, 4.7, 4.8, 7, 7.1, 7.2, 8.3.

## Simultaneous Failures

### 13. Client authentication fails and the retry window has ended

* State: the reservation is ISSUED, and the retry window has ended.
* Request: the first request again, with invalid client authentication.
* Response: `invalid_client`.
* Resulting state: the reservation and the issued grant are unchanged.
* Contrast: with valid client authentication and an invalid DPoP proof,
  the request is outside the retry window, so the IdP validates it and
  returns `invalid_dpop_proof`.
* Sections: 4.5.3, 4.5.5, 4.7, 7, 7.2.

### 14. DPoP proof is invalid and the chain is revoked

* State: an ancestor of the presented hop is revoked.
* Request: a first presentation, or the first request again for an ISSUED
  reservation, with an invalid DPoP proof.
* Response: `invalid_dpop_proof` in both cases.
* Resulting state: no reservation is created or modified.
* Sections: 4.5.3 (checks 4 and 6), 4.5.5, 4.7, 7, 7.2.

### 15. Unsupported authorization detail and invalid DPoP proof

* State: the IdP does not implement the authorization semantics of the
  requested authorization detail's type.
* Request: a first presentation with `authorization_details` containing
  that detail, no `scope`, and an invalid DPoP proof.
* Response: `invalid_dpop_proof`. The request-parameter check verifies only
  that `authorization_details` is a JSON array of objects. The
  authorization check evaluates the detail's type after the DPoP proof.
* Resulting state: no reservation and no hop.
* Contrast: with a valid DPoP proof, the IdP returns
  `invalid_authorization_details`.
* Sections: 4.5.3 (checks 1, 4, and 7), 4.5.3.2, 4.5.5, 4.7.

### 16. Malformed resource and a revoked ancestor

* State: an ancestor of the presented hop is revoked.
* Request: a first presentation whose `resource` value is not an absolute
  URI.
* Response: `invalid_target`. The request-parameter check, which checks
  the syntax of `resource` values, precedes the chain-state check.
* Resulting state: no reservation and no hop.
* Contrast: if the `resource` value is well-formed but not permitted,
  the response is `invalid_continuation`. The chain-state check precedes
  the authorization check.
* Contrast: at an IdP that offers idempotent retry, the assertion has
  an ISSUED reservation within its retry window, and the request
  carries the same malformed `resource` and an invalid DPoP proof. The
  response is still `invalid_target`. The request-parameter check
  precedes the decision on recovery, so the response does not reveal
  the reservation.
* Sections: 4.5.3 (checks 1, 6 and 7), 4.5.3.2, 4.5.5, 4.7, 7.2.

## Replay

### 17. Replay at an IdP without retry

* State: the IdP offers no idempotent retry. An earlier presentation of the
  assertion succeeded, so the assertion is reserved.
* Request: the same assertion again, with a valid DPoP proof.
* Response: `invalid_request`. The request is validated and fails the
  replay check.
* Resulting state: the reservation is unchanged, and no hop is recorded.
* Sections: 4.5.3 (check 5), 4.5.5, 4.7.

### 18. Replay with an invalid DPoP proof at an IdP without retry

* State: the IdP offers no idempotent retry. An earlier presentation of the
  assertion succeeded, so the assertion is reserved.
* Request: the same assertion again, with an invalid DPoP proof.
* Response: `invalid_dpop_proof`. The request is validated, and the
  current actor and binding check precedes the replay check.
* Resulting state: the reservation is unchanged, and no hop is recorded.
* Contrast: at an IdP that offers idempotent retry, the first request
  again, within the retry window and while the grant is unexpired, with
  the same invalid DPoP proof also returns `invalid_dpop_proof`. The
  request matches the ISSUED reservation's `subject_token` hash, so the IdP
  processes it as recovery, and recovery checks the fingerprint before the
  DPoP proof.
* Sections: 4.5.3 (checks 4 and 5), 4.5.5, 4.7, 7, 7.1, 7.2.

## Concurrency and Availability

### 19. Concurrent identical first presentations

* Request: two requests with the same assertion and parameters, each with
  its own client authentication and DPoP proof, arriving at two IdP
  instances at the same time.
* Response: one request acquires the reservation and succeeds. The other
  gets no grant of its own. Its response depends on the reservation's
  state when the IdP routes it:
  * no reservation yet: the request is validated, but only the first
    request can acquire the reservation, so it gets `invalid_request`;
  * RESERVED: the request is validated and fails the replay check
    with `invalid_request`;
  * ISSUED, at an IdP with idempotent retry and within its retry window:
    the `subject_token` hash matches, so the IdP processes the request as
    recovery and returns the same grant; or
  * ISSUED, at an IdP without idempotent retry: the request is validated
    and fails the replay check with `invalid_request`.
* Resulting state: at most one grant and one child hop.
* Variant: the first instance fails after issuing the grant but before
  returning it. The second instance processes the matching request
  while the assertion and grant are unexpired. An IdP offering
  idempotent retry returns the original grant within its retry window.
  Without idempotent retry, the IdP returns `invalid_request`. Neither
  outcome creates another hop.
* Sections: 4.5.3 (check 5), 4.5.5, 4.7, 7, 7.1, 7.2.

### 20. The last available hop

* State: the chain has room for one more hop under its hop-count limit.
* Request: two otherwise valid first presentations of different
  assertions for hops on the chain, arriving at two IdP instances at the
  same time.
* Response: at most one succeeds. A request rejected because the
  continuation would exceed the hop-count limit gets `invalid_grant`.
* Resulting state: at most one additional hop. A request rejected by the
  hop-count limit leaves no reservation and consumes no continuation
  budget, so its assertion can be presented again until it expires.
* Variant: the requests continue different chains associated with the
  same chain authorization. Each has room for another hop, but their
  shared hop-count limit allows only one more. At most one request
  succeeds across both chains. The same refusal and reservation rules
  apply.
* Root retry: a new root uses the last hop under a shared hop-count
  limit. The client loses the response and repeats the otherwise
  authorized root exchange. If the IdP issues a new ID-JAG, it omits
  the handle and creates no chain. An IdP returning the original
  ID-JAG returns its original handle. Neither outcome adds a hop.
* Rotated refresh token: the chains are anchored to a grant. After the
  shared hop-count limit is exhausted, the root client presents a
  rotated refresh token of the same grant in a new root exchange. The
  shared limit still applies, so the IdP omits the handle and creates
  no chain.
* Contrast: the new root exchange under the same grant is for a
  separately authorized task, which policy restricts to different
  targets and actors. The root facts match, but the restrictions
  differ, so the IdP establishes the chain under a new chain
  authorization with those restrictions. The exhausted shared limit
  does not apply to it.
* Contrast: the earlier chain authorization has been revoked. The new
  root exchange cannot use it. The IdP establishes a chain only if
  current policy permits continuation, under a new chain
  authorization.
* Separate authorizations: the IdP associates chain A with chain
  authorization X. The root exchange for chain B meets the conditions
  in 5.1 for X, but the IdP creates a new authorization Y for B.
  X and Y each have a shared limit of two hops. Both roots count
  against X, and only B's root counts against Y. A continuation from
  B fails with `invalid_grant` because X's limit is exhausted.
* Revocation: the IdP revokes X. A ends and X's limit no longer
  applies to B. A fresh assertion for B succeeds, consuming Y's last
  hop. A further continuation from B fails with `invalid_grant` under
  Y's limit.
* Contrast: if the IdP revokes only A, X remains in place. The same
  continuation from B still fails with `invalid_grant` under X's limit.
* Contrast: if both chains use the same chain authorization, revoking
  it ends both chains. An otherwise valid first presentation for a
  recognized hop on either chain gets `invalid_continuation`.
* Sections: 4.1.2, 4.5.3 (check 6), 4.5.5, 4.7, 4.8, 5.1, 5.3, 5.4.

### 21. Shared state unavailable

* State: some IdP state is temporarily unavailable, as each row shows.
  The client authenticates successfully.
* Request: an otherwise valid first presentation, or, at an IdP that
  offers idempotent retry, an otherwise valid recovery of an ISSUED
  reservation.
* Response:

  | Unavailable state | First presentation | Recovery |
  |---|---|---|
  | Reservation | HTTP 503 | HTTP 503 |
  | Hop or ancestor state | HTTP 503 | HTTP 503 |
  | Limit state only | HTTP 503 | the original grant |
  | Any, request malformed | request-parameter error | the same error |

  A 503 response may include a `Retry-After` header field. Recovery
  does not check limits, so it does not need limit state.
* Resulting state: a 503 or request-parameter error creates or
  modifies no reservation and records no hop. A recovery returns the
  grant unchanged and consumes no budget.
* Variant: a root exchange that would establish a chain while hop or
  limit state is unavailable gets 503. The IdP does not issue an
  ID-JAG without a handle instead. A root exchange that tenant policy
  does not permit to continue, or whose subject token resolves to no
  lifecycle anchor, gets an ordinary ID-JAG without that state.
* Sections: 4.1.2, 4.5.3, 4.5.5, 4.7, 5.4, 7, 7.2.

### 22. Client authentication fails and shared state is unavailable

* State: reservation, hop, or limit state is temporarily unavailable
  to the IdP.
* Request: a first presentation with invalid client authentication.
* Response: `invalid_client`. A client authentication failure precedes the
  503 response.
* Resulting state: no reservation is created or modified, and no hop is
  recorded.
* Sections: 4.5.5.

## Assertion Issuance

### 23. Scheduled task with durable RAS state

* State: the RAS holds a durable task authorization bound to H0 and
  designating the actor. The scheduler sends the task identifier.
* Request to the Transaction Token Service: the designated actor
  authenticates, proves possession of its key, and names the task. The
  service checks that the task is active and assigned to the actor, reads
  H0 from task state, and returns a Transaction Token that carries H0
  (B.3).
* Request to the CAI: a Token Exchange request with that Transaction Token
  as the subject token, client authentication, and a DPoP proof (4.4.3).
* Response: unless a condition the domain adds for issuing fails, the CAI
  issues an assertion whose handle is H0, whose `act` identifies the actor,
  and whose `cnf` carries the `jkt` thumbprint of the actor's proven key.
  Before issuing, the CAI confirms against the RAS's task state that H0
  is bound to the active task authorization (4.4.2.1). The CAI does not
  accept a handle supplied by the scheduler.
* Resulting state: the IdP reserves the assertion only when it is
  presented and validated.
* Variant: a RAS that acts as its own CAI resolves the named task to its
  own task authorization and reads H0 from it, with no carrier. It has no
  subject token for Token Exchange, so it uses another issuance method
  (4.4.7). That method replaces the request parameters, subject token
  types, response format, and error codes. Actor authentication, proof of
  possession of the key in `cnf`, the conditions of 4.4.1.2, the ban on
  renewable credentials, and the issuer check of 4.4.5 still apply.
* Variant: the Transaction Token is valid, but its handle differs from
  the handle bound to the task authorization. The CAI returns
  `invalid_request` and issues no assertion.
* Sections: 4.4, 4.4.1, 4.4.1.1, 4.4.1.2, 4.4.2, 4.4.2.1, 4.4.3, 4.4.4,
  4.4.5, 4.4.6, 4.4.7, 4.7, 8.2, B.3.

### 24. Authorization details in the assertion issuance request

* State: the client holds an access token for a RAS authorization that is
  bound to a handle.
* Request to the CAI: a Token Exchange request with the access token as the
  subject token, client authentication, and a DPoP proof, that also
  includes `authorization_details`.
* Response: `invalid_request`. The client must not send
  `authorization_details` to the CAI (4.4.3), and the CAI returns
  `invalid_request` for a prohibited parameter (4.4.6).
* Resulting state: no assertion is issued.
* Contrast: the client requests authorization details in the continuation
  request instead (4.5.1). A request to the CAI that includes `audience`,
  `resource`, or `scope` gets the same response.
* Sections: 4.4.3, 4.4.6, 4.5.1.

## Confirmation Claim

### 25. Unknown member in `cnf`

* State: the assertion's `cnf` claim contains `jkt` and a member the IdP
  does not understand, such as `"example_ext": "v1"`.
* Request: a first presentation, with a DPoP proof for the `jkt` key.
* Response: success. The IdP ignores the unknown member.
* Resulting state: the assertion is reserved; one child hop is recorded.
* Sections: 3.2, 4.5.3 (check 2), 4.5.3.1.

### 26. Excluded confirmation method in `cnf`

* State: the assertion's `cnf` claim contains `jkt` and `x5t#S256`.
* Request: a first presentation, with a DPoP proof for the `jkt` key.
* Response: `invalid_request`. The assertion fails check 2 (format and
  signature).
* Resulting state: no reservation, and no hop is recorded.
* Contrast: the response is the same if `cnf` contains `jwk`, `jwe`,
  `kid`, `jku`, or `osc` instead of `x5t#S256`, or contains no `jkt`, and
  also if the DPoP proof is invalid. Check 2 precedes the DPoP proof
  check (check 4).
* Sections: 3.2, 4.5.3 (checks 2 and 4), 4.5.3.1, 4.5.5.

## Signing Keys

### 27. Signing key trusted only for another tenant

* State: the CAI signs with a separate key for each tenant it serves, and
  the IdP trusts each key only for its own tenant. The assertion is
  otherwise valid, but it is signed with the key for another tenant, not
  the tenant recorded for the hop.
* Request: a first presentation.
* Response: `invalid_request`. The signature verifies with a key from the
  issuer's trusted configuration (check 2), but the IdP does not trust that
  key for the hop's tenant and RAS (check 3).
* Resulting state: no reservation, and no hop is recorded.
* Contrast: the response is the same if the DPoP proof is also invalid,
  because issuer trust (check 3) precedes the DPoP check (check 4).
* Sections: 4.5.3 (checks 2, 3 and 4), 4.5.3.1, 4.5.5, 6.3.

## Authorization Error Choice

### 28. Resource and scope both rejected

* State: the chain authorization and current policy permit none of the
  requested resources and none of the requested scopes.
* Request: continuation exchange with one `resource` value and
  `scope=mail.read`.
* Response: `invalid_target` or `invalid_scope`. The IdP can return the
  error for either failure.
* Resulting state: no reservation and no hop. The assertion can be
  presented again until it expires.
* Contrast: if the tenant has also disabled the actor, the response is
  `access_denied`. The actor check precedes the other authorization
  checks.
* Contrast: if the `audience` does not identify a RAS the IdP trusts,
  the response is `invalid_target`, although no resource or scope can
  then be granted. The target checks precede grant processing.
* Contrast: if the `audience` identifies a trusted RAS but the requested
  audience is not permitted, the response is `access_denied`, although
  no resource or scope can then be granted. Target authorization
  precedes grant processing.
* Contrast: if a `resource` value is malformed, the response is
  `invalid_target` even if the tenant has disabled the actor. The
  request-parameter check precedes the authorization check.
* Contrast: if the request also includes an `authorization_details`
  object of an unsupported type, the response is
  `invalid_authorization_details`. That error takes precedence over
  the resource and scope errors.
* Sections: 4.5.3 (checks 1 and 7), 4.5.3.2, 4.5.5, 4.7.

## Assertion Issuance Errors

### 29. CAI without authority for the actor

* State: the client holds a valid access token for a RAS authorization
  that is bound to a handle. The actor belongs to another trust domain,
  and the CAI has no authority to attest to its association with the
  RAS authorization.
* Request to the CAI: a Token Exchange request with the access token as the
  subject token, client authentication, and a DPoP proof.
* Response: `access_denied`. The token is valid, so a new subject token
  does not resolve the error.
* Resulting state: no assertion is issued.
* Contrast: if the CAI has authority for the actor but the token
  carries a different handle, the response is `invalid_request`.
* Contrast: a workload presents a valid Transaction Token that it
  received unmodified on a downstream call. No authenticated state in
  the domain designates it for the request, so the response is
  `access_denied`.
* Sections: 4.4.1.1, 4.4.1.2, 4.4.6.

## Delegation and Hop Count

### 30. Root ID-JAG without act

* State: AgentApp obtained the root ID-JAG for H0. It has no `act`.
* Request: ToolGateway presents an assertion for H0 to obtain an
  ID-JAG for WikiRAS.
* Response: success. The ID-JAG identifies ToolGateway in `act`
  with no nested actor. Its `client_id` is ToolGateway's identifier
  at WikiRAS.
* Resulting state: the assertion is reserved and H1 is a child of
  H0. AgentApp remains the recorded root client. The single actor
  in the ID-JAG does not mean the chain has no earlier hop.
* Contrast: if the root ID-JAG carried an `act` identifying
  AgentApp, ToolGateway's `act` would nest that object unchanged.
* Contrast: if the root ID-JAG carried `{"sub":"tool-gateway"}` as
  its `act`, the missing `iss` prevents a match. ToolGateway's new
  actor object nests that original object unchanged. This case
  assumes no additional profile requires `iss` on the root actor.
* Variant: the root client also runs as a workload in the accepting
  RAS's domain. It obtains a root ID-JAG without `act` and later
  continues from that root itself. The child ID-JAG names the root
  client as the current actor. If another actor continues from that
  child, its ID-JAG nests the root client's actor object unchanged.
* Sections: 4.1.3, 4.6.2, 4.6.3, 4.7, 5.1.

### 31. A different actor continues from one branch

* State: H1 and H2 are children of H0. The ID-JAG for H1 identifies
  ExpenseService in `act`. The IdP's policy added the extension
  member `"team": "travel"` to that object. H2 names another actor.
* Request: TravelService presents an assertion for H1. Its `act`
  identifies TravelService alone.
* Response: success. The ID-JAG's outermost actor is TravelService.
  Its nested `act` is the entire H1 actor object, including `team`.
  The actor from H2 is absent.
* Resulting state: the assertion is reserved and one child of H1
  is recorded. H2 is unchanged.
* Contrast: if policy forbids disclosing `team` to the target RAS or
  the requesting client, the response is `access_denied`. No grant
  with a shortened actor object is issued. No reservation or child
  hop is created.
* Recovery: if policy first forbids disclosure of `team` after
  issuance, an otherwise valid recovery returns the same grant,
  including `team`. The IdP records no new hop. A fresh assertion
  for the same request results in `access_denied` and remains
  unreserved. The result is the same when another registration that
  maps to TravelService recovers the grant with the same key, even
  if policy forbids disclosing `team` to that registration (case 12).
* Contrast: if the IdP temporarily cannot read H1's grant state,
  the response is HTTP 503. There is no reservation or new hop.
* Redemption variant: the target RAS supports `jwt-dpop` and applies
  the OAuth Actor Profile for Delegation but refuses pre-chained
  assertions. It rejects the nested ID-JAG with `invalid_grant`.
  The child hop remains issued. The RAS issues no access token.
* Sections: 4.5.3.2, 4.5.5, 4.6.2, 4.6.4, 4.7, 7.2, 9, B.2.3.

### 32. Same actor at the last available hop

* State: H1's ID-JAG identifies ToolGateway in the outermost `act`
  and includes a nested actor. One hop remains under the hop-count
  limit. The IdP offers idempotent retry.
* Request: ToolGateway continues from H1 using the same canonical
  actor pair.
* Response: success. The entire `act` value from H1 is unchanged.
* Resulting state: the assertion is reserved and one new child of
  H1 consumes the last hop.
* Recovery: repeating the request within the retry window with fresh
  authentication and proof returns the same unexpired grant. The
  IdP records no further hop.
* Contrast: a fresh assertion for H1 fails with `invalid_grant`
  even if the actor is unchanged. It remains unreserved.
* Sections: 4.5.3 (check 6), 4.6.2, 5.4, 7, 7.2.

## Repeated Redemption

### 33. Distinct authorizations for one hop

* State: the RAS permits a second redemption of the same ID-JAG
  after the first access token expires. Both redemptions identify
  H0. The first authorization supports an active, eligible task.
  The second authorization is active but ineligible for continuation.
* Request: the workload requests an assertion at the CAI using the
  second access token. It is valid for the resource the workload
  operates.
* Response: `invalid_request`. The task's eligibility cannot satisfy
  the check for the second authorization.
* Resulting state: no assertion is issued. The existing task can
  still continue as in case 23. Neither redemption creates a new hop.
* Contrast: if only the second authorization is eligible, the CAI
  issues an assertion for that authorization and refuses a Token
  Exchange for the ineligible task with `invalid_request`.
* Cache variant: ToolGateway has a valid wiki token obtained under
  the first authorization. It covers the new lookup. The user, tenant,
  actor, key, and source hop all match. The incoming call uses the
  ineligible second authorization, so ToolGateway skips the cached token.
  It requests a new assertion and receives `invalid_request` from
  GatewayRAS. It makes no wiki call.
* Forwarded request: a separate CAI receives a valid Transaction
  Token carrying H0. The assignment identifies the second, ineligible
  authorization. The CAI returns `invalid_request` even though the
  first authorization is eligible and bound to the same handle.
* Introspection variant: a separate CAI introspects the second access
  token. The response has `active` set to `true` and carries H0 in
  `identity_continuation_handle`. RAS state records the second
  authorization as ineligible, so the CAI returns `invalid_request`.
  The handle establishes the binding, not eligibility.
* Sections: 4.3, 4.3.1, 4.4.1.2, 4.4.2, 4.4.2.1, 4.4.6, A.3, B.1.6,
  B.2.2.

## Gateway Response Processing

### 34. IdP trust and metadata

* Request: ToolGateway exchanges an incoming access token at GatewayRAS.
* Response: GatewayRAS returns an assertion and the issuer identifier
  of an IdP that ToolGateway trusts for another RAS but not for
  continuation from GatewayRAS.
* Resulting state: ToolGateway sends neither the assertion nor client
  credentials to that IdP, even if its metadata names the same issuer.
* Contrast: if the IdP is trusted but the metadata's `issuer` differs
  from the returned identifier, ToolGateway stops. If a trusted IdP
  publishes no metadata, ToolGateway uses the endpoint configured
  for that issuer.
* Sections: 4.4.5, 4.4.7, B.1.3.

### 35. Unexpected token type

* Request: ToolGateway requests a continuation assertion at GatewayRAS
  or an ID-JAG at the IdP.
* Response: a successful response has `token_type` set to `N_A` but
  `issued_token_type` is missing or identifies a different token type.
* Resulting state: ToolGateway does not forward the returned value
  to the next endpoint. The gateway's check does not undo issuance.
* Sections: 4, 4.4.5, 4.5.4, B.1.3, B.1.4.

### 36. Missing or mismatched ID-JAG binding

* Request: ToolGateway presents an assertion bound to its DPoP key
  and proves possession of that key at the IdP.
* Response: the IdP returns an ID-JAG without `cnf.jkt` or with
  the thumbprint of a different key.
* Resulting state: ToolGateway detects the error when it checks the
  binding. It stops without sending a redemption request to WikiRAS.
* Sections: 4.5.2, 4.6.4, B.1.5.

### 37. Target grant support and access token binding

* State: WikiRAS supports the DPoP-bound JWT grant but does not
  implement continuation. The IdP knows of this support from prior
  configuration. WikiRAS publishes no metadata.
* Request: ToolGateway redeems a correctly bound ID-JAG with a fresh
  DPoP proof for the bound key.
* Response: WikiRAS issues a bearer access token as permitted by the
  base profile.
* Resulting state: the access token can authorize a wiki call under
  local policy. WikiRAS ignores the handle.
* Contrast: a continuation-aware RAS accepting the same grant must
  bind the access token to the same key and return `token_type` of
  `DPoP`, even if the authorization is ineligible for continuation.
* Contrast: if the IdP trusts WikiRAS but knows only of support for
  `jwt-bearer`, the continuation exchange fails with `invalid_target`
  at the IdP. No assertion is reserved and no child hop is created.
  The same applies if the IdP has no information about grant support.
* Sections: 4.3, 4.5.3.2, 4.6.4, 4.7, 6.2, B.1.5.

## Session Identifiers

### 38. Session identifier in the assertion

* Request: a first presentation of a signed assertion with a top-level
  `SessionIndex` claim.
* Response: `invalid_request` at the assertion format check, as for
  a top-level `sid` claim.
* Resulting state: no reservation and no new hop.
* Sections: 3.2, 4.5.3 (check 2), 4.5.3.1, 4.7, 5.2.

## Actor Mapping

### 39. CAI and IdP map the actor differently

* State: ToolGateway's client identifier is `gateway-local-42` at
  GatewayRAS and `tool-gateway` at the IdP. The IdP maps its
  registration to the canonical actor identity
  (`https://gateway.example/`, `tool-gateway`). GatewayRAS, acting as
  CAI, copies the `sub` of ToolGateway's client authentication into
  `act`, giving (`https://gateway.example/`, `gateway-local-42`).
* Request: a first presentation of that assertion, with ToolGateway's
  client authentication at the IdP and a valid DPoP proof.
* Response: `invalid_request`. The `act` claim does not match the
  authenticated client's canonical actor identity (check 4).
* Resulting state: no reservation and no hop. Presenting the same
  assertion again fails the same way. A fresh assertion from a CAI
  that uses the IdP's mapping succeeds.
* Contrast: GatewayRAS has no trusted mapping for ToolGateway. It
  returns `access_denied` and issues no assertion, so no request
  reaches the IdP.
* Sections: 4.4.1.2 (check 3), 4.4.6, 4.5.3 (check 4), 4.5.6.1, A.2,
  B.1.1.

## Resource Restrictions

### 40. Omitted resource at a RAS serving several APIs

* State: WikiRAS serves the wiki and search APIs. The chain
  authorization permits only the wiki API. The IdP selects
  `https://api.wiki.example/` as the default resource.
* Request: a continuation exchange for WikiRAS with `scope=wiki.read`
  and no `resource` parameter.
* Response: success. The ID-JAG restricts `resource` to the wiki API.
  An ID-JAG covering both APIs would exceed the chain authorization.
* Resulting state: the assertion is reserved and one child hop is
  recorded.
* Contrast: if the only configured default is the search API, the
  IdP cannot select a permitted default. It requires an explicit
  `resource`, returns `invalid_target` and records no reservation
  or child hop.
* Contrast: if the chain authorization and current policy permit a
  grant covering all resources at WikiRAS, the IdP can issue that
  grant without a `resource` claim.
* Sections: 4.5.1, 4.5.3 (check 7), 4.5.3.2, 4.5.4, 4.7, 5.1.
