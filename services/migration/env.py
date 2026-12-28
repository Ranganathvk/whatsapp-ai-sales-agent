"""Alembic environment. `services.migration.main` supplies the locked connection."""

from alembic import context

connection = context.config.attributes.get("connection")
if connection is None:
    raise RuntimeError("Run migrations with: python -m services.migration.main <command>")

# One transaction per migration: a failure keeps the earlier ones and rolls back its own.
context.configure(connection=connection, transaction_per_migration=True)
with context.begin_transaction():
    context.run_migrations()
