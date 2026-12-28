from datetime import datetime
import logging
from app.config import settings

logger = logging.getLogger(__name__)


class MongoStoreError(RuntimeError):
    """Raised when a configured MongoDB operation cannot be completed."""


class MongoStore:
    """MongoDB adapter with an in-memory fallback for local/demo mode."""

    def __init__(self, client=None, use_mock=None):
        self.client = None
        self.db = None
        self.use_mock = (
            False if client is not None
            else settings.mock_mode if use_mock is None
            else use_mock
        )
        self.database_configured = client is not None or not self.use_mock
        self.collections = {
            "call_transcripts": [],
            "extracted_customer_details": [],
            "agent_decision_logs": [],
        }
        if self.use_mock:
            return
        if client is not None:
            self._connect(client)
        elif settings.mongodb_uri:
            try:
                from pymongo import MongoClient
                client = MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=3000)
                self._connect(client)
            except Exception as exc:
                logger.error("MongoDB connection failed (%s)", type(exc).__name__)
                self._close_client(client)

    def _connect(self, client):
        try:
            client.admin.command("ping")
            self.client = client
            self.db = client[settings.mongodb_database]
        except Exception as exc:
            logger.error("MongoDB connection failed (%s)", type(exc).__name__)
            self._close_client(client)
            self.client = None
            self.db = None

    @staticmethod
    def _close_client(client):
        close = getattr(client, "close", None)
        if callable(close):
            close()

    def health_check(self):
        if self.db is None:
            return {
                "status": "unavailable" if self.database_configured else "mock",
                "configured": self.database_configured,
            }
        try:
            self.client.admin.command("ping")
            return {"status": "connected", "configured": True}
        except Exception as exc:
            logger.error("MongoDB health check failed (%s)", type(exc).__name__)
            return {"status": "unavailable", "configured": True,
                    "error": type(exc).__name__}

    def insert(self, collection, document):
        document = dict(document)
        document.setdefault("timestamp", datetime.now().isoformat())
        if self.db is not None:
            try:
                self.db[collection].insert_one(document)
            except Exception as exc:
                logger.warning("MongoDB insert failed for %s (%s)", collection, type(exc).__name__)
                raise MongoStoreError(f"Unable to insert a record into {collection}") from exc
        elif self.database_configured:
            raise MongoStoreError("MongoDB is configured but unavailable")
        self.collections.setdefault(collection, []).append(document)
        return document

    def find(self, collection, query=None):
        query = query or {}
        if self.db is not None:
            try:
                return [
                    {key: value for key, value in document.items() if key != "_id"}
                    for document in self.db[collection].find(query)
                ]
            except Exception as exc:
                logger.error("MongoDB retrieval failed for %s (%s)", collection, type(exc).__name__)
                raise MongoStoreError(f"Unable to retrieve records from {collection}") from exc
        elif self.database_configured:
            raise MongoStoreError("MongoDB is configured but unavailable")

        rows = self.collections.get(collection, [])
        return [
            row for row in rows
            if all(self._matches(row, key, value) for key, value in query.items())
        ]

    @staticmethod
    def _matches(document, path, expected):
        value = document
        for key in path.split("."):
            if not isinstance(value, dict) or key not in value:
                return False
            value = value[key]
        return value == expected
