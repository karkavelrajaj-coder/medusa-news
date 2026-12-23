"""MEDUSA® Master Super-Admin Console (/admin) — Tenants, Users & Multi-DB DDL/DML/DQL."""

from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.auth_db import (  # noqa: E402
    MASTER_DB_PATH,
    create_or_update_user,
    create_tenant,
    delete_user,
    hash_password,
    init_master_db,
    list_tenants,
    list_users,
    load_liveliness_summary,
    load_user_activity,
)
from src.config_loader import ASSETS_DIR  # noqa: E402

st.set_page_config(
    page_title="MEDUSA® Master Admin Console",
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
    st.title("MEDUSA® Master Admin — Tenants, Users & DB Console")
    st.caption("Provision New Client Workspaces, Manage Accounts & Execute DDL / DML / DQL")

# --- Super-Admin Auth Gate ---
super_user = _get_secret("SUPERADMIN_USERNAME", "superadmin")
super_pass = _get_secret("SUPERADMIN_PASSWORD", "aurexus2026")

if "superadmin_authed" not in st.session_state:
    st.session_state["superadmin_authed"] = False

if not st.session_state["superadmin_authed"]:
    st.markdown(
        "<style>[data-testid='stSidebar'], [data-testid='stSidebarCollapsedControl'], "
        "[data-testid='stAppDeployButton'] { display: none !important; }</style>",
        unsafe_allow_html=True,
    )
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

init_master_db()
tenants_list = list_tenants(only_active=False)

with st.sidebar:
    st.success(f"Signed in as **{super_user}**")
    st.caption(f"Database: `{MASTER_DB_PATH.name}`")
    if st.button("🚪 Sign Out (/admin)", use_container_width=True):
        st.session_state["superadmin_authed"] = False
        st.rerun()


active_db_path = MASTER_DB_PATH
st.info(f"**Unified Relational Database:** `{active_db_path}` (Foreign Keys: `ON`)")


def _get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(active_db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def _list_tables() -> list[str]:
    with _get_conn() as conn:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
    return [r[0] for r in rows]


tab_tenants, tab_liveliness, tab_browser, tab_sql, tab_profiles = st.tabs(
    [
        "🏢 Tenants & Users Provisioning",
        "📈 Client Liveliness & Usage",
        "📋 Table Browser & Visual Editor (DML)",
        "💻 SQL Console (DQL / DML / DDL)",
        "👥 Tenant Profiles Quick View",
    ]
)

with tab_tenants:
    c_left, c_right = st.columns(2)
    with c_left:
        st.subheader("1. Create New Client Workspace (Tenant + DB)")
        with st.form("create_tenant_form"):
            t_name = st.text_input("Client / Organization Name", placeholder="e.g., LVMH or Ville de Lyon")
            t_lang = st.selectbox("Default Language", options=["fr", "en"])
            t_kws = st.text_input("Initial Keywords (comma-separated)", placeholder="Defaults to Client Name")
            t_secs = st.text_input("Initial Sections (comma-separated)", value="Actualités Client, Concurrents, Tendances")
            t_sites = st.text_input("Target Websites (optional, comma-separated)", placeholder="Leave empty = all web")
            t_sub = st.form_submit_button("➕ Create Client & Isolated DB", type="primary", use_container_width=True)
        if t_sub and t_name.strip():
            new_tid = create_tenant(
                name=t_name.strip(),
                default_language=t_lang,
                initial_keywords=[k.strip() for k in t_kws.split(",") if k.strip()],
                initial_sections=[s.strip() for s in t_secs.split(",") if s.strip()],
                target_websites=[w.strip() for w in t_sites.split(",") if w.strip()],
                created_by=super_user,
            )
            st.success(f"Created tenant `{new_tid}` with isolated DB `data/tenants/{new_tid}.db`!")
            st.rerun()

    with c_right:
        st.subheader("2. Create / Update User Login")
        with st.form("create_user_form"):
            u_name = st.text_input("Username", placeholder="e.g., LVMH_user1 or manager3")
            u_pass = st.text_input("Password (leave blank to keep existing)", type="password")
            u_role = st.selectbox(
                "Role",
                options=["client_user", "global_manager"],
                format_func=lambda r: "Client User (Locked to 1 Tenant)" if r == "client_user" else "Global Manager (All Clients)",
            )
            t_opts = [tn["id"] for tn in tenants_list]
            u_tid = st.selectbox("Assigned Tenant (for Client User)", options=t_opts)
            u_active = st.checkbox("Active", value=True)
            u_sub = st.form_submit_button("💾 Save User Account", type="primary", use_container_width=True)
        if u_sub and u_name.strip():
            try:
                create_or_update_user(u_name.strip(), u_pass, u_role, u_tid, is_active=u_active)
                st.success(f"Saved user `{u_name.strip()}` ({u_role})!")
                st.rerun()
            except Exception as exc:
                st.error(str(exc))

    st.divider()
    c_t_tbl, c_u_tbl = st.columns(2)
    with c_t_tbl:
        st.markdown("**Registered Client Tenants**")
        st.dataframe(pd.DataFrame(tenants_list), use_container_width=True)
    with c_u_tbl:
        st.markdown("**Registered Users (`master_auth.db`)**")
        users_df = pd.DataFrame(list_users())
        st.dataframe(users_df, use_container_width=True)
        if not users_df.empty:
            del_u = st.selectbox("Delete User", options=users_df["username"].tolist())
            if st.button("🗑️ Delete Selected User"):
                delete_user(del_u)
                st.success(f"Deleted `{del_u}`.")
                st.rerun()

with tab_liveliness:
    st.subheader("Client Liveliness & Page Usage Analytics")
    summary_rows = load_liveliness_summary()
    logs_rows = load_user_activity(limit=500)

    if summary_rows:
        sum_df = pd.DataFrame(summary_rows)
        active_users = int((sum_df["last_active_at"].fillna("") != "").sum())
        c_k1, c_k2, c_k3 = st.columns(3)
        c_k1.metric("Total Registered Users", len(sum_df))
        c_k2.metric("Users Active at Least Once", active_users)
        c_k3.metric("Total Recorded Events", len(logs_rows))

        st.markdown("**Per-User Last Seen & Last Page Used**")
        st.dataframe(sum_df, use_container_width=True)

    if logs_rows:
        logs_df = pd.DataFrame(logs_rows)
        c_f1, c_f2 = st.columns(2)
        with c_f1:
            filter_tenant = st.multiselect(
                "Filter by Tenant",
                options=sorted([t_val for t_val in logs_df["tenant_id"].unique() if t_val]),
            )
        with c_f2:
            filter_user = st.multiselect(
                "Filter by User",
                options=sorted(logs_df["username"].unique().tolist()),
            )
        filtered_logs = logs_df.copy()
        if filter_tenant:
            filtered_logs = filtered_logs[filtered_logs["tenant_id"].isin(filter_tenant)]
        if filter_user:
            filtered_logs = filtered_logs[filtered_logs["username"].isin(filter_user)]

        page_views = filtered_logs[filtered_logs["action_type"] == "page_view"]
        if not page_views.empty:
            st.markdown("**Most Visited Pages**")
            st.bar_chart(page_views["page_name"].value_counts())

        st.markdown("**Recent Activity Audit Log**")
        st.dataframe(filtered_logs, use_container_width=True)
        st.download_button(
            "⬇️ Download Activity Log CSV",
            data=filtered_logs.to_csv(index=False).encode("utf-8-sig"),
            file_name="client_liveliness_log.csv",
            mime="text/csv",
        )
    else:
        st.info("No client activity recorded yet. Log in on the main app to see liveliness metrics.")

with tab_browser:
    tables = _list_tables()
    if not tables:
        st.warning("No tables found in selected database.")
    else:
        c_t1, c_t2 = st.columns([2, 1])
        with c_t1:
            sel_table = st.selectbox("Select Table", options=tables)
        with c_t2:
            row_limit = st.number_input("Row Limit", min_value=10, max_value=5000, value=300, step=50)

        with _get_conn() as conn:
            schema_df = pd.DataFrame([dict(r) for r in conn.execute(f'PRAGMA table_info("{sel_table}")').fetchall()])
            data_df = pd.read_sql_query(f'SELECT * FROM "{sel_table}" LIMIT {int(row_limit)}', conn)

        with st.expander("Table Schema (Columns & Types)", expanded=False):
            st.dataframe(schema_df, use_container_width=True)

        # --- Dynamic Column Value Filters (Works for all tables) ---
        filtered_df = data_df.copy()
        is_filtered = False
        with st.expander("🔍 Filter Rows (By Any Column Value or Text)", expanded=False):
            f_c1, f_c2 = st.columns([1.5, 2])
            with f_c1:
                search_txt = st.text_input(
                    "Quick Text Search (all columns)",
                    placeholder="Type any keyword...",
                    key=f"tbl_search_{sel_table}",
                )
            with f_c2:
                filter_cols = st.multiselect(
                    "Filter by Column(s)",
                    options=list(data_df.columns),
                    key=f"tbl_fcols_{sel_table}",
                )

            if search_txt.strip():
                is_filtered = True
                mask = filtered_df.astype(str).apply(
                    lambda col: col.str.contains(search_txt.strip(), case=False, na=False)
                ).any(axis=1)
                filtered_df = filtered_df[mask]

            for f_col in filter_cols:
                uniq_vals = sorted(filtered_df[f_col].dropna().astype(str).unique().tolist())
                chosen_vals = st.multiselect(
                    f"Values for `{f_col}`",
                    options=uniq_vals,
                    key=f"tbl_fval_{sel_table}_{f_col}",
                )
                if chosen_vals:
                    is_filtered = True
                    filtered_df = filtered_df[filtered_df[f_col].astype(str).isin(chosen_vals)]

        st.caption(
            f"Showing **{len(filtered_df)}** of {len(data_df)} row(s) from `{sel_table}`"
            + (" *(filtered — only shown rows will be updated on Save)*" if is_filtered else "")
        )

        edited_df = st.data_editor(
            filtered_df,
            num_rows="dynamic",
            use_container_width=True,
            key=f"ed_master_{sel_table}",
        )
        if st.button("💾 Save Table Changes (Commit DML)", type="primary"):
            try:
                save_df = edited_df.copy()
                if sel_table == "users" and "password" in save_df.columns:
                    save_df["password_hash"] = save_df["password"].apply(
                        lambda p: hash_password(str(p)) if pd.notnull(p) and str(p).strip() else ""
                    )
                pk_cols = schema_df[schema_df["pk"] > 0].sort_values("pk")["name"].tolist()
                with _get_conn() as conn:
                    if is_filtered and pk_cols:
                        # Smart partial update: delete only the previously displayed filtered rows, then insert edited_df
                        where_clause = " AND ".join(f'"{pk}" = ?' for pk in pk_cols)
                        orig_pks = filtered_df[pk_cols].where(pd.notnull(filtered_df[pk_cols]), None).values.tolist()
                        if orig_pks:
                            conn.executemany(f'DELETE FROM "{sel_table}" WHERE {where_clause}', orig_pks)
                    elif not is_filtered:
                        conn.execute(f'DELETE FROM "{sel_table}"')
                    else:
                        st.warning("This table has no primary key; clear filters before saving.")
                        st.stop()

                    if not save_df.empty:
                        cols = list(save_df.columns)
                        placeholders = ", ".join(["?"] * len(cols))
                        col_sql = ", ".join(f'"{c}"' for c in cols)
                        conn.executemany(
                            f'INSERT OR REPLACE INTO "{sel_table}" ({col_sql}) VALUES ({placeholders})',
                            save_df.where(pd.notnull(save_df), None).values.tolist(),
                        )
                    conn.commit()
                st.success(f"Saved {len(save_df)} row(s) to `{sel_table}`!")
            except Exception as exc:
                st.error(f"Error saving changes: {exc}")

with tab_sql:
    st.subheader(f"Execute SQL on `{active_db_path.name}` (SELECT / INSERT / UPDATE / DELETE / CREATE / ALTER / DROP)")
    if "master_sql" not in st.session_state:
        st.session_state["master_sql"] = "SELECT name, type, sql FROM sqlite_master WHERE type='table';"
    sql_input = st.text_area("SQL Statement(s)", key="master_sql", height=160)
    if st.button("▶️ Execute SQL", type="primary"):
        try:
            with _get_conn() as conn:
                trimmed = sql_input.strip()
                upper = trimmed.upper()
                if upper.startswith(("SELECT", "PRAGMA", "WITH")):
                    res_df = pd.read_sql_query(trimmed, conn)
                    st.success(f"Returned {len(res_df)} row(s).")
                    st.dataframe(res_df, use_container_width=True)
                else:
                    conn.executescript(trimmed)
                    conn.commit()
                    st.success("SQL script executed successfully!")
        except Exception as exc:
            st.error(f"SQL Error: {exc}")

with tab_profiles:
    st.subheader("All Client Watch Profiles (`client_profiles` table)")
    with _get_conn() as conn:
        if "client_profiles" in _list_tables():
            st.dataframe(pd.read_sql_query("SELECT * FROM client_profiles ORDER BY tenant_id, id", conn), use_container_width=True)
