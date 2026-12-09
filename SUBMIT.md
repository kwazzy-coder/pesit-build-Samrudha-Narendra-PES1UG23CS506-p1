# P1 - Failed delivery triage

## How to run

```
pip install -r requirements.txt   # once
python app.py
```

Then open **http://127.0.0.1:5000**

Tests: `python -m pytest`

## Assumptions I made

**1. Cleaning the data**
- Exact duplicate rows are logging errors and are removed (SF1001).
- Attempts are sorted by `attempted_at`; the file is not in time order.
- Outcomes are trimmed, uppercased, spaces → underscores (`" customer unreachable"`).
- A blank hub means "not logged", shown as `UNKNOWN` (SF2005).

**2. Reading a shipment**
- The latest attempt decides the outcome, hub and payment mode.
- Hub changes between attempts (often Bangalore ↔ Pune overnight) are treated as data
  noise; the shipment belongs to its latest hub, so only one hub acts on it.
- "At most 3 retries" = at most **3 delivery attempts** in total.

**3. Decision rules** (checked top to bottom, first match wins)

| # | Condition | Action | Why |
|---|---|---|---|
| 1 | Latest outcome `DELIVERED` | Hidden | Done |
| 2 | Delivered earlier, failed later (SF2002) | Escalate | Records conflict; check proof of delivery |
| 3 | Unknown outcome (`LOST_IN_TRANSIT`) | Escalate | Needs manual review |
| 4 | `DAMAGED` | Escalate | Damage claim; beats the attempt limit |
| 5 | Hub `UNKNOWN` | Escalate | No hub team owns it |
| 6 | `REFUSED` | Return to seller | Per the brief |
| 7 | 3+ attempts | Return to seller | Retry limit reached |
| 8 | `ADDRESS_ISSUE` | Escalate | Support confirms the address; a rider can't |
| 9 | `CUSTOMER_UNREACHABLE` | Retry tomorrow | Attempts left |

**4. Payment and refunds**
- On return to seller, prepaid → "seller to refund customer"; COD → no refund. This is a
  note in the reason, not a fourth action (the seller pays the refund).
- Only COD → Prepaid is a valid change (customer pays online later). Was PREPAID, now COD
  → "check before refunding" (SF1004). COD with amount 0 = nothing to collect.

## One thing the AI got wrong and how I caught it

- **Blank hub (SF2005).** The AI treated it only as a display problem: show `UNKNOWN` so the
  filter doesn't break. I asked how a parcel with no hub could be out for delivery: every rider
  starts from a hub, so the hub just wasn't logged, and no hub team would ever pick the
  shipment up. Added the rule: unknown hub → escalate (rule 5 in the table), with a unit test.
- **Refunds and payment mode.** I added "refund the customer if prepaid". The AI then took
  payment mode from the latest attempt only, so SF1004 (PREPAID → COD) would have shown
  "no refund needed" although the customer had probably paid. Asking how payment mode can
  change settled it: COD → Prepaid is possible (the customer pays online later), Prepaid →
  COD is not. Such shipments now say "check before refunding" (section 4 of the assumptions).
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
