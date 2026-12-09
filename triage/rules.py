"""Decide the next action for each shipment.

Pure logic: takes cleaned Shipments, returns Decisions. No file or web access,
so every rule can be tested on its own. Rules are checked in order and the
first one that matches wins (see SUBMIT.md, assumptions 8-14).
"""
from __future__ import annotations

from .loader import UNKNOWN_HUB
from .models import Action, Decision, Shipment

MAX_ATTEMPTS = 3

DELIVERED = "DELIVERED"
CUSTOMER_UNREACHABLE = "CUSTOMER_UNREACHABLE"
ADDRESS_ISSUE = "ADDRESS_ISSUE"
REFUSED = "REFUSED"
DAMAGED = "DAMAGED"
KNOWN_OUTCOMES = {DELIVERED, CUSTOMER_UNREACHABLE, ADDRESS_ISSUE, REFUSED, DAMAGED}

PREPAID = "PREPAID"
COD = "COD"

TIME_FORMAT = "%d %b %H:%M"


def decide(shipment: Shipment) -> Decision | None:
    """The next action for one shipment, or None if it is already delivered."""
    latest = shipment.latest
    attempts = len(shipment.attempts)

    def escalate(reason: str) -> Decision:
        return Decision(shipment, Action.ESCALATE, reason)

    def return_to_seller(reason: str) -> Decision:
        return Decision(shipment, Action.RETURN_TO_SELLER, f"{reason}; {refund_note(shipment)}")

    if latest.outcome == DELIVERED:
        return None

    earlier_delivery = next((a for a in shipment.attempts if a.outcome == DELIVERED), None)
    if earlier_delivery:
        return escalate(
            f"Marked DELIVERED on {earlier_delivery.attempted_at:{TIME_FORMAT}} but attempted again "
            f"on {latest.attempted_at:{TIME_FORMAT}} ({latest.outcome}); records conflict, "
            "check proof of delivery"
        )

    if latest.outcome not in KNOWN_OUTCOMES:
        return escalate(f"Unknown outcome {latest.outcome}; needs manual review")

    if latest.outcome == DAMAGED:
        return escalate("Parcel reported damaged; support to raise a damage claim")

    if shipment.hub == UNKNOWN_HUB:
        return escalate("Hub missing from the log, so no hub team owns this shipment")

    if latest.outcome == REFUSED:
        return return_to_seller("Customer refused the parcel")

    if attempts >= MAX_ATTEMPTS:
        return return_to_seller(
            f"{attempts} attempts made (limit {MAX_ATTEMPTS}), last: {latest.outcome}"
        )

    if latest.outcome == ADDRESS_ISSUE:
        return escalate(
            f"Address issue on attempt {attempts} of {MAX_ATTEMPTS}; support to confirm the "
            "address with the customer or seller before the next attempt"
        )

    # Only CUSTOMER_UNREACHABLE with attempts left reaches here.
    return Decision(
        shipment,
        Action.RETRY,
        f"Customer unreachable on attempt {attempts} of {MAX_ATTEMPTS}; retry tomorrow",
    )


def refund_note(shipment: Shipment) -> str:
    """Refund guidance for a parcel going back to the seller (a note, not an action)."""
    latest_mode = shipment.latest.payment_mode
    modes_seen = {a.payment_mode for a in shipment.attempts}
    if latest_mode == PREPAID:
        return "prepaid: seller to refund customer"
    if latest_mode == COD and PREPAID in modes_seen:
        # COD -> PREPAID is possible (customer pays later); PREPAID -> COD is not.
        return "payment mode conflicts between attempts (was PREPAID, now COD): check before refunding"
    if latest_mode == COD:
        return "COD: nothing was collected, no refund needed"
    return f"payment mode '{latest_mode or 'blank'}' not recognised: check before refunding"


def triage(shipments: list[Shipment]) -> list[Decision]:
    """Decisions for every shipment that is not delivered yet."""
    return [d for d in map(decide, shipments) if d is not None]
