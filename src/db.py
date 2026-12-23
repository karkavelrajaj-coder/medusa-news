"""Unified single-database layer for MEDUSA® News Master (tenant_id Foreign Key isolation)."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.config_loader import ROOT_DIR
from src.models import Anomaly, Article


@dataclass
class DBConfig:
    """Single-database configuration (data/medusa_master.db)."""

    backend: str = "sqlite"
    sqlite_path: str = "data/medusa_master.db"

    @property
    def resolved_sqlite_path(self) -> Path:
        p = Path(self.sqlite_path)
        if not p.is_absolute():
            p = ROOT_DIR / p
        p.parent.mkdir(parents=True, exist_ok=True)
        return p


DEFAULT_DB_CONFIG = DBConfig()


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_master_conn(cfg: DBConfig = DEFAULT_DB_CONFIG) -> sqlite3.Connection:
    """Return SQLite connection with Foreign Keys enabled."""
    conn = sqlite3.connect(str(cfg.resolved_sqlite_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(cfg: DBConfig = DEFAULT_DB_CONFIG) -> None:
    """Initialize all 8 relational tables with tenant_id Foreign Keys."""
    with get_master_conn(cfg) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS tenants (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                default_language TEXT DEFAULT 'fr',
                is_active INTEGER DEFAULT 1,
                created_at TEXT
            );

            CREATE TABLE IF NOT EXISTS users (
                username TEXT PRIMARY KEY,
                password TEXT DEFAULT '',
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL,
                tenant_id TEXT DEFAULT NULL REFERENCES tenants(id) ON DELETE SET NULL,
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
                action_type TEXT NOT NULL,
                page_name TEXT DEFAULT '',
                details TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS client_profiles (
                tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
                id TEXT NOT NULL,
                name TEXT NOT NULL,
                language TEXT DEFAULT 'fr',
                schedule TEXT DEFAULT 'À la demande',
                recipients INTEGER DEFAULT 10,
                default_window TEXT DEFAULT '7d',
                keywords TEXT DEFAULT '[]',
                sections TEXT DEFAULT '[]',
                target_websites TEXT DEFAULT '[]',
                rss_feeds TEXT DEFAULT '[]',
                updated_by TEXT DEFAULT '',
                updated_at TEXT,
                PRIMARY KEY (tenant_id, id)
            );

            CREATE TABLE IF NOT EXISTS articles (
                tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
                id TEXT NOT NULL,
                profile_id TEXT NOT NULL,
                title TEXT,
                url TEXT,
                source TEXT,
                published_at TEXT,
                fetched_at TEXT,
                author TEXT,
                media_type TEXT,
                source_scope TEXT,
                summary_snippet TEXT,
                full_text TEXT,
                image_url TEXT,
                matched_keywords TEXT,
                section TEXT,
                relevance_score REAL,
                sentiment TEXT,
                ai_summary TEXT,
                is_selected INTEGER,
                is_polemic INTEGER,
                cluster_id TEXT,
                paywalled INTEGER,
                PRIMARY KEY (tenant_id, id)
            );

            CREATE TABLE IF NOT EXISTS panoramas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
                profile_id TEXT NOT NULL,
                profile_name TEXT,
                edition_date TEXT,
                editorial TEXT,
                article_count INTEGER,
                article_ids TEXT,
                created_by TEXT,
                created_at TEXT
            );

            CREATE TABLE IF NOT EXISTS saved_searches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
                name TEXT,
                query TEXT,
                profile_id TEXT,
                created_by TEXT,
                created_at TEXT
            );

            CREATE TABLE IF NOT EXISTS anomalies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tenant_id TEXT NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
                profile_id TEXT,
                timestamp TEXT,
                source_name TEXT,
                url TEXT,
                anomaly_type TEXT,
                details TEXT
            );
            """
        )


def _article_to_row(art: Article, tenant_id: str, profile_id: str) -> dict[str, Any]:
    return {
        "tenant_id": tenant_id,
        "id": art.id,
        "profile_id": profile_id,
        "title": art.title,
        "url": art.url,
        "source": art.source,
        "published_at": art.published_at,
        "fetched_at": art.fetched_at,
        "author": art.author,
        "media_type": art.media_type,
        "source_scope": art.source_scope,
        "summary_snippet": art.summary_snippet,
        "full_text": art.full_text,
        "image_url": art.image_url,
        "matched_keywords": json.dumps(art.matched_keywords, ensure_ascii=False),
        "section": art.section,
        "relevance_score": art.relevance_score,
        "sentiment": art.sentiment,
        "ai_summary": art.ai_summary,
        "is_selected": 1 if art.is_selected else 0,
        "is_polemic": 1 if art.is_polemic else 0,
        "cluster_id": art.cluster_id,
        "paywalled": 1 if art.paywalled else 0,
    }


def _row_to_article(row: dict[str, Any]) -> Article:
    kws_raw = row.get("matched_keywords") or "[]"
    try:
        kws = json.loads(kws_raw) if isinstance(kws_raw, str) else list(kws_raw)
    except Exception:
        kws = []
    return Article(
        id=str(row.get("id", "")),
        title=str(row.get("title", "")),
        url=str(row.get("url", "")),
        source=str(row.get("source", "")),
        published_at=str(row.get("published_at", "")),
        fetched_at=str(row.get("fetched_at", "")),
        author=str(row.get("author", "")),
        media_type=str(row.get("media_type", "web")),
        source_scope=str(row.get("source_scope", "régionale")),
        summary_snippet=str(row.get("summary_snippet", "")),
        full_text=str(row.get("full_text", "")),
        image_url=str(row.get("image_url", "")),
        matched_keywords=kws,
        section=str(row.get("section", "")),
        relevance_score=float(row.get("relevance_score", 0.0) or 0.0),
        sentiment=str(row.get("sentiment", "Neutre")),
        ai_summary=str(row.get("ai_summary", "")),
        is_selected=bool(row.get("is_selected", True)),
        is_polemic=bool(row.get("is_polemic", False)),
        cluster_id=str(row.get("cluster_id", "")),
        paywalled=bool(row.get("paywalled", False)),
    )


def save_articles(
    articles: list[Article],
    tenant_id: str,
    profile_id: str,
    cfg: DBConfig = DEFAULT_DB_CONFIG,
) -> None:
    """Upsert scanned articles for a specific tenant."""
    if not articles:
        return
    init_db(cfg)
    rows = [_article_to_row(a, tenant_id, profile_id) for a in articles]
    cols = list(rows[0].keys())
    placeholders = ", ".join(["?"] * len(cols))
    sql = f"INSERT OR REPLACE INTO articles ({', '.join(cols)}) VALUES ({placeholders})"
    with get_master_conn(cfg) as conn:
        conn.executemany(sql, [[r[c] for c in cols] for r in rows])


def load_archived_articles(
    tenant_id: str,
    cfg: DBConfig = DEFAULT_DB_CONFIG,
    profile_id: str | None = None,
    limit: int = 500,
) -> list[Article]:
    """Load stored articles strictly for tenant_id."""
    init_db(cfg)
    with get_master_conn(cfg) as conn:
        if profile_id:
            cur = conn.execute(
                "SELECT * FROM articles WHERE tenant_id = ? AND profile_id = ? ORDER BY fetched_at DESC LIMIT ?",
                (tenant_id, profile_id, limit),
            )
        else:
            cur = conn.execute(
                "SELECT * FROM articles WHERE tenant_id = ? ORDER BY fetched_at DESC LIMIT ?",
                (tenant_id, limit),
            )
        return [_row_to_article(dict(r)) for r in cur.fetchall()]


def load_articles_by_ids(
    tenant_id: str,
    article_ids: list[str],
    cfg: DBConfig = DEFAULT_DB_CONFIG,
) -> list[Article]:
    """Load specific articles by ID list within a tenant."""
    if not article_ids:
        return []
    all_arts = load_archived_articles(tenant_id, cfg=cfg, limit=2000)
    by_id = {a.id: a for a in all_arts}
    result: list[Article] = []
    for aid in article_ids:
        if aid in by_id:
            art = by_id[aid]
            art.is_selected = True
            result.append(art)
    return result


def save_panorama(
    tenant_id: str,
    profile_id: str,
    profile_name: str,
    edition_date: str,
    editorial: str,
    articles: list[Article],
    created_by: str,
    cfg: DBConfig = DEFAULT_DB_CONFIG,
) -> None:
    """Save a validated panorama edition for a tenant."""
    init_db(cfg)
    selected_ids = [a.id for a in articles if a.is_selected]
    with get_master_conn(cfg) as conn:
        conn.execute(
            """
            INSERT INTO panoramas
            (tenant_id, profile_id, profile_name, edition_date, editorial, article_count, article_ids, created_by, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                tenant_id,
                profile_id,
                profile_name,
                edition_date,
                editorial,
                len(selected_ids),
                json.dumps(selected_ids),
                created_by,
                _utc_now(),
            ),
        )


def load_panoramas(
    tenant_id: str,
    cfg: DBConfig = DEFAULT_DB_CONFIG,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Return recent saved panoramas for a tenant."""
    init_db(cfg)
    with get_master_conn(cfg) as conn:
        cur = conn.execute(
            "SELECT * FROM panoramas WHERE tenant_id = ? ORDER BY created_at DESC LIMIT ?",
            (tenant_id, limit),
        )
        return [dict(r) for r in cur.fetchall()]


def save_search(
    tenant_id: str,
    name: str,
    query: str,
    profile_id: str,
    created_by: str,
    cfg: DBConfig = DEFAULT_DB_CONFIG,
) -> None:
    """Save a Boolean search query for a tenant."""
    init_db(cfg)
    with get_master_conn(cfg) as conn:
        conn.execute(
            "INSERT INTO saved_searches (tenant_id, name, query, profile_id, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (tenant_id, name, query, profile_id, created_by, _utc_now()),
        )


def load_saved_searches(
    tenant_id: str,
    cfg: DBConfig = DEFAULT_DB_CONFIG,
) -> list[dict[str, Any]]:
    """Return saved Boolean searches for a tenant."""
    init_db(cfg)
    with get_master_conn(cfg) as conn:
        cur = conn.execute(
            "SELECT * FROM saved_searches WHERE tenant_id = ? ORDER BY created_at DESC LIMIT 50",
            (tenant_id,),
        )
        return [dict(r) for r in cur.fetchall()]


def save_anomalies(
    anomalies: list[Anomaly],
    tenant_id: str,
    profile_id: str,
    cfg: DBConfig = DEFAULT_DB_CONFIG,
) -> None:
    """Persist ingestion anomalies for a tenant."""
    if not anomalies:
        return
    init_db(cfg)
    with get_master_conn(cfg) as conn:
        conn.executemany(
            "INSERT INTO anomalies (tenant_id, profile_id, timestamp, source_name, url, anomaly_type, details) VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (tenant_id, profile_id, an.timestamp, an.source_name, an.url, an.anomaly_type, an.details)
                for an in anomalies
            ],
        )


def save_client_to_db(
    tenant_id: str,
    client_id: str,
    client_cfg: dict[str, Any],
    updated_by: str,
    cfg: DBConfig = DEFAULT_DB_CONFIG,
) -> None:
    """Persist a watch profile under tenant_id in client_profiles."""
    init_db(cfg)
    row = {
        "tenant_id": tenant_id,
        "id": client_id,
        "name": str(client_cfg.get("name", client_id)),
        "language": str(client_cfg.get("language", "fr")),
        "schedule": str(client_cfg.get("schedule", "À la demande")),
        "recipients": int(client_cfg.get("recipients", 10) or 10),
        "default_window": str(client_cfg.get("default_window", "7d")),
        "keywords": json.dumps(client_cfg.get("keywords", []), ensure_ascii=False),
        "sections": json.dumps(client_cfg.get("sections", []), ensure_ascii=False),
        "target_websites": json.dumps(client_cfg.get("target_websites", []), ensure_ascii=False),
        "rss_feeds": json.dumps(client_cfg.get("rss_feeds", []), ensure_ascii=False),
        "updated_by": updated_by,
        "updated_at": _utc_now(),
    }
    cols = list(row.keys())
    placeholders = ", ".join(["?"] * len(cols))
    sql = f"INSERT OR REPLACE INTO client_profiles ({', '.join(cols)}) VALUES ({placeholders})"
    with get_master_conn(cfg) as conn:
        conn.execute(sql, [row[c] for c in cols])


def load_clients_from_db(
    tenant_id: str,
    cfg: DBConfig = DEFAULT_DB_CONFIG,
) -> dict[str, dict[str, Any]]:
    """Load all watch profiles for a tenant."""
    init_db(cfg)
    with get_master_conn(cfg) as conn:
        rows = [dict(r) for r in conn.execute("SELECT * FROM client_profiles WHERE tenant_id = ?", (tenant_id,)).fetchall()]

    result: dict[str, dict[str, Any]] = {}
    for r in rows:
        cid = str(r.get("id", ""))
        if not cid:
            continue
        result[cid] = {
            "name": r.get("name", cid),
            "language": r.get("language", "fr"),
            "schedule": r.get("schedule", "À la demande"),
            "recipients": int(r.get("recipients", 10) or 10),
            "default_window": r.get("default_window", "7d"),
            "target_volume": {"avg": 15, "max": 20},
            "requires_validation": True,
            "template_style": "cctp_panorama",
            "keywords": json.loads(r["keywords"]) if isinstance(r.get("keywords"), str) else (r.get("keywords") or []),
            "sections": json.loads(r["sections"]) if isinstance(r.get("sections"), str) else (r.get("sections") or []),
            "target_websites": (
                json.loads(r["target_websites"])
                if isinstance(r.get("target_websites"), str)
                else (r.get("target_websites") or [])
            ),
            "rss_feeds": json.loads(r["rss_feeds"]) if isinstance(r.get("rss_feeds"), str) else (r.get("rss_feeds") or []),
        }
    return result


def delete_client_from_db(
    tenant_id: str,
    client_id: str,
    cfg: DBConfig = DEFAULT_DB_CONFIG,
) -> None:
    """Delete a watch profile from client_profiles."""
    init_db(cfg)
    with get_master_conn(cfg) as conn:
        conn.execute("DELETE FROM client_profiles WHERE tenant_id = ? AND id = ?", (tenant_id, client_id))


def update_article_selection(
    tenant_id: str,
    article_id: str,
    is_selected: bool,
    section: str,
    ai_summary: str,
    cfg: DBConfig = DEFAULT_DB_CONFIG,
) -> None:
    """Persist real-time curation edits for an article within a tenant."""
    init_db(cfg)
    with get_master_conn(cfg) as conn:
        conn.execute(
            "UPDATE articles SET is_selected = ?, section = ?, ai_summary = ? WHERE tenant_id = ? AND id = ?",
            (1 if is_selected else 0, section, ai_summary, tenant_id, article_id),
        )
