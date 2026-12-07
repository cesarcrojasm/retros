import pytest

import app.db.database as database_module


class FakeCursor:
    def close(self):
        pass


class FakeConnection:
    closed = 0

    def __init__(self):
        self.commits = 0
        self.rollbacks = 0

    def cursor(self, **_kwargs):
        return FakeCursor()

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1


class FakePool:
    def __init__(self):
        self.connection = FakeConnection()
        self.returned = []

    def getconn(self):
        return self.connection

    def putconn(self, connection, close=False):
        self.returned.append((connection, close))


def test_get_db_reuses_and_returns_a_pooled_connection(monkeypatch):
    pool = FakePool()
    monkeypatch.setattr(database_module, "_connection_pool", pool)

    with database_module.get_db() as cursor:
        assert isinstance(cursor, FakeCursor)

    assert pool.connection.commits == 1
    assert pool.connection.rollbacks == 0
    assert pool.returned == [(pool.connection, False)]


def test_get_db_rolls_back_and_returns_connection_on_error(monkeypatch):
    pool = FakePool()
    monkeypatch.setattr(database_module, "_connection_pool", pool)

    with pytest.raises(ValueError, match="query failed"):
        with database_module.get_db():
            raise ValueError("query failed")

    assert pool.connection.commits == 0
    assert pool.connection.rollbacks == 1
    assert pool.returned == [(pool.connection, False)]
