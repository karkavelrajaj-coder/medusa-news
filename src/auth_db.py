"""Unified Authentication, Tenant Registry & Legacy DB Migration (data/medusa_master.db)."""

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
from src.db import (
    DEFAULT_DB_CONFIG,
    get_master_conn,
    init_db,
    load_clients_from_db,
    save_client_to_db,
)

MASTER_DB_PATH = DEFAULT_DB_CONFIG.resolved_sqlite_path
LEGACY_AUTH_DB = ROOT_DIR / "data" / "master_auth.db"
LEGACY_TENANTS_DIR = ROOT_DIR / "data" / "tenants"
TENANTS_SEED_PATH = ROOT_DIR / "config" / "tenants_seed.yaml"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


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


def _migrate_legacy_dbs(conn: sqlite3.Connection) -> None:
    """One-time migration from legacy master_auth.db & data/tenants/*.db into medusa_master.db."""
    if LEGACY_AUTH_DB.exists():
        try:
            l_conn = sqlite3.connect(str(LEGACY_AUTH_DB))
            l_conn.row_factory = sqlite3.Row
            for t in l_conn.execute("SELECT * FROM tenants").fetchall():
                td = dict(t)
                conn.execute(
                    "INSERT OR IGNORE INTO tenants (id, name, default_language, is_active, created_at) VALUES (?, ?, ?, ?, ?)",
                    (td["id"], td["name"], td.get("default_language", "fr"), td.get("is_active", 1), td.get("created_at", _utc_now())),
                )
            for u in l_conn.execute("SELECT * FROM users").fetchall():
                ud = dict(u)
                tid = ud.get("tenant_id") or None
                conn.execute(
                    """
                    INSERT OR IGNORE INTO users
                    (username, password, password_hash, role, tenant_id, is_active, last_login_at, last_active_at, last_page, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        ud["username"],
                        ud.get("password", ""),
                        ud["password_hash"],
                        ud["role"],
                        tid,
                        ud.get("is_active", 1),
                        ud.get("last_login_at", ""),
                        ud.get("last_active_at", ""),
                        ud.get("last_page", ""),
                        ud.get("created_at", _utc_now()),
                    ),
                )
            l_tables = [r[0] for r in l_conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
            if "user_activity_logs" in l_tables:
                for log in l_conn.execute("SELECT * FROM user_activity_logs").fetchall():
                    ld = dict(log)
                    conn.execute(
                        "INSERT INTO user_activity_logs (username, role, tenant_id, action_type, page_name, details, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (ld["username"], ld.get("role", ""), ld.get("tenant_id", ""), ld["action_type"], ld.get("page_name", ""), ld.get("details", ""), ld["created_at"]),
                    )
            l_conn.close()
        except Exception:
            pass

    if LEGACY_TENANTS_DIR.exists():
        for db_file in LEGACY_TENANTS_DIR.glob("*.db"):
            tid = db_file.stem
            try:
                t_conn = sqlite3.connect(str(db_file))
                t_conn.row_factory = sqlite3.Row
                conn.execute(
                    "INSERT OR IGNORE INTO tenants (id, name, default_language, is_active, created_at) VALUES (?, ?, 'fr', 1, ?)",
                    (tid, tid.upper(), _utc_now()),
                )
                tables = [r[0] for r in t_conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
                if "clients" in tables:
                    for c in t_conn.execute("SELECT * FROM clients").fetchall():
                        cd = dict(c)
                        conn.execute(
                            """
                            INSERT OR IGNORE INTO client_profiles
                            (tenant_id, id, name, language, schedule, recipients, default_window, keywords, sections, target_websites, rss_feeds, updated_by, updated_at)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                tid, cd["id"], cd["name"], cd.get("language", "fr"), cd.get("schedule", "À la demande"),
                                cd.get("recipients", 10), cd.get("default_window", "7d"), cd.get("keywords", "[]"),
                                cd.get("sections", "[]"), cd.get("target_websites", "[]"), cd.get("rss_feeds", "[]"),
                                cd.get("updated_by", ""), cd.get("updated_at", _utc_now()),
                            ),
                        )
                if "articles" in tables:
                    for a in t_conn.execute("SELECT * FROM articles").fetchall():
                        ad = dict(a)
                        conn.execute(
                            """
                            INSERT OR IGNORE INTO articles
                            (tenant_id, id, profile_id, title, url, source, published_at, fetched_at, author, media_type, source_scope,
                             summary_snippet, full_text, image_url, matched_keywords, section, relevance_score, sentiment, ai_summary,
                             is_selected, is_polemic, cluster_id, paywalled)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                tid, ad["id"], ad.get("profile_id", ""), ad.get("title", ""), ad.get("url", ""), ad.get("source", ""),
                                ad.get("published_at", ""), ad.get("fetched_at", ""), ad.get("author", ""), ad.get("media_type", "web"),
                                ad.get("source_scope", "régionale"), ad.get("summary_snippet", ""), ad.get("full_text", ""),
                                ad.get("image_url", ""), ad.get("matched_keywords", "[]"), ad.get("section", ""),
                                ad.get("relevance_score", 0.0), ad.get("sentiment", "Neutre"), ad.get("ai_summary", ""),
                                ad.get("is_selected", 1), ad.get("is_polemic", 0), ad.get("cluster_id", ""), ad.get("paywalled", 0),
                            ),
                        )
                if "panoramas" in tables:
                    for p in t_conn.execute("SELECT * FROM panoramas").fetchall():
                        pd_row = dict(p)
                        conn.execute(
                            "INSERT INTO panoramas (tenant_id, profile_id, profile_name, edition_date, editorial, article_count, article_ids, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                            (tid, pd_row.get("profile_id", ""), pd_row.get("profile_name", ""), pd_row.get("edition_date", ""), pd_row.get("editorial", ""), pd_row.get("article_count", 0), pd_row.get("article_ids", "[]"), pd_row.get("created_by", ""), pd_row.get("created_at", _utc_now())),
                        )
                if "saved_searches" in tables:
                    for s in t_conn.execute("SELECT * FROM saved_searches").fetchall():
                        sd = dict(s)
                        conn.execute(
                            "INSERT INTO saved_searches (tenant_id, name, query, profile_id, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                            (tid, sd.get("name", ""), sd.get("query", ""), sd.get("profile_id", ""), sd.get("created_by", ""), sd.get("created_at", _utc_now())),
                        )
                if "anomalies" in tables:
                    for an in t_conn.execute("SELECT * FROM anomalies").fetchall():
                        and_row = dict(an)
                        conn.execute(
                            "INSERT INTO anomalies (tenant_id, profile_id, timestamp, source_name, url, anomaly_type, details) VALUES (?, ?, ?, ?, ?, ?, ?)",
                            (tid, and_row.get("profile_id", ""), and_row.get("timestamp", ""), and_row.get("source_name", ""), and_row.get("url", ""), and_row.get("anomaly_type", ""), and_row.get("details", "")),
                        )
                t_conn.close()
            except Exception:
                pass


def init_master_db() -> None:
    """Initialize unified medusa_master.db, migrate legacy DBs if needed, and seed defaults."""
    init_db(DEFAULT_DB_CONFIG)
    with get_master_conn(DEFAULT_DB_CONFIG) as conn:
        existing_tenants = conn.execute("SELECT COUNT(*) FROM tenants").fetchone()[0]
        if existing_tenants == 0:
            _migrate_legacy_dbs(conn)

        existing_tenants = conn.execute("SELECT COUNT(*) FROM tenants").fetchone()[0]
        if existing_tenants == 0 and TENANTS_SEED_PATH.exists():
            with TENANTS_SEED_PATH.open("r", encoding="utf-8") as fh:
                seed_data = yaml.safe_load(fh) or {}
            for tid, tcfg in (seed_data.get("tenants") or {}).items():
                conn.execute(
                    "INSERT OR IGNORE INTO tenants (id, name, default_language, is_active, created_at) VALUES (?, ?, ?, 1, ?)",
                    (tid, tcfg.get("name", tid), tcfg.get("default_language", "fr"), _utc_now()),
                )
                conn.commit()
                for pid, pcfg in (tcfg.get("profiles") or {}).items():
                    save_client_to_db(tid, pid, pcfg, "system_seed", DEFAULT_DB_CONFIG)

        existing_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if existing_users == 0:
            default_users = [
                ("AD38_user1", "ad38pass1", "client_user", "ad38"),
                ("AD38_user2", "ad38pass2", "client_user", "ad38"),
                ("Champagne_user1", "champagne1", "client_user", "champagne"),
                ("Aurexus_user1", "aurexus1", "client_user", "aurexus"),
                ("ceo_admin", "aurexus_ceo", "global_manager", None),
                ("manager1", "aurexus_mgr1", "global_manager", None),
                ("manager2", "aurexus_mgr2", "global_manager", None),
            ]
            for uname, pwd, role, tid in default_users:
                conn.execute(
                    "INSERT OR IGNORE INTO users (username, password, password_hash, role, tenant_id, is_active, created_at) VALUES (?, ?, ?, ?, ?, 1, ?)",
                    (uname, pwd, hash_password(pwd), role, tid, _utc_now()),
                )


def authenticate_user(username: str, password: str) -> dict[str, Any] | None:
    """Return user record dict if active and password matches, else None."""
    init_master_db()
    with get_master_conn(DEFAULT_DB_CONFIG) as conn:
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
    with get_master_conn(DEFAULT_DB_CONFIG) as conn:
        q = "SELECT * FROM tenants" + (" WHERE is_active = 1" if only_active else "") + " ORDER BY id"
        return [dict(r) for r in conn.execute(q).fetchall()]


def create_tenant(
    name: str,
    default_language: str = "fr",
    initial_keywords: list[str] | None = None,
    initial_sections: list[str] | None = None,
    target_websites: list[str] | None = None,
    created_by: str = "superadmin",
) -> str:
    """Create a new client tenant row and its default profile in client_profiles."""
    init_master_db()
    base_id = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "client"
    tid = base_id
    with get_master_conn(DEFAULT_DB_CONFIG) as conn:
        counter = 2
        while conn.execute("SELECT 1 FROM tenants WHERE id = ?", (tid,)).fetchone():
            tid = f"{base_id}_{counter}"
            counter += 1

        conn.execute(
            "INSERT INTO tenants (id, name, default_language, is_active, created_at) VALUES (?, ?, ?, 1, ?)",
            (tid, name.strip(), default_language, _utc_now()),
        )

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
    save_client_to_db(tid, f"{tid}_default", default_profile, created_by, DEFAULT_DB_CONFIG)
    return tid


def list_users() -> list[dict[str, Any]]:
    """Return all user accounts including editable password field."""
    init_master_db()
    with get_master_conn(DEFAULT_DB_CONFIG) as conn:
        rows = conn.execute(
            "SELECT username, password, role, tenant_id, is_active, last_login_at, last_active_at, last_page, created_at FROM users ORDER BY role, tenant_id, username"
        ).fetchall()
        return [dict(r) for r in rows]


def create_or_update_user(
    username: str,
    password: str | None,
    role: str,
    tenant_id: str | None,
    is_active: bool = True,
) -> None:
    """Create a user or update role/tenant/password."""
    init_master_db()
    uname = username.strip()
    eff_tid = None if role == "global_manager" else (tenant_id or None)
    with get_master_conn(DEFAULT_DB_CONFIG) as conn:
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
    """Delete a user account from users."""
    init_master_db()
    with get_master_conn(DEFAULT_DB_CONFIG) as conn:
        conn.execute("DELETE FROM users WHERE username = ?", (username,))


def ensure_tenant_profiles(tenant_id: str) -> dict[str, dict[str, Any]]:
    """Return profiles for a tenant from client_profiles."""
    return load_clients_from_db(tenant_id, DEFAULT_DB_CONFIG)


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
    with get_master_conn(DEFAULT_DB_CONFIG) as conn:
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
    """Return per-user liveliness summary."""
    init_master_db()
    with get_master_conn(DEFAULT_DB_CONFIG) as conn:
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
    with get_master_conn(DEFAULT_DB_CONFIG) as conn:
        rows = conn.execute(
            "SELECT * FROM user_activity_logs ORDER BY id DESC LIMIT ?",
            (int(limit),),
        ).fetchall()
        return [dict(r) for r in rows]
