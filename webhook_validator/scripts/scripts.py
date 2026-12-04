
import logging

from shared.constants import SHOPS
from webhook_validator.models import WebhookCheck
from webhook_validator.utils import CredentialContext, PaypalAccessTokenManager
from webhook_validator.webhook_ensurer import WebhookSubscriptionClient

logger: logging.Logger = logging.getLogger(name=__name__)


def ensure_subscriptions() -> None:
    for shop in SHOPS:
        subscription_config: CredentialContext = CredentialContext(shop_name=shop)
        access_token_manager: PaypalAccessTokenManager = PaypalAccessTokenManager(
            shop_name=shop
        )
        subscription_client: WebhookSubscriptionClient = WebhookSubscriptionClient(
            subscription_config=subscription_config,
            access_token_manager=access_token_manager,
            shop_name=shop,
        )

        logger.info("ensure subscription for shop '%a'", shop)
        subscription: (
            None | WebhookCheck
        ) = subscription_client.check_subscription()
        if not subscription or subscription.status != "ACTIVE":
            if not subscription:
                logger.info("subscription is '%a' for shop '%d'", subscription, shop)
                try:
                    subscription_client.create_subscription()
                except Exception as e:
                    logger.error(
                        "Failed to create subscription for shop '%s': %s", shop, str(e)
                    )
            else:
                try:
                    subscription_client.delete_subscription()
                    subscription_client.create_subscription()
                except Exception as e:
                    logger.error(
                        "Failed to update subscription for shop '%s': %s", shop, str(e)
                    )

if __name__ == "__main__":
    ensure_subscriptions()