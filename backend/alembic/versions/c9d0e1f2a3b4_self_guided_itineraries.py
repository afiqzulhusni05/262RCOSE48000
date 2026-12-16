"""self-guided itineraries: an itinerary can plan a trip city without a booking

Revision ID: c9d0e1f2a3b4
Revises: b8c9d0e1f2a3
Create Date: 2026-12-16 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'c9d0e1f2a3b4'
down_revision: Union[str, Sequence[str], None] = 'b8c9d0e1f2a3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.alter_column('itineraries', 'booking_id', existing_type=sa.Integer(), nullable=True)
    op.add_column('itineraries', sa.Column('segment_id', sa.Integer(), nullable=True))
    op.create_foreign_key(
        'itineraries_segment_id_fkey', 'itineraries', 'trip_segments', ['segment_id'], ['id'], ondelete='CASCADE'
    )
    op.create_unique_constraint('itineraries_segment_id_key', 'itineraries', ['segment_id'])


def downgrade() -> None:
    """Downgrade schema. Self-guided itineraries (no booking) are removed first."""
    op.execute("DELETE FROM itineraries WHERE booking_id IS NULL")
    op.drop_constraint('itineraries_segment_id_key', 'itineraries', type_='unique')
    op.drop_constraint('itineraries_segment_id_fkey', 'itineraries', type_='foreignkey')
    op.drop_column('itineraries', 'segment_id')
    op.alter_column('itineraries', 'booking_id', existing_type=sa.Integer(), nullable=False)
