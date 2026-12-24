# Purchase-to-Pay: Process Mining & AI Invoice Check

**Status: in progress.** Nothing below is finished until it is ticked.

Where does a company lose time between ordering goods and paying the invoice, and can part of that be automated?
This project answers the first question with real event data, builds a solution for the second, and then measures the
solution with the same process mining method.

## Plan

- [ ] 1. Load the event log into PostgreSQL, clean and analyse it with SQL and PM4Py
- [ ] 2. Dashboard and recommendations
- [ ] 3. Sample invoices and extraction with an LLM
- [ ] 4. Rule-based check against the order, with a human for unclear cases (Camunda)
- [ ] 5. Evaluation: seeded errors caught, and process mining on the system's own log

## Data

- **Event log:** [BPI Challenge 2019](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1), purchase order
  handling at a coatings and paints company in the Netherlands (real, anonymized).
- **Invoices (step 3):** synthetic. The event log contains no invoice documents, so they will be generated from selected
  orders, some with errors added on purpose.

## Design rule

The LLM only reads invoices. Approving or rejecting is decided by code, and unclear cases go to a person.
