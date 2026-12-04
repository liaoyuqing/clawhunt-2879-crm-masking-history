"""Fixtures: real database schema, isolated rows per test, one app client."""

from __future__ import annotations

import os
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.orm import sessionmaker

from app import config
from app.main import build_engine, create_app
from app.models import Contact, CrmChangeLog, Base
from tests.support import (
    ACTOR_ID,
    DEFAULT_CONTACT,
    READ_PERMISSION,
    TEST_HMAC_KEY,
)


@pytest.fixture(scope="session")
def database_url(tmp_path_factory) -> str:
    external = os.environ.get("TEST_DATABASE_URL")
    if external:
        return external
    path = tmp_path_factory.mktemp("db") / "crm_history_test.db"
    return "sqlite+pysqlite:///" + path.as_posix()


@pytest.fixture(scope="session")
def engine(database_url):
    engine = build_engine(database_url)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture()
def session(engine):
    with engine.begin() as connection:
        connection.execute(delete(CrmChangeLog))
        connection.execute(delete(Contact))
    factory = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    instance = factory()
    config.set_history_key(TEST_HMAC_KEY)
    try:
        yield instance
    finally:
        instance.rollback()
        instance.close()
        config.set_history_key(TEST_HMAC_KEY)


@pytest.fixture()
def settings(database_url):
    return config.Settings(
        history_key=TEST_HMAC_KEY.encode("utf-8"), database_url=database_url
    )


@pytest.fixture()
def client(settings):
    application = create_app(settings)
    with TestClient(application, raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture()
def auth_headers() -> dict:
    return {
        "X-Actor-Id": ACTOR_ID,
        "X-Actor-Permissions": READ_PERMISSION,
        "X-Org-Id": str(uuid.UUID("11111111-1111-1111-1111-111111111111")),
    }


@pytest.fixture()
def make_contact(session):
    def _make(**overrides):
        values = dict(DEFAULT_CONTACT)
        values.update(overrides)
        contact = Contact(
            id=values.pop("id", uuid.uuid4()),
            org_id=values.get("org_id"),
            site_id=None,
            company_id=values.get("company_id"),
            name=values.get("name"),
            title=values.get("title"),
            mobile=values.get("mobile"),
            email=values.get("email"),
            member_identity=values.get("member_identity"),
            wechat_bind_status=values.get("wechat_bind_status"),
            wechat_unionid=values.get("wechat_unionid"),
            is_primary=bool(values.get("is_primary", False)),
        )
        session.add(contact)
        session.flush()
        session.commit()
        return contact

    return _make
