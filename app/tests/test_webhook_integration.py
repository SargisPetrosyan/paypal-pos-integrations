from unittest.mock import patch

import pytest

from app.inventory_models import InventoryBalanceUpdateValidator

from .mocked_data import (
    mocked_webhook_subscription_event_failed_status,
    mocked_webhook_subscription_event_valid,
    mocked_webhook_subscription_uuid,
    to_sqs_event,
)


def test_valid_subscription(lambda_module, mock_signing_key_manager, monkeypatch):
    monkeypatch.setenv("DALA_SUBSCRIPTION_UUID", mocked_webhook_subscription_uuid)
    response = lambda_module.lambda_handler(
        to_sqs_event(mocked_webhook_subscription_event_valid), None
    )

    assert response == {
        "statusCode": 200,
        "body": "Webhook subscription event received successfully",
    }
    mock_signing_key_manager.store_signing_keys.assert_called_once()
    assert mock_signing_key_manager.store_signing_keys.call_args.kwargs["subscription"].signing_key == (
        "test-signing-key"
    )


def test_inventory_event_uses_mocked_signing_keys(
    lambda_module,
    mock_signing_key_manager,
    mock_inventory_db_manager,
    mock_event_data_processor,
):
    event: InventoryBalanceUpdateValidator = InventoryBalanceUpdateValidator.model_construct()
    body = {"event": "inventory update"}
    headers = {"signature": "sha256=test", "contentType": "application/json"}
    signing_keys = [("test-signing-key",)]
    with (
        patch.object(
            lambda_module.event_adapter, "validate_python", return_value=event
        ),
        patch.object(
            mock_signing_key_manager, "get_signing_keys", return_value=signing_keys
        ) as get_signing_keys,
        patch.object(lambda_module, "webhook_validation") as webhook_validation,
    ):
        lambda_module.lambda_handler(
            to_sqs_event({"headers": headers, "body": body}), None #type: ignore
        )

    get_signing_keys.assert_called_once_with()
    webhook_validation.assert_called_once_with(
        header=headers, body=body, webhook_signing_keys=signing_keys
    )
    mock_event_data_processor.assert_called_once_with(
        event=event, inventory_db_manager=mock_inventory_db_manager
    )


def test_inactive_subscription_does_not_store_signing_key(
    lambda_module, mock_signing_key_manager
):
    with pytest.raises(ValueError, match="Webhook subscription is not active"):
        lambda_module.lambda_handler(
            to_sqs_event(mocked_webhook_subscription_event_failed_status), None
        )

    mock_signing_key_manager.store_signing_keys.assert_not_called()
    mock_signing_key_manager.get_signing_keys.assert_not_called()
