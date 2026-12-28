"""Knowledge tables: items and searchable chunks.

Full-text search uses a generated tsvector column, which replaces the separate
SQLite FTS5 table and cannot drift from the chunk text.
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE knowledge_item (
            id                        uuid PRIMARY KEY,
            business_id               uuid NOT NULL,
            lineage_id                uuid NOT NULL,
            version_no                integer NOT NULL DEFAULT 1,
            kind                      text NOT NULL,
            title                     text NOT NULL,
            language_tag              text,
            status                    text NOT NULL,
            supersedes_id             uuid,
            extraction_status         text NOT NULL DEFAULT 'pending',
            extraction_failure_reason text,
            extracted_text            text,
            created_by                text NOT NULL,
            updated_by                text NOT NULL,
            created_at                timestamptz NOT NULL DEFAULT now(),
            updated_at                timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT fk_knowledge_item_business
                FOREIGN KEY (business_id) REFERENCES business (id) ON DELETE CASCADE,
            CONSTRAINT fk_knowledge_item_supersedes
                FOREIGN KEY (supersedes_id) REFERENCES knowledge_item (id),
            CONSTRAINT ck_knowledge_item_kind
                CHECK (kind IN ('document', 'catalogue', 'policy')),
            CONSTRAINT ck_knowledge_item_status
                CHECK (status IN ('draft', 'ready', 'withdrawn', 'superseded')),
            CONSTRAINT ck_knowledge_item_extraction_status
                CHECK (extraction_status IN ('pending', 'ok', 'failed')),
            CONSTRAINT ck_knowledge_item_ready_is_complete CHECK (
                status <> 'ready'
                OR (
                    extraction_status = 'ok'
                    AND language_tag IS NOT NULL
                    AND extracted_text IS NOT NULL
                    AND btrim(extracted_text) <> ''
                )
            )
        )
        """
    )
    op.execute("CREATE INDEX ix_knowledge_item_business_status ON knowledge_item (business_id, status)")
    op.execute(
        """
        CREATE INDEX ix_knowledge_item_ready_language
            ON knowledge_item (business_id, language_tag) WHERE status = 'ready'
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX uq_knowledge_item_one_ready_per_lineage
            ON knowledge_item (lineage_id) WHERE status = 'ready'
        """
    )
    op.execute(
        """
        CREATE TABLE knowledge_chunk (
            id            uuid PRIMARY KEY,
            business_id   uuid NOT NULL,
            item_id       uuid NOT NULL,
            language_tag  text NOT NULL,
            chunk_index   integer NOT NULL,
            chunk_text    text NOT NULL,
            search_vector tsvector NOT NULL
                GENERATED ALWAYS AS (to_tsvector('english'::regconfig, chunk_text)) STORED,
            CONSTRAINT fk_knowledge_chunk_business
                FOREIGN KEY (business_id) REFERENCES business (id) ON DELETE CASCADE,
            CONSTRAINT fk_knowledge_chunk_item
                FOREIGN KEY (item_id) REFERENCES knowledge_item (id) ON DELETE CASCADE
        )
        """
    )
    op.execute("CREATE INDEX ix_knowledge_chunk_item_id ON knowledge_chunk (item_id)")
    op.execute(
        "CREATE INDEX ix_knowledge_chunk_business_language ON knowledge_chunk (business_id, language_tag)"
    )
    op.execute("CREATE INDEX ix_knowledge_chunk_search ON knowledge_chunk USING gin (search_vector)")


def downgrade() -> None:
    op.execute("DROP TABLE knowledge_chunk")
    op.execute("DROP TABLE knowledge_item")
