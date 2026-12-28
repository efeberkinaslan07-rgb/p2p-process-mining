"""Export the steps Camunda recorded for every invoice as an event log.

data/invoices/process_log.csv   one row per step: the invoice, the step, when it started and when it ended

Needs the running Camunda in which the invoices were processed. Run from the project root:
python3 src/export_process_log.py
"""

import csv
import json
import urllib.request
from pathlib import Path

CAMUNDA = "http://localhost:8080/v2/"
PROCESS = "invoice_check"
TARGET = Path("data/invoices/process_log.csv")


def search(what):
    """All entries of one kind that belong to the process. Camunda returns them in pages."""
    items, cursor = [], None
    while True:
        body = {"filter": {"processDefinitionId": PROCESS}, "page": {"limit": 500, **({"after": cursor} if cursor else {})}}
        request = urllib.request.Request(f"{CAMUNDA}{what}/search", json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.loads(response.read())
        items += result["items"]
        cursor = result["page"].get("endCursor")
        if not result["items"] or len(items) >= result["page"]["totalItems"]:
            return items


def main():
    invoices = {instance["processInstanceKey"]: instance["businessId"] for instance in search("process-instances")}
    # Gateways only choose the way and take no time.
    steps = [step for step in search("element-instances") if not step["type"].endswith("GATEWAY")]
    # The keys grow with time, so they put steps with the same timestamp in the right order.
    steps.sort(key=lambda step: (int(step["processInstanceKey"]), int(step["elementInstanceKey"])))
    with open(TARGET, "w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["invoice", "step", "started", "ended"])
        for step in steps:
            writer.writerow([invoices[step["processInstanceKey"]], step["elementName"], step["startDate"], step["endDate"]])
    print(f"{TARGET}: {len(invoices)} invoices, {len(steps)} steps")


if __name__ == "__main__":
    main()
