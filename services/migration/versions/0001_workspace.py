"""Workspace tables: business, membership, stated hours, escalation rules."""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE business (
            id                  uuid PRIMARY KEY,
            name                text NOT NULL,
            timezone            text,
            assistant_state     text NOT NULL DEFAULT 'off',
            monthly_reply_cap   integer,
            fallback_language   text,
            has_ready_knowledge boolean NOT NULL DEFAULT false,
            owner_test_passed   boolean NOT NULL DEFAULT false,
            CONSTRAINT ck_business_assistant_state
                CHECK (assistant_state IN ('off', 'enabled', 'paused'))
        )
        """
    )
    op.execute(
        """
        CREATE TABLE membership (
            business_id uuid NOT NULL,
            user_id     text NOT NULL,
            role        text NOT NULL,
            CONSTRAINT pk_membership PRIMARY KEY (business_id, user_id),
            CONSTRAINT fk_membership_business
                FOREIGN KEY (business_id) REFERENCES business (id) ON DELETE CASCADE,
            CONSTRAINT ck_membership_role CHECK (role IN ('owner', 'sales', 'member'))
        )
        """
    )
    op.execute("CREATE INDEX ix_membership_user_id ON membership (user_id)")
    op.execute(
        """
        CREATE TABLE stated_hours_window (
            id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            business_id uuid NOT NULL,
            weekday     smallint NOT NULL,
            start_local time NOT NULL,
            end_local   time NOT NULL,
            CONSTRAINT fk_stated_hours_window_business
                FOREIGN KEY (business_id) REFERENCES business (id) ON DELETE CASCADE
        )
        """
    )
    op.execute("CREATE INDEX ix_stated_hours_window_business_id ON stated_hours_window (business_id)")
    op.execute(
        """
        CREATE TABLE extra_escalation_rule (
            id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            business_id uuid NOT NULL,
            topic       text NOT NULL,
            active      boolean NOT NULL DEFAULT true,
            CONSTRAINT fk_extra_escalation_rule_business
                FOREIGN KEY (business_id) REFERENCES business (id) ON DELETE CASCADE
        )
        """
    )
    op.execute("CREATE INDEX ix_extra_escalation_rule_business_id ON extra_escalation_rule (business_id)")


def downgrade() -> None:
    op.execute("DROP TABLE extra_escalation_rule")
    op.execute("DROP TABLE stated_hours_window")
    op.execute("DROP TABLE membership")
    op.execute("DROP TABLE business")
