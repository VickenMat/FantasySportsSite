"""Duration validity only; callers must still verify exact scope and run admission.

Missing duration means a legacy temporary approval. Reading a legacy decision never
upgrades its authority. One-time run binding/consumption belongs to admission, not
this predicate: a bound execution remains current until it is consumed/completed.
"""
from __future__ import annotations
import datetime as dt

DURATIONS = frozenset({'until_revoked', 'one_time', 'temporary', 'task', 'product'})


def _timestamp(value):
    if not isinstance(value, str) or not value:
        raise ValueError('An explicit timezone timestamp is required.')
    parsed = dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError('An explicit timezone timestamp is required.')
    return parsed


def approval_current(approval, at=None):
    """Return whether an approved human decision is current, without mutating it.

    This does not authorize a target, broaden a scope, or admit a second one-time
    run. A caller admitting work must atomically bind an unused one-time decision
    and reject any different execution when one_time_run_id is already present.
    """
    if not isinstance(approval, dict) or approval.get('status') != 'approved':
        return False
    if approval.get('revoked_at') is not None:
        return False
    decision = approval.get('decision')
    if not isinstance(decision, dict) or decision.get('actor_kind') != 'human' or decision.get('actor') != 'project_owner':
        return False
    at = at if at is not None else dt.datetime.now(dt.timezone.utc)
    if not isinstance(at, dt.datetime) or at.tzinfo is None or at.utcoffset() is None:
        return False
    try:
        if _timestamp(decision.get('recorded_at')) > at:
            return False
        if 'duration' not in approval:
            return _timestamp(approval.get('expires_at')) > at
        duration = approval['duration']
        if not isinstance(duration, str) or duration not in DURATIONS:
            return False
        if duration == 'temporary':
            return _timestamp(approval.get('expires_at')) > at
        # A non-expiring decision must be explicit and internally consistent.
        if approval.get('expires_at') is not None:
            return False
        if duration == 'one_time':
            bound = approval.get('one_time_run_id')
            if bound is not None and (not isinstance(bound, str) or not bound.strip()):
                return False
            return approval.get('consumed_at') is None
        return True
    except (ValueError, TypeError, OverflowError):
        return False
