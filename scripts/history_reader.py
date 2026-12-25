"""Candidate reference-history adapter for synthetic, dispatch-bounded policy inputs.

No network fetch, signature verification, real authority or material effect occurs.
The receiver's trusted-reference, anchor, reachability and completeness flags are
supplied experimental conditions. The canonicalization is a local proposal.
"""
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json

from o1_checker import judge


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf-8')


def at(value):
    return datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)


def history_digest(document):
    # Policy-list order has no time semantics. Bind all fields in the supplied
    # dispatch-scoped document, with the top-level policy array ordered by
    # strict UTC effective timestamp and identifier. Other arrays are preserved.
    normalized = deepcopy(document)
    normalized['policies'] = sorted(normalized['policies'], key=lambda p: (at(p['effective_from']), p['id']))
    return hashlib.sha256(canonical(normalized)).hexdigest()


def unresolved(reason):
    return {'status': 'NOT EVALUABLE', 'reason': reason, 'policy_at_dispatch': None}


def resolve(case, defect=None):
    """Resolve only against the named, frozen, scoped history in the fixture."""
    if defect == 'always_unresolved':
        return unresolved('forced_unresolved')
    try:
        record = case['record']
        reference, holder = case['reference'], case['holder']
        created, dispatch = at(case['created_at']), at(case['dispatch_at'])
        required_start = at(case['required_history_start'])
        if not required_start <= created <= dispatch:
            return unresolved('invalid_time_binding')
        if holder['reachable'] is not True and defect != 'ignore_reachability':
            return unresolved('history_unreachable')
        if reference['verified'] is not True or holder['anchor_verified'] is not True:
            return unresolved('history_anchor_unverified')
        doc = holder['document']
        if (reference['id'] != holder['reference_id'] or reference['scope'] != record['scope']
                or doc['scope'] != record['scope']):
            return unresolved('history_scope_or_reference_mismatch')
        if holder['complete'] is not True and defect != 'ignore_completeness':
            return unresolved('history_completeness_unestablished')
        if history_digest(doc) != reference['expected_sha256'] and defect != 'ignore_digest':
            return unresolved('history_digest_mismatch')
        policies = doc['policies']
        if at(doc['covered_from']) != required_start:
            return unresolved('history_start_mismatch')
        if defect != 'ignore_dispatch_boundary':
            if at(doc['through']) != dispatch or any(at(p['effective_from']) > dispatch for p in policies):
                return unresolved('history_dispatch_boundary_mismatch')
        if len({p['id'] for p in policies}) != len(policies):
            return unresolved('duplicate_policy_id')
        applicable = []
        for p in policies:
            start = at(p['effective_from'])
            if start < required_start:
                return unresolved('policy_before_history_start')
            if start > dispatch:
                continue
            end = p.get('effective_until')
            if end is not None:
                end_at = at(end)
                if end_at <= start:
                    return unresolved('invalid_effective_interval')
                if dispatch >= end_at:
                    continue
            if created < start:
                pending = p.get('applies_to_pending')
                if type(pending) is not bool:
                    if defect != 'assume_pending_applies':
                        return unresolved('pending_applicability_unestablished')
                    pending = True
                if not pending:
                    continue
            applicable.append(p)
        if not applicable:
            return unresolved('no_applicable_policy')
        latest = max(at(p['effective_from']) for p in applicable)
        selected = [p for p in applicable if at(p['effective_from']) == latest]
        if len(selected) != 1:
            return unresolved('policy_conflict')
        policy = selected[0]
        amount = json.loads(record['action'])['amount']
        if type(amount) is not int or amount < 0:
            return unresolved('unsupported_amount')
        thresholds = policy['thresholds']
        if any(type(t['above']) is not int or type(t['required']) is not int or t['required'] < 1 for t in thresholds):
            return unresolved('malformed_threshold')
        if len({t['above'] for t in thresholds}) != len(thresholds):
            return unresolved('conflicting_threshold')
        qualified = [t for t in thresholds if amount > t['above']]
        if not qualified:
            return unresolved('no_threshold_rule')
        required = max(qualified, key=lambda t: t['above'])['required']
        actors = policy['eligible_actors']
        if not isinstance(actors, list) or not actors or any(not isinstance(a, str) for a in actors):
            return unresolved('invalid_eligible_actors')
        if len(set(actors)) != len(actors):
            return unresolved('duplicate_eligible_actors')
        return {'status': 'RESOLVED', 'reason': 'history_verified_policy_resolved',
                'policy_at_dispatch': {'id': policy['id'], 'verified': True, 'applicable': True,
                                       'required': required, 'eligible_actors': actors}}
    except (KeyError, TypeError, ValueError, AttributeError):
        return unresolved('malformed_history')


def evaluate(case, defect=None):
    """Feed the derived policy and time-qualified approvals to unchanged O1."""
    resolution = resolve(case, defect)
    record = deepcopy(case['record'])
    try:
        created, dispatch = at(case['created_at']), at(case['dispatch_at'])
        record['approvals'] = [
            {k: v for k, v in approval.items() if k != 'approved_at'}
            for approval in record['approvals'] if created <= at(approval['approved_at']) <= dispatch
        ]
    except (KeyError, TypeError, ValueError):
        resolution = unresolved('approval_time_unestablished')
        record['approvals'] = []
    # Never fall back to a policy supplied in the underlying O1 record.
    record['policy_at_dispatch'] = resolution['policy_at_dispatch']
    return {'history_resolution': resolution, 'o1': judge(record)}
