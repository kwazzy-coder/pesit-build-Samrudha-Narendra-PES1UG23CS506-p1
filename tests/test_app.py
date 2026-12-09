"""The web layer: HTML page and JSON endpoint, on the real data file."""
import pytest

from app import app

URGENCY = ["Escalate to support", "Return to seller", "Retry tomorrow"]


@pytest.fixture
def client():
    return app.test_client()


def test_page_loads(client):
    page = client.get("/")
    assert page.status_code == 200
    assert "Failed delivery triage" in page.get_data(as_text=True)


def test_api_lists_every_shipment_needing_action(client):
    assert len(client.get("/api/decisions").get_json()) == 26


def test_most_urgent_actions_come_first(client):
    actions = [d["action"] for d in client.get("/api/decisions").get_json()]
    assert actions == sorted(actions, key=URGENCY.index)


@pytest.mark.parametrize("hub, expected", [("BLR-KORA", 9), ("BLR-WHFD", 9), ("PNQ-HADP", 7), ("UNKNOWN", 1)])
def test_hub_filter_shows_only_that_hub(client, hub, expected):
    decisions = client.get(f"/api/decisions?hub={hub}").get_json()
    assert len(decisions) == expected
    assert {d["hub"] for d in decisions} == {hub}


def test_page_filter_matches_api(client):
    page = client.get("/?hub=UNKNOWN").get_data(as_text=True)
    assert "SF2005" in page
    assert "SF2001" not in page  # a BLR-KORA shipment


def test_selected_hub_tab_is_marked(client):
    page = client.get("/?hub=PNQ-HADP").get_data(as_text=True)
    assert 'href="/?hub=PNQ-HADP" aria-current="page"' in page
    assert 'href="/" aria-current="page"' not in page


def test_unknown_hub_shows_empty_state(client):
    page = client.get("/?hub=NOWHERE").get_data(as_text=True)
    assert "Nothing to action for this hub." in page
