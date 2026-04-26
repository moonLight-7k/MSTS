import logging

from msts.utils.logger import DataLogger, setup_logging


def test_setup_logging_clears_handlers():
    root = logging.getLogger("msts")
    root.handlers.clear()
    setup_logging()
    assert len(root.handlers) == 1
    setup_logging()
    assert len(root.handlers) == 1


def test_csv_header_not_duplicated(tmp_path):
    csv_path = tmp_path / "decisions.csv"
    csv_path.write_text("")
    dl = DataLogger(log_dir=str(tmp_path), sqlite_enabled=False, csv_enabled=True)
    dl.initialize()
    dl.shutdown()
    content = csv_path.read_text()
    assert content.count("timestamp") == 1


def test_csv_header_on_restart(tmp_path):
    csv_path = tmp_path / "decisions.csv"
    csv_path.write_text("")
    dl1 = DataLogger(log_dir=str(tmp_path), sqlite_enabled=False, csv_enabled=True)
    dl1.initialize()
    dl1.shutdown()
    dl2 = DataLogger(log_dir=str(tmp_path), sqlite_enabled=False, csv_enabled=True)
    dl2.initialize()
    dl2.shutdown()
    content = csv_path.read_text()
    assert content.count("timestamp") == 1


def test_csv_scene_description_logged(tmp_path):
    csv_path = tmp_path / "decisions.csv"
    csv_path.write_text("")
    dl = DataLogger(log_dir=str(tmp_path), sqlite_enabled=False, csv_enabled=True)
    dl.initialize()

    class FakeDecision:
        active_phase = "ns"
        green_road = "north"
        green_duration_s = 15.0
        scores = {"north": 1.2}
        fallback = False
        scene_description = "2 car(s) detected"

    dl.log_decision(FakeDecision())
    dl.shutdown()
    content = csv_path.read_text()
    assert "2 car(s) detected" in content


def test_sqlite_scene_description_stored(tmp_path):
    dl = DataLogger(log_dir=str(tmp_path), sqlite_enabled=True, csv_enabled=False)
    dl.initialize()

    class FakeDecision:
        active_phase = "ns"
        green_road = "north"
        green_duration_s = 15.0
        scores = {"north": 1.2}
        fallback = False
        scene_description = "1 bus detected"

    dl.log_decision(FakeDecision())
    dl.shutdown()

    import sqlite3
    db = sqlite3.connect(str(tmp_path / "msts.db"))
    row = db.execute("SELECT scene_description FROM decisions").fetchone()
    db.close()
    assert row[0] == "1 bus detected"
