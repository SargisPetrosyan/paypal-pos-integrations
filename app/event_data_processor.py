from app.db.models import InventoryBalanceUpdateModel
from app.inventory_models import InventoryBalanceUpdateValidator
from app.utils import InventoryBalanceUpdateRecordBuilder
from app.db.manager import InventoryDBManager


def event_data_processor(event: InventoryBalanceUpdateValidator,inventory_db_manager: InventoryDBManager) -> None:
    records: list[InventoryBalanceUpdateModel] = InventoryBalanceUpdateRecordBuilder(
        inventory_balance_update=event).build_records_for_db()

    inventory_db_manager.store_inventory_items(items=records)