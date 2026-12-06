"""Root test setup.

1. The SQLite schema must exist before any test runs.
2. Tests must not mutate the shipped repo: preset and music writes are redirected
   to a temp copy of the real folders, and any stale stored paths are dropped
   from jimvids_config.json so load_config() picks up the temp directories.
"""
from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

from backend import config as app_config
from backend import database as db

db.init_db()

_TEST_ASSETS = Path(tempfile.mkdtemp(prefix="jimvids_test_assets_"))
for _key in ("presets_dir", "music_dir"):
    _src = Path(app_config.DEFAULT_CONFIG[_key])
    _dst = _TEST_ASSETS / _key
    if _src.is_dir():
        shutil.copytree(_src, _dst, dirs_exist_ok=True)
    else:
        _dst.mkdir(parents=True, exist_ok=True)
    app_config.DEFAULT_CONFIG[_key] = str(_dst)

# Drop stored overrides of the redirected dirs so load_config() uses the copies
if app_config.CONFIG_FILE.exists():
    try:
        _stored = json.loads(app_config.CONFIG_FILE.read_text(encoding="utf-8"))
        _dirty = [k for k in ("presets_dir", "music_dir") if k in _stored]
        if _dirty:
            for k in _dirty:
                _stored.pop(k, None)
            app_config.CONFIG_FILE.write_text(json.dumps(_stored, indent=2), encoding="utf-8")
    except Exception:
        pass
