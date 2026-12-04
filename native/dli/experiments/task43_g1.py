"""Tie-aware G1 recall on a previously verified filtered plan artifact.

This function does not establish representation equivalence or verify that
returned IDs satisfy the predicate; those are separate gates.
"""


def recall_g1(returned_ids, tie_ids, k_eff):
    if type(k_eff) is not int or not 0 <= k_eff <= 30:
        raise ValueError("invalid effective k")
    returned = list(returned_ids)
    ties = list(tie_ids)
    if len(returned) > k_eff:
        raise ValueError("more returned IDs than live matches or top-k")
    for name, ids in (("returned", returned), ("tie", ties)):
        if any(type(x) is not int or x <= 0 for x in ids) or len(set(ids)) != len(ids):
            raise ValueError(f"{name} IDs must be unique positive integers")
    if k_eff == 0:
        if returned or ties:
            raise ValueError("empty filtered population cannot contain IDs")
        return {"hits": 0, "k_eff": 0, "recall": None, "excluded": True}
    if len(ties) < k_eff:
        raise ValueError("tie set cannot contain fewer IDs than effective k")
    hits = len(set(returned).intersection(ties))
    return {"hits": hits, "k_eff": k_eff, "recall": hits / k_eff, "excluded": False}


def require_eligible(returned_ids, live_ids, payload, threshold):
    """Reject IDs that cannot satisfy the shared A10 integer predicate.

    IDs are one-based; payload row zero belongs to ID one. The caller must
    independently verify that both the live set and payload match the pinned
    plan. Do not repair invalid results or hide underfill here.
    """
    if type(threshold) is not int or not 0 <= threshold <= 10000:
        raise ValueError("invalid payload threshold")
    seen = set()
    for point_id in returned_ids:
        if (type(point_id) is not int or point_id <= 0 or point_id > len(payload)
                or point_id in seen or point_id not in live_ids):
            raise ValueError("returned ID is invalid, duplicate, or not live")
        value = payload[point_id - 1]
        if type(value) is not int or not 0 <= value < 10000 or value >= threshold:
            raise ValueError("returned ID fails the payload predicate")
        seen.add(point_id)


def verified_filtered_recall(returned_ids, tie_ids, k_eff, live_ids, payload, threshold):
    """Check eligibility before any returned IDs contribute to G1 recall."""
    returned = list(returned_ids)
    require_eligible(returned, live_ids, payload, threshold)
    return recall_g1(returned, tie_ids, k_eff)
