"""AureXus Super-Admin Database Console (/admin) — DDL, DML, DQL & Client Manager."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.config_loader import ASSETS_DIR  # noqa: E402
from src.db import DBConfig, init_db  # noqa: E402

st.set_page_config(
    page_title="MEDUSA® Admin DB Console",
    page_icon=str(ASSETS_DIR / "medusa_logo.png") if (ASSETS_DIR / "medusa_logo.png").exists() else "🛠️",
    layout="wide",
)


def _load_dotenv() -> dict[str, str]:
    env_path = ROOT_DIR / ".env"
    values: dict[str, str] = {}
    if not env_path.exists():
        return values
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        values[k.strip()] = v.strip().strip('"').strip("'")
    return values


_DOTENV = _load_dotenv()


def _get_secret(key: str, default: str = "") -> str:
    if _DOTENV.get(key):
        return _DOTENV[key]
    if os.environ.get(key):
        return os.environ[key]
    try:
        val = st.secrets.get(key, "")
        return str(val) if val else default
    except Exception:
        return default


# --- Header ---
col_logo, col_title = st.columns([1, 7])
with col_logo:
    logo_file = ASSETS_DIR / "medusa_logo.png"
    if logo_file.exists():
        st.image(str(logo_file), width=80)
with col_title:
    st.title("MEDUSA® Admin — Database & Client Console")
    st.caption("Full DDL / DML / DQL Management Console (AureXus Internal Only)")

# --- Super-Admin Authentication Gate ---
super_user = _get_secret("SUPERADMIN_USERNAME", "superadmin")
super_pass = _get_secret("SUPERADMIN_PASSWORD", "aurexus2026")

if "superadmin_authed" not in st.session_state:
    st.session_state["superadmin_authed"] = False

if not st.session_state["superadmin_authed"]:
    _, c_mid, _ = st.columns([1.2, 1.6, 1.2])
    with c_mid:
        with st.form("admin_login_form"):
            st.subheader("Super-Admin Sign In")
            u_in = st.text_input("Username")
            p_in = st.text_input("Password", type="password")
            sub = st.form_submit_button("Sign In to /admin", type="primary", use_container_width=True)
        if sub:
            if u_in == super_user and p_in == super_pass:
                st.session_state["superadmin_authed"] = True
                st.rerun()
            else:
                st.error("Invalid super-admin credentials.")
    st.stop()

with st.sidebar:
    st.success(f"Signed in as **{super_user}**")
    if st.button("🚪 Sign Out (/admin)", use_container_width=True):
        st.session_state["superadmin_authed"] = False
        st.rerun()

db_cfg = DBConfig(
    backend=_get_secret("DB_BACKEND", "sqlite"),
    sqlite_path=_get_secret("SQLITE_PATH", "data/ad38_medusa.db"),
    supabase_url=_get_secret("SUPABASE_URL", ""),
    supabase_key=_get_secret("SUPABASE_KEY", ""),
)
init_db(db_cfg)
db_path = db_cfg.resolved_sqlite_path
st.info(f"**Active SQLite Database:** `{db_path}` | **Configured Backend:** `{db_cfg.backend}`")


def _get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _list_tables() -> list[str]:
    with _get_conn() as conn:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
    return [r[0] for r in rows]


tab_browser, tab_sql, tab_clients = st.tabs(
    [
        "📋 Table Browser & Visual Editor (DML)",
        "💻 SQL Console (DQL / DML / DDL)",
        "👥 Clients Quick View",
    ]
)

with tab_browser:
    tables = _list_tables()
    if not tables:
        st.warning("No tables found in database.")
    else:
        c_t1, c_t2 = st.columns([2, 1])
        with c_t1:
            sel_table = st.selectbox("Select Table", options=tables)
        with c_t2:
            row_limit = st.number_input("Row Limit", min_value=10, max_value=5000, value=200, step=50)

        with _get_conn() as conn:
            schema_df = pd.DataFrame([dict(r) for r in conn.execute(f'PRAGMA table_info("{sel_table}")').fetchall()])
            data_df = pd.read_sql_query(f'SELECT * FROM "{sel_table}" LIMIT {int(row_limit)}', conn)

        with st.expander("Table Schema (Columns & Types)", expanded=False):
            st.dataframe(schema_df, use_container_width=True)

        st.caption(f"Showing {len(data_df)} row(s) from `{sel_table}`. Edit cells, add rows (`+`), or delete rows below:")
        edited_df = st.data_editor(
            data_df,
            num_rows="dynamic",
            use_container_width=True,
            key=f"editor_{sel_table}",
        )

        if st.button("💾 Save Table Changes (Commit DML)", type="primary"):
            try:
                with _get_conn() as conn:
                    conn.execute(f'DELETE FROM "{sel_table}"')
                    if not edited_df.empty:
                        cols = list(edited_df.columns)
                        placeholders = ", ".join(["?"] * len(cols))
                        col_sql = ", ".join(f'"{c}"' for c in cols)
                        conn.executemany(
                            f'INSERT INTO "{sel_table}" ({col_sql}) VALUES ({placeholders})',
                            edited_df.where(pd.notnull(edited_df), None).values.tolist(),
                        )
                    conn.commit()
                st.success(f"Saved {len(edited_df)} row(s) to `{sel_table}`!")
            except Exception as exc:
                st.error(f"Error saving changes: {exc}")

with tab_sql:
    st.subheader("Execute Any SQL (SELECT / INSERT / UPDATE / DELETE / CREATE / ALTER / DROP)")
    q1, q2, q3, q4 = st.columns(4)
    if "admin_sql" not in st.session_state:
        st.session_state["admin_sql"] = "SELECT name, type, sql FROM sqlite_master WHERE type='table';"

    if q1.button("Show All Tables"):
        st.session_state["admin_sql"] = "SELECT name, type, sql FROM sqlite_master WHERE type='table';"
    if q2.button("View Clients"):
        st.session_state["admin_sql"] = "SELECT id, name, language, keywords, sections, target_websites, updated_by, updated_at FROM clients;"
    if q3.button("View Latest Articles"):
        st.session_state["admin_sql"] = "SELECT id, profile_id, title, source, section, is_selected, published_at FROM articles ORDER BY fetched_at DESC LIMIT 25;"
    if q4.button("DDL Example (CREATE)"):
        st.session_state["admin_sql"] = "CREATE TABLE IF NOT EXISTS audit_notes (\n  id INTEGER PRIMARY KEY AUTOINCREMENT,\n  note TEXT,\n  created_at TEXT\n);"

    sql_input = st.text_area("SQL Statement(s)", key="admin_sql", height=160)
    if st.button("▶️ Execute SQL", type="primary"):
        try:
            with _get_conn() as conn:
                trimmed = sql_input.strip()
                upper = trimmed.upper()
                if upper.startswith("SELECT") or upper.startswith("PRAGMA") or upper.startswith("WITH"):
                    res_df = pd.read_sql_query(trimmed, conn)
                    st.success(f"Returned {len(res_df)} row(s).")
                    st.dataframe(res_df, use_container_width=True)
                    st.download_button(
                        "⬇️ Download Result CSV",
                        data=res_df.to_csv(index=False).encode("utf-8-sig"),
                        file_name="sql_result.csv",
                        mime="text/csv",
                    )
                else:
                    conn.executescript(trimmed)
                    conn.commit()
                    st.success("SQL script executed successfully (DDL/DML committed)!")
        except Exception as exc:
            st.error(f"SQL Error: {exc}")

with tab_clients:
    st.subheader("Saved Client Profiles (`clients` table)")
    with _get_conn() as conn:
        clients_df = pd.read_sql_query("SELECT * FROM clients ORDER BY id", conn)
    st.dataframe(clients_df, use_container_width=True)
