"""Failed delivery triage - web entry point."""
from pathlib import Path

from flask import Flask, render_template, request

from triage.loader import load_shipments
from triage.rules import triage

# Resolved relative to this file, so the app runs from any folder on any machine.
DATA_FILE = Path(__file__).parent / "data" / "p1_delivery_attempts.csv"

app = Flask(__name__)


@app.route("/")
def index():
    # Read on every request so the evening's updated file is picked up without a restart.
    shipments = load_shipments(DATA_FILE)
    all_decisions = triage(shipments)
    hubs = sorted({s.hub for s in shipments})
    selected = request.args.get("hub", "")
    decisions = [d for d in all_decisions if not selected or d.shipment.hub == selected]
    return render_template(
        "index.html",
        decisions=decisions,
        delivered=len(shipments) - len(all_decisions),
        hubs=hubs,
        selected=selected,
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
