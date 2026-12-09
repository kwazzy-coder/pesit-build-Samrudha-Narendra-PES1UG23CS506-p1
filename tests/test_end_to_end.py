"""The real data file through loader + rules + web page."""
from collections import Counter
from pathlib import Path

import pytest

from app import app
from triage.loader import load_shipments
from triage.models import Action
from triage.rules import triage

REAL_FILE = Path(__file__).resolve().parent.parent / "data" / "p1_delivery_attempts.csv"
RETRY, RETURN, ESCALATE = Action.RETRY, Action.RETURN_TO_SELLER, Action.ESCALATE

SHIPMENTS = load_shipments(REAL_FILE)
DECISIONS = {d.shipment.shipment_id: d for d in triage(SHIPMENTS)}


def test_action_counts():
    assert len(SHIPMENTS) - len(DECISIONS) == 10  # delivered, hidden
    assert Counter(d.action for d in DECISIONS.values()) == {RETRY: 6, RETURN: 5, ESCALATE: 15}


@pytest.mark.parametrize(
    "shipment_id, expected",
    [
        ("SF1001", RETRY),  # logged twice; see test_duplicate_row_counts_once
        ("SF2001", RETURN),  # four attempts, over the limit
        ("SF2002", ESCALATE),  # delivered, then attempted again
        ("SF2004", RETRY),  # " customer unreachable" needs cleaning
        ("SF2005", ESCALATE),  # damaged, hub missing
        ("SF2006", ESCALATE),  # LOST_IN_TRANSIT is not a known outcome
        ("SF1017", ESCALATE),  # refused twice, then damaged
        ("SF1004", RETURN),  # third attempt was an address issue
        ("SF1010", RETURN),  # refused
    ],
)
def test_planted_cases(shipment_id, expected):
    assert DECISIONS[shipment_id].action == expected


def test_duplicate_row_counts_once():
    # SF1001 is RETRY with 1 or 2 attempts, so the action alone can't catch a missed dedupe.
    assert "attempt 1 of 3" in DECISIONS["SF1001"].reason


@pytest.mark.parametrize("shipment_id", ["SF2003", "SF1015", "SF1022"])
def test_delivered_shipments_are_hidden(shipment_id):
    # SF2003 is out of order in the file; SF1015 was refused before it was delivered.
    assert shipment_id not in DECISIONS


@pytest.mark.parametrize(
    "shipment_id, note",
    [
        ("SF1007", "seller to refund customer"),  # COD -> PREPAID
        ("SF1004", "check before refunding"),  # PREPAID -> COD
        ("SF2001", "no refund needed"),  # COD throughout
    ],
)
def test_refund_notes(shipment_id, note):
    assert note in DECISIONS[shipment_id].reason


def test_hub_filter_shows_only_that_hub():
    page = app.test_client().get("/?hub=UNKNOWN").get_data(as_text=True)
    assert "SF2005" in page
    assert "SF2001" not in page  # a BLR-KORA shipment
