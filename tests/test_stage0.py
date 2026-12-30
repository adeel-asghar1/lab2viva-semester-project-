"""Tests for Lab2Viva foundation (Stage 0)."""

import os
import tempfile

import pytest

from lab2viva.config import get_settings
from lab2viva.database import DB_PATH, init_db, tables_exist, get_connection


@pytest.fixture
def tmp_db_path():
    with tempfile.TemporaryDirectory() as tmp:
        yield os.path.join(tmp, "test.db")


def test_database_initializes(tmp_db_path):
    init_db(tmp_db_path)
    assert os.path.exists(tmp_db_path)


def test_expected_tables_exist(tmp_db_path):
    init_db(tmp_db_path)
    conn = get_connection(tmp_db_path)
    try:
        assert tables_exist(conn) is True
    finally:
        conn.close()


def test_foreign_key_enforcement(tmp_db_path):
    init_db(tmp_db_path)
    conn = get_connection(tmp_db_path)
    try:
        # Referencing a non-existent document should fail.
        with pytest.raises(Exception):
            conn.execute(
                "INSERT INTO chat_messages (role, content, document_id) "
                "VALUES ('user', 'hello', 99999)"
            )
            conn.commit()
    finally:
        conn.close()


def test_configuration_loads():
    settings = get_settings()
    assert "openrouter_api_key" in settings
    assert "openrouter_model" in settings
    assert "openrouter_base_url" in settings
    assert settings["openrouter_base_url"] == "https://openrouter.ai/api/v1"
