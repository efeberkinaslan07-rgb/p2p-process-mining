"""Send invoices into the Camunda process, in the order in which they arrived.

The next invoice starts only after the previous one was checked. Otherwise a copy could be checked before its original.
Invoices that are already in the register are skipped unless --again is given.

Needs a running Camunda and src/invoice_worker.py in another terminal. Run from the project root:
uv run --no-project --with camunda-orchestration-sdk==10.4.6 python src/start_invoices.py --only 001 009
"""

import argparse
import asyncio
import sys
import time

from camunda_orchestration_sdk import CamundaAsyncClient, ProcessCreationById, ProcessInstanceCreationInstructionBaseVariables
from camunda_orchestration_sdk.models import CreateDocumentData
from camunda_orchestration_sdk.types import File

from invoice_register import is_checked, known_files
from read_invoices import PDFS


async def start(client, pdf):
    """Upload the PDF, so that a person can see it in the form, and start the process."""
    with open(pdf, "rb") as file:
        document = await client.create_document(data=CreateDocumentData(file=File(file, pdf.name, "application/pdf")))
    variables = ProcessInstanceCreationInstructionBaseVariables.from_dict({"file": pdf.name, "invoice_pdf": [document.to_dict()]})
    instance = await client.create_process_instance(
        data=ProcessCreationById(process_definition_id="invoice_check", variables=variables, business_id=pdf.stem))
    return str(instance.process_instance_key)


async def main():
    parser = argparse.ArgumentParser(description="Send invoices into the Camunda process.")
    parser.add_argument("--only", nargs="+", metavar="NUMBER", help="invoice numbers such as 001")
    parser.add_argument("--again", action="store_true", help="also start invoices that are already in the register")
    parser.add_argument("--wait", type=int, default=60, help="seconds to wait for the check of one invoice")
    arguments = parser.parse_args()

    pdfs = sorted(PDFS.glob("invoice_*.pdf"))
    if arguments.only:
        pdfs = [PDFS / f"invoice_{number}.pdf" for number in sorted(arguments.only)]
        missing = [pdf.name for pdf in pdfs if not pdf.exists()]
        if missing:
            sys.exit(f"Not found: {', '.join(missing)}")
    if not arguments.again:
        known = known_files()
        pdfs = [pdf for pdf in pdfs if pdf.name not in known]

    async with CamundaAsyncClient() as client:
        for pdf in pdfs:
            instance = await start(client, pdf)
            end = time.monotonic() + arguments.wait
            while not is_checked(instance):
                if time.monotonic() > end:
                    sys.exit(f"{pdf.name} was started but not checked within {arguments.wait} s. Is src/invoice_worker.py running? "
                             "Its output and Operate show what went wrong.")
                await asyncio.sleep(0.1)
    print(f"{len(pdfs)} invoices started")


if __name__ == "__main__":
    asyncio.run(main())
