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
* The request conforms to 4.4.1. Unless the case says otherwise, it carries
  neither `scope` nor `authorization_details`, and a policy default scope
  exists.
* The client authenticates afresh on each request, its canonical actor
  identity resolves within the chain's tenant and matches `act`, and its
  DPoP proof is valid for the `cnf` key.
* An invalid DPoP proof has a defect other than its nonce, so
  `use_dpop_nonce` does not apply (4.4.4).
* The IdP checks the DPoP proof in the listed order. An IdP that validates
  the proof before the assertion (4.4.4) returns `invalid_dpop_proof` for
  an invalid proof after check 1 and before any error from check 2,
  check 3, or the `act` comparison in check 4.
* The client may use this grant type. The IdP trusts the RAS identified
  by `audience` and has established its support for the DPoP-bound JWT
  grant. The user's account at the IdP is enabled. The IdP can resolve
  the user's subject identifier and the client's identifier there.
* The chain authorization and current policy permit the actor, the
  `audience`, the requested `resource`, and the granted scope or
  authorization details, alone and in combination, and the continuation is
  within every limit.
* The IdP can access reservation, chain, hop, and limit state for the
  request.
* The IdP retains the state of ended chains, so it can still resolve their
  handles (5).
* For assertion issuance cases, the IdP trusts the CAI for the RAS, the
  actor authenticates to the CAI and proves possession of its key, and the
  RAS authorization is active and bound to the handle.
* For retry cases, the IdP offers idempotent retry (4.4.4.4), it has issued
  the grant for the reserved assertion, and the assertion and the grant are
  unexpired. The request is the first request again, from the same
  client with the same parameters, fresh client authentication, and a
  new DPoP proof for the same key.

## Authorization

### 1. Some requested scopes permitted

* State: policy permits `mail.read` but not `mail.send` at the audience.
  The IdP grants the permitted subset rather than refusing the request.
* Request: continuation exchange with `scope=mail.read mail.send`.
* Response: success. The response and the ID-JAG carry the granted
  `scope`, `mail.read`.
* Resulting state: the assertion is reserved; one child hop is recorded.
* Retry: the response is the original grant, unchanged, and reports the
  granted `scope`, `mail.read`.
* Sections: 4.4.4 (check 7), 4.4.4.2, 4.4.4.3, 4.4.4.4, 4.4.6, B.1.7.

### 2. Details-only request, no detail granted

* State: policy permits no authorization detail that the IdP could derive
  from the request.
* Request: `authorization_details` with one detail and no `scope`.
* Response: `invalid_authorization_details`.
* Resulting state: no reservation and no hop. The assertion can be
  presented again until it expires.
* Sections: 4.4.4 (check 7), 4.4.4.2, 4.4.4.3.

### 3. Mixed request, every detail omitted

* State: policy permits the requested scope and no requested detail. The
  detail conforms to its type's definition, and the IdP implements that
  type's authorization semantics. The IdP derives no detail from
  `scope`.
* Request: `scope=mail.read` and `authorization_details` with one detail.
* Response: success. The response carries `"authorization_details": []`.
  The ID-JAG carries `scope` and can omit `authorization_details`.
* Resulting state: the assertion is reserved; one child hop is recorded.
* Retry: the response again includes `"authorization_details": []`, even
  if the original ID-JAG omitted the claim.
* Contrast: if the requested detail has an unknown type, the IdP
  returns `invalid_authorization_details` even though `mail.read`
  is permitted. It issues no grant and records no reservation or hop.
* Sections: 4.4.4 (check 7), 4.4.4.2, 4.4.4.3, 4.4.4.4, 4.4.6.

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
* Sections: 4.4.4 (check 7), 4.4.4.2, 4.4.4.3.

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
* Sections: 4.4.4 (check 7), 4.4.4.2, 4.4.4.3.

### 51. Authentication context too weak for the target

* State: the `acr` available at the root exchange meets policy for
  `tickets.read`. Policy requires a stronger `acr` for `tickets.write`
  and otherwise permits it.
* Request: a continuation exchange with `scope=tickets.write`.
* Response: `invalid_scope`, or `insufficient_user_authentication` if the
  IdP reports that the authentication context is insufficient.
* Resulting state: no reservation or hop is created. The chain stays
  active, but no assertion for it can satisfy the policy.
* Variant: no `acr` was available at the root exchange. The chain can
  still be established, but the response to this request is the same.
* Contrast: with `scope=tickets.read`, the request succeeds. The ID-JAG
  carries the `auth_time`, `acr`, and `amr` that were available at the
  root exchange, unchanged. If only `auth_time` was available and policy
  requires no `acr` for `tickets.read`, the request also succeeds and the
  ID-JAG carries only `auth_time`.
* Contrast: with `scope=tickets.read tickets.write`, the IdP can grant
  `tickets.read` alone.
* Contrast: the request also contains an authorization detail of an
  unsupported type. The response is `invalid_authorization_details`,
  because stronger authentication alone would not resolve the failure.
* Sections: 4.4.4.3, 4.4.5.1, 4.6.

## Tenant and Trust Changes

### 6. Tenant disables the actor after issuance

* State: after the grant is issued, the tenant disables the client for
  the chain's tenant. Its registration remains.
* Request: the first request again.
* Response: the original grant, unchanged.
* Resulting state: unchanged. The retry records no hop and does not
  count toward any limit.
* Contrast: the table compares disabling the client with removing its
  registration in the chain's tenant. When the registration in the chain's
  tenant is removed, the client still authenticates, and may still use this
  grant type, through a registration in another tenant only. Without that
  permission, a fresh assertion and a retry both return
  `unauthorized_client`, because check 1 precedes check 4. If the
  request is also malformed, the parameter error applies instead.

  | Request | Client disabled, registration kept | Registration in the chain's tenant removed |
  |---|---|---|
  | Fresh assertion | `access_denied` (check 7) | `invalid_request` (check 4) |
  | Retry of the first request | the original grant, unchanged | `invalid_request` (check 4) |
  | Fresh assertion, chain also revoked | `invalid_continuation` (check 6 precedes check 7) | `invalid_request` (check 4 precedes check 6) |

* Contrast: the IdP disables the user's account but leaves the chain's
  anchor active. A fresh assertion results in `access_denied` (check 7),
  and a retry of the first request returns the original grant. If
  disabling the account also ends the anchor, both result in
  `invalid_continuation` (check 6).
* Sections: 4.4.3, 4.4.4 (checks 1, 4, 6 and 7), 4.4.4.3, 4.4.4.4, 5.3.

### 7. Tenant withdraws permission to continue the chain

* State: tenant policy withdraws the chain's permission to continue. The
  IdP still recognizes the presented handle as identifying a hop on that
  chain.
* Request: a first presentation of an assertion for a hop on the chain, or
  a retry of the first request.
* Response: `invalid_continuation` in both cases.
* Resulting state: the chain has ended. The client can continue only
  after a new root exchange. Restoring the permission does not
  reactivate the chain.
* Contrast: the tenant stops permitting new chains but still permits
  existing ones to continue. An otherwise valid first presentation for a
  hop on an existing chain succeeds. An otherwise valid root exchange
  returns an ID-JAG without a handle and starts no chain (4.1.2).
* Contrast: the chain remains active. The IdP issues an ID-JAG for H1
  from an assertion identifying H0. The response is lost and the
  administrator revokes only H1. On a matching retry, the IdP
  returns the same unexpired ID-JAG because the revocation check
  covers H0 and its ancestors. H1 remains revoked.
  An otherwise valid first presentation of an assertion identifying
  H1 returns `invalid_continuation`.
* Variant: instead of a policy withdrawal, the chain reaches the
  maximum lifetime set by its chain authorization. Both requests
  return `invalid_continuation`, even though the issued grant has
  not expired. The chain has ended.
* Two-chain variant: two chains each have a maximum lifetime of 24
  hours. The IdP established the first at 09:00 and the second
  at 15:00. At 10:00 the next day, a first presentation
  for a hop on the first chain returns `invalid_continuation`. An
  otherwise valid first presentation for a hop on the second chain
  succeeds.
* Sections: 4.1.2, 4.4.4 (check 6), 4.4.4.4, 4.6, 5, 5.1, 5.3.

### 8. Tenant withdraws trust in the CAI after issuance

* State: after the grant is issued, the tenant withdraws its trust in the
  CAI that issued the assertion.
* Request: the first request again.
* Response: `invalid_request`. The assertion fails the format and
  signature or issuer trust check, and a retry has to pass both.
* Resulting state: the reservation and the issued grant are unchanged.
* Contrast: a first presentation of another assertion from that CAI fails
  the same way.
* Sections: 4.4.4 (checks 2 and 3), 4.4.4.1, 4.4.4.2, 4.4.4.4, 6.3.

## Retry and Lifetimes

### 9. Assertion expired, grant unexpired

* State: the IdP has issued a grant for the assertion, and the grant is
  unexpired. The current time is at or after the assertion's `exp` plus the
  IdP's permitted clock skew.
* Request: the first request again.
* Response: `invalid_request`. The assertion fails the validity period
  check.
* Resulting state: unchanged. The client obtains a fresh assertion, which
  can create another child hop.
* Contrast: before that time, the response is the original grant,
  unchanged. If the response includes `expires_in`, it gives the grant's
  remaining lifetime. The retry records no hop and does not count
  toward any limit.
* Sections: 4.4.4 (check 5), 4.4.4.2, 4.4.4.4, 4.6.4.

### 10. Grant expired, assertion unexpired

* State: the IdP has issued a grant for the assertion. The grant has
  expired, and the assertion has not.
* Request: the first request again.
* Response: `invalid_request`.
* Resulting state: unchanged. The client obtains a fresh assertion.
* Sections: 4.4.4 (check 5), 4.4.4.4, 4.6.4.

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
* Sections: 4.4.4 (checks 5 and 6), 4.4.4.2, 4.6, 5.4.

### 12. Request changed on retry

* Request: the first request again, except with a different set of
  scopes.
* Response: `invalid_request`. If only the order of the scopes or of the
  `resource` values differs, the response is the original grant.
* Resulting state: the reservation and the issued grant are unchanged. The
  first request again, unchanged, then returns the original grant.
* Variant: the original request included `authorization_details`. The
  retry changes only the order of members in a JSON object. The
  form-decoded strings differ, so the response is `invalid_request`.
  Changing only the percent encoding of the same string still matches.
* Contrast: if the chain has also ended, the response is still
  `invalid_request`. The replay check precedes the chain-state check.
* Contrast: a different client at the IdP repeats the request. It maps
  to the same canonical actor in the chain's tenant and proves the
  `cnf` key. The response is `invalid_request` (check 5), because the
  client that obtained the grant did not make the request.
* Contrast: the original client repeats the request after its
  credential is rotated. It authenticates with the new credential and
  proves the `cnf` key. The response is the original grant.
* Contrast: a proof with a different key results in
  `invalid_dpop_proof` (check 4), whether the original client or another
  client that maps to the same canonical actor makes the request.
* Sections: 4.4.3, 4.4.4 (checks 4, 5 and 6), 4.4.4.2, 4.4.4.4, 4.6.

## Simultaneous Failures

### 13. Client authentication fails on an expired assertion

* State: the IdP has issued a grant for the assertion, and the assertion
  has expired.
* Request: the first request again, with invalid client authentication.
* Response: `invalid_client`.
* Resulting state: the reservation and the issued grant are unchanged.
* Contrast: with valid client authentication and an invalid DPoP proof,
  the response is `invalid_dpop_proof`. Check 4 precedes the validity
  period check (check 5).
* Sections: 4.4.4 (checks 4 and 5), 4.4.4.2, 4.4.4.4.

### 14. DPoP proof is invalid and the chain is revoked

* State: an ancestor of the presented hop is revoked.
* Request: a first presentation, or a retry of the first request, with an
  invalid DPoP proof.
* Response: `invalid_dpop_proof` in both cases.
* Resulting state: no reservation is created or modified.
* Sections: 4.4.4 (checks 4 and 6), 4.4.4.2, 4.4.4.4.

### 15. Unsupported authorization detail and invalid DPoP proof

* State: the IdP does not implement the authorization semantics of the
  requested authorization detail's type.
* Request: a first presentation with `authorization_details` containing
  that detail, no `scope`, and an invalid DPoP proof.
* Response: `invalid_dpop_proof`. The request-parameter check verifies only
  that `authorization_details` is a JSON array of objects. The DPoP error
  takes precedence over the authorization check, which covers the
  detail's type.
* Resulting state: no reservation and no hop.
* Contrast: with a valid DPoP proof, the IdP returns
  `invalid_authorization_details`.
* Sections: 4.4.4 (checks 1, 4, and 7), 4.4.4.2, 4.4.4.3.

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
* Contrast: at an IdP that offers idempotent retry, the IdP has issued a
  grant for the assertion, and the request carries the same malformed
  `resource` and an invalid DPoP proof. The response is still
  `invalid_target`. The request-parameter error takes precedence over the
  replay check, so the response does not reveal the reservation.
* Sections: 4.4.4 (checks 1, 5, 6 and 7), 4.4.4.2, 4.4.4.3, 4.4.4.4.

### 49. Early DPoP validation

* State: the IdP validates the DPoP proof before the assertion (4.4.4) and
  requires a nonce. The assertion's signature does not verify.
* Request: a first presentation whose DPoP proof lacks the nonce.
* Response: `use_dpop_nonce`. When the client repeats the request with the
  nonce, the response is `invalid_request` (check 2).
* Resulting state: no reservation and no hop.
* Contrast: the proof lacks the nonce, and its own signature does not
  verify. The response is `invalid_dpop_proof`, because the nonce is not
  the only defect.
* Contrast: the assertion is valid. The proof lacks the nonce and uses
  a different key from the one in `cnf`. The IdP returns `use_dpop_nonce`
  before comparing keys. A fresh proof with the nonce and the same
  wrong key results in `invalid_dpop_proof` (check 4).
* Contrast: the proof is valid, including its nonce, but uses a key other
  than the one in `cnf`. The response is `invalid_request` (check 2),
  because the IdP compares the key with `cnf` only in check 4.
* Contrast: the assertion is valid, its chain is revoked, and the proof is
  valid but uses the wrong key. The response is `invalid_dpop_proof`
  (check 4), which does not reveal the state of the chain.
* Contrast: the proof lacks the nonce and the request omits a required
  parameter or includes `actor_token`. In either case, the response is
  `invalid_request` (check 1).
* Sections: 4.4.4 (checks 1, 2, 4 and 6), 4.4.4.1.

## Replay

### 17. Replay at an IdP without retry

* State: the IdP offers no idempotent retry. An earlier presentation of the
  assertion succeeded, so the assertion is reserved.
* Request: the same assertion again, with a valid DPoP proof.
* Response: `invalid_request`. The request is validated and fails the
  replay check.
* Resulting state: the reservation is unchanged, and no hop is recorded.
* Sections: 4.4.4 (check 5), 4.4.4.2, 4.4.4.4.

### 18. Replay with an invalid DPoP proof

* State: an earlier presentation of the assertion succeeded, so the
  assertion is reserved.
* Request: the same assertion again, with an invalid DPoP proof.
* Response: `invalid_dpop_proof`, whether or not the IdP offers idempotent
  retry. The actor and proof-of-possession check precedes the replay
  check.
* Resulting state: the reservation is unchanged, and no hop is recorded.
* Sections: 4.4.4 (checks 4 and 5), 4.4.4.2, 4.4.4.4.

## Concurrency and Availability

### 19. Concurrent identical first presentations

* Request: two requests with the same assertion and parameters, each with
  its own client authentication and DPoP proof, arriving at two IdP
  instances at the same time.
* Response: one request acquires the reservation and succeeds. The other
  gets no grant of its own. If the IdP offers idempotent retry and has
  already issued the grant when that request reaches the replay check, the
  IdP returns the same grant. Otherwise, the request fails the replay check
  or loses the reservation, and the response is `invalid_request`. The
  response is the same if the first request took the last available hop.
  Losing the reservation determines the error (5.4).
* Resulting state: at most one grant and one child hop.
* Variant: the first instance fails after issuing the grant but before
  returning it. The second instance processes the matching request
  while the assertion and grant are unexpired. An IdP offering
  idempotent retry returns the original grant. Without idempotent
  retry, the IdP returns `invalid_request`. Neither outcome creates
  another hop.
* Variant: the first instance reserves the assertion but fails before
  issuing the grant, for example after signing an ID-JAG but before adding
  the child hop. A matching request gets `invalid_request` even if the IdP
  offers idempotent retry. The IdP never returns the signed ID-JAG. The
  client obtains a fresh assertion.
* Sections: 4.4.4 (checks 5 and 6), 4.4.4.2, 4.4.4.4, 5.4.

### 20. The last available hop

* State: the chain has room for one more hop under its hop-count limit.
* Request: two otherwise valid first presentations of different
  assertions for hops on the chain, arriving at two IdP instances at the
  same time.
* Response: at most one succeeds. A request rejected because the
  continuation would exceed the hop-count limit gets `invalid_grant`.
* Resulting state: at most one additional hop. A request rejected by the
  hop-count limit leaves no reservation and adds no hop. The client can
  present the assertion again until it expires.
* Variant: the requests continue different chains that share a
  hop-count limit. Each has room for another hop, but the shared limit
  allows only one more. At most one request succeeds across both
  chains. The same refusal and reservation rules apply.
* Root exchange: tenant policy limits the hops across all chains from
  one OAuth grant, and the limit is exhausted. A continuation on either
  chain returns `invalid_grant`. An otherwise authorized root exchange
  under that grant returns an ID-JAG without a handle. How the IdP counts
  toward this limit, including whether ended chains count, is policy.
* Sections: 4.1.2, 4.4.4 (check 6), 4.4.4.2, 4.6, 5.3, 5.4.

### 21. Shared state unavailable

* State: information the IdP needs is temporarily unavailable, as each
  row shows. The client authenticates successfully.
* Request: an otherwise valid first presentation, or, at an IdP that
  offers idempotent retry, an otherwise valid retry of a request that
  produced a grant.
* Response:

  | Unavailable state | First presentation | Retry |
  |---|---|---|
  | Reservation | HTTP 503 | HTTP 503 |
  | Hop or ancestor state | HTTP 503 | HTTP 503 |
  | Chain state | HTTP 503 | HTTP 503 |
  | Limit state only | HTTP 503 | the original grant |
  | CAI signing keys, none cached | HTTP 503 | HTTP 503 |
  | Target RAS metadata, grant support not otherwise known | HTTP 503 | the original grant |
  | User account status, or an identifier at the target RAS | HTTP 503 | the original grant |
  | Any, request malformed | request-parameter error | the same error |

  A 503 response may include a `Retry-After` header field. A retry
  does not check limits or authorization, so it does not need the
  information for those checks. It still needs chain and hop state,
  because check 6 rejects a retry on a revoked or expired chain (5.3).
* Resulting state: for the failures during validation shown above, a
  503 or request-parameter error creates or modifies no reservation and
  records no hop. A successful retry returns the grant unchanged and
  does not count toward any limit.
* Variant: validation succeeds and the IdP reserves the assertion. Hop
  state then becomes unavailable before the IdP issues a grant. The
  response is HTTP 503 and the reservation remains. A later
  presentation of the assertion gets `invalid_request` while no grant
  exists (check 5). The client obtains a fresh assertion.
* Contrast: on a first presentation, the CAI's signing keys are
  unavailable and the assertion also has a malformed `cnf`, the wrong
  `aud`, or no `jti`. The response is `invalid_request` (check 2),
  because the claim checks precede the signature check.
* Contrast: the IdP retrieves the CAI's JWK Set, but the set does not
  contain the key that signed the assertion. The response is
  `invalid_request` (check 2), because nothing is unavailable.
* Contrast: the CAI starts signing with a new key, and the IdP's cached
  JWK Set does not contain the assertion's `kid`. The IdP refreshes the
  set, finds the key, and continues with validation (6.3). The result is
  the same if the assertion has no `kid` and no cached key verifies its
  signature. If a rate limit prevents the refresh and the cached set is
  still usable, the response is `invalid_request` (check 2). If the
  cached set is too old to use, the response is HTTP 503.
* Contrast: the IdP knows that the user's account is disabled or that the
  client has no identifier at the target RAS. A first presentation
  results in `access_denied` (check 7).
* Variant: chain, hop, or limit state needed to establish a chain is
  unavailable during a root exchange. The response is an otherwise
  authorized ID-JAG without a handle, or HTTP 503. A root exchange that
  tenant policy does not permit to continue, or whose subject token
  resolves to no anchor, gets an ordinary ID-JAG without that state.
* Sections: 4.1.2, 4.4.4, 4.4.4.1, 4.4.4.2, 4.4.4.3, 4.4.4.4, 4.4.7,
  5.3, 5.4, 6.3.

### 22. Client authentication fails and shared state is unavailable

* State: reservation, chain, hop, or limit state is temporarily
  unavailable to the IdP.
* Request: a first presentation with invalid client authentication.
* Response: `invalid_client`. A client authentication failure precedes the
  503 response.
* Resulting state: no reservation is created or modified, and no hop is
  recorded.
* Sections: 4.4.4, 4.4.7.

## Assertion Issuance

### 23. Scheduled task with durable RAS state

* State: the RAS holds a durable task authorization bound to H0 and
  assigned to the actor. The scheduler sends the task identifier.
* Request to the Transaction Token Service: the assigned actor
  authenticates, proves possession of its key, and names the task. The
  service checks that the task is active and assigned to the actor, reads
  H0 from task state, and returns a Transaction Token that carries H0
  (B.3).
* Request to the CAI: a Token Exchange request with that Transaction Token
  as the subject token, client authentication, and a DPoP proof (4.3.4.1).
* Response: unless a condition the domain adds for issuing fails, the CAI
  issues an assertion whose handle is H0, whose `act` identifies the actor,
  and whose `cnf` carries the `jkt` thumbprint of the actor's proven key.
  Before issuing, the CAI confirms against the RAS's task state that H0
  is bound to the active task authorization (4.3.3.1). The CAI does not
  accept a handle supplied by the scheduler.
* Resulting state: the IdP reserves the assertion only when it is
  presented and validated.
* Variant: a RAS that acts as its own CAI resolves the named task to its
  own task authorization and reads H0 from it, with no carrier. It has no
  subject token for Token Exchange, so it uses another issuance method
  (4.3.5). That method replaces the request parameters, subject token
  types, response format, and error codes. Actor authentication, proof of
  possession of the key in `cnf`, the conditions of 4.3.2, the ban on
  renewable credentials, and the issuer check of 4.3.6 still apply.
* Variant: the Transaction Token is valid, but its handle differs from
  the handle bound to the task authorization. The CAI returns
  `invalid_request` and issues no assertion.
* Variant: two authorizations are bound to H0, and the RAS has revoked the
  one the Transaction Token represents. The CAI returns
  `invalid_request`, because the other authorization cannot substitute.
  The response is the same if neither the token nor authenticated state
  identifies the authorization.
* Variant: the actor still holds an unexpired ID-JAG, access token, or
  refresh token for the target from an earlier run. It does not use them
  for the new run and requests a fresh assertion. Neither the IdP nor the
  target RAS can detect a client that uses them.
* Variant: the task is disabled after the service issues the Transaction
  Token but before the CAI processes it. The CAI finds the task
  authorization inactive and returns `invalid_request`. If the task is
  disabled earlier, the service issues no Transaction Token.
* Sections: 4.2.1, 4.3, 4.3.1, 4.3.2, 4.3.3, 4.3.3.1, 4.3.4.1,
  4.3.4.2, 4.3.4.3, 4.3.4.4, 4.3.5, 4.3.6, 4.4.4.2, 7.3, A.3, B.3.

### 24. Authorization details in the assertion issuance request

* State: the client holds an access token for a RAS authorization that is
  bound to a handle.
* Request to the CAI: a Token Exchange request with the access token as the
  subject token, client authentication, and a DPoP proof, that also
  includes `authorization_details`.
* Response: `invalid_request`. The client must not send
  `authorization_details` to the CAI (4.3.4.1), and the CAI returns
  `invalid_request` for a prohibited parameter (4.3.4.4).
* Resulting state: no assertion is issued.
* Contrast: the client requests authorization details in the continuation
  request instead (4.4.1). A request to the CAI that includes `audience`,
  `resource`, or `scope` gets the same response.
* Sections: 4.3.4.1, 4.3.4.4, 4.4.1.

## Confirmation Claim

### 25. Unknown member in `cnf`

* State: the assertion's `cnf` claim contains `jkt` and a member the IdP
  does not understand, such as `"example_ext": "v1"`.
* Request: a first presentation, with a DPoP proof for the `jkt` key.
* Response: success. The IdP ignores the unknown member.
* Resulting state: the assertion is reserved; one child hop is recorded.
* Sections: 3.2, 4.4.4 (check 2), 4.4.4.1.

### 26. Other confirmation method in `cnf`

* State: the assertion's `cnf` claim contains `jkt` and `x5t#S256`. The CAI
  does not conform to 3.2, which allows no other confirmation method.
* Request: a first presentation, with a DPoP proof for the `jkt` key.
* Response: success. The IdP uses only `jkt` and ignores `x5t#S256`.
* Resulting state: the assertion is reserved; one child hop is recorded.
* Contrast: if `cnf` contains no `jkt`, the assertion fails check 2 (format
  and signature) with `invalid_request`. If that request also has an
  invalid DPoP proof, an IdP that validates the proof before the assertion
  returns `invalid_dpop_proof` instead.
* Sections: 3.2, 4.4.4 (checks 2 and 4), 4.4.4.1.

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
  because issuer trust (check 3) precedes the DPoP check (check 4). An IdP
  that validates the proof before the assertion returns
  `invalid_dpop_proof` instead.
* Variant: the CAI serves two RASes in the same tenant and signs with a
  separate key for each. The IdP trusts each key only for its own RAS.
  The assertion is signed with the key for one RAS, but its handle
  identifies a hop at the other. The response is `invalid_request`
  (check 3), with no reservation and no hop. If the IdP trusts one key
  for both RASes, the key passes this check.
* Sections: 4.4.4 (checks 2, 3 and 4), 4.4.4.1, 6.3, 7.5.

### 46. Signing algorithm not allowed for the CAI

* State: the IdP supports `ES384` and `PS256` but allows only `ES384` for
  this CAI.
* Request: a continuation exchange with an assertion that the CAI signed
  with `PS256`.
* Response: `invalid_request`. The assertion fails check 2 (format and
  signature).
* Resulting state: no reservation, and no hop is recorded.
* Contrast: the IdP allows `PS256` for this CAI, and the CAI signs with a
  3072-bit RSA key from its trusted configuration. The assertion passes
  check 2.
* Contrast: the CAI supports only `ES384` and signs with it. The assertion
  passes check 2. The CAI does not also need to support `PS256`.
* Contrast: the IdP allows `PS256`, but the CAI signs with a 2048-bit RSA
  key. The response is `invalid_request`.
* Variant: the IdP issues a grant for an assertion signed with `PS256`,
  then stops allowing `PS256` for this CAI. The client sends the first
  request again. The response is `invalid_request`, because a retry also
  has to pass check 2. The reservation and the issued grant are
  unchanged.
* Variant: during a planned transition, the IdP allows both `PS256` and
  `ES384` for this CAI. Assertions signed with either one pass check 2.
* Contrast: the IdP advertises `RS256` for signing ID-JAGs, and the CAI
  signs the assertion with `RS256`, which the IdP does not allow for this
  CAI. The response is `invalid_request`.
* Sections: 3.1, 4.4.4 (check 2), 4.4.4.1, 4.4.4.2, 4.4.4.4, 6.3, 7.7,
  A.2.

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
* Sections: 4.4.4 (checks 1 and 7), 4.4.4.2, 4.4.4.3.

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
* Contrast: if the CAI does not attest to the hops of the RAS that issued
  the access token, the response is `invalid_request`, because the
  subject token fails validation.
* Contrast: a workload presents a valid Transaction Token that it
  received unmodified on a downstream call. No authenticated state in
  the domain assigns the request to it, so the response is
  `access_denied`, even if the RAS has withdrawn the authorization.
* Sections: 4.3.2, 4.3.4.2, 4.3.4.4.

## Delegation and Hop Count

### 30. Root ID-JAG without act

* State: AgentApp obtained the root ID-JAG for H0. It has no `act`.
* Request: ToolGateway presents an assertion for H0 to obtain an ID-JAG
  for TrackerRAS.
* Response: success. The ID-JAG identifies ToolGateway in `act` with no
  nested actor. Its `client_id` is ToolGateway's identifier at
  TrackerRAS.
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
* Sections: 4.1.1, 4.4.4.2, 4.4.5.2, 4.4.5.3, 5.1.

### 31. A different actor continues from one branch

* State: H1 and H2 are children of H0. The ID-JAG for H1 identifies
  TicketWorker in `act`. The IdP's policy added the extension
  member `"team": "gateway"` to that object. H2 names another actor.
* Request: TrackerAPI presents an assertion for H1. Its `act`
  identifies TrackerAPI alone.
* Response: success. The ID-JAG's outermost actor is TrackerAPI.
  Its nested `act` is the entire H1 actor object, including `team`.
  The actor from H2 is absent.
* Resulting state: the assertion is reserved and one child of H1
  is recorded. H2 is unchanged.
* Contrast: if policy forbids disclosing `team` to the target RAS or
  the requesting client, the response is `access_denied`. No grant
  with a shortened actor object is issued. No reservation or child
  hop is created.
* Retry: if policy first forbids disclosure of `team` after
  issuance, an otherwise valid retry returns the same grant,
  including `team`. The IdP records no new hop. A fresh assertion
  for the same request results in `access_denied` and remains
  unreserved.
* Contrast: if the IdP temporarily cannot read hop state for H1,
  the response is HTTP 503. There is no reservation or new hop.
* Redemption variant: the target RAS supports `jwt-dpop` and applies
  the OAuth Actor Profile for Delegation but refuses pre-chained
  assertions. It rejects the nested ID-JAG with `invalid_grant`.
  The child hop remains issued. The RAS issues no access token.
* Sections: 4.4.4.2, 4.4.4.3, 4.4.4.4, 4.4.5.2, 4.4.7, 4.5, 8, B.2.3.

### 32. Same actor at the last available hop

* State: H1's ID-JAG identifies ToolGateway in the outermost `act`
  and includes a nested actor. One hop remains under the hop-count
  limit. The IdP offers idempotent retry.
* Request: ToolGateway continues from H1 using the same canonical
  actor pair.
* Response: success. The entire `act` value from H1 is unchanged.
* Resulting state: the assertion is reserved and one new child of
  H1 consumes the last hop.
* Retry: repeating the request before the assertion expires, with fresh
  authentication and proof, returns the same unexpired grant. The
  IdP records no further hop.
* Contrast: a fresh assertion for H1 fails with `invalid_grant`
  even if the actor is unchanged. It remains unreserved.
* Sections: 4.4.4 (check 6), 4.4.5.2, 4.4.4.2, 4.4.4.4, 5.4.

## Repeated Redemption

### 33. Distinct authorizations for one hop

* State: the RAS permits a second redemption of the same ID-JAG
  after the first access token expires. Both redemptions identify
  H0. The first authorization supports an active task and is bound to
  H0. RAS policy does not permit continuation from the second, so the
  RAS does not bind H0 to it. The second authorization is active.
* Request: the workload requests an assertion at the CAI using the
  second access token. It is valid for the resource the workload
  operates.
* Response: `invalid_request`. The second authorization has no bound
  handle, and the task's binding cannot satisfy the check for it.
* Resulting state: no assertion is issued. The existing task can
  still continue as in case 23. Neither redemption creates a new hop.
* Contrast: if only the second authorization is bound to H0, the CAI
  issues an assertion for that authorization and refuses a Token
  Exchange for the task with `invalid_request`.
* Cache variant: ToolGateway has a valid tracker token obtained under
  the first authorization. It covers the new lookup. The user, tenant,
  client, actor, key, and source hop all match. The incoming call uses the
  second authorization, so ToolGateway skips the cached token. It
  requests a new assertion and receives `invalid_request` from
  GatewayRAS. It does not call the issue tracker API.
* Unused assertion variant: ToolGateway holds an unexpired assertion that
  it obtained for the first authorization and has not presented. It does
  not present that assertion for a call that uses the second
  authorization. The IdP cannot detect a client that does.
* Forwarded request: a separate CAI receives a valid Transaction
  Token carrying H0. The assignment identifies the second
  authorization. The CAI returns `invalid_request` even though the
  first authorization is bound to H0.
* Introspection variant: a separate CAI introspects the second access
  token. The response has `active` set to `true` and no
  `identity_continuation_handle` member. RAS state shows no binding,
  so the CAI returns `invalid_request`.
* Withdrawal variant: before the first access token expires, the RAS
  removes H0's binding from the first authorization, which remains
  active. The token is self-contained and still carries H0. A CAI that
  checks RAS state or obtains a fresh introspection response returns
  `invalid_request`. A separate CAI that relies on the token or on an
  introspection response cached before the removal can still issue
  assertions while that evidence remains valid. If the tenant requires
  issuance to stop when the RAS removes the binding, that evidence is not
  sufficient. The CAI checks RAS state or obtains a fresh introspection
  response and returns `invalid_request`.
* Sections: 4.2, 4.2.1, 4.2.2, 4.3, 4.3.2, 4.3.3, 4.3.3.1, 4.3.4.4, A.3,
  B.2.2.

### 50. A second ID-JAG for the same user and client

* State: AgentApp redeems ID-JAG A, which GatewayRAS accepts without
  binding its handle. AgentApp then redeems ID-JAG B, the root of another
  chain for the same user, and GatewayRAS permits continuation.
* Request: ToolGateway presents the access token issued for ID-JAG A to
  GatewayRAS, acting as the CAI.
* Response: `invalid_request`. The token for A cannot support
  continuation from B's hop, even if GatewayRAS keeps one record for the
  user and client.
* Refresh variant: GatewayRAS issued a refresh token with the token for
  A. AgentApp uses it after redeeming ID-JAG B. The refreshed access
  token still cannot support continuation from B's hop.
* Ended chain variant: GatewayRAS bound A's handle, A's chain has ended,
  and the IdP retains A's hop. The CAI can issue an assertion for A's
  hop. The IdP rejects it with `invalid_continuation`. The token for A
  cannot continue on B's chain.
* Sections: 4.2, 4.2.1, 4.3.2 (check 5), 4.3.4.4, 5.3.

## Gateway Response Processing

### 34. IdP trust and metadata

* Request: ToolGateway exchanges an incoming access token at GatewayRAS.
* Response: GatewayRAS returns an assertion and the issuer identifier
  of an IdP that ToolGateway trusts for another RAS but not for
  continuation from GatewayRAS.
* Resulting state: ToolGateway does not use that identifier to retrieve
  authorization server metadata. It sends neither the assertion nor
  client credentials to that IdP.
* Variant: TicketWorker receives an assertion from a CAI shared by two
  RASes and cannot identify which RAS accepted the ID-JAG. It trusts
  the returned IdP for only one of the two RASes. TicketWorker stops
  before retrieving metadata or sending the assertion or credentials.
  If its configuration explicitly trusts the IdP for continuation
  through that CAI, TicketWorker can proceed.
* Contrast: if the IdP is trusted but the metadata's `issuer` differs
  from the returned identifier, ToolGateway stops. If a trusted IdP
  publishes no metadata, ToolGateway uses the endpoint configured
  for that issuer.
* Variant: the issuer identifier of a trusted IdP is
  `https://idp.example/tenant1`, and the IdP publishes its metadata only
  at the OpenID Connect Discovery location. ToolGateway first tries
  `https://idp.example/.well-known/oauth-authorization-server/tenant1`.
  After that retrieval fails, it can try
  `https://idp.example/tenant1/.well-known/openid-configuration`. The
  same `issuer` check applies.
* Contrast: the first location returns status code 200 with content type
  `application/json`, but the JSON is malformed or its `issuer` is missing
  or different. ToolGateway stops and does not try the second location.
* Variant: a trusted IdP's metadata omits
  `identity_continuation_supported` or sets it to `false`. The result is
  the same in both cases. ToolGateway proceeds if its trusted
  configuration establishes that the IdP supports continuation.
  Otherwise, it stops.
* Sections: 4.3.4.3, 4.3.5, 4.3.6, 6.1, B.1.4.

### 35. Unexpected token type

* Request: ToolGateway requests a continuation assertion at GatewayRAS
  or an ID-JAG at the IdP.
* Response: a successful response has `token_type` set to `N_A` but
  `issued_token_type` is missing or identifies a different token type.
* Resulting state: ToolGateway does not forward the returned value
  to the next endpoint. ToolGateway's check does not undo issuance.
* Sections: 4.3.4.3, 4.4.6, B.1.4, B.1.5.

### 36. Missing or mismatched ID-JAG binding

* Request: ToolGateway presents an assertion bound to its DPoP key
  and proves possession of that key at the IdP.
* Response: the IdP returns an ID-JAG without `cnf.jkt` or with
  the thumbprint of a different key.
* Resulting state: ToolGateway detects the error when it checks the
  binding. It stops without sending a redemption request to TrackerRAS.
* Sections: 4.4.2, 4.5, B.1.6.

### 37. Target grant support and access token binding

* State: TrackerRAS supports `jwt-dpop` but does not implement
  continuation. The IdP knows of this support from prior configuration.
  TrackerRAS publishes no metadata.
* Request: ToolGateway redeems a correctly bound ID-JAG with a fresh
  DPoP proof for the bound key.
* Response: TrackerRAS issues a bearer access token as permitted by the
  base profile.
* Resulting state: the access token can authorize an issue tracker API
  call under local policy. TrackerRAS ignores the handle.
* Variant: TrackerRAS does not require client authentication. ToolGateway
  redeems the ID-JAG without it. The DPoP proof for the key in `cnf` takes
  the place of the client check, and the redemption succeeds.
* Contrast: a continuation-aware RAS accepting the same grant must
  bind the access token to the same key and return `token_type` of
  `DPoP`, even if it does not permit continuation.
* Contrast: if the IdP trusts TrackerRAS but knows only of support for
  `jwt-bearer`, the continuation exchange fails with `invalid_target` at
  the IdP. No assertion is reserved and no child hop is created. The
  same applies if the IdP has no information about grant support.
* Sections: 4.2, 4.4.4.2, 4.4.4.3, 4.5, 6.2, B.1.6.

### 55. Missing DPoP proof at the target RAS

* State: ToolGateway holds an unexpired ID-JAG bound to its DPoP key.
  TrackerRAS implements this specification and does not require a nonce.
* Request: ToolGateway presents the ID-JAG using `jwt-dpop` without a
  `DPoP` header.
* Response: `invalid_dpop_proof`.
* Resulting state: TrackerRAS has not consumed the ID-JAG. ToolGateway
  retries redemption with the same ID-JAG and a fresh proof of the
  bound key. Redemption succeeds without adding a hop.
* Variant: TrackerRAS requires a nonce. The same request without a
  proof results in `use_dpop_nonce` with a `DPoP-Nonce` header.
  ToolGateway retries as in case 52.
* Variant: a valid proof made with a different key results in
  `invalid_grant`.
* Variant: TrackerRAS does not implement this specification and returns
  `invalid_grant` for the missing proof, as Section 9.11.1.2.2 of ID-JAG
  requires. ToolGateway finds that it sent no proof and retries with the
  same ID-JAG and a fresh proof.
* Sections: 4.5, 4.6.

### 52. DPoP nonce required at the target RAS

* State: ToolGateway has an unexpired ID-JAG for TrackerRAS.
* Request: ToolGateway redeems it with a valid proof that has no nonce.
* Response: `use_dpop_nonce` with a nonce from TrackerRAS.
* Resulting state: ToolGateway repeats the redemption with the same
  ID-JAG and a fresh proof containing that nonce. It requests neither a
  new assertion nor a new ID-JAG, so no hop is added. It does not use the
  nonce at another server.
* Sections: 4.5, 4.6, B.1.6.

### 53. Cached token for another API at the same RAS

* State: the ticket and search APIs share TrackerRAS and the scope
  `tickets.read`. ToolGateway has a cached token obtained for the ticket
  API.
* Request: an incoming call under the same authorization requires the
  search API.
* Resulting state: ToolGateway does not reuse the cached token unless it
  can establish that the token covers the search API. Otherwise, it
  requests a new token.
* Sections: A.3.

### 54. Downstream permission missing

* State: AgentApp's access token is valid at ToolGateway. The chain
  authorization permits only read access to the issue tracker.
* Request: AgentApp asks ToolGateway to close a ticket. The IdP grants
  only `tickets.read`.
* Resulting state: ToolGateway does not call the issue tracker API to
  close the ticket. It reports the missing permission to AgentApp and
  does not ask for a broader gateway scope.
* Contrast: ToolGateway's policy does not permit this caller to use the
  ticket tool. ToolGateway refuses the request without requesting an
  assertion or using a cached token that covers the request.
* Variant: ToolGateway would normally forward the request that its policy
  does not permit to another workload, or schedule it as a task. It
  refuses the request without forwarding or scheduling it.
* Sections: 4.3, 4.4.6, 7.2, B.1.7.

## Session Identifiers

### 38. Session identifier in the assertion

* Request: a first presentation of a signed assertion with a top-level
  `SessionIndex` claim.
* Response: `invalid_request` at the assertion format check, as for
  a top-level `sid` claim.
* Resulting state: no reservation and no new hop.
* Sections: 3.2, 4.4.4 (check 2), 4.4.4.1, 4.4.4.2, 5.2.

### 48. Identity assertion without a session identifier

* State: tenant policy permits continuation, and no shared hop-count
  limit applies. The IdP can identify the session in which it issued each
  ID Token.
* Request: a root exchange with an ID Token that has no `sid`.
* Response: if that session is active, an ID-JAG with a handle.
* Resulting state: a chain anchored to that session.
* Contrast: the IdP determines that the ID Token identifies no session, or
  that the session has ended. There is no anchor, so the IdP establishes
  no chain. Any otherwise authorized ID-JAG has no handle.
* Contrast: the IdP temporarily cannot look up the session, which it needs
  only to establish the chain. The response is an otherwise authorized
  ID-JAG without a handle, or HTTP 503.
* Contrast: the IdP temporarily cannot validate the ID Token itself. The
  IdP issues no ID-JAG.
* Contrast: tenant policy does not permit continuation. The IdP does not
  need the session, so an outage does not affect the response.
* Sections: 4.1.2, 5.2.

## Actor Mapping

### 39. CAI and IdP map the actor differently

* State: ToolGateway's client identifier is `gateway-local-42` at
  GatewayRAS and `idp-gateway-83` at the IdP. The IdP maps its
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
* Contrast: ToolGateway has a separate registration at the IdP for each
  tenant, and its canonical actor identity differs between them.
  GatewayRAS uses the mapping for the tenant in its binding, and the
  assertion passes this check. With the mapping for another tenant, the
  response is `invalid_request`.
* Contrast: GatewayRAS has no trusted mapping for ToolGateway. It
  returns `access_denied` and issues no assertion, so no request
  reaches the IdP.
* Sections: 4.3.2 (check 3), 4.3.4.4, 4.4.3, 4.4.4 (check 4), A.2,
  B.1.4, B.1.5.

### 47. Two clients map to one actor

* State: two clients at the IdP, `idp-gateway-83` and `idp-gateway-84`,
  map to the same canonical actor identity. At TrackerRAS they are
  registered as `tracker-gw-27` and `tracker-gw-28`.
* Request: a first presentation by `idp-gateway-84`.
* Response: an ID-JAG whose `client_id` is `tracker-gw-28`. The
  IdP looks up the identifier from the authenticated client. With
  `tracker-gw-27`, redemption fails if the client authenticates at
  TrackerRAS. If it does not, TrackerRAS identifies the wrong client.
* Contrast: `idp-gateway-84` has no client identifier at TrackerRAS. The
  response is `access_denied`. The IdP does not use the other client's
  identifier.
* Cache variant: both clients share a token cache and a DPoP key. A
  request that `idp-gateway-84` handles does not reuse a tracker token
  that `idp-gateway-83` obtained, because TrackerRAS issued it to
  `tracker-gw-27`.
* Sections: 4.4.3, 4.4.4.3, 4.4.5, 4.4.5.2, A.3.

## Resource Restrictions

### 40. Omitted resource at a RAS serving several APIs

* State: TrackerRAS serves the ticket and search APIs. The chain
  authorization permits only the ticket API. The IdP selects
  `https://api.tracker.example/` as the default resource.
* Request: a continuation exchange for TrackerRAS with
  `scope=tickets.read` and no `resource` parameter.
* Response: success. The ID-JAG restricts `resource` to the ticket API.
  An ID-JAG covering both APIs would exceed the chain authorization.
* Resulting state: the assertion is reserved and one child hop is
  recorded.
* Contrast: if the only configured default is the search API, the
  IdP cannot select a permitted default. It requires an explicit
  `resource`, returns `invalid_target` and records no reservation
  or child hop.
* Contrast: if the chain authorization and current policy permit a grant
  covering all resources at TrackerRAS, the IdP can issue that grant
  without a `resource` claim.
* Sections: 4.4.1, 4.4.4 (check 7), 4.4.4.2, 4.4.4.3, 4.4.6, 5.1.

### 56. Policy permits another scope after chain establishment

* State: the chain authorization permits TrackerRAS, with only
  `tickets.read` there. Tenant policy later also permits `tickets.write`
  at TrackerRAS.
* Request: a continuation exchange with `scope=tickets.write`.
* Response: `invalid_scope`. The policy change does not expand what the
  chain permits.
* Resulting state: no reservation and no hop.
* Contrast: the request has `scope=tickets.read tickets.write`. The IdP
  grants `tickets.read` alone.
* Contrast: the chain authorization leaves the access at TrackerRAS to
  current policy. The IdP can grant `tickets.write`.
* Contrast: the chain authorization leaves both the targets and the
  access at them to current policy. The IdP can grant `tickets.write`.
* Contrast: the chain authorization leaves the targets to current policy
  but permits no scope at TrackerRAS. The IdP returns `invalid_scope` for
  `scope=tickets.write` without reserving the assertion or adding a hop.
* Sections: 4.4.4 (check 7), 4.4.4.3, 5.1, 7.2.

## Handle Binding

### 41. RAS policy does not permit continuation

* State: a continuation-aware RAS has no policy that permits
  continuation from the authorization.
* Request: a client redeems an otherwise valid ID-JAG that contains
  `identity_continuation_handle`.
* Response: success. The RAS issues an access token that does not carry
  the handle.
* Resulting state: the authorization is active and has no bound handle.
  Introspection of the access token returns `active` set to `true` and
  no `identity_continuation_handle` member.
* Continuation: a workload presents that access token to the CAI. The
  response is `invalid_request`.
* Variant: the client obtained the access token through an authorization
  code grant at the RAS, not by redeeming an ID-JAG. The CAI returns
  `invalid_request`. The access token remains valid at the resource.
* Contrast: the RAS does not implement the continuation grant profile and
  copies the claim into its self-contained access token. A separate CAI
  cannot establish from metadata or configuration that the RAS follows
  the binding rules in 4.2. It does not rely on the handle and returns
  `invalid_request`.
* Sections: 4.2, 4.2.2, 4.3.2, 4.3.3, 4.3.3.1, 4.3.4.4, 6.2, 7.3.

### 42. Handle placed in another IdP's ID-JAG

* State: a RAS trusts two IdPs, A and B. B issued a handle for a hop at
  the RAS. IdP A is hostile and puts that handle in an ID-JAG that A
  issues for the RAS. The RAS accepts the ID-JAG and binds the handle to
  the authorization together with A's issuer identifier.
* Request: a workload presents the resulting access token to a separate
  CAI. The token carries the handle and does not identify the IdP.
* Response: the CAI checks RAS state, which names A as the issuer of
  the accepted ID-JAG, and issues an assertion whose `aud` is A. If no
  evidence identifies that issuer, the response is `invalid_request`.
  The assertion never names B, although B generated the handle.
* Resulting state: B receives no assertion for its hop, so B's chain is
  unchanged.
* Contrast: the same IdP issued every ID-JAG for which the CAI could
  still accept evidence. The CAI can use configuration that names that
  IdP.
* Contrast: the RAS stops accepting ID-JAGs from B, but authorizations
  that B's ID-JAGs established are still active. Configuration that names
  only A is not sufficient.
* Contrast: the RAS withdraws its last authorization from B's ID-JAGs,
  but the CAI could still accept a cached introspection response for
  one. Configuration that names only A is not sufficient.
* Sections: 4.2, 4.3.2, 4.3.3.1, 4.3.4.4, 7.3.

### 43. RAS state unavailable at the CAI

* State: RAS authorization state and introspection are temporarily
  unavailable. The CAI has no other evidence for the authorization.
* Request: an otherwise valid Token Exchange request to the CAI.
* Response: HTTP 503, with or without a `Retry-After` header field.
* Resulting state: no assertion is issued. The same subject token can
  succeed once the state is available.
* Variant: the CAI has a cached introspection response with `active` set
  to `true` and a handle, but no `exp`, and it cannot otherwise determine
  the token's expiry. It cannot rely on that response, so the result is
  still HTTP 503.
* Contrast: introspection is available. A fresh response has `active` set
  to `true` and the handle, but no `exp`. The CAI can rely on it and
  issues the assertion if all other checks pass.
* Contrast: the CAI reads RAS state and finds no bound handle. The
  response is `invalid_request`.
* Sections: 4.3.2, 4.3.3, 4.3.3.1, 4.3.4.4.

### 44. Equivalent grant after subtree revocation

* State: the IdP issued H1 to an actor continuing from H0. An
  administrator then revokes the subtree at H1. H0 and the chain remain
  active, and policy is unchanged.
* Request: the actor obtains a fresh assertion identifying H0 and
  requests a grant equivalent to the one issued for H1.
* Response: success, subject to the continuation limits. The IdP issues
  an ID-JAG for a new hop H2, a sibling of H1.
* Resulting state: H1 and its descendants remain revoked. A workload can
  continue from H2 if the target RAS permits it.
* Contrast: current policy no longer permits the actor to reach that
  target. The response is `access_denied`, and no hop is created.
* Contrast: the administrator revokes the entire chain, and the IdP
  retains its state. The response is `invalid_continuation`. The actor
  can still obtain an equivalent grant through another chain that
  permits it.
* Sections: 4.4.4 (checks 6 and 7), 4.4.4.3, 5.3, 5.4.

### 45. Assertion obtained for a different target

* State: the domain restricts issuance at the CAI to calls intended for
  TrackerRAS. From local context, the CAI determines that ToolGateway
  intends to call TrackerRAS and issues an assertion. The chain
  authorization and current policy also permit ToolGateway to reach
  CalendarRAS.
* Request: ToolGateway presents the assertion to the IdP and requests an
  ID-JAG for CalendarRAS.
* Response: success. The assertion carries no target restriction, and
  the IdP does not learn of the restriction at the CAI.
* Resulting state: the IdP reserves the assertion and records a child
  hop for CalendarRAS. The assertion cannot yield a second grant for
  TrackerRAS.
* Contrast: the chain authorization excludes CalendarRAS. The response is
  `access_denied`, and the assertion remains unreserved.
* Sections: 3.2, 4.3.2, 4.4.4.2, 4.4.4.3.

## IdP State

An IdP can represent the following state in any storage model.

| Record | Contents |
|---|---|
| Chain | User, tenant, root client, authentication context, anchor, restrictions, maximum lifetime if any, and status (5.1) |
| Hop | Handle, chain, parent, RAS audience, issued `act` if any, and revocation status |
| Reservation | Assertion `iss` and `jti` through `exp` plus clock skew (4.4.4.2) |
| Optional retry | Original ID-JAG, client, and request parameters kept with the reservation (4.4.4.4) |
| Limits | Hops per chain, and counts for any other limits the IdP applies (5.4) |

Each presentation of an assertion has the following effects on that state.

| Event | Reservation | Child hop | Response |
|---|---|---|---|
| Check fails (4.4.4) | Unchanged | None added | Error for that check |
| Limit exceeded (5.4) | None created | None added | `invalid_grant` |
| Reservation race lost, even if over a limit (5.4) | Held by the other request | None added | `invalid_request` |
| ID-JAG issued (4.4.5) | Created | Added | New ID-JAG |
| Idempotent retry succeeds (4.4.4.4) | Unchanged | None added | Original ID-JAG |
| Data needed for the current step unavailable (4.4.7) | May exist | May exist | HTTP 503 |
