from datetime import datetime

import pytest

from triage.models import Action, Attempt, Shipment
from triage.rules import (
    ADDRESS_ISSUE,
    CUSTOMER_UNREACHABLE,
    DAMAGED,
    DELIVERED,
    REFUSED,
    decide,
)

RETRY, RETURN, ESCALATE = Action.RETRY, Action.RETURN_TO_SELLER, Action.ESCALATE


def make(*outcomes, hub="BLR-KORA", payments=None):
    """A shipment with one attempt per outcome, one day apart, oldest first."""
    payments = payments or ["COD"] * len(outcomes)
    attempts = tuple(
        Attempt("SF1", datetime(2026, 12, 1 + i, 10, 0), outcome, hub, payment, None)
        for i, (outcome, payment) in enumerate(zip(outcomes, payments))
    )
    return Shipment("SF1", attempts)


# --- one test per rule -------------------------------------------------------

def test_delivered_needs_no_action():
    assert decide(make(CUSTOMER_UNREACHABLE, DELIVERED)) is None


def test_failed_attempt_after_delivery_escalates():
    decision = decide(make(DELIVERED, CUSTOMER_UNREACHABLE))
    assert decision.action == ESCALATE
    assert "proof of delivery" in decision.reason


def test_unknown_outcome_escalates():
    decision = decide(make("LOST_IN_TRANSIT"))
    assert decision.action == ESCALATE
    assert "LOST_IN_TRANSIT" in decision.reason


def test_damaged_escalates():
    assert decide(make(DAMAGED)).action == ESCALATE


def test_unknown_hub_escalates():
    decision = decide(make(CUSTOMER_UNREACHABLE, hub="UNKNOWN"))
    assert decision.action == ESCALATE
    assert "Hub missing" in decision.reason


def test_refused_returns_to_seller_on_first_attempt():
    assert decide(make(REFUSED)).action == RETURN


@pytest.mark.parametrize("attempts, expected", [(1, RETRY), (2, RETRY), (3, RETURN), (4, RETURN)])
def test_unreachable_retries_until_three_attempts(attempts, expected):
    assert decide(make(*[CUSTOMER_UNREACHABLE] * attempts)).action == expected


def test_address_issue_escalates():
    assert decide(make(ADDRESS_ISSUE)).action == ESCALATE


# --- when two rules compete, the earlier one wins -----------------------------

def test_damaged_beats_attempt_limit():
    assert decide(make(REFUSED, REFUSED, DAMAGED)).action == ESCALATE


def test_attempt_limit_beats_address_issue():
    assert decide(make(CUSTOMER_UNREACHABLE, CUSTOMER_UNREACHABLE, ADDRESS_ISSUE)).action == RETURN


def test_latest_outcome_wins_over_earlier_refusal():
    assert decide(make(REFUSED, CUSTOMER_UNREACHABLE, DELIVERED)) is None


# --- refund note on return to seller ------------------------------------------

@pytest.mark.parametrize(
    "payments, expected",
    [
        (["PREPAID"], "seller to refund customer"),
        (["COD", "PREPAID"], "seller to refund customer"),  # paid online later: valid
        (["PREPAID", "COD"], "check before refunding"),  # impossible change
        (["COD"], "no refund needed"),
    ],
)
def test_refund_note(payments, expected):
    outcomes = [CUSTOMER_UNREACHABLE] * (len(payments) - 1) + [REFUSED]
    decision = decide(make(*outcomes, payments=payments))
    assert decision.action == RETURN
    assert expected in decision.reason
