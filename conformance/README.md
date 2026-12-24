# Checking continuation behavior

[Vectors](vectors.json) describe inputs and expected outcomes for a subset of
the [informative cases](../CONFORMANCE.md). Numeric references point to those
cases. String references identify sections of the draft.

Run these commands from the repository root with Python 3.

```sh
python3 conformance/check.py
python3 conformance/check.py observations.json
```

The first command checks internal consistency. The second compares normalized
results from your implementation with the fixtures. Neither sends HTTP
requests or validates tokens.

## Run a case

1. Start each case independently with the assumptions in CONFORMANCE.md and
   the gateway configuration in Appendix B.1. Use `configuration` for the
   shared identities and keys. Apply `initial` overrides. By default H0 has
   no prior actor, authorization A is active and bound to H0, and the
   caller's proof has been verified if required.
2. Select the template in `requests` using `request.endpoint`. Replace
   fields with `request.parameters`. Serialize authorization details as JSON
   before form encoding. Supply valid local tokens for the placeholders.
   Authenticate to that endpoint and sign a fresh DPoP proof per request.
3. For `concurrent_pair`, send the same assertion and parameters twice
   concurrently with distinct proofs and client authentication. For
   `prior_matching_grant`, complete an identical exchange before measuring
   state changes. Retain the original ID-JAG for comparison.
4. Record only the fields shown in `expect`. Count changes across the whole
   case, excluding setup. Key the observations file by case ID.

## Normalize observations

The checker compares these projections exactly. Omit unrelated fields,
including credentials and token values. Preserve the difference between
a missing member and an empty array.

* `responses` contains one object per response, in either completion order.
  Use the HTTP `status` and the listed token response fields. For HTTP 503
  ignore the optional retry delay.
* `claims` selects fields of the issued ID-JAG. For `nested_act`, report
  whether its outermost actor contains another actor. For `binding_key`,
  report the configured key name after verifying the assertion's binding.
  Set `same_grant` from an exact comparison with the original ID-JAG.
* `state` contains counts from your test harness. Count distinct issued
  ID-JAGs for `distinct_grants`. A matching retry creates no new reservation
  or hop. For CAI responses count issued assertions separately.

For example, one entry of the observations file looks like this.

```json
{
  "active-without-binding": {
    "responses": [{"status": 400, "error": "invalid_request"}],
    "state": {"new_hops": 0, "new_reservations": 0, "assertions_issued": 0}
  }
}
```

Supply all case IDs for a complete comparison. The fixtures select specific
policy choices, such as granting a permitted subset and disabling idempotent
retry for the concurrent case. Other choices can conform to the draft.
