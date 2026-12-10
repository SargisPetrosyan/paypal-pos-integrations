from datetime import UTC, datetime
from unittest.mock import MagicMock, patch
from uuid import uuid4

from sqlalchemy.dialects import postgresql

from app.db.manager import InventoryDBManager
from app.db.models import InventoryBalanceUpdateModel


def test_store_inventory_items_ignores_duplicate_rows():
    item = InventoryBalanceUpdateModel(
        timestamp=datetime(2026, 11, 27, 11, 30, tzinfo=UTC),
        organization_uuid=uuid4(),
        product_uuid=uuid4(),
        variant_uuid=uuid4(),
        before=10,
        after=8,
    )

    with patch("app.db.manager.Session") as session_factory:
        session = session_factory.return_value.__enter__.return_value
        InventoryDBManager(engine=MagicMock()).store_inventory_items(items=[item])

    statement = session.execute.call_args.args[0]
    compiled_statement = str(statement.compile(dialect=postgresql.dialect()))
    assert "ON CONFLICT" in compiled_statement
    assert "DO NOTHING" in compiled_statement
    session.commit.assert_called_once()
