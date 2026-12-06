"""Shared test setup.

The suite writes to the local SQLite database (jimvids.db, gitignored), so the
schema has to exist before any test touches it. Without this the DB-backed
tests fail with "no such table: jobs" on a fresh clone.
"""
from __future__ import annotations

from backend import database as db

db.init_db()
