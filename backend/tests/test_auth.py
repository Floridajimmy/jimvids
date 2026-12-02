"""Authentication tests for JimVids private instances."""
from __future__ import annotations
import tempfile
from pathlib import Path
import httpx
import pytest

from backend import auth
from backend import database as db
from backend.config import load_config, save_config


@pytest.fixture(autouse=True)
def _auth_db(tmp_path: Path, monkeypatch):
    db.DB_PATH = tmp_path / "test.db"
    db.init_db()
    monkeypatch.setattr(auth, "CREDENTIALS_FILE", tmp_path / "auth_credentials.json")
    monkeypatch.setattr(auth, "SECRET_FILE", tmp_path / ".session_secret")
    from backend import config as cfgmod
    monkeypatch.setattr(cfgmod, "CONFIG_FILE", tmp_path / "config.json")
    yield


def test_hash_verify():
    stored = auth.hash_password("correct-horse")
    assert auth.verify_password("correct-horse", stored)
    assert not auth.verify_password("wrong", stored)
    assert stored != "correct-horse"


def test_authenticate_flow():
    user, _ = auth.create_user("alice", "s3cret!")
    assert auth.authenticate("alice", "s3cret!") is not None
    assert auth.authenticate("alice", "wrong") is None
    assert auth.authenticate("bob", "s3cret!") is None


def test_session_lifecycle():
    user, _ = auth.create_user("alice", "s3cret!")
    sess = auth.create_session(user)
    assert auth.get_session(sess.token) is not None
    auth.revoke_session(sess.token)
    assert auth.get_session(sess.token) is None


def test_ensure_default_user_first_run():
    user, pwd, created = auth.ensure_default_user()
    assert created
    assert user.username == "admin"
    assert len(pwd) >= 10
    assert auth.CREDENTIALS_FILE.exists()
    assert auth.authenticate("admin", pwd) is not None
    # second call is idempotent
    u2, p2, created2 = auth.ensure_default_user()
    assert not created2
    assert u2.id == user.id


def test_change_password():
    user, _ = auth.create_user("alice", "oldpwd")
    auth.change_password(user, "newpwd")
    assert auth.authenticate("alice", "oldpwd") is None
    assert auth.authenticate("alice", "newpwd") is not None


@pytest.mark.asyncio
async def test_auth_api_end_to_end():
    from backend.app import app

    user, pwd, _ = auth.ensure_default_user()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # me unauthed -> 200 with authenticated=False
        r = await client.get("/api/auth/me")
        assert r.status_code == 200
        assert r.json()["authenticated"] is False
        # mutating endpoint unauthed -> 401
        r = await client.post("/api/jobs", json={"topic": "t"})
        assert r.status_code == 401

        # wrong password
        r = await client.post("/api/auth/login", json={"username": "admin", "password": "bad"})
        assert r.status_code == 401

        # correct login sets cookie and returns token
        r = await client.post("/api/auth/login", json={"username": "admin", "password": pwd})
        assert r.status_code == 200
        data = r.json()
        assert data["user"]["username"] == "admin"
        token = data["token"]

        # me authed via cookie
        r = await client.get("/api/auth/me")
        assert r.status_code == 200

        # me authed via bearer
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test", headers={"Authorization": f"Bearer {token}"}
        ) as c2:
            r2 = await c2.get("/api/auth/me")
            assert r2.status_code == 200

        # status endpoint
        r = await client.get("/api/auth/status")
        assert r.status_code == 200
        assert r.json()["authenticated"] is True

        # change password
        r = await client.post(
            "/api/auth/change-password",
            json={"old_password": pwd, "new_password": "brandnewpassword123"},
        )
        assert r.status_code == 200

        # old password fails now
        r = await client.post("/api/auth/login", json={"username": "admin", "password": pwd})
        assert r.status_code == 401

        # new password works
        r = await client.post(
            "/api/auth/login", json={"username": "admin", "password": "brandnewpassword123"}
        )
        assert r.status_code == 200

        # logout
        r = await client.post("/api/auth/logout")
        assert r.status_code == 200
        r = await client.get("/api/auth/me")
        assert r.status_code == 200
        assert r.json()['authenticated'] is False


@pytest.mark.asyncio
async def test_api_guards_when_auth_required():
    from backend.app import app

    user, pwd, _ = auth.ensure_default_user()
    save_config({**load_config(), "auth_required": True})
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        r = await client.post("/api/jobs", json={"topic": "test topic"})
        assert r.status_code == 401
        r = await client.put("/api/config", json={"vram_headroom_gb": 6.0})
        assert r.status_code == 401
        # read endpoints still accessible
        r = await client.get("/api/preflight")
        assert r.status_code == 200
        r = await client.get("/api/jobs")
        assert r.status_code == 200

    # authenticated admin CAN create jobs
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        r = await client.post("/api/auth/login", json={"username": "admin", "password": pwd})
        assert r.status_code == 200
        tok = r.json()["token"]
        r = await client.post(
            "/api/jobs", json={"topic": "test topic", "target_duration_seconds": 15},
            headers={"Authorization": f"Bearer {tok}"},
        )
        assert r.status_code == 200
        # config save works when authenticated
        r = await client.put(
            "/api/config", json={"auth_required": True}, headers={"Authorization": f"Bearer {tok}"}
        )
        assert r.status_code == 200
