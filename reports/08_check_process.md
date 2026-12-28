# Process mining on the invoice check

At the start of this project I looked for delays in the event log of a company. Here I use the same method on the check I
built, with the steps that Camunda recorded for all 130 invoices.

![Process map of the invoice check](check_process_map.svg)

## The paths

| Path after the check | Invoices |
|---|---|
| Approved by the rules | 65 (50.0%) |
| Reviewed, then rejected | 35 (26.9%) |
| Reviewed, then approved | 15 (11.5%) |
| Rejected by the rules | 15 (11.5%) |

There are only four paths, and all 130 invoices follow the process model. That was to be expected: Camunda lets nobody leave
the model. In the company's log I found 6,428 paths, but that process is much larger, so the two numbers cannot be
compared.

## Where an invoice waits

Without a person, an invoice took about one second. The LLM's answers had been saved earlier. Reading an invoice anew took a
median of 5.6 seconds and 10.5 at most, so a new invoice would need less than 12 seconds.

With a person, it took a median of 46.5 hours. This number says nothing about real work: I left the tasks open for two
days and then entered most decisions with a script. What the log does show is where waiting can happen at all. It is the
review, and nothing else.

## What I would change

The number of reviews matters more than the speed of the program. 15 of the 50 reviews ended with an approval, for two
reasons:

- **The order number was missing or unknown (10).** Vendor, bank account, items, quantities and prices all fitted the
  suggested order. The rules could accept such an invoice without a person if the company agrees.
- **The LLM had misread a number (5).** A second reading, perhaps with a larger model, could come before the review.

If both worked, 35 reviews instead of 50 would remain, and all of them concern invoices with a real error. I have not tested
this. The first change also carries a risk: a vendor with two similar orders could get the wrong one.

## Limits

- The invoices are synthetic, and almost half of them contain an error. A company would have other shares for each path.
- All invoices were sent within about two minutes. The log cannot show how the process behaves with a normal workload.
- The check was not used in a company. Whether it would shorten the time to payment there remains open.

## Reproduce

With the Camunda in which the invoices were processed still running:

```bash
python3 src/export_process_log.py
uv run --no-project --with pm4py python src/check_process_map.py
```
