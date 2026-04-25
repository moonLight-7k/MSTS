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
