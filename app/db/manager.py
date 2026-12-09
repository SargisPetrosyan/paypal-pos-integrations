from collections.abc import Sequence

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.db.models import InventoryBalanceUpdateModel, PaypalPosSigningKey
from app.models import WebhookSubscription


class InventoryDBManager:
    def __init__(self,engine: Engine) -> None:
        self.engine: Engine = engine

    def store_inventory_items(
        self,
        items: Sequence[InventoryBalanceUpdateModel],
    ) -> None:
        with Session(self.engine) as session:
            session.add_all(items)
            session.commit()


class SigningKeyDBManager:
    def __init__(self,engine: Engine) -> None:
        self.engine: Engine = engine

    def get_signing_keys(self) -> list[tuple[str]]:
        with Session(self.engine) as session:
            signing_keys: Sequence[str] = session.scalars(select(PaypalPosSigningKey.signing_key)).all()
            return [(signing_key,) for signing_key in signing_keys]
 
    def store_signing_keys(self, subscription: WebhookSubscription) -> None:
        with Session(self.engine) as session:
            signing_key: PaypalPosSigningKey | None = session.scalar(
                statement=select(PaypalPosSigningKey).where(
                    PaypalPosSigningKey.shop_id == subscription.uuid
                )
            )

            if signing_key is None:
                signing_key = PaypalPosSigningKey(
                    shop_id=subscription.uuid,
                    signing_key=subscription.signing_key,
                    updated=subscription.updated,
                )
                session.add(instance=signing_key)
            else:
                signing_key.signing_key = subscription.signing_key
                signing_key.updated = subscription.updated

            session.commit()
