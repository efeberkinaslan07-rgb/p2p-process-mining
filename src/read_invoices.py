"""Let an LLM read the invoice PDFs and save the fields it finds.

data/invoices/read/<model>/invoice_001.json ...   the fields, the tokens used and the seconds taken

The LLM runs through Codex, which uses the ChatGPT account that is signed in there. Each invoice is a separate
conversation that starts from a picture of the page. Codex could normally open files too, so its tools are switched off
as far as possible, and a result is rejected if any tool was used. To use another service, replace read_with_codex.

Invoices that already have a result are skipped, so an interrupted run can simply be started again. Each result keeps a
fingerprint of the PDF and the settings. If either has changed since, the program stops instead of mixing old and new.

Needs pdftoppm (part of Poppler) and Codex. Run from the project root:
python3 src/read_invoices.py                      all invoices
python3 src/read_invoices.py --only 001 017 042   some of them
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PDFS = Path("data/invoices/pdf")
RESULTS = Path("data/invoices/read")
SCHEMA = Path("src/invoice_schema.json")
CODEX_IN_CHATGPT_APP = "/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex"

PROMPT = """The picture shows one invoice, in English or German. Copy the requested fields from it.

Copy what is printed, even if it looks wrong. Do not calculate, correct or complete anything.
Use null for a field that is not on the invoice.
List the invoice lines in the printed order.
Only the notation changes: dates as YYYY-MM-DD, amounts with a decimal point and without thousands separators or
currency, IBAN without spaces. German invoices use a decimal comma and a point for thousands."""

# Everything that would let Codex do more than look at the picture and answer
TOOLS_OFF = ["shell_tool", "unified_exec", "view_image", "apps", "plugins", "hooks", "multi_agent",
             "image_generation", "browser_use", "browser_use_external", "in_app_browser", "computer_use", "goals", "sleep_tool"]


def fingerprint(pdf, model, effort):
    """Changes when the invoice, the prompt, the schema or the model settings change."""
    settings = "\n".join([PROMPT, SCHEMA.read_text(), model, effort])
    return hashlib.sha256(pdf.read_bytes() + settings.encode()).hexdigest()


def read_with_codex(picture, folder, model, effort):
    """Send one picture to the LLM. Returns the fields and the number of tokens used."""
    codex = os.environ.get("CODEX") or shutil.which("codex") or CODEX_IN_CHATGPT_APP
    answer = folder / "answer.json"
    command = [
        codex, "exec", "--json", "--ephemeral", "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check",
        "--sandbox", "read-only", "--web-search", "disabled", "--no-read-memories", "--no-subagents",
        "--cd", str(folder), "--model", model, "--effort", effort,
        "--output-schema", str(SCHEMA.resolve()), "--output-last-message", str(answer),
    ]
    for tool in TOOLS_OFF:
        command += ["--disable", tool]
    command += ["--image", str(picture), "--", PROMPT]
    run = subprocess.run(command, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=300)

    events = [json.loads(line) for line in run.stdout.splitlines() if line.startswith("{")]
    problems = [event for event in events if event["type"] in ("error", "turn.failed")]
    if run.returncode != 0 or not answer.exists():
        raise RuntimeError(json.dumps(problems) if problems else run.stderr[-1500:])
    # Anything besides thinking and answering means that a tool was used after all.
    others = [event["item"] for event in events if "item" in event and event["item"]["type"] not in ("reasoning", "agent_message")]
    if others:
        raise RuntimeError(f"Codex did more than answer: {json.dumps(others)}")
    usage = next(event["usage"] for event in events if event["type"] == "turn.completed")
    return json.loads(answer.read_text()), usage


def read_invoice(pdf, target, model, effort):
    with tempfile.TemporaryDirectory(prefix="invoice_") as name:
        folder = Path(name)
        subprocess.run(["pdftoppm", "-r", "150", "-png", "-singlefile", str(pdf), str(folder / "page")], check=True)
        start = time.monotonic()
        fields, usage = read_with_codex(folder / "page.png", folder, model, effort)
        seconds = round(time.monotonic() - start, 1)
    result = {
        "file": pdf.name,
        "model": model,
        "effort": effort,
        "fingerprint": fingerprint(pdf, model, effort),
        "seconds": seconds,
        "usage": usage,
        "fields": fields,
    }
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return seconds


def load_fields(pdf, model):
    """The fields that were read from an invoice. Stops if they come from another PDF or other settings."""
    path = RESULTS / model / f"{pdf.stem}.json"
    result = json.loads(path.read_text())
    if result.get("fingerprint") != fingerprint(pdf, result["model"], result["effort"]):
        sys.exit(f"{path} comes from another invoice or other settings. Read the invoices again.")
    return result["fields"]


def main():
    parser = argparse.ArgumentParser(description="Read the invoice PDFs with an LLM.")
    parser.add_argument("--only", nargs="+", metavar="NUMBER", help="invoice numbers such as 001")
    parser.add_argument("--model", default="gpt-6-luna")
    parser.add_argument("--effort", default="low")
    parser.add_argument("--workers", type=int, default=8, help="invoices read at the same time")
    arguments = parser.parse_args()

    results = RESULTS / arguments.model
    results.mkdir(parents=True, exist_ok=True)
    pdfs = sorted(PDFS.glob("invoice_*.pdf"))
    if arguments.only:
        pdfs = [PDFS / f"invoice_{number}.pdf" for number in arguments.only]
    waiting, outdated = [], []
    for pdf in pdfs:
        target = results / f"{pdf.stem}.json"
        if not target.exists():
            waiting.append(pdf)
        elif json.loads(target.read_text()).get("fingerprint") != fingerprint(pdf, arguments.model, arguments.effort):
            outdated.append(pdf.stem)
    if outdated:
        sys.exit(f"{len(outdated)} results in {results} come from other invoices or settings, such as {outdated[0]}. "
                 "Move that folder away to read everything again.")
    print(f"{len(pdfs) - len(waiting)} already read, {len(waiting)} to read")

    failed = 0
    with ThreadPoolExecutor(arguments.workers) as pool:
        jobs = {pdf: pool.submit(read_invoice, pdf, results / f"{pdf.stem}.json", arguments.model, arguments.effort) for pdf in waiting}
        for pdf, job in jobs.items():
            try:
                print(f"{pdf.name}: {job.result()} s", flush=True)
            except Exception as error:
                failed += 1
                print(f"{pdf.name}: failed: {error}", file=sys.stderr, flush=True)
                # Probably a used-up limit or a broken setup: do not start the rest.
                if failed == 3:
                    pool.shutdown(cancel_futures=True)
                    sys.exit("Stopped after 3 failures. Run the same command again to continue.")
    if failed:
        sys.exit(f"{failed} not read. Run the same command again to retry.")


if __name__ == "__main__":
    main()
