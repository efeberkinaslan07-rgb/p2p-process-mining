"""Do the automatic steps of the invoice check in Camunda.

Camunda keeps track of every invoice and asks this program for three kinds of work:

read-invoice      get the fields of the PDF. A saved result is used if there is one, otherwise the LLM reads the invoice.
check-invoice     apply the rules from check_invoices.py
record-decision   store the final decision, made by the rules or by a person

The program first deploys the process and the form from the folder camunda, then waits for work until it is stopped with
Ctrl+C. If a step fails, Camunda tries it three times and then shows an incident in Operate.

Needs a running Camunda 8.10 on localhost:8080. Run from the project root:
uv run --no-project --with camunda-orchestration-sdk==10.4.6 python src/invoice_worker.py
"""

import asyncio
import logging
from decimal import Decimal
from pathlib import Path

from camunda_orchestration_sdk import CamundaAsyncClient, WorkerConfig

from check_invoices import REVIEW, amount, check, load_company, load_settings, plain
from invoice_register import check_and_store, store_decision
from read_invoices import PDFS, RESULTS, load_fields, read_invoice

PROCESS = [Path("camunda/invoice_check.bpmn"), Path("camunda/invoice_review.form")]
MODEL, EFFORT = "gpt-6-luna", "low"


def get_fields(file):
    pdf = PDFS / file
    target = RESULTS / MODEL / f"{pdf.stem}.json"
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        read_invoice(pdf, target, MODEL, EFFORT)
    try:
        return load_fields(pdf, MODEL)
    except SystemExit as stop:  # would end the whole program instead of only this step
        raise RuntimeError(str(stop)) from None


def times(line):
    return f"{line['quantity']} x {line['unit_price']}"


def for_the_form(fields, result, company):
    """The two tables a person sees: the invoice next to what the company knows."""
    vendor = company.vendors.get(result.vendor, {})
    items = company.orders.get(result.order, [])
    ordered = {plain(item["description"]): item for item in items}
    amounts = [amount(line["amount"]) for line in fields["lines"]]
    facts = [
        ("Vendor", fields["vendor_name"], vendor.get("name")),
        ("Bank account", fields["iban"], vendor.get("iban")),
        ("Order number", fields["order_number"], result.order),
        ("Invoice number", fields["invoice_number"], None),
        ("Invoice date", fields["invoice_date"], None),
        ("Sum of the lines", None if None in amounts else str(sum(amounts, Decimal())), None),
        ("Net amount", fields["net"], str(sum(item["quantity"] * item["unit_price"] for item in items)) if items else None),
        ("VAT", fields["vat"], None),
        ("Gross amount", fields["gross"], None),
    ]
    lines = []
    for line in fields["lines"]:
        item = ordered.pop(plain(line["description"]), None)
        lines.append({"item": line["description"], "invoiced": times(line), "amount": line["amount"], "ordered": times(item) if item else "-"})
    lines += [{"item": item["description"], "invoiced": "-", "amount": "-", "ordered": times(item)} for item in ordered.values()]
    return {"facts": [{"field": field, "invoice": invoice or "-", "company": known or "-"} for field, invoice, known in facts], "lines": lines}


async def read_step(job):
    file = job.variables.to_dict()["file"]
    return {"fields": await asyncio.to_thread(get_fields, file)}


async def check_step(job):
    variables = job.variables.to_dict()
    file, fields = variables["file"], variables["fields"]
    company, settings = load_company(), load_settings()
    result = check_and_store(file, str(job.process_instance_key), fields, lambda earlier: check(fields, company, earlier, settings))
    print(f"{file}: {result.decision} {', '.join(rule for rule, _ in result.reasons)}", flush=True)
    return {
        "check_decision": result.decision,
        "rules": [rule for rule, _ in result.reasons],
        "reasons": [explanation for _, explanation in result.reasons],
        **for_the_form(fields, result, company),
    }


async def record_step(job):
    variables = job.variables.to_dict()
    by_person = variables["check_decision"] == REVIEW
    decision = variables["person_decision"] if by_person else variables["check_decision"]
    decided_by = "person" if by_person else "rules"
    store_decision(variables["file"], str(job.process_instance_key), decision, decided_by, variables.get("comment"))
    print(f"{variables['file']}: {decision}, decided by {decided_by}", flush=True)
    return {"decision": decision, "decided_by": decided_by}


async def main():
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
    async with CamundaAsyncClient(logger=logging.getLogger("camunda")) as client:
        await client.deploy_resources_from_files(PROCESS)
        # Reading may take up to 5 minutes. After the timeout Camunda would give the job out a second time.
        for job_type, step, seconds in (("read-invoice", read_step, 400), ("check-invoice", check_step, 60), ("record-decision", record_step, 60)):
            client.create_job_worker(config=WorkerConfig(job_type=job_type, job_timeout_milliseconds=seconds * 1000), callback=step)
        print("Waiting for invoices. Stop with Ctrl+C.", flush=True)
        await client.run_workers()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
