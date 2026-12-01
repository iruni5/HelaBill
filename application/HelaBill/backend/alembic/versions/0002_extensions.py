"""Documented extensions to the §3 schema (see docs/adr/0003-schema-extensions.md).

1. documents.stage / documents.progress_pct: back the `GET /documents/{id}`
   response fields `stage` and `progress_pct` that §4 requires.
2. kb_chunks.embedding nullable: lets knowledge documents be ingested and
   searched by full-text when no Gemini key is configured; embeddings are
   back-filled later. Retrieval simply skips the vector leg for NULL rows.
3. bills.meter_digits: remembers the meter's digit count used to accept a
   roll-over (§5 "allow meter roll-over if ... digit count makes it plausible").

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-29
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("alter table documents add column stage text not null default 'queued'")
    op.execute(
        "alter table documents add column progress_pct int not null default 0 "
        "check (progress_pct between 0 and 100)"
    )
    op.execute("alter table kb_chunks alter column embedding drop not null")
    op.execute("alter table bills add column meter_digits int check (meter_digits between 3 and 8)")


def downgrade() -> None:
    op.execute("alter table bills drop column meter_digits")
    op.execute("delete from kb_chunks where embedding is null")
    op.execute("alter table kb_chunks alter column embedding set not null")
    op.execute("alter table documents drop column progress_pct")
    op.execute("alter table documents drop column stage")
