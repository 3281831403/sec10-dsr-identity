"""Public smoke tests for data subject request identity."""

from __future__ import annotations

import pytest

from dsr import (
    check_assurance,
    check_authority,
    check_request_type,
    deadline_for,
    decide,
    evaluate,
    parse_request,
    request_state,
)

REQUEST = "type=access; subject=s-1; assurance=strong; authority=self; received=19000"
NOW = 19010


def held(stage, reason, state=None):
    return {"verdict": "none", "stage": stage, "reason": reason, "deadline": None,
            "state": state}


def test_request_record_is_strict() -> None:
    assert parse_request(REQUEST) == {
        "type": "access",
        "subject": "s-1",
        "assurance": "strong",
        "authority": "self",
        "received": "19000",
    }
    with pytest.raises(ValueError):
        parse_request(REQUEST + "; type=erase")
    with pytest.raises(ValueError):
        parse_request(REQUEST + "; note=1")
    with pytest.raises(ValueError):
        parse_request("type=access; subject=s-1; assurance=strong; authority=self")
    with pytest.raises(ValueError):
        parse_request(REQUEST + "; authority=")


def test_type_and_assurance_vocabulary() -> None:
    assert check_request_type("ERASE") == "erase"
    for bad in ("delete", "", "access2"):
        with pytest.raises(ValueError):
            check_request_type(bad)
    assert check_assurance("Strong") == "strong"
    assert check_assurance("none") == "none"
    for bad in ("high", "", "stronger"):
        with pytest.raises(ValueError):
            check_assurance(bad)


def test_authority_and_deadline() -> None:
    assert check_authority("Agent") == "agent"
    for bad in ("parent", "", "selfish"):
        with pytest.raises(ValueError):
            check_authority(bad)
    assert deadline_for("access", 19000) == 19030
    assert deadline_for("portability", 19000) == 19030
    assert deadline_for("erase", 19000) == 19045
    assert deadline_for("rectify", 19000) == 19045
    with pytest.raises(ValueError):
        deadline_for("access", -1)


def test_policy_matrix() -> None:
    assert decide("access", "strong", "self", 20) == "accept"
    assert decide("access", "basic", "self", 20) == "accept"
    assert decide("erase", "strong", "self", 20) == "accept"
    assert decide("erase", "basic", "self", 20) == "step_up"
    assert decide("rectify", "basic", "self", 20) == "step_up"
    assert decide("erase", "strong", "agent", 20) == "reject"
    assert decide("access", "strong", "agent", 20) == "accept"
    assert decide("access", "none", "self", 20) == "reject"
    assert decide("access", "strong", "self", 3) == "expedite"
    assert decide("access", "strong", "self", 4) == "accept"


def test_state_machine_and_pipeline() -> None:
    assert request_state("received", "verify") == "verifying"
    assert request_state("verifying", "fulfill") == "fulfilled"
    assert request_state("verifying", "reject") == "rejected"
    for state in ("fulfilled", "rejected"):
        for event in ("verify", "fulfill", "reject"):
            with pytest.raises(ValueError):
                request_state(state, event)
    ctx = {"now": NOW, "state": "received", "event": "verify"}
    assert evaluate(REQUEST, ctx) == {
        "verdict": "accept",
        "stage": "settle",
        "reason": "",
        "deadline": 19030,
        "state": "verifying",
    }
    step = REQUEST.replace("type=access", "type=rectify").replace("assurance=strong",
                                                                  "assurance=basic")
    assert evaluate(step, ctx)["verdict"] == "step_up"
    assert evaluate(REQUEST, dict(ctx, state="fulfilled")) == held(
        "state", "bad_transition", state="fulfilled")