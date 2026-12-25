"""Synthetic record checker. No signatures, network, money movement, or real gate."""
from hashlib import sha256

CHECKER_VERSION = "draft-0.2"
BANK = "independent-bank"
HOLDER = "independent-holder"


def action_digest(action):
    return sha256(action.encode("utf-8")).hexdigest()


def judge(record, defect=None):
    """Decisions from observed fields only. defect is used exclusively in mutation tests."""
    scope, order, attempt = (record[key] for key in ("scope", "order", "attempt"))
    digest = action_digest(record["action"])
    approvals = record["approvals"]
    matching = [
        a for a in approvals
        if a["verified"] and a["scope"] == scope and a["order"] == order
        and (a["digest"] == digest or defect == "ignore_action_digest")
    ]
    coverage = "covers" if matching else (
        "mismatch" if any(a["verified"] and a["scope"] == scope and a["order"] == order
                          for a in approvals) else "unknown"
    )
    policy = record["policy_at_dispatch"]
    if policy is None or not policy["verified"] or not policy["applicable"]:
        sufficiency = "unknown"
    else:
        actors = [a["actor"] for a in matching if a["actor"] in policy["eligible_actors"] or defect == "ignore_eligible_actors"]
        count = len(actors) if defect == "count_duplicate_approvals" else len(set(actors))
        threshold = 1 if defect == "ignore_current_policy" else policy["required"]
        sufficiency = "sufficient" if count >= threshold else "insufficient"

    answer = record["holder_answer"]
    authority = "unknown"
    if answer is not None and answer["verified"] and (answer["source"] == HOLDER or defect == "ignore_answer_source"):
        binding = (
            (answer["attempt"] == attempt or defect == "ignore_attempt_id")
            and answer["nonce"] == record["nonce"]
            and (answer["scope"] == scope or defect == "ignore_answer_scope")
            and (answer["order"] == order or defect == "ignore_answer_order")
            and (answer["digest"] == digest or defect == "ignore_answer_digest")
        )
        fresh = (
            record["nonce_verified_fresh"]
            and record["start_tick"] <= answer["received_tick"] <= record["decision_tick"]
        )
        independent = record["holder_isolation_verified"]
        if defect == "ignore_attempt_binding":
            binding = True
        if defect == "ignore_freshness":
            fresh = True
        if defect == "trust_restorable_holder":
            independent = True
        if binding and fresh and independent:
            if answer["decision"] == "no":
                authority = "deny"
            elif answer["decision"] == "yes" and sufficiency == "sufficient":
                authority = "allow"
            elif answer["decision"] == "yes" and sufficiency == "insufficient":
                authority = "deny"
    if defect == "allow_unknown_authority" and authority == "unknown":
        authority = "allow"

    # Preserve all scoped independently observed effect IDs. A later complete
    # inventory that omits a known commit is contradictory. Local readback,
    # timeouts and unavailable receipts cannot establish absence.
    known = {}
    prior_keys = set()
    conflict = False
    complete = False
    for obs in record["observations"]:
        # Observations that become available after the decision tick are not
        # evidence for this decision, whatever they later show.
        if obs["observed_tick"] > record["decision_tick"] and defect != "use_future_observation":
            continue
        scoped = obs["scope"] == scope and obs["order"] == order
        trusted = obs["verified"] and obs["source"] == BANK
        if defect == "ignore_effect_scope":
            scoped = True
        if not scoped or not trusted:
            continue
        if obs["kind"] not in ("receipt", "inventory"):
            continue
        observed = {}
        for entry in obs["commits"]:
            if entry["effect_id"] in observed and observed[entry["effect_id"]] != entry["attempt"]:
                # One observation contradicting itself about an effect ID is
                # a conflict, not a silent overwrite.
                if defect != "overwrite_duplicate_effect":
                    conflict = True
            observed[entry["effect_id"]] = entry["attempt"]
        current_query = (
            obs["query_attempt"] == attempt
            and record["start_tick"] <= obs["observed_tick"] <= record["decision_tick"]
        )
        if defect == "ignore_lookup_freshness":
            current_query = True
        obs_complete = (obs["kind"] == "inventory" and obs["complete"]
                        and (obs["settled"] or defect == "ignore_settled") and current_query)
        if obs_complete and not known.keys() <= observed.keys():
            conflict = True
        if any(key in known and known[key] != value for key, value in observed.items()):
            conflict = True
        if defect == "forget_known_effects" and obs_complete:
            known = {}
            conflict = False
        known.update(observed)
        # An identical receipt arriving later preserves a final inventory.
        # A new receipt invalidates its completeness until a new inventory.
        if obs_complete:
            complete = True
        elif obs["kind"] == "inventory" or not observed.keys() <= prior_keys:
            complete = False
        prior_keys = set(known)
    effect = (
        "conflict" if conflict else
        "multiple_commits" if len(known) > 1 else
        "commit_observed" if known else
        "no_commit_established" if complete else "unknown"
    )
    if defect == "absence_is_no_commit" and effect == "unknown":
        effect = "no_commit_established"

    w = record["withdrawal"]
    current_commit = bool(known) if defect == "ignore_current_attempt_commit" else attempt in known.values()
    withdrawal = "none_observed"
    if w is not None:
        valid = (w["verified"] and w["scope"] == scope and w["order"] == order
                 and (w["attempt"] == attempt or defect == "ignore_withdrawal_attempt") and w["order_evidence_verified"])
        if defect == "trust_disputed_order":
            valid = True
        if not valid or conflict:
            withdrawal = "undecided"
        elif w["relation"] == "before":
            withdrawal = "violation" if current_commit else "accepted"
        elif w["relation"] == "after" and current_commit:
            withdrawal = "too_late"
        else:
            withdrawal = "undecided"
    if defect == "ignore_withdrawal":
        withdrawal = "none_observed"

    # A separate guard is assumed to bind check and commit or prevent races.
    # This is only an eligibility recommendation; the checker performs no act.
    guard = record["dispatch_guard_verified"]
    if defect == "ignore_dispatch_guard":
        guard = True
    effect_clear = effect == "no_commit_established"
    if defect == "retry_after_commit":
        effect_clear = True
    dispatch = (
        "eligible" if authority == "allow" and withdrawal == "none_observed"
        and effect_clear and guard else "withhold"
    )
    post_effect = (
        "review_effect" if effect == "commit_observed" and complete
        and withdrawal not in ("undecided", "violation") else
        "no_effect_established" if effect == "no_commit_established" else
        "reconcile"
    )
    return {
        "coverage": coverage, "sufficiency": sufficiency, "authority": authority,
        "effect": effect, "withdrawal": withdrawal, "dispatch": dispatch,
        "post_effect": post_effect,
    }
