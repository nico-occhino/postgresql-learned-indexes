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
