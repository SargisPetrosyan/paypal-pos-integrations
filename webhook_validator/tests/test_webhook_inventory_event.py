import json
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from .mocked_data import (
    mocked_inventory_body_empty_balance_after,
    mocked_inventory_body_empty_field,
    mocked_inventory_body_empty_payload,
    mocked_inventory_body_invalid_uuid,
    mocked_inventory_body_valid,
)


@pytest.mark.parametrize(
    argnames="mocked_event",
    argvalues=[
        mocked_inventory_body_empty_payload,
        mocked_inventory_body_empty_balance_after,
        mocked_inventory_body_empty_field,
        mocked_inventory_body_invalid_uuid
    ],
)

def test_webhook_event_invalid_body(
    mocked_event, lambda_module
):
    with pytest.raises(expected_exception=ValidationError):
        lambda_module.lambda_handler(mocked_event, None)

def test_inventory_event_uses_mocked_signing_keys(
    lambda_module, mock_dsql_connector, mock_sqs_client, monkeypatch
):
    signing_keys = [("test-signing-key",)]
    headers = {"x-izettle-signature": "sha256=test"}
    queue_url = "https://sqs.example.com/inventory-events"
    message_group_id = "inv-message"
    monkeypatch.setenv("INVENTORY_EVENT_QUEUE_URL", queue_url)
    monkeypatch.setenv("INVENTORY_EVENT_MESSAGE_GROUP_ID", message_group_id)

    with (
        patch.object(
            mock_dsql_connector, "get_signing_keys", return_value=signing_keys
        ) as get_signing_keys,
        patch.object(lambda_module, "webhook_validation") as webhook_validation,
    ):
        lambda_module.lambda_handler(
            {"headers": headers, "body": mocked_inventory_body_valid}, None
        )

    get_signing_keys.assert_called_once_with()
    webhook_validation.assert_called_once_with(
        header=headers,
        body=mocked_inventory_body_valid,
        webhook_signing_keys=signing_keys,
    )
    mock_sqs_client.send_message.assert_called_once_with(
        message_group_id=message_group_id,
        message_body=json.dumps(mocked_inventory_body_valid),
        queue_url=queue_url,
    )

