"""Create users, tee times, reservations, and idempotency records."""

from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    """Create the initial set of application tables and indexes."""
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_table(
        "tee_times",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("date_time", sa.DateTime(), nullable=False, unique=True),
        sa.Column("max_players", sa.Integer(), nullable=False),
    )
    op.create_index("ix_tee_times_date_time", "tee_times", ["date_time"], unique=True)
    op.create_table(
        "reservations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tee_time_id", sa.Integer(), sa.ForeignKey("tee_times.id"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("players", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "idempotency_records",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("key", sa.String(100), nullable=False),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("response_json", sa.Text(), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=False),
        sa.UniqueConstraint("user_id", "key"),
    )


def downgrade():
    """Remove the initial application tables and indexes in dependency order."""
    op.drop_table("idempotency_records")
    op.drop_table("reservations")
    op.drop_index("ix_tee_times_date_time", table_name="tee_times")
    op.drop_table("tee_times")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
