"""Additive schema upgrades without a migration tool.

`Base.metadata.create_all` creates missing *tables* but never changes existing ones, so a
database created by an older GardenOps version would be missing new columns. This adds any
missing columns (and fills scalar defaults into existing rows). It never drops, renames or
alters anything, so it is safe to run on every start.

Foreign-key constraints are not added for columns created this way; relationships still work,
they just aren't enforced by the database for upgraded installs. Alembic migrations are on the
roadmap for changes that need more than this.
"""

import logging

from sqlalchemy import MetaData, inspect
from sqlalchemy.engine import Engine

log = logging.getLogger(__name__)


def sync_schema(engine: Engine, metadata: MetaData) -> list[str]:
    """Add columns that are in the models but not the database. Returns 'table.column' names."""
    added: list[str] = []
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    quote = engine.dialect.identifier_preparer.quote

    with engine.begin() as conn:
        for table in metadata.sorted_tables:
            if table.name not in existing_tables:
                continue  # create_all handles new tables
            present = {c["name"] for c in inspector.get_columns(table.name)}
            for column in table.columns:
                if column.name in present:
                    continue
                col_type = column.type.compile(dialect=engine.dialect)
                conn.exec_driver_sql(
                    f"ALTER TABLE {quote(table.name)} ADD COLUMN {quote(column.name)} {col_type}"
                )
                default = column.default
                if default is not None and default.is_scalar:
                    conn.execute(table.update().values({column.name: default.arg}))
                added.append(f"{table.name}.{column.name}")

    if added:
        log.info("Upgraded database schema, added columns: %s", ", ".join(added))
    return added
