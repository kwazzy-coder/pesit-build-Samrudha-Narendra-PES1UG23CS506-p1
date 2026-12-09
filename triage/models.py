"""Plain data types shared by the loader, the rules and the web layer."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class Action(Enum):
    """The only three next steps the operations team can take."""

    RETRY = "Retry tomorrow"
    RETURN_TO_SELLER = "Return to seller"
    ESCALATE = "Escalate to support"


@dataclass(frozen=True)
class Attempt:
    """One row of the attempts log, after cleaning."""

    shipment_id: str
    attempted_at: datetime
    outcome: str
    hub: str
    payment_mode: str
    cod_amount: int | None


@dataclass(frozen=True)
class Shipment:
    """All attempts for one shipment, oldest first."""

    shipment_id: str
    attempts: tuple[Attempt, ...]

    @property
    def latest(self) -> Attempt:
        return self.attempts[-1]

    @property
    def hub(self) -> str:
        """The hub that owns the shipment now: the hub of its latest attempt."""
        return self.latest.hub

    @property
    def hubs_seen(self) -> list[str]:
        """Hubs in the order the shipment passed through them, without repeats."""
        return list(dict.fromkeys(a.hub for a in self.attempts))


@dataclass(frozen=True)
class Decision:
    """What to do next with a shipment that is not delivered, and why."""

    shipment: Shipment
    action: Action
    reason: str
