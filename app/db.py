from pymongo import MongoClient
from config import Config

_client = None
_db_name_override = None


def get_client():
    global _client
    if _client is None:
        _client = MongoClient(Config.MONGO_URI, serverSelectionTimeoutMS=15000)
    return _client


def set_db_name(name):
    global _db_name_override
    _db_name_override = name


def get_db():
    name = _db_name_override or Config.MONGO_DB_NAME
    return get_client()[name]


def col(name):
    return get_db()[name]


def close_db():
    global _client
    if _client is not None:
        _client.close()
        _client = None
