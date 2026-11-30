"""adiciona is_admin em users

O front não guarda nem decide nada sobre a conta: quem é administrador é o servidor.
A coluna marca as contas de operação (as que podem baixar, cancelar e estornar cobrança).

Revision ID: d4c7b1e9a2f5
Revises: b2e8f4a6c1d9
Create Date: 2026-11-30 02:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd4c7b1e9a2f5'
down_revision: Union[str, Sequence[str], None] = 'b2e8f4a6c1d9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        'users',
        sa.Column('is_admin', sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('users', 'is_admin')
