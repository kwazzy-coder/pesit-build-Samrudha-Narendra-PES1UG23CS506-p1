"""Read the attempts CSV and turn it into clean, per-shipment history."""
from __future__ import annotations

import csv
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from .models import Attempt, Shipment

UNKNOWN_HUB = "UNKNOWN"
TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M"


def normalise_outcome(raw: str) -> str:
    """' customer unreachable' -> 'CUSTOMER_UNREACHABLE'."""
    return "_".join(raw.split()).upper()


def _field(row: dict, name: str) -> str:
    # DictReader gives None for a missing trailing column.
    return (row.get(name) or "").strip()


def parse_row(row: dict, line_no: int) -> Attempt:
    try:
        shipment_id = _field(row, "shipment_id").upper()
        if not shipment_id:
            raise ValueError("missing shipment_id")
        cod_raw = _field(row, "cod_amount")
        return Attempt(
            shipment_id=shipment_id,
            attempted_at=datetime.strptime(_field(row, "attempted_at"), TIMESTAMP_FORMAT),
            outcome=normalise_outcome(_field(row, "outcome")),
            hub=_field(row, "hub").upper() or UNKNOWN_HUB,
            payment_mode=_field(row, "payment_mode").upper(),
            cod_amount=int(cod_raw) if cod_raw else None,
        )
    except ValueError as exc:
        raise ValueError(f"line {line_no}: {exc}") from exc


def load_attempts(path: Path) -> list[Attempt]:
    """All attempts in the file, cleaned, with exact duplicates removed."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        attempts = [parse_row(row, line_no) for line_no, row in enumerate(csv.DictReader(f), start=2)]
    # An identical row logged twice is a logging error, not a second attempt; keep the first.
    return list(dict.fromkeys(attempts))


def group_shipments(attempts: list[Attempt]) -> list[Shipment]:
    """One Shipment per id, attempts sorted by time (the file is not in time order)."""
    by_id: dict[str, list[Attempt]] = defaultdict(list)
    for attempt in attempts:
        by_id[attempt.shipment_id].append(attempt)
    return [
        Shipment(shipment_id, tuple(sorted(group, key=lambda a: a.attempted_at)))
        for shipment_id, group in sorted(by_id.items())
    ]


def load_shipments(path: Path) -> list[Shipment]:
    return group_shipments(load_attempts(path))
