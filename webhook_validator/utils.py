from dataclasses import dataclass, field
from datetime import datetime, timedelta
import hashlib
import hmac
import json
import logging
import os
from typing import Union

import httpx
# pylint:disable=import-error
import pytz

from pydantic import TypeAdapter
from shared.constants import (
    ACCESS_KEY_EXPIRES_DATE,
    PAYPAL_AUTH_URL,
    PAYPAL_GRANT_TYPE,
    PAYPAL_HEADERS,
    SHOP_SUBSCRIPTION_EVENTS,
    UTC_TIMEZONE_NAME,
    WEBHOOK_NAME,
)
from shared.inventory_models import InventoryBalanceUpdateValidator

from models import AccessToken, WebhookSubscription

logger: logging.Logger = logging.getLogger(name=__name__)


def webhook_validation(
    header: dict, body: dict, webhook_signing_keys: list[tuple[str]] | None
) -> None:
    received_signature: str | None = header.get("x-izettle-signature")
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


@dataclass
class PaypalAccessTokenManager:
    shop_name: str
    _access_key: str | None = None
    _access_token_dict: dict[str, str] = field(default_factory=dict)

    @property
    def access_key(self) -> str:
        if not self._access_key:
            raise ValueError("access_key is empty")
        return self._access_key

    @access_key.setter
    def access_key(self, access_key:str):
        self._access_key = access_key

    def _expired_or_empty(self, current_date: datetime):
        expires_date: str | None = self._access_token_dict.get(ACCESS_KEY_EXPIRES_DATE)
        if not expires_date:
            return True
        date_object: datetime = datetime.strptime(expires_date, "%Y-%m-%d %H:%M:%S")
        return date_object <= current_date


    def get_access_key(self) -> str:
        date: datetime = datetime.now()

        if self._expired_or_empty(current_date=date):
            headers: dict[str, str] = {"Content-Type": PAYPAL_HEADERS}
            url: str = PAYPAL_AUTH_URL

            data: dict[str, str] = {
                "grant_type": PAYPAL_GRANT_TYPE,
                "client_id": os.environ[f"{self.shop_name.upper()}_CLIENT_ID"],
                "assertion": os.environ[f"{self.shop_name.upper()}_KEY"],
            }

            with httpx.Client() as client:
                response: httpx.Response = client.post(
                    url=url,
                    data=data,
                    headers=headers,
                    timeout=15,
                )
            response.raise_for_status()

            formatted_data = response.json()

            validated_access_key: AccessToken = AccessToken.model_validate(formatted_data)

            self._access_token_dict[ACCESS_KEY_EXPIRES_DATE] = str(
                datetime.now() + timedelta(seconds=validated_access_key.expires_in)
            )

            self._access_token_dict["access_key"] = validated_access_key.access_token
        return self._access_token_dict["access_key"]



def any_to_utc(date: datetime) -> datetime:
    """convert any timezone datetime to utc"""
    utc: datetime = date.astimezone(pytz.timezone(UTC_TIMEZONE_NAME))
    return utc


@dataclass
class CredentialContext:
    shop_name: str
    mail: str = os.environ["MAIL"]
    events: list[str] = field(default_factory=list[str])
    subscription_uuid: str = field(init=False)
    destination_url: str = field(init=False)

    def __post_init__(self):
        self.subscription_uuid: str = os.environ[
            f"{self.shop_name.upper()}_SUBSCRIPTION_UUID"
        ]
        self.destination_url: str = (
            os.environ["DESTINATION_URL"] + "/" + WEBHOOK_NAME
        )
        self.events = SHOP_SUBSCRIPTION_EVENTS
