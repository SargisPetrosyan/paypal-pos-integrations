from dotenv import load_dotenv
from sqlalchemy import Engine

from app.db.manager import InventoryDBManager, SigningKeyDBManager
from app.db.config import create_dsql_engine
from app.models import WebhookSubscription
from app.utils import (
    validate_subscription_event, 
    webhook_validation, 
    event_adapter,
    SQSRecord)
from app.inventory_models import InventoryBalanceUpdateValidator
from app.event_data_processor import event_data_processor



load_dotenv()
dsql_engine: Engine = create_dsql_engine()
inventory_db_manager = InventoryDBManager(engine=dsql_engine)
signing_key_manager = SigningKeyDBManager(engine=dsql_engine)

def lambda_handler(event, context):  # type: ignore
    SQS_message = SQSRecord(event=event)
    header:dict = SQS_message.headers
    body: dict = SQS_message.body
    event: WebhookSubscription | InventoryBalanceUpdateValidator = (
        event_adapter.validate_python(body)
    )
    if isinstance(event, WebhookSubscription):
        if event.status != "ACTIVE":
            raise ValueError("Webhook subscription is not active")
        if not validate_subscription_event(event=event):
            raise ValueError("Invalid webhook subscription UUID")
        signing_key_manager.store_signing_keys(subscription=event)
        return {
            "statusCode": 200,
            "body": "Webhook subscription event received successfully",
        }
    webhook_signing_keys: list[tuple[str]] = signing_key_manager.get_signing_keys()
    webhook_validation(header=header, body=body, webhook_signing_keys=webhook_signing_keys)
    event_data_processor(event=event, inventory_db_manager=inventory_db_manager)
