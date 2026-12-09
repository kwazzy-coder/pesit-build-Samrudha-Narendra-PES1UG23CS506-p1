"""Failed delivery triage - web entry point.

GET /                     HTML table for the operations team
GET /api/decisions        the same decisions as JSON
Both accept ?hub=<HUB> to show one hub only.
"""
from collections import Counter
from pathlib import Path

from flask import Flask, jsonify, render_template, request

from triage.loader import load_shipments
from triage.models import Action, Decision
from triage.rules import triage

# Resolved relative to this file, so the app runs from any folder on any machine.
DATA_FILE = Path(__file__).parent / "data" / "p1_delivery_attempts.csv"

# Most urgent first: support needs to act, then parcels leaving the network, then routine retries.
ACTION_ORDER = [Action.ESCALATE, Action.RETURN_TO_SELLER, Action.RETRY]

app = Flask(__name__)
app.json.sort_keys = False  # keep the field order below in the JSON output


def load():
    # Read on every request so the evening's updated file is picked up without a restart.
    shipments = load_shipments(DATA_FILE)
    return shipments, triage(shipments)


def for_hub(decisions: list[Decision], hub: str) -> list[Decision]:
    """Decisions for one hub (all hubs if hub is empty), most urgent first."""
    picked = [d for d in decisions if not hub or d.shipment.hub == hub]
    return sorted(
        picked,
        key=lambda d: (ACTION_ORDER.index(d.action), d.shipment.hub, d.shipment.shipment_id),
    )


def as_dict(decision: Decision) -> dict:
    s = decision.shipment
    return {
        "shipment_id": s.shipment_id,
        "action": decision.action.value,
        "reason": decision.reason,
        "hub": s.hub,
        "hubs_seen": s.hubs_seen,
        "attempts": len(s.attempts),
        "outcome_history": [a.outcome for a in s.attempts],
        "payment_mode": s.latest.payment_mode,
        "cod_amount": s.latest.cod_amount,
    }


@app.route("/")
def index():
    shipments, decisions = load()
    hub = request.args.get("hub", "")
    shown = for_hub(decisions, hub)
    counts = Counter(d.action for d in shown)
    in_hub = sum(1 for s in shipments if not hub or s.hub == hub)
    per_hub = Counter(d.shipment.hub for d in decisions)
    return render_template(
        "index.html",
        decisions=shown,
        counts=[(action, counts[action]) for action in ACTION_ORDER],
        delivered=in_hub - len(shown),
        # (filter value, label, shipments needing action) for the hub tabs
        tabs=[("", "All hubs", len(decisions))]
        + [(h, h, per_hub[h]) for h in sorted({s.hub for s in shipments})],
        selected=hub,
        data_as_of=max((s.latest.attempted_at for s in shipments), default=None),
    )


@app.route("/api/decisions")
def api_decisions():
    _, decisions = load()
    return jsonify([as_dict(d) for d in for_hub(decisions, request.args.get("hub", ""))])


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
