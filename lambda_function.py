from dotenv import load_dotenv
from sqlalchemy import Engine

from app.db.manager import InventoryDBManager, SigningKeyDBManager
from app.db.config import create_dsql_engine
from app.models import WebhookSubscription
from app.utils import (
    webhook_validation, 
    event_adapter,
    subscription_processor,
    SQSRecord,
    SQSEvent,
)
from app.inventory_models import InventoryBalanceUpdateValidator
from app.event_data_processor import event_data_processor



load_dotenv()
dsql_engine: Engine = create_dsql_engine()
inventory_db_manager = InventoryDBManager(engine=dsql_engine)
signing_key_manager = SigningKeyDBManager(engine=dsql_engine)

def lambda_handler(event: SQSEvent, context):
    SQS_message = SQSRecord(event=event)
    header: dict = SQS_message.headers
    body: dict = SQS_message.body
    webhook_event: WebhookSubscription | InventoryBalanceUpdateValidator = (
        event_adapter.validate_python(body)
    )
    if isinstance(webhook_event, WebhookSubscription):
        return subscription_processor(event=webhook_event, signing_key_manager=signing_key_manager)
    webhook_signing_keys: list[tuple[str]] = signing_key_manager.get_signing_keys()
    webhook_validation(header=header, body=body, webhook_signing_keys=webhook_signing_keys)
    event_data_processor(event=webhook_event, inventory_db_manager=inventory_db_manager)
