import sqlite3

import pytest

from src.web.database import MIGRATIONS, Database

EXTRA = "ALTER TABLE sets ADD COLUMN genre TEXT; CREATE TABLE notes (id INTEGER PRIMARY KEY)"


def schema(database):
    tables = [row["name"] for row in database.query("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
    columns = {table: [tuple(row) for row in database.query(f"PRAGMA table_info({table})")] for table in tables}
    return columns, database.query_one("PRAGMA user_version")[0]


def test_new_and_updated_databases_are_equal(tmp_path):
    old = Database(tmp_path / "old.sqlite3")
    with old.transaction() as connection:
        connection.execute("""INSERT INTO sets (platform, external_id, url, title, channel, duration, created_at,
                                                search_text) VALUES ('youtube', '1', 'u', 't', 'c', 1, 'x', 's')""")
    old.close()

    updated = Database(tmp_path / "old.sqlite3", (*MIGRATIONS, EXTRA))
    new = Database(tmp_path / "new.sqlite3", (*MIGRATIONS, EXTRA))
    assert schema(updated) == schema(new)
    assert schema(new)[1] == len(MIGRATIONS) + 1
    assert updated.query_one("SELECT title FROM sets")["title"] == "t"


def test_opening_again_changes_nothing(tmp_path):
    first = Database(tmp_path / "a.sqlite3")
    before = schema(first)
    first.close()
    assert schema(Database(tmp_path / "a.sqlite3")) == before


def test_a_failed_migration_leaves_the_previous_version(tmp_path):
    path = tmp_path / "a.sqlite3"
    Database(path).close()
    with pytest.raises(sqlite3.Error):
        Database(path, (*MIGRATIONS, "CREATE TABLE notes (id INTEGER); ESTO NO ES SQL"))
    columns, version = schema(Database(path))
    assert "notes" not in columns
    assert version == len(MIGRATIONS)


def test_database_from_a_newer_version(tmp_path):
    path = tmp_path / "a.sqlite3"
    Database(path, (*MIGRATIONS, EXTRA)).close()
    with pytest.raises(RuntimeError, match="más nueva"):
        Database(path)


def test_a_transaction_is_all_or_nothing(tmp_path):
    database = Database(tmp_path / "a.sqlite3")
    with pytest.raises(ZeroDivisionError):
        with database.transaction() as connection:
            connection.execute("""INSERT INTO sets (platform, external_id, url, title, channel, duration, created_at,
                                                    search_text) VALUES ('youtube', '1', 'u', 't', 'c', 1, 'x', 's')""")
            1 / 0
    assert database.query("SELECT * FROM sets") == []


@pytest.mark.parametrize("version", range(1, len(MIGRATIONS)))
def test_updating_an_older_version_keeps_its_data(tmp_path, version):
    old = Database(tmp_path / "a.sqlite3", MIGRATIONS[:version])
    with old.transaction() as connection:
        connection.execute("""INSERT INTO sets (platform, external_id, url, title, channel, duration, created_at,
                                                search_text) VALUES ('youtube', '1', 'u', 't', 'c', 1, 'x', 's')""")
        connection.execute("""INSERT INTO entries (set_id, kind, position, end_position, title, search_text)
                              VALUES (1, 'track', 0, 1, 'Mía', 'mia')""")
    old.close()
    updated = Database(tmp_path / "a.sqlite3")
    assert tuple(updated.query_one("SELECT title, description FROM sets")) == ("t", None)
    entry = updated.query_one("SELECT title, list_status, library_path, analyzed FROM entries")
    assert tuple(entry) == ("Mía", None, None, 1)
