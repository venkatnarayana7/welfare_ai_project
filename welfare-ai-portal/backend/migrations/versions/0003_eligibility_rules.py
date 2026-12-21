"""eligibility engine structures (phase 4)

* citizen_profiles.area_type            rural | urban
* schemes.summary / schemes.source_titles
* eligibility_rules: rule_key, kind, description, evidence (quote + page of the verified document), sort,
  plus a uniqueness guarantee per (scheme, rule_key)

Revision ID: 0003
Revises: 0002
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: Union[str, Sequence[str], None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("citizen_profiles", sa.Column("area_type", sa.String(length=10), nullable=True))
    op.add_column("schemes", sa.Column("summary", sa.Text(), nullable=True))
    op.add_column("schemes", sa.Column("source_titles", sa.JSON(), nullable=True))
    op.add_column("eligibility_rules", sa.Column("rule_key", sa.String(length=100), nullable=True))
    op.add_column("eligibility_rules", sa.Column("kind", sa.String(length=10), nullable=False, server_default="require"))
    op.add_column("eligibility_rules", sa.Column("description", sa.Text(), nullable=True))
    op.add_column("eligibility_rules", sa.Column("evidence", sa.JSON(), nullable=True))
    op.add_column("eligibility_rules", sa.Column("sort", sa.Integer(), nullable=False, server_default="0"))
    op.create_unique_constraint("uq_eligibility_rules_scheme_key", "eligibility_rules", ["scheme_id", "rule_key"])


def downgrade() -> None:
    op.drop_constraint("uq_eligibility_rules_scheme_key", "eligibility_rules", type_="unique")
    for col in ("sort", "evidence", "description", "kind", "rule_key"):
        op.drop_column("eligibility_rules", col)
    op.drop_column("schemes", "source_titles")
    op.drop_column("schemes", "summary")
    op.drop_column("citizen_profiles", "area_type")
