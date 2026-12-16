# Conformance Cases

These cases are informative. The draft governs; if a case disagrees with it,
the case is wrong. Each case gives the initial state, the request, the
expected response, and the resulting state, and cites the sections that
decide it. Section numbers refer to the editor's copy.

Unless a case says otherwise, assume:

* The chain is active, its anchor is live, and the presented hop and its
  ancestors are unrevoked.
* The CAI is trusted for the hop's RAS, and the assertion is well-formed,
  unexpired, and unreserved.
* The client authenticates, its canonical actor identity resolves within the
  chain's tenant and matches `act`, and its DPoP proof is valid for the
  `cnf` key.
* The client may use this grant type. The `audience` identifies a RAS the
  IdP trusts, and the IdP can resolve the user's subject identifier and the
  actor's client identifier there.
* The chain authorization and current policy permit the actor, the
  `audience`, and the requested `resource`, and the continuation is within
  every limit.
* For recovery cases, the IdP offers idempotent retry; the reservation is
  ISSUED, the retry window has not ended, and the grant is unexpired. The
  request is the first request again, with fresh client authentication and
  a new DPoP proof for the same key.

## Authorization

### 1. Some requested scopes permitted

* State: policy permits `mail.read` but not `mail.send` at the audience.
* Request: continuation exchange with `scope=mail.read mail.send`.
* Response: success. The response and the ID-JAG carry the granted
  `scope`, `mail.read`.
* Resulting state: the assertion is reserved; one child hop is recorded.
* Sections: 4.3.3 (rule 7), 4.3.4, 4.3.8, B.3.4.

### 2. Details-only request, no detail granted

* State: policy permits no authorization detail that the IdP could derive
  from the request.
* Request: `authorization_details` with one detail and no `scope`.
* Response: `invalid_authorization_details`.
* Resulting state: no reservation and no hop. The assertion can be
  presented again until it expires.
* Sections: 4.3.3 (rule 7), 4.3.6, 4.3.8.

### 3. Mixed request, every detail omitted

* State: policy permits the requested scope and no requested detail. The
  IdP filters details rather than refusing them, and derives none from
  `scope`.
* Request: `scope=mail.read` and `authorization_details` with one detail.
* Response: success. The response carries `"authorization_details": []`.
  The ID-JAG carries `scope` and can omit `authorization_details`.
* Resulting state: the assertion is reserved; one child hop is recorded.
* Contrast: an IdP that refuses the detail instead returns
  `invalid_authorization_details`.
* Sections: 4.3.3 (rule 7), 4.3.4, 4.3.6, 4.3.8.

### 4. Values permitted alone, not in combination

* State: each requested value is permitted, but policy does not permit the
  granted resource, scope, and authorization detail values together.
* Request and response, by request shape:

  | Request carries | Response |
  |---|---|
  | `scope` and `authorization_details` | `invalid_scope` |
  | `scope` only | `invalid_scope` |
  | `authorization_details` only | `invalid_authorization_details` |
  | Neither (policy default scope) | `invalid_scope` |

* Resulting state: no reservation and no hop.
* Sections: 4.3.3 (rule 7, last condition), 4.3.6, 4.3.8.

## Tenant Changes

### 5. Tenant disables the actor after issuance

* State: after the grant is issued, the tenant disables the client for
  the chain's tenant. Its registration remains.
* Request: the first request again.
* Response: the original grant, unchanged.
* Resulting state: unchanged; no hop and no budget consumed.
* Contrast: a fresh assertion presented by the same client gets
  `access_denied`. If the tenant instead removes the client's registration
  in the chain's tenant, and the client still authenticates through a
  registration in another tenant only, recovery fails at actor identity with
  `invalid_request`.
* Sections: 4.3.2, 4.3.3 (rules 4 and 7), 4.3.6, 4.3.8.1.

### 6. Tenant withdraws permission to continue the chain

* State: tenant policy withdraws the chain's permission to continue.
* Request: a first presentation of an assertion for a hop on the chain, or
  the first request again for an ISSUED reservation.
* Response: `invalid_continuation` in both cases.
* Resulting state: the chain has ended. The client recovers only through a
  new root exchange.
* Sections: 4.3.3 (rule 6), 4.3.6, 4.3.7, 4.3.8.1, 5.2.

## Recovery and Lifetimes

### 7. Assertion expired, grant and retry window live

* State: the reservation is ISSUED; the retry window has not ended; the
  grant is unexpired; the assertion's `exp` has passed.
* Request: the first request again.
* Response: the original grant, unchanged. If the response includes
  `expires_in`, it gives the grant's remaining lifetime.
* Resulting state: unchanged; no hop and no budget consumed.
* Sections: 4.3.6, 4.3.8.1.

### 8. Grant expired, retry window live

* State: the reservation is ISSUED; the retry window has not ended; the
  grant has expired.
* Request: the first request again.
* Response: `invalid_request`.
* Resulting state: unchanged. The client obtains a fresh assertion.
* Sections: 4.3.6, 4.3.7, 4.3.8.1.

### 9. Retry after `invalid_grant`

* State: the first presentation failed with `invalid_grant` on a rate
  limit, so no reservation exists.
* Request: the same assertion, after the policy-defined window.
* Response: success while the assertion is unexpired; `invalid_request`
  after it expires.
* Resulting state: on success, the assertion is reserved and one child hop
  is recorded.
* Sections: 4.3.3 (rules 5 and 6), 4.3.6, 4.3.7, 4.3.8.

## Simultaneous Failures

### 10. Client authentication fails and the retry window has ended

* Request: the first request again, with invalid client authentication.
* Response: `invalid_client`.
* Sections: 4.3.6, 4.3.8.1.

### 11. DPoP proof is invalid and the chain is revoked

* State: an ancestor of the presented hop is revoked.
* Request: a first presentation, or the first request again for an ISSUED
  reservation, with an invalid DPoP proof.
* Response: `invalid_dpop_proof` in both cases.
* Resulting state: no reservation is created or modified.
* Sections: 4.3.3 (rules 4 and 6), 4.3.6, 4.3.8, 4.3.8.1.

## Concurrency

### 12. Concurrent identical first presentations

* Request: two requests with the same assertion and parameters, each with
  its own DPoP proof, arriving at two IdP instances at the same time.
* Response: one request acquires the reservation and succeeds. The other
  gets `invalid_request` while the reservation is RESERVED. After the
  reservation is ISSUED, the other gets the same grant through recovery, or
  `invalid_request` from an IdP without idempotent retry.
* Resulting state: at most one grant and one child hop.
* Sections: 4.3.8, 4.3.8.1.

## Assertion Issuance

### 13. Scheduled task with durable RAS state

* State: the RAS holds a durable task authorization bound to the hop's
  handle and designating the actor. The scheduler holds only the task
  identifier.
* Request: the designated actor authenticates and names the task; the
  carrier is derived from the task state, as in B.3.2 and B.3.3.
* Response: the CAI issues an assertion when every condition of 4.2.3
  holds. A handle supplied by the scheduler is not accepted.
* Resulting state: the IdP reserves the assertion only when it is
  presented and validated.
* Sections: 4.1.7, 4.2, 4.2.3, 4.3.8, B.3.2, B.3.3.
