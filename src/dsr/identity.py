"""Data subject request identity and deadline assessment.

A request names its type, the subject, the assurance level reached by the
identity check, who is acting and the day it arrived.  The verdict depends on
the request type crossed with assurance and authority, and the statutory
deadline depends on the request type alone.
"""

from __future__ import annotations

FIELDS = ("type", "subject", "assurance", "authority", "received")
TYPES = ("access", "erase", "portability", "rectify")
ASSURANCES = ("none", "basic", "strong")
AUTHORITIES = ("self", "guardian", "agent")
DAYS = {"access": 30, "portability": 30, "erase": 45, "rectify": 45}
STATES = ("received", "verifying", "fulfilled", "rejected")
EVENTS = ("verify", "fulfill", "reject")
TERMINAL = ("fulfilled", "rejected")
TRANSITIONS = {
    ("received", "verify"): "verifying",
    ("verifying", "fulfill"): "fulfilled",
    ("verifying", "reject"): "rejected",
}
_ERROR = "invalid data subject request"


def parse_request(text):
    """Split one request into its five fields."""
    if not isinstance(text, str):
        raise ValueError(_ERROR)
    fields = {}
    seen = set()
    for part in (item.strip() for item in text.split(";")):
        if not part:
            continue
        key, separator, value = part.partition("=")
        key = key.strip().lower()
        value = value.strip().lower()
        if not separator or not key or not value:
            raise ValueError(_ERROR)
        if key in seen:
            raise ValueError(_ERROR)
        seen.add(key)
        if key not in FIELDS:
            raise ValueError(_ERROR)
        fields[key] = value
    for name in FIELDS:
        if name not in fields:
            raise ValueError(_ERROR)
    return {name: fields[name] for name in FIELDS}


def check_request_type(value):
    """Return the canonical request type."""
    if not isinstance(value, str):
        raise ValueError(_ERROR)
    text = value.strip().lower()
    if text not in TYPES:
        raise ValueError(_ERROR)
    return text


def check_assurance(value):
    """Return the canonical assurance level."""
    if not isinstance(value, str):
        raise ValueError(_ERROR)
    text = value.strip().lower()
    if text not in ASSURANCES:
        raise ValueError(_ERROR)
    return text


def check_authority(value):
    """Return the canonical acting capacity."""
    if not isinstance(value, str):
        raise ValueError(_ERROR)
    text = value.strip().lower()
    if text not in AUTHORITIES:
        raise ValueError(_ERROR)
    return text


def deadline_for(request_type, received):
    """Return the day the request is due, counted from the arrival day."""
    kind = check_request_type(request_type)
    if isinstance(received, bool) or not isinstance(received, int):
        raise ValueError(_ERROR)
    if received < 0:
        raise ValueError(_ERROR)
    return received + DAYS[kind]


def decide(request_type, assurance, authority, remaining):
    """Fold type, assurance, authority and remaining days into a verdict."""
    kind = check_request_type(request_type)
    level = check_assurance(assurance)
    capacity = check_authority(authority)
    if isinstance(remaining, bool) or not isinstance(remaining, int):
        raise ValueError(_ERROR)
    if capacity == "agent" and kind in ("erase", "rectify"):
        return "reject"
    if level == "none":
        return "reject"
    if level == "basic" and kind in ("erase", "rectify"):
        return "step_up"
    if remaining <= 3:
        return "expedite"
    return "accept"


def request_state(state, event):
    """Advance the request state; fulfilled and rejected are terminal."""
    if state not in STATES or event not in EVENTS:
        raise ValueError(_ERROR)
    if state in TERMINAL:
        raise ValueError(_ERROR)
    try:
        return TRANSITIONS[(state, event)]
    except KeyError:
        raise ValueError(_ERROR) from None


def evaluate(text, ctx):
    """Walk parse, type, assurance, authority, deadline, policy, state, settle."""
    result = {
        "verdict": "none",
        "stage": "parse",
        "reason": "malformed",
        "deadline": None,
        "state": None,
    }
    if not isinstance(ctx, dict):
        return result
    try:
        fields = parse_request(text)
    except (ValueError, TypeError):
        return result
    now = ctx.get("now")
    state = ctx.get("state")
    event = ctx.get("event")
    if isinstance(now, bool) or not isinstance(now, int) or now < 0:
        return result
    if state not in STATES or event not in EVENTS:
        return result
    result["state"] = state
    result["stage"] = "type"
    result["reason"] = "bad_type"
    try:
        kind = check_request_type(fields["type"])
    except (ValueError, TypeError):
        return result
    result["stage"] = "assurance"
    result["reason"] = "bad_assurance"
    try:
        level = check_assurance(fields["assurance"])
    except (ValueError, TypeError):
        return result
    result["stage"] = "authority"
    result["reason"] = "bad_authority"
    try:
        capacity = check_authority(fields["authority"])
    except (ValueError, TypeError):
        return result
    result["stage"] = "deadline"
    result["reason"] = "bad_deadline"
    try:
        received = _number(fields["received"])
        deadline = deadline_for(kind, received)
    except (ValueError, TypeError):
        return result
    result["stage"] = "policy"
    result["reason"] = "rejected"
    decision = decide(kind, level, capacity, deadline - now)
    if decision == "reject":
        return result
    result["stage"] = "state"
    result["reason"] = "bad_transition"
    try:
        settled = request_state(state, event)
    except ValueError:
        return result
    result["state"] = settled
    result["deadline"] = deadline
    result["verdict"] = decision
    result["stage"] = "settle"
    result["reason"] = ""
    return result


def _number(text):
    """Parse a decimal integer without leading zeros."""
    if not isinstance(text, str):
        raise ValueError(_ERROR)
    if not text.isascii() or not text.isdigit():
        raise ValueError(_ERROR)
    if len(text) > 1 and text[0] == "0":
        raise ValueError(_ERROR)
    if len(text) > 9:
        raise ValueError(_ERROR)
    return int(text)