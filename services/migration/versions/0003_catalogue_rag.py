"""Catalogue CSV tables: knowledge_source, catalogue_item, knowledge_event; chunk metadata."""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE knowledge_source (
            id                uuid PRIMARY KEY,
            business_id       uuid NOT NULL,
            knowledge_item_id uuid NOT NULL,
            original_name     text NOT NULL,
            media_type        text NOT NULL,
            content_hash      text NOT NULL,
            storage_ref       text NOT NULL,
            created_at        timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT fk_knowledge_source_business
                FOREIGN KEY (business_id) REFERENCES business (id) ON DELETE CASCADE,
            CONSTRAINT fk_knowledge_source_item
                FOREIGN KEY (knowledge_item_id) REFERENCES knowledge_item (id) ON DELETE CASCADE,
            CONSTRAINT uq_knowledge_source_one_per_item UNIQUE (knowledge_item_id),
            CONSTRAINT ck_knowledge_source_media_type
                CHECK (media_type IN ('csv', 'document', 'image', 'video'))
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_knowledge_source_business_id ON knowledge_source (business_id)"
    )

    op.execute(
        """
        CREATE TABLE knowledge_event (
            id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            business_id       uuid NOT NULL,
            knowledge_item_id uuid,
            event_type        text NOT NULL,
            detail            jsonb,
            actor_user_id     text NOT NULL,
            created_at        timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT fk_knowledge_event_business
                FOREIGN KEY (business_id) REFERENCES business (id) ON DELETE CASCADE,
            CONSTRAINT fk_knowledge_event_item
                FOREIGN KEY (knowledge_item_id) REFERENCES knowledge_item (id) ON DELETE SET NULL,
            CONSTRAINT ck_knowledge_event_type CHECK (
                event_type IN (
                    'uploaded',
                    'parse_ok',
                    'parse_failed',
                    'mark_ready',
                    'withdraw',
                    'superseded'
                )
            )
        )
        """
    )
    op.execute(
        """
        CREATE INDEX ix_knowledge_event_business_created
            ON knowledge_event (business_id, created_at DESC)
        """
    )
    op.execute(
        "CREATE INDEX ix_knowledge_event_item_id ON knowledge_event (knowledge_item_id)"
    )

    op.execute(
        """
        CREATE TABLE catalogue_item (
            id                  uuid PRIMARY KEY,
            business_id         uuid NOT NULL,
            knowledge_item_id   uuid NOT NULL,
            external_item_id    text NOT NULL,
            item_type           text NOT NULL,
            name                text NOT NULL,
            category            text,
            price_or_fee        text,
            size_or_duration    text,
            target_audience     text,
            description         text,
            key_details         text,
            source_url          text,
            created_at          timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT fk_catalogue_item_business
                FOREIGN KEY (business_id) REFERENCES business (id) ON DELETE CASCADE,
            CONSTRAINT fk_catalogue_item_knowledge_item
                FOREIGN KEY (knowledge_item_id) REFERENCES knowledge_item (id) ON DELETE CASCADE,
            CONSTRAINT ck_catalogue_item_type
                CHECK (item_type IN ('product', 'service', 'course')),
            CONSTRAINT uq_catalogue_item_external_per_upload
                UNIQUE (knowledge_item_id, external_item_id)
        )
        """
    )
    op.execute(
        """
        CREATE INDEX ix_catalogue_item_business_item
            ON catalogue_item (business_id, knowledge_item_id)
        """
    )
    op.execute(
        """
        CREATE INDEX ix_catalogue_item_business_external
            ON catalogue_item (business_id, external_item_id)
        """
    )

    op.execute(
        """
        ALTER TABLE knowledge_chunk
            ADD COLUMN catalogue_item_id uuid,
            ADD COLUMN category text,
            ADD COLUMN item_type text,
            ADD COLUMN external_item_id text,
            ADD CONSTRAINT fk_knowledge_chunk_catalogue_item
                FOREIGN KEY (catalogue_item_id) REFERENCES catalogue_item (id) ON DELETE SET NULL,
            ADD CONSTRAINT ck_knowledge_chunk_catalogue_item_type CHECK (
                item_type IS NULL OR item_type IN ('product', 'service', 'course')
            )
        """
    )
    op.execute(
        """
        CREATE INDEX ix_knowledge_chunk_catalogue_item_id
            ON knowledge_chunk (catalogue_item_id)
        """
    )
    op.execute(
        """
        CREATE INDEX ix_knowledge_chunk_business_filters
            ON knowledge_chunk (business_id, language_tag, item_type, category)
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX ix_knowledge_chunk_business_filters")
    op.execute("DROP INDEX ix_knowledge_chunk_catalogue_item_id")
    op.execute(
        """
        ALTER TABLE knowledge_chunk
            DROP CONSTRAINT IF EXISTS ck_knowledge_chunk_catalogue_item_type,
            DROP CONSTRAINT IF EXISTS fk_knowledge_chunk_catalogue_item,
            DROP COLUMN IF EXISTS external_item_id,
            DROP COLUMN IF EXISTS item_type,
            DROP COLUMN IF EXISTS category,
            DROP COLUMN IF EXISTS catalogue_item_id
        """
    )
    op.execute("DROP TABLE catalogue_item")
    op.execute("DROP TABLE knowledge_event")
    op.execute("DROP TABLE knowledge_source")