import os
from dotenv import load_dotenv
from sqlalchemy import Engine,create_engine
import aurora_dsql_psycopg as dsql
from app.constants import AURORA_DSQL_USER
load_dotenv()

DSQL_DB_CLUSTER = os.environ['DSQL_DB_CLUSTER']
AURORA_DSQL_USER = os.environ['AURORA_DSQL_USER']


def create_dsql_engine() -> Engine:
    return create_engine(
        "postgresql+psycopg://",
        creator=lambda: dsql.connect(
            host=DSQL_DB_CLUSTER,
            user=AURORA_DSQL_USER,
            autocommit=True),
        isolation_level="AUTOCOMMIT",
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=0,
        pool_recycle=3300,  # Recycle before DSQL's 1-hour limit
    )
