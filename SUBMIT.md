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

- **Blank hub (SF2005).** The AI treated it only as a display problem: show `UNKNOWN` so the
  filter doesn't break. I asked how a parcel with no hub could be out for delivery: every rider
  starts from a hub, so the hub just wasn't logged, and no hub team would ever pick the
  shipment up. Added the rule: unknown hub → escalate (assumption 4), with a unit test.
- **Refunds and payment mode.** I added "refund the customer if prepaid". The AI then took
  payment mode from the latest attempt only, so SF1004 (PREPAID → COD) would have shown
  "no refund needed" although the customer had probably paid. Asking how payment mode can
  change settled it: COD → Prepaid is possible (the customer pays online later), Prepaid →
  COD is not. Such shipments now say "check before refunding" (assumption 16).
- **A test that could not fail.** The AI's first test for SF1001 (logged twice) only checked
  the action, "Retry", which is the same with 1 or 2 attempts, so it would pass even with
  duplicate removal broken. Caught by asking "would this test fail if the bug existed?";
  it now checks "attempt 1 of 3".
- **A miscount.** The AI's hand-counted breakdown said 6 address-issue escalations; printing
  every decision against the end-to-end counts showed 5.

## One bug I hit and how I fixed it

I changed the page so hub names would not wrap, reloaded, and nothing changed. The cause:
an old copy of the app from an earlier run was still running in the background on port 5000.
On Windows the new copy started on the same port without any error, but the browser kept
talking to the old copy, which still had the old page loaded. I confirmed it because the new
server's log showed no requests, and `Get-NetTCPConnection -LocalPort 5000` showed the old
process. Stopping the old process fixed it.

## What I would do with more time

- Confirm the open rules with the ops team (3 attempts vs 3 retries; retry vs escalate for
  address issues) and move them into config instead of constants.
- Skip and list malformed rows on the page instead of failing the whole page on one bad row.
- Click a summary tile to filter by action (e.g. support sees only escalations).
- A data-quality panel listing duplicates, hub changes and payment-mode conflicts.
- With a destination pincode or hub column, detect parcels sent to the wrong city.
- Store each evening's decisions so actions can be audited and tracked over time.
