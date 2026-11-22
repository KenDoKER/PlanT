"""Run the real migration in a private PostgreSQL schema for this test session."""

import os
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.schema import CreateSchema, DropSchema

from plant_core.config import database_url


@pytest.fixture(scope="session", autouse=True)
def isolated_database():
    base = make_url(database_url())
    admin = create_engine(base)
    schema = "plant_test_" + uuid4().hex
    original = os.environ.get("DATABASE_URL")
    with admin.begin() as connection:
        connection.execute(CreateSchema(schema))
    os.environ["DATABASE_URL"] = base.update_query_dict(
        {"options": f"-csearch_path={schema}"}
    ).render_as_string(hide_password=False)
    try:
        command.upgrade(Config("alembic.ini"), "head")
        yield
    finally:
        from plant_core.db import engine

        engine.dispose()
        with admin.begin() as connection:
            connection.execute(DropSchema(schema, cascade=True))
        admin.dispose()
        if original is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = original
