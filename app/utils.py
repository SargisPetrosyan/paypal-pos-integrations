from dataclasses import dataclass
import hmac
import json
import logging
import hashlib
from typing import TypedDict, Union
from datetime import datetime
import os

from pydantic import TypeAdapter
import pytz
from app.constants import UTC_TIMEZONE_NAME
from app.db.models import InventoryBalanceUpdateModel
from app.inventory_models import InventoryBalanceUpdateValidator, Payload
from app.db.manager import SigningKeyDBManager


from app.models import WebhookSubscription

logger: logging.Logger = logging.getLogger(name=__name__)


def webhook_validation(
    header: dict, body: dict, webhook_signing_keys: list[tuple[str]] | None
) -> None:
    received_signature: str | None = header.get("signature")
    if not webhook_signing_keys:
        raise PermissionError("No signing keys found for validation")
    if not received_signature:
        raise ValueError("Missing webhook signature")

    signature: str = received_signature.removeprefix("sha256=")
    raw_body: bytes = json.dumps(body).encode("utf-8")
    validated: bool = False
    for Key_data in webhook_signing_keys[0]:
        expected_signature: str = hmac.new(
            key=Key_data.encode(encoding="utf-8"),
            msg=raw_body,
            digestmod=hashlib.sha256,
        ).hexdigest()
        if hmac.compare_digest(expected_signature, signature):
            validated = True
            break
    if not validated:
        raise PermissionError("Invalid webhook permission: signature mismatch")


AnyLambdaEvent = Union[WebhookSubscription, InventoryBalanceUpdateValidator]
event_adapter: TypeAdapter[WebhookSubscription | InventoryBalanceUpdateValidator] = (
    TypeAdapter(AnyLambdaEvent)
)


class SQSMessageEnvelope(TypedDict):
    headers: dict[str, str]
    body: dict[str, object]


class SQSMessageRecord(TypedDict):
    body: str


class SQSEvent(TypedDict):
    Records: list[SQSMessageRecord]


def any_to_utc(date: datetime) -> datetime:
    """convert any timezone datetime to utc"""
    utc: datetime = date.astimezone(pytz.timezone(UTC_TIMEZONE_NAME))
    return utc

@dataclass
class InventoryBalanceUpdateRecordBuilder:
    inventory_balance_update: InventoryBalanceUpdateValidator

    def build_records_for_db(self) -> list[InventoryBalanceUpdateModel]:
        list_of_updates: list[InventoryBalanceUpdateModel] = []
        for id_, _, in enumerate(self.inventory_balance_update.payload.balance_before):
            payload: Payload = self.inventory_balance_update.payload
            local_timezone: datetime = any_to_utc(date=payload.updated.timestamp)

            inventory_balance:InventoryBalanceUpdateModel = InventoryBalanceUpdateModel(
                timestamp=local_timezone,
                organization_uuid=payload.organization_uuid,
                product_uuid=payload.balance_before[id_].product_uuid,
                variant_uuid=payload.balance_before[id_].variant_uuid,
                before=payload.balance_before[id_].balance,
                after=payload.balance_after[id_].balance,
            )

            list_of_updates.append(inventory_balance)
        return list_of_updates

def validate_subscription_event(event: WebhookSubscription) -> bool:
    dala_subscription_uuid: str = os.environ.get("DALA_SUBSCRIPTION_UUID", "")
    art_subscription_uuid: str = os.environ.get("ART_SUBSCRIPTION_UUID", "")
    cafe_subscription_uuid: str = os.environ.get("CAFE_SUBSCRIPTION_UUID", "")
    list_of_subscription_uuids: list[str] = [
        dala_subscription_uuid,
        art_subscription_uuid,
        cafe_subscription_uuid,
    ]
    for i in list_of_subscription_uuids:
        if i == str(event.uuid):
            return True
    return False


class SQSRecord:
    def __init__(self, event: SQSEvent) -> None:
        self.record = event["Records"]
        parsed_record: SQSMessageEnvelope = json.loads(self.record[0]["body"])
        self.headers: dict = parsed_record.get("headers", {})
        self.body: dict = parsed_record.get("body", {})

def subscription_processor(event: WebhookSubscription, signing_key_manager: SigningKeyDBManager) -> dict:
    if event.status != "ACTIVE":
        raise ValueError("Webhook subscription is not active")
    if not validate_subscription_event(event=event):
        raise ValueError("Invalid webhook subscription UUID")
    signing_key_manager.store_signing_keys(subscription=event)
    return {
        "statusCode": 200,
        "body": "Webhook subscription event received successfully",
    }
