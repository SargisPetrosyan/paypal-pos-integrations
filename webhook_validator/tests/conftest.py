import importlib
import sys
from types import ModuleType
from unittest.mock import MagicMock, patch

import pytest


@pytest.fixture(scope="module")
def lambda_module():
    connector = MagicMock()
    sqs_client = MagicMock()
    mocked_db_connect = ModuleType("db_connect")
    mocked_db_connect.__dict__["DSQLConnector"] = MagicMock(return_value=connector)
    mocked_capo_sqs = ModuleType("capo_sqs")
    mocked_capo_sqs.__dict__["SQSClient"] = MagicMock(return_value=sqs_client)
    models_module: ModuleType = importlib.import_module("models")

    with patch.dict(
        sys.modules,
        {
            "db_connect": mocked_db_connect,
            "models": models_module,
            "capo_sqs": mocked_capo_sqs,
        },
    ):
        utils_module: ModuleType = importlib.import_module("webhook_validator.utils")
        with patch.dict(sys.modules, {"utils": utils_module}):
            yield importlib.import_module("webhook_validator.lambda_function")


@pytest.fixture
def mock_dsql_connector(lambda_module: ModuleType):
    connector = lambda_module.dsql_connector
    connector.reset_mock()
    return connector


@pytest.fixture
def mock_sqs_client(lambda_module: ModuleType):
    sqs_client = lambda_module.sqs_client
    sqs_client.reset_mock()
    return sqs_client
