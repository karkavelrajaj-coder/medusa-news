"""Master Authentication & Tenant Registry (data/master_auth.db)."""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from src.config_loader import ROOT_DIR
from src.db import DBConfig, init_db, load_clients_from_db, save_client_to_db

MASTER_DB_PATH = ROOT_DIR / "data" / "master_auth.db"
TENANTS_DIR = ROOT_DIR / "data" / "tenants"
TENANTS_SEED_PATH = ROOT_DIR / "config" / "tenants_seed.yaml"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _get_master_conn() -> sqlite3.Connection:
    MASTER_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    TENANTS_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(MASTER_DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def hash_password(password: str, salt: str | None = None) -> str:
    """Return salted PBKDF2-HMAC-SHA256 hash string."""
    use_salt = salt or os.urandom(16).hex()
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), use_salt.encode("utf-8"), 100_000)
    return f"{use_salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify plaintext password against stored salted hash."""
    if "$" not in (stored_hash or ""):
        return False
    salt, expected_hex = stored_hash.split("$", 1)
    candidate = hash_password(password, salt=salt).split("$", 1)[1]
    return hmac.compare_digest(candidate, expected_hex)


def init_master_db() -> None:
    """Create tenants and users tables in master_auth.db and seed initial data if empty."""
    with _get_master_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS tenants (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                db_path TEXT NOT NULL,
                default_language TEXT DEFAULT 'fr',
                is_active INTEGER DEFAULT 1,
                created_at TEXT
            );

            CREATE TABLE IF NOT EXISTS users (
                username TEXT PRIMARY KEY,
                password TEXT DEFAULT '',
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL,           -- 'client_user' or 'global_manager'
                tenant_id TEXT DEFAULT '',    -- required for client_user, empty for global_manager
                is_active INTEGER DEFAULT 1,
                last_login_at TEXT DEFAULT '',
                last_active_at TEXT DEFAULT '',
                last_page TEXT DEFAULT '',
                created_at TEXT
            );

            CREATE TABLE IF NOT EXISTS user_activity_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                role TEXT DEFAULT '',
                tenant_id TEXT DEFAULT '',
                action_type TEXT NOT NULL,   -- login, page_view, run_scan, save_panorama
                page_name TEXT DEFAULT '',
                details TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );
            """
        )

        # Migrate existing users table if newer columns were not yet present
        user_cols = [r[1] for r in conn.execute("PRAGMA table_info('users')").fetchall()]
        for col_name in ("password", "last_login_at", "last_active_at", "last_page"):
            if col_name not in user_cols:
                conn.execute(f"ALTER TABLE users ADD COLUMN {col_name} TEXT DEFAULT ''")

        # Seed default tenants & profiles from tenants_seed.yaml if tenants table is empty
        existing_tenants = conn.execute("SELECT COUNT(*) FROM tenants").fetchone()[0]
        if existing_tenants == 0 and TENANTS_SEED_PATH.exists():
            with TENANTS_SEED_PATH.open("r", encoding="utf-8") as fh:
                seed_data = yaml.safe_load(fh) or {}
            for tid, tcfg in (seed_data.get("tenants") or {}).items():
                db_rel = f"data/tenants/{tid}.db"
                conn.execute(
                    "INSERT OR IGNORE INTO tenants (id, name, db_path, default_language, is_active, created_at) VALUES (?, ?, ?, ?, 1, ?)",
                    (tid, tcfg.get("name", tid), db_rel, tcfg.get("default_language", "fr"), _utc_now()),
                )
                t_db_cfg = DBConfig(backend="sqlite", sqlite_path=db_rel)
                init_db(t_db_cfg)
                for pid, pcfg in (tcfg.get("profiles") or {}).items():
                    save_client_to_db(pid, pcfg, "system_seed", t_db_cfg)

        # Seed initial users if users table is empty
        existing_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if existing_users == 0:
            default_users = [
                ("AD38_user1", "ad38pass1", "client_user", "ad38"),
                ("AD38_user2", "ad38pass2", "client_user", "ad38"),
                ("Champagne_user1", "champagne1", "client_user", "champagne"),
                ("Aurexus_user1", "aurexus1", "client_user", "aurexus"),
                ("ceo_admin", "aurexus_ceo", "global_manager", ""),
                ("manager1", "aurexus_mgr1", "global_manager", ""),
                ("manager2", "aurexus_mgr2", "global_manager", ""),
            ]
            for uname, pwd, role, tid in default_users:
                conn.execute(
                    "INSERT OR IGNORE INTO users (username, password, password_hash, role, tenant_id, is_active, created_at) VALUES (?, ?, ?, ?, ?, 1, ?)",
                    (uname, pwd, hash_password(pwd), role, tid, _utc_now()),
                )


def authenticate_user(username: str, password: str) -> dict[str, Any] | None:
    """Return user record dict if active and password matches, else None."""
    init_master_db()
    with _get_master_conn() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE username = ? AND is_active = 1",
            (username.strip(),),
        ).fetchone()
    if not row:
        return None
    user = dict(row)
    plain_pwd = user.get("password") or ""
    if plain_pwd and hmac.compare_digest(password, plain_pwd):
        return user
    if verify_password(password, user["password_hash"]):
        return user
    return None


def list_tenants(only_active: bool = True) -> list[dict[str, Any]]:
    """Return all registered client tenants."""
    init_master_db()
    with _get_master_conn() as conn:
        q = "SELECT * FROM tenants" + (" WHERE is_active = 1" if only_active else "") + " ORDER BY id"
        return [dict(r) for r in conn.execute(q).fetchall()]


def get_tenant(tenant_id: str) -> dict[str, Any] | None:
    """Return single tenant record."""
    init_master_db()
    with _get_master_conn() as conn:
        row = conn.execute("SELECT * FROM tenants WHERE id = ?", (tenant_id,)).fetchone()
        return dict(row) if row else None


def get_tenant_db_config(tenant_id: str) -> DBConfig:
    """Build isolated DBConfig for a given tenant_id."""
    tenant = get_tenant(tenant_id)
    db_rel = tenant["db_path"] if tenant else f"data/tenants/{tenant_id}.db"
    cfg = DBConfig(backend="sqlite", sqlite_path=db_rel)
    init_db(cfg)
    return cfg


def create_tenant(
    name: str,
    default_language: str = "fr",
    initial_keywords: list[str] | None = None,
    initial_sections: list[str] | None = None,
    target_websites: list[str] | None = None,
    created_by: str = "superadmin",
) -> str:
    """Create a new isolated client tenant, its SQLite DB, and default profile."""
    init_master_db()
    base_id = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "client"
    tid = base_id
    with _get_master_conn() as conn:
        counter = 2
        while conn.execute("SELECT 1 FROM tenants WHERE id = ?", (tid,)).fetchone():
            tid = f"{base_id}_{counter}"
            counter += 1

        db_rel = f"data/tenants/{tid}.db"
        conn.execute(
            "INSERT INTO tenants (id, name, db_path, default_language, is_active, created_at) VALUES (?, ?, ?, ?, 1, ?)",
            (tid, name.strip(), db_rel, default_language, _utc_now()),
        )

    t_db_cfg = DBConfig(backend="sqlite", sqlite_path=db_rel)
    init_db(t_db_cfg)
    default_profile = {
        "name": f"{name.strip()} — Veille Presse",
        "language": default_language,
        "schedule": "Quotidien",
        "recipients": 10,
        "default_window": "7d",
        "target_volume": {"avg": 15, "max": 25},
        "requires_validation": True,
        "template_style": "cctp_panorama",
        "keywords": [k.strip() for k in (initial_keywords or []) if k.strip()] or [name.strip()],
        "sections": [s.strip() for s in (initial_sections or []) if s.strip()]
        or ["Actualités Client", "Concurrents", "Tendances Secteur"],
        "target_websites": [w.strip() for w in (target_websites or []) if w.strip()],
        "rss_feeds": [],
    }
    save_client_to_db(f"{tid}_default", default_profile, created_by, t_db_cfg)
    return tid


def list_users() -> list[dict[str, Any]]:
    """Return all user accounts including editable password field."""
    init_master_db()
    with _get_master_conn() as conn:
        rows = conn.execute(
            "SELECT username, password, role, tenant_id, is_active, created_at FROM users ORDER BY role, tenant_id, username"
        ).fetchall()
        return [dict(r) for r in rows]


def create_or_update_user(
    username: str,
    password: str | None,
    role: str,
    tenant_id: str,
    is_active: bool = True,
) -> None:
    """Create a user or update role/tenant/password."""
    init_master_db()
    uname = username.strip()
    eff_tid = "" if role == "global_manager" else tenant_id
    with _get_master_conn() as conn:
        existing = conn.execute("SELECT password, password_hash FROM users WHERE username = ?", (uname,)).fetchone()
        if existing:
            if password and password.strip():
                new_pwd = password.strip()
                pwd_hash = hash_password(new_pwd)
            else:
                new_pwd = existing["password"] or ""
                pwd_hash = existing["password_hash"]
            conn.execute(
                "UPDATE users SET password = ?, password_hash = ?, role = ?, tenant_id = ?, is_active = ? WHERE username = ?",
                (new_pwd, pwd_hash, role, eff_tid, 1 if is_active else 0, uname),
            )
        else:
            if not password or not password.strip():
                raise ValueError("Password is required for a new user.")
            new_pwd = password.strip()
            conn.execute(
                "INSERT INTO users (username, password, password_hash, role, tenant_id, is_active, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (uname, new_pwd, hash_password(new_pwd), role, eff_tid, 1 if is_active else 0, _utc_now()),
            )


def delete_user(username: str) -> None:
    """Delete a user account from master_auth.db."""
    init_master_db()
    with _get_master_conn() as conn:
        conn.execute("DELETE FROM users WHERE username = ?", (username,))


def ensure_tenant_profiles(tenant_id: str) -> dict[str, dict[str, Any]]:
    """Return profiles for a tenant from its isolated DB."""
    t_cfg = get_tenant_db_config(tenant_id)
    return load_clients_from_db(t_cfg)


def log_user_activity(
    username: str,
    role: str,
    tenant_id: str,
    action_type: str,
    page_name: str = "",
    details: str = "",
) -> None:
    """Record a user login, page view, or key action and update liveliness timestamps."""
    init_master_db()
    now = _utc_now()
    with _get_master_conn() as conn:
        conn.execute(
            """
            INSERT INTO user_activity_logs (username, role, tenant_id, action_type, page_name, details, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (username, role, tenant_id, action_type, page_name, details, now),
        )
        if action_type == "login":
            conn.execute(
                "UPDATE users SET last_login_at = ?, last_active_at = ? WHERE username = ?",
                (now, now, username),
            )
        elif page_name:
            conn.execute(
                "UPDATE users SET last_active_at = ?, last_page = ? WHERE username = ?",
                (now, page_name, username),
            )
        else:
            conn.execute(
                "UPDATE users SET last_active_at = ? WHERE username = ?",
                (now, username),
            )


def load_liveliness_summary() -> list[dict[str, Any]]:
    """Return per-user liveliness summary (last login, last active, last page, total actions)."""
    init_master_db()
    with _get_master_conn() as conn:
        rows = conn.execute(
            """
            SELECT
                u.username,
                u.role,
                u.tenant_id,
                u.is_active,
                u.last_login_at,
                u.last_active_at,
                u.last_page,
                COUNT(l.id) AS total_actions
            FROM users u
            LEFT JOIN user_activity_logs l ON u.username = l.username
            GROUP BY u.username
            ORDER BY u.last_active_at DESC, u.username ASC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def load_user_activity(limit: int = 300) -> list[dict[str, Any]]:
    """Return recent user activity logs."""
    init_master_db()
    with _get_master_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM user_activity_logs ORDER BY id DESC LIMIT ?",
            (int(limit),),
        ).fetchall()
        return [dict(r) for r in rows]
