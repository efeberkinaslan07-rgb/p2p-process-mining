"""Load the two CSV tables into an in-memory DuckDB and run SQL files in order.

uv run --no-project --with duckdb python src/run_sql.py sql/01_invoice_items.sql sql/02_payment_block.sql
"""

import sys
from pathlib import Path

import duckdb

TABLES = """
create table cases as
    select * from read_csv('data/interim/cases.csv', all_varchar = true);
create table events as
    select case_id, event_number::integer as event_number, activity,
           event_time::timestamp as event_time, resource,
           cumulative_net_worth_eur::double as cumulative_net_worth_eur
    from read_csv('data/interim/events.csv', all_varchar = true);
"""


def main():
    connection = duckdb.connect()
    connection.execute(TABLES)
    for path in sys.argv[1:]:
        print(f"== {path}")
        for statement in connection.extract_statements(Path(path).read_text()):
            result = connection.execute(statement)
            if statement.type == duckdb.StatementType.SELECT:
                print(" | ".join(column[0] for column in result.description))
                for row in result.fetchall():
                    print(" | ".join(str(value) for value in row))
                print()


if __name__ == "__main__":
    main()
