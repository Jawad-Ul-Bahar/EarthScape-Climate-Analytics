"""Tests for the Hadoop, satellite, scheduler and export additions.

These tests mock external tools, so they run without a Hadoop
cluster, MongoDB server or network access.
"""

import os
import sys
from datetime import datetime, timedelta, timezone
from unittest import mock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


def test_hadoop_job_command(monkeypatch):
    from config import Config
    from mapreduce import run_jobs

    monkeypatch.setattr(Config, "HADOOP_STREAMING_JAR", "/opt/hadoop/hadoop-streaming.jar")
    fake = mock.Mock(returncode=0, stdout="", stderr="")
    with mock.patch.object(run_jobs.subprocess, "run", return_value=fake) as run:
        duration = run_jobs._run_hadoop_job(
            "avg", "avg_mapper.py", "avg_reducer.py",
            "/earthscape/raw/input_test", "/earthscape/processed/results_test/avg",
        )
    assert duration >= 0
    cmd = run.call_args[0][0]
    assert cmd[1] == "jar"
    assert "/opt/hadoop/hadoop-streaming.jar" in cmd
    assert "python3 avg_mapper.py" in cmd
    assert "python3 avg_reducer.py" in cmd
    assert "/earthscape/raw/input_test" in cmd


def test_hdfs_wrapper_commands():
    from storage import hdfs

    fake = mock.Mock(returncode=0, stdout="drwxr-xr-x  - user group 0 2026-01-01 /earthscape/raw\n", stderr="")
    with mock.patch.object(hdfs, "check_hdfs"), \
            mock.patch.object(hdfs.subprocess, "run", return_value=fake) as run:
        hdfs.mkdir("/earthscape/raw")
        assert run.call_args[0][0][-3:] == ["-mkdir", "-p", "/earthscape/raw"]
        names = hdfs.list_dir("/earthscape")
        assert names == ["/earthscape/raw"]


def test_hdfs_missing_gives_clear_error(monkeypatch):
    from storage import hdfs

    monkeypatch.setenv("HDFS_BIN", "hdfs-command-that-does-not-exist")
    try:
        hdfs.check_hdfs()
        assert False, "expected HdfsError"
    except hdfs.HdfsError as exc:
        assert "hdfs command not found" in str(exc)


def test_satellite_ingestion(tmp_path):
    from PIL import Image
    from ingestion.satellite import ingest_satellite_image

    image_path = tmp_path / "karachi_2026.png"
    Image.new("RGB", (40, 30), color=(120, 80, 40)).save(image_path)
    (tmp_path / "karachi_2026.json").write_text(
        '{"city": "Karachi", "satellite": "TestSat", "captured_at": "2026-01-01"}'
    )

    record = ingest_satellite_image(
        str(image_path), save_db=False, summary_dir=str(tmp_path / "out")
    )
    assert record["width"] == 40 and record["height"] == 30
    assert record["city"] == "Karachi"
    assert record["bands"] == ["R", "G", "B"]
    assert record["band_statistics"][0]["mean"] == 120.0
    assert os.path.exists(record["summary_file"])


def test_scheduler_due_jobs():
    from scripts.scheduler import due_jobs

    now = datetime(2026, 1, 10, tzinfo=timezone.utc)
    assert due_jobs(now, None, None) == ["backup", "retrain"]
    assert due_jobs(now, now - timedelta(hours=1), now - timedelta(days=1)) == []
    assert due_jobs(now, now - timedelta(days=2), now - timedelta(days=1)) == ["backup"]
    assert due_jobs(now, now, now - timedelta(days=8)) == ["retrain"]


def test_tableau_export_from_backup(tmp_path):
    from scripts.export_tableau import export_all

    results = export_all(str(tmp_path))
    assert results["climate_monthly"] > 0
    assert results["extreme_events"] > 0
    assert results["ml_forecast"] > 0
    header = (tmp_path / "climate_monthly.csv").read_text().splitlines()[0]
    assert "city" in header and "temp_mean" in header


def test_restore_can_keep_setup_admin(tmp_path):
    """First-time setup: loading backup data must not replace the admin
    account created during setup, or the chosen login stops working."""
    from scripts import restore

    (tmp_path / "users.json").write_text('[{"email": "old@example.com"}]')
    (tmp_path / "climate_monthly.json").write_text('[{"city": "Karachi"}]')

    class FakeCollection:
        def __init__(self):
            self.docs = [{"email": "admin@earthscape.org"}]

        def options(self):
            return {}

        def delete_many(self, _query):
            self.docs = []

        def insert_many(self, docs):
            self.docs.extend(docs)

    class FakeDb(dict):
        def __getitem__(self, name):
            return self.setdefault(name, FakeCollection())

    fake_db = FakeDb()
    fake_client = {"earthscape_db": fake_db}
    with mock.patch.object(restore, "get_client", return_value=fake_client):
        restore.restore_backup(
            str(tmp_path), "earthscape_db", force=True,
            skip_collections=("users", "login_attempts"),
        )

    assert fake_db["users"].docs == [{"email": "admin@earthscape.org"}]
    assert fake_db["climate_monthly"].docs == [{"city": "Karachi"}]
