"""Apply process mining to the invoice check itself and draw reports/check_process_map.svg.

Reads the event log from src/export_process_log.py, finds the paths with PM4Py and compares them with the BPMN model.

Run from the project root: uv run --no-project --with pm4py python src/check_process_map.py
"""

import json
from html import escape
from pathlib import Path

import pandas as pd
import pm4py

LOG = Path("data/invoices/process_log.csv")
READ = Path("data/invoices/read/gpt-6-luna")
MODEL = "camunda/invoice_check.bpmn"
TARGET = Path("reports/check_process_map.svg")

INK, MUTED, SURFACE = "#0b0b0b", "#52514e", "#fcfcfb"
LINE, HIGHLIGHT = "#a9a7a0", "#eb6834"
WIDTH, HEIGHT, BOX_WIDTH, BOX_HEIGHT = 1120, 400, 164, 56

REVIEW = "Review invoice"
# Centre of each box
BOXES = {
    "Invoice received": (110, 150),
    "Read invoice with LLM": (330, 150),
    "Check against order": (550, 150),
    REVIEW: (660, 310),
    "Record decision": (780, 150),
    "Invoice approved": (1010, 150),
    "Invoice rejected": (1010, 310),
}
# Start, end and label position of each arrow
ARROWS = {
    ("Invoice received", "Read invoice with LLM"): ((192, 150), (248, 150), (220, 134)),
    ("Read invoice with LLM", "Check against order"): ((412, 150), (468, 150), (440, 134)),
    ("Check against order", "Record decision"): ((632, 150), (698, 150), (662, 134)),
    ("Check against order", REVIEW): ((570, 178), (635, 282), (582, 240)),
    (REVIEW, "Record decision"): ((685, 282), (755, 178), (742, 240)),
    ("Record decision", "Invoice approved"): ((862, 150), (928, 150), (892, 134)),
    ("Record decision", "Invoice rejected"): ((830, 178), (960, 282), (922, 226)),
}


def draw(total, counts, steps):
    if set(counts) != set(BOXES) or set(steps) != set(ARROWS):
        raise SystemExit("The log has steps without a position in BOXES or ARROWS.")

    def text(x, y, content, size=13, color=INK, anchor="middle", extra=""):
        return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}" {extra}>{escape(content)}</text>'

    shapes, labels = [], []
    for number, (step, count) in enumerate(steps.items()):
        (x1, y1), (x2, y2), (label_x, label_y) = ARROWS[step]
        width = 1.5 + 7 * count / total
        color = HIGHLIGHT if REVIEW in step else LINE
        head = 8 + 1.2 * width
        length = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
        end_x, end_y = x2 - (x2 - x1) / length * head * 0.8, y2 - (y2 - y1) / length * head * 0.8
        shapes.append(
            f'<marker id="a{number}" viewBox="0 0 10 10" refX="2" refY="5" markerWidth="{head:.1f}" markerHeight="{head:.1f}" '
            f'markerUnits="userSpaceOnUse" orient="auto"><path d="M0 0L10 5L0 10z" fill="{color}"/></marker>'
            f'<line x1="{x1}" y1="{y1}" x2="{end_x:.1f}" y2="{end_y:.1f}" stroke="{color}" stroke-width="{width:.1f}" '
            f'marker-end="url(#a{number})"/>')
        labels.append(text(label_x, label_y, str(count), 14, INK, "middle",
                           f'font-weight="600" stroke="{SURFACE}" stroke-width="5" paint-order="stroke" stroke-linejoin="round"'))
    for name, (x, y) in BOXES.items():
        shapes.append(
            f'<rect x="{x - BOX_WIDTH / 2}" y="{y - BOX_HEIGHT / 2}" width="{BOX_WIDTH}" height="{BOX_HEIGHT}" rx="6" '
            f'fill="#ffffff" stroke="{HIGHLIGHT if name == REVIEW else MUTED}"/>'
            + text(x, y - 4, name, 13, INK, "middle", 'font-weight="600"')
            + text(x, y + 16, f"{counts[name]} invoices", 12, MUTED))
    title = [
        text(28, 36, "The way of an invoice through the check", 18, INK, "start", 'font-weight="600"'),
        text(28, 60, f"{total} synthetic invoices. The numbers on the arrows are invoices. Orange: a person is needed.",
             13, MUTED, "start"),
    ]
    TARGET.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" '
        'aria-label="Process map of the invoice check" '
        'font-family="system-ui, -apple-system, Segoe UI, Helvetica, Arial, sans-serif">\n'
        f'<rect width="{WIDTH}" height="{HEIGHT}" fill="{SURFACE}"/>\n' + "\n".join(shapes + labels + title) + "\n</svg>\n",
        encoding="utf-8")


def main():
    steps = pd.read_csv(LOG, parse_dates=["started", "ended"])
    # A small number in the order of the file keeps steps with the same timestamp apart.
    steps["time"] = steps["started"] + pd.to_timedelta(range(len(steps)), unit="ns")
    log = pm4py.format_dataframe(steps, case_id="invoice", activity_key="step", timestamp_key="time")
    total = log["case:concept:name"].nunique()

    print("Paths")
    for path, count in sorted(pm4py.get_variants(log).items(), key=lambda entry: -entry[1]):
        print(f"  {count:>4} ({count / total:.1%})  {' > '.join(path)}")

    # The model names only the tasks, so the start and end events are left out of the comparison.
    model = pm4py.convert_to_petri_net(pm4py.read_bpmn(MODEL))
    tasks = {transition.label for transition in model[0].transitions if transition.label}
    replay = pm4py.conformance_diagnostics_token_based_replay(log[log["concept:name"].isin(tasks)], *model)
    print(f"\nInvoices that follow the model: {sum(trace['trace_is_fit'] for trace in replay)} of {len(replay)}")

    steps["seconds"] = (steps["ended"] - steps["started"]).dt.total_seconds()
    print("\nSeconds per step (median, longest)")
    for step, seconds in steps.groupby("step").seconds:
        print(f"  {step:<24}{seconds.median():>12.3f}{seconds.max():>12.3f}")
    whole = steps.groupby("invoice").agg(start=("started", "min"), end=("ended", "max"))
    whole = (whole.end - whole.start).dt.total_seconds()
    reviewed = whole.index.isin(steps.loc[steps.step == REVIEW, "invoice"])
    print(f"Whole process without a person: median {whole[~reviewed].median():.2f} s, longest {whole[~reviewed].max():.2f} s")
    print(f"Whole process with a person: median {whole[reviewed].median() / 3600:.1f} h")
    llm = pd.Series([json.loads(path.read_text())["seconds"] for path in READ.glob("*.json")])
    print(f"LLM reading, measured earlier: median {llm.median():.1f} s, longest {llm.max():.1f} s")

    arrows, _, _ = pm4py.discover_dfg(log)
    draw(total, steps.groupby("step").invoice.nunique().to_dict(), dict(arrows))
    print(f"\n{TARGET} written")


if __name__ == "__main__":
    main()
