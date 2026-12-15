
import os
from collections.abc import Callable
from typing import Any

from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database as MongoDatabase


class Database:
    """Manages the TamoSearch MongoDB connection."""

    def __init__(
        self,
        uri: str,
        database_name: str,
        server_selection_timeout_ms: int = 5000,
        connect_timeout_ms: int = 5000,
        max_pool_size: int = 20,
        min_pool_size: int = 0,
        client_factory: Callable[..., Any] | None = None,
    ) -> None:
        if not isinstance(uri, str) or not uri.strip():
            raise ValueError("MongoDB URI cannot be empty.")

        if not uri.startswith(("mongodb://", "mongodb+srv://")):
            raise ValueError("Invalid MongoDB connection URI.")

        if not isinstance(database_name, str) or not database_name.strip():
            raise ValueError("Database name cannot be empty.")

        self._validate_positive_integer(
            server_selection_timeout_ms,
            "server_selection_timeout_ms",
        )
        self._validate_positive_integer(
            connect_timeout_ms,
            "connect_timeout_ms",
        )
        self._validate_positive_integer(max_pool_size, "max_pool_size")

        if (
            isinstance(min_pool_size, bool)
            or not isinstance(min_pool_size, int)
            or min_pool_size < 0
        ):
            raise ValueError("min_pool_size must be a non-negative integer.")

        if min_pool_size > max_pool_size:
            raise ValueError("min_pool_size cannot exceed max_pool_size.")

        factory = client_factory or MongoClient

        self.database_name = database_name.strip()
        self._client = factory(
            uri,
            appname="TamoSearch",
            serverSelectionTimeoutMS=server_selection_timeout_ms,
            connectTimeoutMS=connect_timeout_ms,
            maxPoolSize=max_pool_size,
            minPoolSize=min_pool_size,
        )
        self._database: MongoDatabase = self._client[self.database_name]
        self._closed = False

    @staticmethod
    def _validate_positive_integer(value: int, name: str) -> None:
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ValueError(f"{name} must be a positive integer.")

    @classmethod
    def from_env(cls) -> "Database":
        """Create a database manager using environment variables."""

        load_dotenv()

        uri = os.getenv("MONGODB_URI")
        database_name = os.getenv("MONGODB_DATABASE")

        if not uri:
            raise ValueError("MONGODB_URI is missing from the environment.")

        if not database_name:
            raise ValueError(
                "MONGODB_DATABASE is missing from the environment."
            )

        return cls(
            uri=uri,
            database_name=database_name,
        )

    def connect(self) -> None:
        """Verify that MongoDB is reachable."""

        if self._closed:
            raise RuntimeError("Database connection has been closed.")

        self._client.admin.command("ping")

    def get_database(self) -> MongoDatabase:
        """Return the configured MongoDB database."""

        if self._closed:
            raise RuntimeError("Database connection has been closed.")

        return self._database

    def get_collection(self, name: str) -> Collection[Any]:
        """Return a collection from the configured database."""

        if self._closed:
            raise RuntimeError("Database connection has been closed.")

        if not isinstance(name, str) or not name.strip():
            raise ValueError("Collection name cannot be empty.")

        return self._database[name.strip()]

    def close(self) -> None:
        """Close the MongoDB client."""

        if not self._closed:
            self._client.close()
            self._closed = True

    def __enter__(self) -> "Database":
        self.connect()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: Any,
    ) -> None:
        self.close()
