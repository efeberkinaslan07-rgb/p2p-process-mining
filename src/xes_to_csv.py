"""Convert the BPI Challenge 2019 event log (XES) into two CSV files.

data/interim/cases.csv   one row per purchase order item
data/interim/events.csv  one row per event, numbered in the order of the log

Run from the project root: python3 src/xes_to_csv.py
"""

import csv
import gzip
import xml.etree.ElementTree as ET
from pathlib import Path

SOURCE = Path("data/raw/BPI_Challenge_2019.xes.gz")
TARGET = Path("data/interim")

# XES key -> column name
CASE_COLUMNS = {
    "concept:name": "case_id",
    "Purchasing Document": "purchasing_document",
    "Item": "item",
    "Item Type": "item_type",
    "Item Category": "item_category",
    "Document Type": "document_type",
    "Purch. Doc. Category name": "document_category",
    "Company": "company",
    "Source": "source_system",
    "Vendor": "vendor",
    "Name": "vendor_name",
    "Spend classification text": "spend_classification",
    "Spend area text": "spend_area",
    "Sub spend area text": "sub_spend_area",
    "GR-Based Inv. Verif.": "gr_based_invoice_verification",
    "Goods Receipt": "goods_receipt_expected",
}
EVENT_COLUMNS = {
    "concept:name": "activity",
    "time:timestamp": "event_time",
    "org:resource": "resource",
    "Cumulative net worth (EUR)": "cumulative_net_worth_eur",
}


def tag_name(element):
    return element.tag.rsplit("}", 1)[-1]


def attributes(element):
    return {child.get("key"): child.get("value") for child in element if child.get("key")}


def main():
    TARGET.mkdir(parents=True, exist_ok=True)
    cases = events = 0
    with (
        gzip.open(SOURCE) as source,
        open(TARGET / "cases.csv", "w", newline="", encoding="utf-8") as case_file,
        open(TARGET / "events.csv", "w", newline="", encoding="utf-8") as event_file,
    ):
        case_writer = csv.writer(case_file)
        event_writer = csv.writer(event_file)
        case_writer.writerow(CASE_COLUMNS.values())
        event_writer.writerow(["case_id", "event_number", *EVENT_COLUMNS.values()])

        parser = ET.iterparse(source, events=("start", "end"))
        _, root = next(parser)
        for kind, element in parser:
            if kind != "end" or tag_name(element) != "trace":
                continue
            case = attributes(element)
            case_writer.writerow([case.get(key, "") for key in CASE_COLUMNS])
            cases += 1
            number = 0
            for child in element:
                if tag_name(child) != "event":
                    continue
                number += 1
                event = attributes(child)
                event_writer.writerow(
                    [case["concept:name"], number, *(event.get(key, "") for key in EVENT_COLUMNS)]
                )
            events += number
            root.clear()  # keeps memory use flat

    print(f"{cases:,} cases, {events:,} events written to {TARGET}")


if __name__ == "__main__":
    main()
