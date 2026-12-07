from contextlib import contextmanager


class FakeCursor:
    def __init__(self, responses=None, execute_error=None):
        self.responses = list(responses or [])
        self.execute_error = execute_error
        self.queries = []

    def execute(self, query, params=None):
        self.queries.append((query, params))
        if self.execute_error:
            raise self.execute_error

    def fetchone(self):
        return self.responses.pop(0)

    def fetchall(self):
        return self.responses.pop(0)


def fake_db(cursor):
    @contextmanager
    def get_db():
        yield cursor
    return get_db
