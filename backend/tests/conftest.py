import os
import shutil
import tempfile
from pathlib import Path
import pytest

TEST_DIR = Path(tempfile.mkdtemp(prefix="jimvids_test_"))
os.environ["JIMVIDS_MOCK"] = "1"
os.environ["JOBS_DIR_OVERRIDE"] = str(TEST_DIR / "jobs")


@pytest.fixture(autouse=True)
def isolated_db(monkeypatch, tmp_path):
    import backend.database as db
    from backend.config import DEFAULT_CONFIG

    db_path = tmp_path / "test.db"
    monkeypatch.setattr(db, "DB_PATH", db_path)
    monkeypatch.setattr(db, "JOBS_DIR", tmp_path / "jobs")
    db.init_db()

    cfg = dict(DEFAULT_CONFIG)
    cfg["jobs_dir"] = str(tmp_path / "jobs")
    cfg["mock_mode"] = True
    cfg["mock_sleep"] = 0.005
    # Copy the shipped tracks once so tests can use them without writing
    # uploads (e.g. concert song.wav) into the repository's assets folder.
    music_copy = TEST_DIR / "music"
    if not music_copy.exists():
        shutil.copytree(
            Path(__file__).resolve().parent.parent.parent / "assets" / "music",
            music_copy,
            dirs_exist_ok=True,
        )
    cfg["music_dir"] = str(music_copy)
    monkeypatch.setattr("backend.config.load_config", lambda: dict(cfg))
    return tmp_path
