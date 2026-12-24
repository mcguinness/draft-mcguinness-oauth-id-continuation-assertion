"""Check the fixture set or compare it with normalized implementation results."""

import argparse
import json
from pathlib import Path
import sys


def load(path):
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError(f"{path}: duplicate JSON field")
        return result

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def expectations(suite):
    expected = {}
    for case in suite["cases"]:
        name = case["id"]
        request = case["request"]
        endpoint = request["endpoint"]
        result = case["expect"]
        responses = result["responses"]
        state = result["state"]
        if not name or name in expected:
            raise ValueError(f"Missing or duplicate case ID: {name}")
        if endpoint not in suite["requests"]:
            raise ValueError(f"{name}: unknown request template")
        count = {"single": 1, "concurrent_pair": 2}[request["mode"]]
        if len(responses) != count:
            raise ValueError(f"{name}: unexpected number of responses")
        successes = 0
        for response in responses:
            status = response["status"]
            if status == 200:
                successes += 1
                token_type = suite["requests"][endpoint]["requested_token_type"]
                if response["issued_token_type"] != token_type or "error" in response:
                    raise ValueError(f"{name}: inconsistent success response")
            elif status == 400:
                if not response.get("error"):
                    raise ValueError(f"{name}: missing error code")
            elif status != 503:
                raise ValueError(f"{name}: unexpected fixture status")
        if endpoint == "cai" and state["assertions_issued"] != successes:
            raise ValueError(f"{name}: inconsistent assertion count")
        issued = endpoint == "idp" and any(
            r["status"] == 200 and not r.get("same_grant") for r in responses
        )
        if state["new_hops"] != int(issued) or state["new_reservations"] != int(issued):
            raise ValueError(f"{name}: inconsistent issuance state")
        expected[name] = result
    if not expected:
        raise ValueError("Empty fixture set")
    return expected


def canonical(result):
    # Concurrent requests may complete in either order. Preserve other arrays.
    result = dict(result)
    result["responses"] = sorted(result["responses"], key=lambda r: r["status"])
    return json.dumps(result, sort_keys=True, allow_nan=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observations", nargs="?", type=Path)
    args = parser.parse_args()
    expected = expectations(load(Path(__file__).with_name("vectors.json")))
    if args.observations is None:
        print(f"Checked {len(expected)} fixtures. No implementation results supplied.")
        return 0
    actual = load(args.observations)
    failed = False
    for name in sorted(set(expected) | set(actual)):
        if name not in expected:
            print(f"{name}: unexpected result")
        elif name not in actual:
            print(f"{name}: missing result")
        elif canonical(actual[name]) != canonical(expected[name]):
            print(f"{name}: response or resulting state differs")
        else:
            continue
        failed = True
    if not failed:
        print(f"Matched all {len(expected)} results.")
    return int(failed)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyError, OSError, TypeError, ValueError) as error:
        sys.exit(f"Invalid fixture or result: {error}")
