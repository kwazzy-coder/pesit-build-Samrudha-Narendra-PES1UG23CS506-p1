from pathlib import Path

import pytest

from triage.loader import UNKNOWN_HUB, load_attempts, load_shipments, normalise_outcome

HEADER = "shipment_id,attempted_at,outcome,hub,payment_mode,cod_amount\n"
REAL_FILE = Path(__file__).resolve().parent.parent / "data" / "p1_delivery_attempts.csv"


def write_csv(tmp_path, *lines):
    path = tmp_path / "attempts.csv"
    path.write_text(HEADER + "\n".join(lines) + "\n", encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("CUSTOMER_UNREACHABLE", "CUSTOMER_UNREACHABLE"),
        (" customer unreachable", "CUSTOMER_UNREACHABLE"),
        ("Address  Issue ", "ADDRESS_ISSUE"),
    ],
)
def test_outcome_is_normalised(raw, expected):
    assert normalise_outcome(raw) == expected


def test_blank_hub_becomes_unknown(tmp_path):
    path = write_csv(tmp_path, "SF1,2026-12-01 10:00,DAMAGED,,COD,499")
    assert load_attempts(path)[0].hub == UNKNOWN_HUB


def test_blank_cod_amount_is_none(tmp_path):
    path = write_csv(tmp_path, "SF1,2026-12-01 10:00,DAMAGED,BLR-KORA,PREPAID,")
    assert load_attempts(path)[0].cod_amount is None


def test_exact_duplicate_rows_are_dropped(tmp_path):
    row = "SF1,2026-12-01 10:00,CUSTOMER_UNREACHABLE,BLR-KORA,COD,0"
    path = write_csv(tmp_path, row, row)
    assert len(load_attempts(path)) == 1


def test_attempts_are_sorted_by_time_not_file_order(tmp_path):
    path = write_csv(
        tmp_path,
        "SF1,2026-12-03 09:00,DELIVERED,BLR-KORA,PREPAID,",
        "SF1,2026-12-01 09:00,ADDRESS_ISSUE,PNQ-HADP,PREPAID,",
    )
    [shipment] = load_shipments(path)
    assert [a.outcome for a in shipment.attempts] == ["ADDRESS_ISSUE", "DELIVERED"]
    assert shipment.hub == "BLR-KORA"  # hub of the latest attempt
    assert shipment.hubs_seen == ["PNQ-HADP", "BLR-KORA"]


def test_bad_timestamp_names_the_line(tmp_path):
    path = write_csv(tmp_path, "SF1,yesterday,DELIVERED,BLR-KORA,PREPAID,")
    with pytest.raises(ValueError, match="line 2"):
        load_attempts(path)


def test_real_file_loads():
    assert len(load_attempts(REAL_FILE)) == 59  # 60 rows, SF1001 logged twice
    assert len(load_shipments(REAL_FILE)) == 36
