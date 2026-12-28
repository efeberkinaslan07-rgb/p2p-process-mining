# The invoice check as a Camunda process

Camunda moves every invoice through the same steps, gives the unclear ones to a person and records when each step started
and ended. The process mining in step 5 will use these times.

## Steps

The diagram is [camunda/invoice_check.bpmn](../camunda/invoice_check.bpmn). Camunda Modeler opens it.

1. **Read invoice with LLM:** gets the fields of the PDF.
2. **Check against order:** applies [the rules](check_rules.md) and decides approve, review or reject.
3. **Review invoice:** only for the decision review. A person sees the form and approves or rejects.
4. **Record decision:** stores the final decision and whether the rules or a person made it.

The invoice then ends as approved or rejected. Nothing is paid or sent to a vendor.

## The form

[camunda/invoice_review.form](../camunda/invoice_review.form) shows why the invoice was stopped, the invoice next to the
company's records, every line next to the order, and the PDF itself. The person has to choose approve or reject and can add a
comment. The PDF matters because the fields may have been misread: if the table says 5 pieces and the PDF says 5,279, the
invoice is fine.

## How the person decides

I wrote these criteria down before the 130 invoices went through the process, so that similar cases get the same decision.
The person compares the PDF with the order.

| Case | Decision |
|---|---|
| The order number is missing or wrong, everything else fits the suggested order | Approve |
| The LLM misread something, and the PDF fits the order | Approve |
| A unit price differs by more than 2%, or a quantity differs | Reject |
| The bank account is not the stored one | Reject. In a real company, call the vendor first |
| The order was already invoiced | Reject |

If two cases apply, one reason to reject is enough. A company could also reject every invoice without an order number.
That teaches vendors to add it, but it delays the payment of correct invoices.

## Programs

| File | What it does |
|---|---|
| [src/invoice_worker.py](../src/invoice_worker.py) | Deploys the process and the form, then does the three automatic steps |
| [src/start_invoices.py](../src/start_invoices.py) | Uploads the PDFs and starts one process per invoice, in the order of arrival |
| [src/invoice_register.py](../src/invoice_register.py) | Keeps the list of arrived invoices in `data/invoices/register.sqlite` |

The register is needed for duplicates, because Camunda does not compare one invoice with another. The next invoice starts
only after the previous one was checked, so a copy is never checked before its original.

If a step fails, Camunda tries it three times and then shows an incident in Operate. The invoice waits there and is not lost.

## Result of the run

All 130 invoices went through the process without an incident.

| Decided by | Approved | Rejected |
|---|---|---|
| Rules | 65 | 15 |
| Person | 15 | 35 |

I decided the 50 unclear invoices with the criteria above. This is not an independent test of how well a person works: I
had planted the errors myself, and I used a comparison of the PDFs with the orders that was prepared for me. A script
entered 45 of the decisions in two batches, so the times of the review step in Camunda do not show how long a review takes.

## Set up Camunda

I use Camunda 8 Run 8.10.13, which needs Java but no Docker. By default it forgets uploaded PDFs when it stops. These
lines in its `.env` file keep them, with a folder that already exists:

```
DOCUMENT_STORE_LOCAL_CLASS=io.camunda.document.store.localstorage.LocalStorageDocumentStoreProvider
DOCUMENT_STORE_LOCAL_PATH=/path/to/a/folder
DOCUMENT_DEFAULT_STORE_ID=local
```

Start it in its own folder with `./c8run start --disable-connectors --no-browser` and stop it with `./c8run stop`.

## Run the process

In one terminal, from the project root:

```bash
uv run --no-project --with camunda-orchestration-sdk==10.4.6 python src/invoice_worker.py
```

In another:

```bash
uv run --no-project --with camunda-orchestration-sdk==10.4.6 python src/start_invoices.py --only 001 009
```

Without `--only`, all invoices are started that are not in the register yet. The review tasks are in Tasklist at
http://localhost:8080/tasklist (user and password are `demo`), the state of every invoice is in Operate at
http://localhost:8080/operate.

## Limits

- The person can only approve or reject. Correcting a misread field and checking the invoice again is not possible.
- All review tasks go to one user. A company would have several people and rules for who may approve which amount.
- If a saved reading result exists, the first step uses it and takes less than a second. The time the LLM needed is in the
  saved result, not in Camunda's times.
- This is a local installation with a default password and without access control, for this project only.
