"""Reconcile class enrollment and task migrations

Revision ID: 41ef6c8a720d
Revises: 8d241b6c512e, e41f8a2c9b67
Create Date: 2026-11-30 23:01:47.535320
"""
from typing import Sequence, Union


revision: str = '41ef6c8a720d'
down_revision: Union[str, Sequence[str], None] = ('8d241b6c512e', 'e41f8a2c9b67')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
