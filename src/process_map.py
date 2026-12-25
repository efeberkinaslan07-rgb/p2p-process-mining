"""Discover the main process with PM4Py and draw it as reports/process_map.svg.

Items: 3-way match where the invoice may come before the goods, ordered January to September 2018,
all dates in 2018 or 2019. sql/06_process_paths.sql counts the same steps in PostgreSQL.

Run from the project root: uv run --no-project --with pm4py python src/process_map.py
"""

from html import escape
from pathlib import Path

import pandas as pd
import pm4py

DATA = Path("data/interim")
TARGET = Path("reports/process_map.svg")
MIN_ACTIVITY_SHARE = 0.05  # draw activities found in at least 5% of items
MIN_STEP_SHARE = 0.025  # draw steps taken by at least 2.5% of items
LONG_WAIT_DAYS = 10

INK, MUTED, SURFACE = "#0b0b0b", "#52514e", "#fcfcfb"
LINE, HIGHLIGHT = "#a9a7a0", "#eb6834"
WIDTH, HEIGHT, BOX_WIDTH, BOX_HEIGHT = 1120, 930, 224, 52

# Centre of each box
BOXES = {
    "Create Purchase Requisition Item": (150, 110),
    "Create Purchase Order Item": (560, 110),
    "Receive Order Confirmation": (150, 290),
    "Change Quantity": (970, 290),
    "Vendor creates invoice": (350, 460),
    "Record Goods Receipt": (770, 460),
    "Record Invoice Receipt": (560, 640),
    "Remove Payment Block": (920, 740),
    "Clear Invoice": (560, 860),
}
# Start, end and label position of each arrow
ARROWS = {
    ("Create Purchase Requisition Item", "Create Purchase Order Item"): ((262, 110), (448, 110), (352, 96)),
    ("Create Purchase Order Item", "Receive Order Confirmation"): ((470, 136), (190, 264), (300, 192)),
    ("Create Purchase Order Item", "Change Quantity"): ((650, 136), (930, 264), (822, 192)),
    ("Create Purchase Order Item", "Vendor creates invoice"): ((530, 136), (370, 434), (418, 236)),
    ("Create Purchase Order Item", "Record Goods Receipt"): ((590, 136), (750, 434), (694, 236)),
    ("Receive Order Confirmation", "Vendor creates invoice"): ((170, 316), (280, 434), (176, 385)),
    ("Receive Order Confirmation", "Record Goods Receipt"): ((262, 300), (670, 434), (352, 306)),
    ("Change Quantity", "Record Goods Receipt"): ((950, 316), (840, 434), (946, 385)),
    ("Change Quantity", "Vendor creates invoice"): ((858, 300), (450, 434), (768, 306)),
    ("Vendor creates invoice", "Record Goods Receipt"): ((462, 450), (658, 450), (556, 437)),
    ("Record Goods Receipt", "Vendor creates invoice"): ((658, 474), (462, 474), (564, 496)),
    ("Vendor creates invoice", "Record Invoice Receipt"): ((370, 486), (500, 614), (390, 562)),
    ("Record Goods Receipt", "Record Invoice Receipt"): ((720, 486), (585, 614), (606, 540)),
    ("Record Invoice Receipt", "Record Goods Receipt"): ((655, 614), (785, 486), (760, 562)),
    ("Record Goods Receipt", "Remove Payment Block"): ((850, 486), (930, 714), (938, 600)),
    ("Record Invoice Receipt", "Remove Payment Block"): ((672, 650), (808, 726), (768, 668)),
    ("Remove Payment Block", "Clear Invoice"): ((850, 766), (672, 856), (796, 838)),
    ("Record Invoice Receipt", "Clear Invoice"): ((560, 666), (560, 834), (608, 752)),
}


def load_items():
    events = pd.read_csv(
        DATA / "events.csv",
        usecols=["case_id", "event_number", "activity", "event_time"],
        parse_dates=["event_time"],
    )
    cases = pd.read_csv(DATA / "cases.csv", usecols=["case_id", "item_category"])
    category = cases.loc[cases.item_category == "3-way match, invoice before GR", "case_id"]
    events = events[events.case_id.isin(category)]

    def day(text):
        return pd.Timestamp(text, tz="UTC")

    times = events.groupby("case_id").event_time.agg(["min", "max"])
    ordered = events[events.activity == "Create Purchase Order Item"].groupby("case_id").event_time.min()
    clean = times[(times["min"] >= day("2018-01-01")) & (times["max"] < day("2020-01-01"))].index
    selected = clean.intersection(ordered[ordered < day("2018-10-01")].index)
    return events[events.case_id.isin(selected)].sort_values(["case_id", "event_number"])


def discover(events):
    """Return the item count, items per activity, and items and median days per step."""
    total = events.case_id.nunique()
    items = events.groupby("activity").case_id.nunique()
    main = items[items >= MIN_ACTIVITY_SHARE * total]

    log = pm4py.format_dataframe(
        events, case_id="case_id", activity_key="activity", timestamp_key="event_time"
    )
    log = pm4py.filter_event_attribute_values(
        log, "concept:name", list(main.index), level="event", retain=True
    )
    waits, _, _ = pm4py.discover_performance_dfg(log)

    # PM4Py counts every occurrence of a step; the map shows how many items take it at least once
    log = log.sort_values(["case_id", "event_number"])
    log["next"] = log.groupby("case_id").activity.shift(-1)
    pairs = log.dropna(subset=["next"]).drop_duplicates(["case_id", "activity", "next"])
    counts = pairs.groupby(["activity", "next"]).size()
    counts = counts[counts >= MIN_STEP_SHARE * total].sort_values(ascending=False)
    steps = {step: (count, waits[step]["median"] / 86400) for step, count in counts.items()}
    return total, main, steps


def draw(total, activities, steps):
    if set(activities.index) != set(BOXES) or set(steps) != set(ARROWS):
        raise SystemExit("The data has activities or steps without a position in BOXES or ARROWS.")

    def text(x, y, content, size=13, color=INK, anchor="middle", extra=""):
        return (
            f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}" {extra}>'
            f"{escape(content)}</text>"
        )

    lines, labels = [], []
    for number, (step, (count, days)) in enumerate(steps.items()):
        (x1, y1), (x2, y2), (label_x, label_y) = ARROWS[step]
        share = count / total
        width = 1.5 + 9 * share
        color = HIGHLIGHT if days >= LONG_WAIT_DAYS else LINE
        head = 9 + 1.4 * width
        # stop the line inside the arrowhead so that thick lines keep a sharp tip
        length = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
        end_x, end_y = x2 - (x2 - x1) / length * head * 0.8, y2 - (y2 - y1) / length * head * 0.8
        lines.append(
            f'<marker id="a{number}" viewBox="0 0 10 10" refX="2" refY="5" markerWidth="{head:.1f}" '
            f'markerHeight="{head:.1f}" markerUnits="userSpaceOnUse" orient="auto">'
            f'<path d="M0 0L10 5L0 10z" fill="{color}"/></marker>'
            f'<line x1="{x1}" y1="{y1}" x2="{end_x:.1f}" y2="{end_y:.1f}" stroke="{color}" '
            f'stroke-width="{width:.1f}" marker-end="url(#a{number})"/>'
        )
        wait = f"{days:.0f} d" if days >= 10 else f"{days:.1f} d"
        labels.append(
            text(label_x, label_y, f"{100 * share:.0f}% · {wait}", 13, INK, "middle",
                 f'stroke="{SURFACE}" stroke-width="5" paint-order="stroke" stroke-linejoin="round"')
        )

    boxes = []
    for name, (x, y) in BOXES.items():
        boxes.append(
            f'<rect x="{x - BOX_WIDTH / 2}" y="{y - BOX_HEIGHT / 2}" width="{BOX_WIDTH}" height="{BOX_HEIGHT}" '
            f'rx="6" fill="#ffffff" stroke="{MUTED}"/>'
            + text(x, y - 4, name, 13, INK, "middle", 'font-weight="600"')
            + text(x, y + 15, f"{100 * activities[name] / total:.0f}% of items", 12, MUTED)
        )

    legend = [
        text(38, 34, "From purchase order to payment", 18, INK, "start", 'font-weight="600"'),
        text(38, 56, f"{total:,} order items, January to September 2018. Arrow labels: share of items taking "
             "the step, and median days until the next activity.", 13, MUTED, "start"),
        f'<line x1="38" y1="800" x2="78" y2="800" stroke="{HIGHLIGHT}" stroke-width="5"/>',
        text(88, 804, f"median wait of {LONG_WAIT_DAYS} days or more", 13, MUTED, "start"),
        f'<line x1="38" y1="824" x2="78" y2="824" stroke="{LINE}" stroke-width="5"/>',
        text(88, 828, "shorter wait", 13, MUTED, "start"),
        text(38, 852, "Thicker lines: more items", 13, MUTED, "start"),
        text(38, 876, "Steps under 2.5% of items are not drawn", 13, MUTED, "start"),
    ]
    TARGET.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" '
        'aria-label="Process map from purchase order to payment" '
        'font-family="system-ui, -apple-system, Segoe UI, Helvetica, Arial, sans-serif">\n'
        f'<rect width="{WIDTH}" height="{HEIGHT}" fill="{SURFACE}"/>\n'
        + "\n".join(lines + boxes + labels + legend)
        + "\n</svg>\n",
        encoding="utf-8",
    )


def main():
    total, activities, steps = discover(load_items())
    draw(total, activities, steps)
    for (start, end), (count, days) in steps.items():
        print(f"{start} | {end} | {count} | {100 * count / total:.1f} | {days:.1f}")
    print(f"{TARGET}: {total:,} items, {len(activities)} activities, {len(steps)} steps")


if __name__ == "__main__":
    main()
