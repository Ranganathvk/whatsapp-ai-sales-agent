"""Ingest job queue for admin-staged uploads processed by ingest worker."""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE ingest_job (
            id                  uuid PRIMARY KEY,
            business_id         uuid NOT NULL,
            knowledge_item_id   uuid NOT NULL,
            status              text NOT NULL DEFAULT 'pending',
            storage_ref         text NOT NULL,
            attempt_count       integer NOT NULL DEFAULT 0,
            last_error          text,
            created_at          timestamptz NOT NULL DEFAULT now(),
            updated_at          timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT fk_ingest_job_business
                FOREIGN KEY (business_id) REFERENCES business (id) ON DELETE CASCADE,
            CONSTRAINT fk_ingest_job_knowledge_item
                FOREIGN KEY (knowledge_item_id) REFERENCES knowledge_item (id) ON DELETE CASCADE,
            CONSTRAINT uq_ingest_job_one_per_item UNIQUE (knowledge_item_id),
            CONSTRAINT ck_ingest_job_status CHECK (
                status IN ('pending', 'processing', 'succeeded', 'failed')
            )
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_ingest_job_business_id ON ingest_job (business_id)"
    )
    op.execute(
        """
        CREATE INDEX ix_ingest_job_status_created
            ON ingest_job (status, created_at)
            WHERE status IN ('pending', 'processing')
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX ix_ingest_job_status_created")
    op.execute("DROP INDEX ix_ingest_job_business_id")
    op.execute("DROP TABLE ingest_job")