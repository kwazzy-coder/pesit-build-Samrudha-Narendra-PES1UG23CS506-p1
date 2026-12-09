"""Failed delivery triage - web entry point."""
import csv
from pathlib import Path

from flask import Flask, render_template, request

# Resolved relative to this file, so the app runs from any folder on any machine.
DATA_FILE = Path(__file__).parent / "data" / "p1_delivery_attempts.csv"

app = Flask(__name__)


def read_rows(path=DATA_FILE):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


@app.route("/")
def index():
    rows = read_rows()
    hubs = sorted({r["hub"] or "UNKNOWN" for r in rows})
    selected = request.args.get("hub", "")
    if selected:
        rows = [r for r in rows if (r["hub"] or "UNKNOWN") == selected]
    return render_template("index.html", rows=rows, hubs=hubs, selected=selected)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
