from unittest.mock import patch

import pytest
from pydantic import ValidationError

from .mocked_data import (
    mocked_inventory_body_empty_balance_after,
    mocked_inventory_body_empty_field,
    mocked_inventory_body_empty_payload,
    mocked_inventory_body_invalid_uuid,
    mocked_inventory_body_valid,
    to_sqs_event,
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
        lambda_module.lambda_handler(
            to_sqs_event(
                {
                    "headers": {
                        "signature": "sha256=test",
                        "contentType": "application/json",
                    },
                    "body": mocked_event,
                }
            ),
            None,
        )

def test_inventory_event_uses_mocked_signing_keys(
    lambda_module,
    mock_signing_key_manager,
    mock_inventory_db_manager,
    mock_event_data_processor,
):
    signing_keys = [("test-signing-key",)]
    headers = {"signature": "sha256=test", "contentType": "application/json"}

    with (
        patch.object(
            mock_signing_key_manager, "get_signing_keys", return_value=signing_keys
        ) as get_signing_keys,
        patch.object(lambda_module, "webhook_validation") as webhook_validation,
    ):
        lambda_module.lambda_handler(
            to_sqs_event(
                {"headers": headers, "body": mocked_inventory_body_valid}
            ),
            None,
        )

    get_signing_keys.assert_called_once_with()
    webhook_validation.assert_called_once_with(
        header=headers,
        body=mocked_inventory_body_valid,
        webhook_signing_keys=signing_keys,
    )
    mock_event_data_processor.assert_called_once()
    assert (
        mock_event_data_processor.call_args.kwargs["inventory_db_manager"]
        is mock_inventory_db_manager
    )

