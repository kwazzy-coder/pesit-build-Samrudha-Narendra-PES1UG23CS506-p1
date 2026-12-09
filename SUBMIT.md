# P1 - Failed delivery triage

## How to run

```
pip install -r requirements.txt   # once
python app.py
```

Then open **http://127.0.0.1:5000**

Tests: `python -m pytest`

## Assumptions I made

**Cleaning the data**
1. Exact duplicate rows are logging errors and are removed (SF1001 is logged twice).
2. Rows are sorted by `attempted_at` per shipment, because the file is not in time order.
3. Outcomes are trimmed, uppercased, and inner spaces become underscores
   (`" customer unreachable"` → `CUSTOMER_UNREACHABLE`).
4. A blank hub means the hub was not logged; the parcel still had a hub. It is shown as
   `UNKNOWN` so it stays visible in the filter, and the shipment is escalated, because no
   hub team would pick it up.

**Reading a shipment's state**
5. The latest attempt is the source of truth for outcome, hub and payment mode.
6. Hubs change between attempts for many shipments, often Bangalore ↔ Pune overnight.
   I treat this as noise in the data and use the latest attempt's hub. Each shipment
   belongs to one hub, so two hubs don't act on the same parcel.
7. Shipments whose latest outcome is `DELIVERED` are done and hidden from the action list.

**Decision rules (the first rule that matches wins)**
8. Delivered earlier but a failed attempt later → **Escalate**. The records conflict
   (a false delivery or a wrong scan), and someone needs to check the proof of delivery.
9. Outcome not in the known list (e.g. `LOST_IN_TRANSIT`) → **Escalate**.
10. `DAMAGED` → **Escalate**. This comes before the attempt limit because damage needs a
    claim, not just a return.
11. `REFUSED` → **Return to seller**.
12. "At most 3 retries" means at most 3 delivery attempts in total. At 3 or more
    attempts → **Return to seller**.
13. `ADDRESS_ISSUE` → **Escalate**. A rider can't fix an address. Support confirms it with
    the customer or the seller, and the shipment then goes back into the queue.
14. `CUSTOMER_UNREACHABLE` with fewer than 3 attempts → **Retry tomorrow**.

**Payment and refunds**
15. On Return to seller, a prepaid shipment gets a note in the reason: "seller to refund
    customer". COD shipments need no refund because the customer never paid. The refund
    is a note, not a fourth action, because the seller pays it, not the delivery company.
16. Payment mode can change only from COD to Prepaid (the customer pays online later).
    Prepaid → COD is not possible. If a shipment returned to the seller was ever PREPAID
    but now shows COD, the reason says "payment mode conflicts between attempts; check
    before refunding". COD with an amount of 0 is treated as nothing to collect.

## One thing the AI got wrong and how I caught it

_To be filled in._

## One bug I hit and how I fixed it

_To be filled in._

## What I would do with more time

_To be filled in._
