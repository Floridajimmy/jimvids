"""Root test setup: the suite needs the SQLite schema before any test runs."""
from __future__ import annotations

from backend import database as db

db.init_db()
