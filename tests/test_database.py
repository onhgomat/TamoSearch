
import pytest

from crawler.hatc.storage.database import Database


class FakeAdmin:
    def __init__(self):
        self.commands = []

    def command(self, command):
        self.commands.append(command)
        return {"ok": 1}


class FakeMongoDatabase:
    def __init__(self, name):
        self.name = name

    def __getitem__(self, collection_name):
        return {
            "database": self.name,
            "collection": collection_name,
        }


class FakeMongoClient:
    def __init__(self, uri, **kwargs):
        self.uri = uri
        self.options = kwargs
        self.admin = FakeAdmin()
        self.closed = False
        self.databases = {}

    def __getitem__(self, name):
        if name not in self.databases:
            self.databases[name] = FakeMongoDatabase(name)

        return self.databases[name]

    def close(self):
        self.closed = True


def fake_factory_holder():
    clients = []

    def factory(uri, **kwargs):
        client = FakeMongoClient(uri, **kwargs)
        clients.append(client)
        return client

    return factory, clients


def test_database_initializes_client():
    factory, clients = fake_factory_holder()

    db = Database(
        uri="mongodb://localhost:27017",
        database_name="tamosearch",
        client_factory=factory,
    )

    assert db.database_name == "tamosearch"
    assert len(clients) == 1
    assert clients[0].options["appname"] == "TamoSearch"


def test_connect_sends_ping():
    factory, clients = fake_factory_holder()

    db = Database(
        "mongodb://localhost:27017",
        "tamosearch",
        client_factory=factory,
    )

    db.connect()

    assert clients[0].admin.commands == ["ping"]


def test_get_database_returns_configured_database():
    factory, _ = fake_factory_holder()

    db = Database(
        "mongodb://localhost:27017",
        "tamosearch",
        client_factory=factory,
    )

    assert db.get_database().name == "tamosearch"


def test_get_collection_returns_requested_collection():
    factory, _ = fake_factory_holder()

    db = Database(
        "mongodb://localhost:27017",
        "tamosearch",
        client_factory=factory,
    )

    collection = db.get_collection("crawled_pages")

    assert collection == {
        "database": "tamosearch",
        "collection": "crawled_pages",
    }


def test_close_closes_client():
    factory, clients = fake_factory_holder()

    db = Database(
        "mongodb://localhost:27017",
        "tamosearch",
        client_factory=factory,
    )

    db.close()

    assert clients[0].closed is True


def test_close_is_safe_to_call_multiple_times():
    factory, clients = fake_factory_holder()

    db = Database(
        "mongodb://localhost:27017",
        "tamosearch",
        client_factory=factory,
    )

    db.close()
    db.close()

    assert clients[0].closed is True


def test_operations_fail_after_close():
    factory, _ = fake_factory_holder()

    db = Database(
        "mongodb://localhost:27017",
        "tamosearch",
        client_factory=factory,
    )

    db.close()

    with pytest.raises(RuntimeError):
        db.connect()

    with pytest.raises(RuntimeError):
        db.get_database()

    with pytest.raises(RuntimeError):
        db.get_collection("crawled_pages")


def test_context_manager_connects_and_closes():
    factory, clients = fake_factory_holder()

    with Database(
        "mongodb://localhost:27017",
        "tamosearch",
        client_factory=factory,
    ) as db:
        assert db.database_name == "tamosearch"
        assert clients[0].admin.commands == ["ping"]

    assert clients[0].closed is True


def test_from_env_creates_database(monkeypatch):
    factory, _ = fake_factory_holder()

    monkeypatch.setenv(
        "MONGODB_URI",
        "mongodb://localhost:27017",
    )
    monkeypatch.setenv(
        "MONGODB_DATABASE",
        "tamosearch",
    )

    monkeypatch.setattr(
        "crawler.hatc.storage.database.MongoClient",
        factory,
    )

    db = Database.from_env()

    assert db.database_name == "tamosearch"


@pytest.mark.parametrize(
    "uri",
    ["", "invalid://localhost", None],
)
def test_database_rejects_invalid_uri(uri):
    with pytest.raises(ValueError):
        Database(uri, "tamosearch")


@pytest.mark.parametrize(
    "database_name",
    ["", "   ", None],
)
def test_database_rejects_invalid_database_name(database_name):
    with pytest.raises(ValueError):
        Database(
            "mongodb://localhost:27017",
            database_name,
        )


@pytest.mark.parametrize(
    "timeout",
    [0, -1, True, 1.5, "5000"],
)
def test_database_rejects_invalid_server_selection_timeout(timeout):
    with pytest.raises(ValueError):
        Database(
            "mongodb://localhost:27017",
            "tamosearch",
            server_selection_timeout_ms=timeout,
        )


@pytest.mark.parametrize(
    "pool_size",
    [0, -1, True, 1.5],
)
def test_database_rejects_invalid_pool_size(pool_size):
    with pytest.raises(ValueError):
        Database(
            "mongodb://localhost:27017",
            "tamosearch",
            max_pool_size=pool_size,
        )


def test_database_rejects_minimum_pool_larger_than_maximum():
    with pytest.raises(ValueError):
        Database(
            "mongodb://localhost:27017",
            "tamosearch",
            max_pool_size=5,
            min_pool_size=6,
        )


@pytest.mark.parametrize(
    "collection_name",
    ["", "   ", None],
)
def test_database_rejects_invalid_collection_name(collection_name):
    factory, _ = fake_factory_holder()

    db = Database(
        "mongodb://localhost:27017",
        "tamosearch",
        client_factory=factory,
    )

    with pytest.raises(ValueError):
        db.get_collection(collection_name)
