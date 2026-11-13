
"""
MarketSignal: Local FastAPI Snowflake connection.

Uses existing credentials and encrypted private key
stored outside the Git repository.
"""

import os
from pathlib import Path

import snowflake.connector
from dotenv import dotenv_values


def get_connection():
    home = Path.home()

    env_file = home / ".marketsignal" / "airflow.env"
    key_file = home / ".dbt" / "keys" / "marketsignal_dbt.p8"

    if not env_file.is_file():
        raise FileNotFoundError(
            "MarketSignal credentials file was not found."
        )

    if not key_file.is_file():
        raise FileNotFoundError(
            "Snowflake private key file was not found."
        )

    config = dotenv_values(env_file)

    account = (
        os.getenv("SNOWFLAKE_ACCOUNT")
        or config.get("SNOWFLAKE_ACCOUNT")
    )

    passphrase = (
        os.getenv("DBT_PRIVATE_KEY_PASSPHRASE")
        or config.get("DBT_PRIVATE_KEY_PASSPHRASE")
    )

    if not account or not passphrase:
        raise RuntimeError(
            "Missing Snowflake account or key passphrase."
        )

    return snowflake.connector.connect(
        account=account,
        user="MARKETSIGNAL_DBT_SVC",
        role="MARKETSIGNAL_DBT_ROLE",
        warehouse="MARKETSIGNAL_WH",
        database="MARKETSIGNAL",
        schema="GOLD",
        authenticator="SNOWFLAKE_JWT",
        private_key_file=str(key_file),
        private_key_file_pwd=passphrase,
        login_timeout=30,
    )
