from datetime import datetime, timedelta

from shared.constants import ACCESS_KEY_EXPIRES_DATE
from webhook_validator.utils import PaypalAccessTokenManager


def test_get_access_key_reuses_unexpired_token_with_fractional_expiry() -> None:
    manager = PaypalAccessTokenManager(
        shop_name="dala",
        _access_token_dict={
            ACCESS_KEY_EXPIRES_DATE: str(datetime.now() + timedelta(minutes=1)),
            "access_key": "cached-token",
        },
    )

    assert manager.get_access_key() == "cached-token"
