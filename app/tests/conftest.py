import importlib
from types import ModuleType
from unittest.mock import MagicMock, patch

import pytest


@pytest.fixture(scope="module")
def lambda_module():
    dsql_engine = MagicMock(name="dsql_engine")
    inventory_db_manager = MagicMock(name="inventory_db_manager")
    signing_key_manager = MagicMock(name="signing_key_manager")
    db_manager = importlib.import_module("app.db.manager")
    mocked_db_config = ModuleType("app.db.config")
    mocked_db_config.__dict__["create_dsql_engine"] = MagicMock(
        return_value=dsql_engine
    )

    with (
        patch.dict("sys.modules", {"app.db.config": mocked_db_config}),
        patch.object(db_manager, "InventoryDBManager", return_value=inventory_db_manager),
        patch.object(db_manager, "SigningKeyDBManager", return_value=signing_key_manager),
    ):
        yield importlib.import_module("lambda_function")


@pytest.fixture
def mock_dsql_engine(lambda_module):
    lambda_module.dsql_engine.reset_mock()
    return lambda_module.dsql_engine


@pytest.fixture
def mock_inventory_db_manager(lambda_module):
    lambda_module.inventory_db_manager.reset_mock()
    return lambda_module.inventory_db_manager


@pytest.fixture
def mock_signing_key_manager(lambda_module):
    lambda_module.signing_key_manager.reset_mock()
    return lambda_module.signing_key_manager


@pytest.fixture
def mock_event_data_processor(lambda_module):
    with patch.object(lambda_module, "event_data_processor") as event_data_processor:
        yield event_data_processor
