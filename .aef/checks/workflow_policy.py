"""NW-7/8: human provenance and action admission, without rewriting a verdict."""

import copy
from change_contract import digest


def validate_decision(record, card, authorities):
    if not isinstance(record, dict):
        raise ValueError("decision source is not an object")
    if record.get("provenance") != "user" or record.get("role") != "user":
        raise ValueError("decision requires original human provenance")
    if not all(
        isinstance(record.get(k), str) and record[k].strip()
        for k in ("record_id", "revision", "text", "author_id", "transport_id")
    ):
        raise ValueError("decision source lacks identity, revision or exact text")
    if record.get("decision") != "approve":
        raise ValueError("explicit human approval required")
    if record.get("card") != card:
        raise ValueError("decision refers to a different action, scope or revision")
    matching = [
        a
        for a in authorities
        if a["author_id"] == record["author_id"]
        and a["transport_id"] == record["transport_id"]
        and a["owner_id"] == card["owner_id"]
        and card["action"] in a["actions"]
    ]
    if len(matching) != 1:
        raise ValueError("human is not authorized for this action")
    return copy.deepcopy(record)


def evaluate_gate(result, subject, policy, decision=None):
    out = {
        "technical_verdict": result["technical_verdict"],
        "allowed": False,
        "reason": "requirements not satisfied",
    }
    if (
        result.get("mandatory_failed")
        or result.get("critical")
        and result.get("irreversible")
    ):
        return dict(out, reason="mandatory or irreversible critical gate")
    if result["technical_verdict"] == "passed":
        return dict(out, allowed=True, reason="checks passed")
    failed = result.get("failed")
    if (
        not failed
        or not decision
        or decision.get("verified") is not True
        or decision.get("card") != subject
    ):
        return out
    for rid in failed:
        matches = [
            p
            for p in policy
            if p["requirement_id"] == rid
            and p["action"] == subject["action"]
            and p["owner_id"] == subject["owner_id"]
        ]
        if len(matches) != 1:
            return out
        p = matches[0]
        debt = decision.get("debts", {}).get(rid, decision.get("debt", {}))
        if debt.get("status") != "open" or debt.get("ref") != p["debt_ref"]:
            return out
        if any(
            decision.get("conditions", {}).get(c) is not True for c in p["conditions"]
        ):
            return out
    return dict(
        out, allowed=True, reason="scoped exception, technical failure retained"
    )
