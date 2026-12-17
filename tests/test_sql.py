import configparser
import py_compile
from pathlib import Path

import pytest

from redshift_dwh import sql_queries as q
from redshift_dwh.config import Settings

ROOT = Path(__file__).resolve().parents[1]


def test_module_imports_without_any_config_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # no dwh.cfg here; import must not read one
    import importlib

    importlib.reload(q)


def test_every_table_is_dropped_and_created():
    assert len(q.create_table_queries) == len(q.drop_table_queries) == 7


def test_fact_is_loaded_after_dimensions():
    assert q.insert_table_queries[-1] == q.songplay_table_insert


def test_inserts_are_guarded_against_duplicates():
    for stmt in (q.user_table_insert, q.song_table_insert, q.artist_table_insert, q.time_table_insert):
        assert "NOT IN" in stmt


def test_small_dimensions_use_diststyle_all():
    for ddl in (q.user_table_create, q.artist_table_create, q.time_table_create):
        assert "DISTSTYLE ALL" in ddl


def test_copy_queries_use_iam_role_and_never_keys(monkeypatch):
    cfg = configparser.ConfigParser()
    cfg.read(ROOT / "dwh.cfg.example")
    monkeypatch.setenv("DWH_DB_PASSWORD", "x")
    s = Settings.load(ROOT / "dwh.cfg.example")
    for stmt in q.copy_table_queries(s):
        assert "IAM_ROLE" in stmt and "ACCESS_KEY" not in stmt.upper()


def test_settings_require_password_from_environment(monkeypatch):
    monkeypatch.delenv("DWH_DB_PASSWORD", raising=False)
    with pytest.raises(KeyError):
        Settings.load(ROOT / "dwh.cfg.example")


def test_iac_script_compiles_and_has_no_embedded_credentials():
    path = ROOT / "src" / "redshift_dwh" / "iac.py"
    py_compile.compile(str(path), doraise=True)
    text = path.read_text(encoding="utf-8")
    assert "aws_access_key_id" not in text and "get('AWS'" not in text
