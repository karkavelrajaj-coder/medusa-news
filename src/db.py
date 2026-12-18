"""Configurable database layer for AD38 MEDUSA® News (SQLite default + MySQL + optional Supabase)."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

from src.config_loader import ROOT_DIR
from src.models import Anomaly, Article


@dataclass
class DBConfig:
    """Database backend configuration loaded from .env / secrets."""

    backend: str = "sqlite"  # "sqlite", "mysql", or "supabase"
    sqlite_path: str = "data/ad38_medusa.db"
    mysql_host: str = "localhost"
    mysql_port: int = 3306
    mysql_database: str = ""
    mysql_user: str = ""
    mysql_password: str = ""
    supabase_url: str = ""
    supabase_key: str = ""

    @property
    def use_supabase(self) -> bool:
        return (
            self.backend.lower() == "supabase"
            and bool(self.supabase_url.strip())
            and bool(self.supabase_key.strip())
        )

    @property
    def use_mysql(self) -> bool:
        return (
            self.backend.lower() == "mysql"
            and bool(self.mysql_database.strip())
            and bool(self.mysql_user.strip())
        )

    @property
    def resolved_sqlite_path(self) -> Path:
        p = Path(self.sqlite_path)
        if not p.is_absolute():
            p = ROOT_DIR / p
        p.parent.mkdir(parents=True, exist_ok=True)
        return p


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _get_conn(cfg: DBConfig) -> sqlite3.Connection:
    conn = sqlite3.connect(str(cfg.resolved_sqlite_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def get_mysql_conn(cfg: DBConfig):
    """Return a PyMySQL connection with DictCursor."""
    import pymysql
    import pymysql.cursors

    return pymysql.connect(
        host=cfg.mysql_host or "localhost",
        port=int(cfg.mysql_port or 3306),
        user=cfg.mysql_user,
        password=cfg.mysql_password,
        database=cfg.mysql_database,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
    )


def init_db(cfg: DBConfig) -> None:
    """Initialize tables in SQLite or MySQL (Supabase tables are managed in Supabase)."""
    if cfg.use_supabase:
        return

    if cfg.use_mysql:
        ddl_statements = [
            """
            CREATE TABLE IF NOT EXISTS clients (
                id VARCHAR(128) PRIMARY KEY,
                name VARCHAR(255),
                language VARCHAR(16),
                schedule VARCHAR(255),
                recipients INT,
                default_window VARCHAR(16),
                keywords LONGTEXT,
                sections LONGTEXT,
                target_websites LONGTEXT,
                rss_feeds LONGTEXT,
                updated_by VARCHAR(128),
                updated_at VARCHAR(64)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """,
            """
            CREATE TABLE IF NOT EXISTS articles (
                id VARCHAR(64) PRIMARY KEY,
                profile_id VARCHAR(128),
                title TEXT,
                url TEXT,
                source VARCHAR(255),
                published_at VARCHAR(128),
                fetched_at VARCHAR(64),
                author VARCHAR(255),
                media_type VARCHAR(64),
                source_scope VARCHAR(64),
                summary_snippet LONGTEXT,
                full_text LONGTEXT,
                image_url TEXT,
                matched_keywords LONGTEXT,
                section VARCHAR(255),
                relevance_score DOUBLE,
                sentiment VARCHAR(32),
                ai_summary LONGTEXT,
                is_selected TINYINT(1),
                is_polemic TINYINT(1),
                cluster_id VARCHAR(255),
                paywalled TINYINT(1)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """,
            """
            CREATE TABLE IF NOT EXISTS panoramas (
                id INT AUTO_INCREMENT PRIMARY KEY,
                profile_id VARCHAR(128),
                profile_name VARCHAR(255),
                edition_date VARCHAR(64),
                editorial LONGTEXT,
                article_count INT,
                article_ids LONGTEXT,
                created_by VARCHAR(128),
                created_at VARCHAR(64)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """,
            """
            CREATE TABLE IF NOT EXISTS saved_searches (
                id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(255),
                query TEXT,
                profile_id VARCHAR(128),
                created_by VARCHAR(128),
                created_at VARCHAR(64)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """,
            """
            CREATE TABLE IF NOT EXISTS anomalies (
                id INT AUTO_INCREMENT PRIMARY KEY,
                profile_id VARCHAR(128),
                timestamp VARCHAR(64),
                source_name VARCHAR(255),
                url TEXT,
                anomaly_type VARCHAR(64),
                details TEXT
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """,
        ]
        with get_mysql_conn(cfg) as conn:
            with conn.cursor() as cur:
                for stmt in ddl_statements:
                    cur.execute(stmt)
        return

    with _get_conn(cfg) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS clients (
                id TEXT PRIMARY KEY,
                name TEXT,
                language TEXT,
                schedule TEXT,
                recipients INTEGER,
                default_window TEXT,
                keywords TEXT,
                sections TEXT,
                target_websites TEXT,
                rss_feeds TEXT,
                updated_by TEXT,
                updated_at TEXT
            );

            CREATE TABLE IF NOT EXISTS articles (
                id TEXT PRIMARY KEY,
                profile_id TEXT,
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
                paywalled INTEGER
            );

            CREATE TABLE IF NOT EXISTS panoramas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                profile_id TEXT,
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
                name TEXT,
                query TEXT,
                profile_id TEXT,
                created_by TEXT,
                created_at TEXT
            );

            CREATE TABLE IF NOT EXISTS anomalies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                profile_id TEXT,
                timestamp TEXT,
                source_name TEXT,
                url TEXT,
                anomaly_type TEXT,
                details TEXT
            );
            """
        )


def _supabase_headers(cfg: DBConfig) -> dict[str, str]:
    return {
        "apikey": cfg.supabase_key,
        "Authorization": f"Bearer {cfg.supabase_key}",
        "Content-Type": "application/json",
        "Prefer": "resolution=merge-duplicates",
    }


def _article_to_row(art: Article, profile_id: str) -> dict[str, Any]:
    return {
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


def save_articles(articles: list[Article], profile_id: str, cfg: DBConfig) -> None:
    """Upsert scanned articles into SQLite, MySQL, or Supabase."""
    if not articles:
        return
    rows = [_article_to_row(a, profile_id) for a in articles]

    if cfg.use_supabase:
        try:
            url = f"{cfg.supabase_url.rstrip('/')}/rest/v1/articles"
            requests.post(url, headers=_supabase_headers(cfg), json=rows, timeout=15)
            return
        except Exception:
            pass

    if cfg.use_mysql:
        init_db(cfg)
        cols = list(rows[0].keys())
        placeholders = ", ".join(["%s"] * len(cols))
        updates = ", ".join(f"{c}=VALUES({c})" for c in cols if c != "id")
        sql = f"INSERT INTO articles ({', '.join(cols)}) VALUES ({placeholders}) ON DUPLICATE KEY UPDATE {updates}"
        with get_mysql_conn(cfg) as conn:
            with conn.cursor() as cur:
                cur.executemany(sql, [[r[c] for c in cols] for r in rows])
        return

    init_db(cfg)
    cols = list(rows[0].keys())
    placeholders = ", ".join(["?"] * len(cols))
    sql = f"INSERT OR REPLACE INTO articles ({', '.join(cols)}) VALUES ({placeholders})"
    with _get_conn(cfg) as conn:
        conn.executemany(sql, [[r[c] for c in cols] for r in rows])


def load_archived_articles(
    cfg: DBConfig,
    profile_id: str | None = None,
    limit: int = 500,
) -> list[Article]:
    """Load stored articles from SQLite, MySQL, or Supabase."""
    if cfg.use_supabase:
        try:
            url = f"{cfg.supabase_url.rstrip('/')}/rest/v1/articles?order=fetched_at.desc&limit={limit}"
            if profile_id:
                url += f"&profile_id=eq.{profile_id}"
            resp = requests.get(url, headers=_supabase_headers(cfg), timeout=15)
            if resp.ok:
                return [_row_to_article(r) for r in resp.json()]
        except Exception:
            pass

    if cfg.use_mysql:
        init_db(cfg)
        with get_mysql_conn(cfg) as conn:
            with conn.cursor() as cur:
                if profile_id:
                    cur.execute(
                        "SELECT * FROM articles WHERE profile_id = %s ORDER BY fetched_at DESC LIMIT %s",
                        (profile_id, int(limit)),
                    )
                else:
                    cur.execute("SELECT * FROM articles ORDER BY fetched_at DESC LIMIT %s", (int(limit),))
                return [_row_to_article(r) for r in cur.fetchall()]

    init_db(cfg)
    with _get_conn(cfg) as conn:
        if profile_id:
            cur = conn.execute(
                "SELECT * FROM articles WHERE profile_id = ? ORDER BY fetched_at DESC LIMIT ?",
                (profile_id, limit),
            )
        else:
            cur = conn.execute("SELECT * FROM articles ORDER BY fetched_at DESC LIMIT ?", (limit,))
        return [_row_to_article(dict(r)) for r in cur.fetchall()]


def save_panorama(
    profile_id: str,
    profile_name: str,
    edition_date: str,
    editorial: str,
    articles: list[Article],
    created_by: str,
    cfg: DBConfig,
) -> None:
    """Save a validated panorama edition to the archive."""
    selected_ids = [a.id for a in articles if a.is_selected]
    row = {
        "profile_id": profile_id,
        "profile_name": profile_name,
        "edition_date": edition_date,
        "editorial": editorial,
        "article_count": len(selected_ids),
        "article_ids": json.dumps(selected_ids),
        "created_by": created_by,
        "created_at": _utc_now(),
    }

    if cfg.use_supabase:
        try:
            url = f"{cfg.supabase_url.rstrip('/')}/rest/v1/panoramas"
            requests.post(url, headers=_supabase_headers(cfg), json=row, timeout=15)
            return
        except Exception:
            pass

    if cfg.use_mysql:
        init_db(cfg)
        with get_mysql_conn(cfg) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO panoramas
                    (profile_id, profile_name, edition_date, editorial, article_count, article_ids, created_by, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        row["profile_id"],
                        row["profile_name"],
                        row["edition_date"],
                        row["editorial"],
                        row["article_count"],
                        row["article_ids"],
                        row["created_by"],
                        row["created_at"],
                    ),
                )
        return

    init_db(cfg)
    with _get_conn(cfg) as conn:
        conn.execute(
            """
            INSERT INTO panoramas
            (profile_id, profile_name, edition_date, editorial, article_count, article_ids, created_by, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                row["profile_id"],
                row["profile_name"],
                row["edition_date"],
                row["editorial"],
                row["article_count"],
                row["article_ids"],
                row["created_by"],
                row["created_at"],
            ),
        )


def load_panoramas(cfg: DBConfig, limit: int = 50) -> list[dict[str, Any]]:
    """Return recent saved panoramas."""
    if cfg.use_supabase:
        try:
            url = f"{cfg.supabase_url.rstrip('/')}/rest/v1/panoramas?order=created_at.desc&limit={limit}"
            resp = requests.get(url, headers=_supabase_headers(cfg), timeout=15)
            if resp.ok:
                return resp.json()
        except Exception:
            pass

    if cfg.use_mysql:
        init_db(cfg)
        with get_mysql_conn(cfg) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM panoramas ORDER BY created_at DESC LIMIT %s", (int(limit),))
                return list(cur.fetchall())

    init_db(cfg)
    with _get_conn(cfg) as conn:
        cur = conn.execute("SELECT * FROM panoramas ORDER BY created_at DESC LIMIT ?", (limit,))
        return [dict(r) for r in cur.fetchall()]


def load_articles_by_ids(article_ids: list[str], cfg: DBConfig) -> list[Article]:
    """Load specific articles by ID list (used to reopen saved panoramas)."""
    if not article_ids:
        return []
    all_arts = load_archived_articles(cfg, limit=2000)
    by_id = {a.id: a for a in all_arts}
    result: list[Article] = []
    for aid in article_ids:
        if aid in by_id:
            art = by_id[aid]
            art.is_selected = True
            result.append(art)
    return result


def save_search(name: str, query: str, profile_id: str, created_by: str, cfg: DBConfig) -> None:
    """Save a Boolean search query for reuse (CCTP Art. 4.2b)."""
    row = {
        "name": name,
        "query": query,
        "profile_id": profile_id,
        "created_by": created_by,
        "created_at": _utc_now(),
    }
    if cfg.use_supabase:
        try:
            url = f"{cfg.supabase_url.rstrip('/')}/rest/v1/saved_searches"
            requests.post(url, headers=_supabase_headers(cfg), json=row, timeout=15)
            return
        except Exception:
            pass

    if cfg.use_mysql:
        init_db(cfg)
        with get_mysql_conn(cfg) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO saved_searches (name, query, profile_id, created_by, created_at) VALUES (%s, %s, %s, %s, %s)",
                    (row["name"], row["query"], row["profile_id"], row["created_by"], row["created_at"]),
                )
        return

    init_db(cfg)
    with _get_conn(cfg) as conn:
        conn.execute(
            "INSERT INTO saved_searches (name, query, profile_id, created_by, created_at) VALUES (?, ?, ?, ?, ?)",
            (row["name"], row["query"], row["profile_id"], row["created_by"], row["created_at"]),
        )


def load_saved_searches(cfg: DBConfig) -> list[dict[str, Any]]:
    """Return saved Boolean searches."""
    if cfg.use_supabase:
        try:
            url = f"{cfg.supabase_url.rstrip('/')}/rest/v1/saved_searches?order=created_at.desc&limit=50"
            resp = requests.get(url, headers=_supabase_headers(cfg), timeout=15)
            if resp.ok:
                return resp.json()
        except Exception:
            pass

    if cfg.use_mysql:
        init_db(cfg)
        with get_mysql_conn(cfg) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM saved_searches ORDER BY created_at DESC LIMIT 50")
                return list(cur.fetchall())

    init_db(cfg)
    with _get_conn(cfg) as conn:
        cur = conn.execute("SELECT * FROM saved_searches ORDER BY created_at DESC LIMIT 50")
        return [dict(r) for r in cur.fetchall()]


def save_anomalies(anomalies: list[Anomaly], profile_id: str, cfg: DBConfig) -> None:
    """Persist ingestion anomalies to SQLite, MySQL, or Supabase."""
    if not anomalies:
        return
    rows = [
        {
            "profile_id": profile_id,
            "timestamp": an.timestamp,
            "source_name": an.source_name,
            "url": an.url,
            "anomaly_type": an.anomaly_type,
            "details": an.details,
        }
        for an in anomalies
    ]
    if cfg.use_supabase:
        try:
            url = f"{cfg.supabase_url.rstrip('/')}/rest/v1/anomalies"
            requests.post(url, headers=_supabase_headers(cfg), json=rows, timeout=15)
            return
        except Exception:
            pass

    if cfg.use_mysql:
        init_db(cfg)
        with get_mysql_conn(cfg) as conn:
            with conn.cursor() as cur:
                cur.executemany(
                    "INSERT INTO anomalies (profile_id, timestamp, source_name, url, anomaly_type, details) VALUES (%s, %s, %s, %s, %s, %s)",
                    [
                        (r["profile_id"], r["timestamp"], r["source_name"], r["url"], r["anomaly_type"], r["details"])
                        for r in rows
                    ],
                )
        return

    init_db(cfg)
    with _get_conn(cfg) as conn:
        conn.executemany(
            "INSERT INTO anomalies (profile_id, timestamp, source_name, url, anomaly_type, details) VALUES (?, ?, ?, ?, ?, ?)",
            [
                (r["profile_id"], r["timestamp"], r["source_name"], r["url"], r["anomaly_type"], r["details"])
                for r in rows
            ],
        )


def save_client_to_db(client_id: str, client_cfg: dict[str, Any], updated_by: str, cfg: DBConfig) -> None:
    """Persist a client profile (name, keywords, sections, target_websites) to DB."""
    row = {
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
    if cfg.use_supabase:
        try:
            url = f"{cfg.supabase_url.rstrip('/')}/rest/v1/clients"
            requests.post(url, headers=_supabase_headers(cfg), json=row, timeout=15)
            return
        except Exception:
            pass

    if cfg.use_mysql:
        init_db(cfg)
        cols = list(row.keys())
        placeholders = ", ".join(["%s"] * len(cols))
        updates = ", ".join(f"{c}=VALUES({c})" for c in cols if c != "id")
        sql = f"INSERT INTO clients ({', '.join(cols)}) VALUES ({placeholders}) ON DUPLICATE KEY UPDATE {updates}"
        with get_mysql_conn(cfg) as conn:
            with conn.cursor() as cur:
                cur.execute(sql, [row[c] for c in cols])
        return

    init_db(cfg)
    cols = list(row.keys())
    placeholders = ", ".join(["?"] * len(cols))
    sql = f"INSERT OR REPLACE INTO clients ({', '.join(cols)}) VALUES ({placeholders})"
    with _get_conn(cfg) as conn:
        conn.execute(sql, [row[c] for c in cols])


def load_clients_from_db(cfg: DBConfig) -> dict[str, dict[str, Any]]:
    """Load saved client profiles from DB keyed by client_id."""
    rows: list[dict[str, Any]] = []
    if cfg.use_supabase:
        try:
            url = f"{cfg.supabase_url.rstrip('/')}/rest/v1/clients?order=id.asc"
            resp = requests.get(url, headers=_supabase_headers(cfg), timeout=15)
            if resp.ok:
                rows = resp.json()
        except Exception:
            pass
    elif cfg.use_mysql:
        init_db(cfg)
        with get_mysql_conn(cfg) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM clients")
                rows = list(cur.fetchall())
    else:
        init_db(cfg)
        with _get_conn(cfg) as conn:
            cur = conn.execute("SELECT * FROM clients")
            rows = [dict(r) for r in cur.fetchall()]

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


def delete_client_from_db(client_id: str, cfg: DBConfig) -> None:
    """Delete a custom client profile from DB."""
    if cfg.use_supabase:
        try:
            url = f"{cfg.supabase_url.rstrip('/')}/rest/v1/clients?id=eq.{client_id}"
            requests.delete(url, headers=_supabase_headers(cfg), timeout=15)
            return
        except Exception:
            pass
    if cfg.use_mysql:
        init_db(cfg)
        with get_mysql_conn(cfg) as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM clients WHERE id = %s", (client_id,))
        return
    init_db(cfg)
    with _get_conn(cfg) as conn:
        conn.execute("DELETE FROM clients WHERE id = ?", (client_id,))


def update_article_selection(
    article_id: str,
    is_selected: bool,
    section: str,
    ai_summary: str,
    cfg: DBConfig,
) -> None:
    """Persist real-time curation edits (Include, Section, Summary) for an article."""
    if cfg.use_supabase:
        try:
            url = f"{cfg.supabase_url.rstrip('/')}/rest/v1/articles?id=eq.{article_id}"
            requests.patch(
                url,
                headers=_supabase_headers(cfg),
                json={"is_selected": 1 if is_selected else 0, "section": section, "ai_summary": ai_summary},
                timeout=10,
            )
            return
        except Exception:
            pass
    if cfg.use_mysql:
        init_db(cfg)
        with get_mysql_conn(cfg) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE articles SET is_selected = %s, section = %s, ai_summary = %s WHERE id = %s",
                    (1 if is_selected else 0, section, ai_summary, article_id),
                )
        return
    init_db(cfg)
    with _get_conn(cfg) as conn:
        conn.execute(
            "UPDATE articles SET is_selected = ?, section = ?, ai_summary = ? WHERE id = ?",
            (1 if is_selected else 0, section, ai_summary, article_id),
        )
