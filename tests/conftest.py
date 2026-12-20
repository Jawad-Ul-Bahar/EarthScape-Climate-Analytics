import pytest
from app import create_app
from app.db import close_db, get_client, set_db_name

TEST_DB_NAME = "earthscape_test_db"


@pytest.fixture(scope="session")
def app():
    set_db_name(TEST_DB_NAME)
    application = create_app({"TESTING": True})
    yield application
    get_client().drop_database(TEST_DB_NAME)
    close_db()


@pytest.fixture
def client(app):
    return app.test_client()
