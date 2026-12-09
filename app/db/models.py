import datetime
import uuid

from sqlalchemy import DateTime, Integer, String, Uuid
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from app.constants import (
    INVENTORY_DB_TABLE_NAME,
    SIGNING_KEY_TABLE_NAME,
    PAYPAL_MESSAGE_ID_LOG_TABLE_NAME)


class Base(DeclarativeBase):
    pass


def utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


class InventoryBalanceUpdateModel(Base):
    __tablename__ = INVENTORY_DB_TABLE_NAME

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    timestamp: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True, nullable=False)
    organization_uuid: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    product_uuid: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    variant_uuid: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    before: Mapped[int] = mapped_column(Integer, nullable=False)
    after: Mapped[int] = mapped_column(Integer, nullable=False)

    def __repr__(self) -> str:
        return (
            f"<InventoryBalanceUpdateModel(id={self.id}, "
            f"timestamp={self.timestamp}, before={self.before}, after={self.after})>"
        )


class PaypalPosSigningKey(Base):
    __tablename__ = SIGNING_KEY_TABLE_NAME

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    shop_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    signing_key: Mapped[str] = mapped_column(String, nullable=False)
    updated: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True, nullable=False)

    def __repr__(self) -> str:
        return (
            f"<PaypalPosSigningKey(id={self.id}, shop_id={self.shop_id}, "
            f"updated={self.updated})>"
        )


class PaypalMessageIdLog(Base):
    __tablename__ = PAYPAL_MESSAGE_ID_LOG_TABLE_NAME

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    message_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), unique=True, index=True, nullable=False)