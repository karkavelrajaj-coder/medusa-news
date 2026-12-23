"""MEDUSA® News Master — Multi-Tenant Press Monitoring & Panorama Platform."""

from __future__ import annotations

from datetime import datetime
from email.utils import parsedate_to_datetime
import json
import os
from pathlib import Path
import re
import threading

import altair as alt
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from src.analyzer import analyze_articles, generate_editorial_summary
from src.auth_db import (
    authenticate_user,
    ensure_tenant_profiles,
    init_master_db,
    list_tenants,
    log_user_activity,
)
from src.config_loader import ASSETS_DIR
from src.db import (
    DEFAULT_DB_CONFIG,
    delete_client_from_db,
    load_archived_articles,
    load_articles_by_ids,
    load_panoramas,
    load_saved_searches,
    save_anomalies,
    save_articles,
    save_client_to_db,
    save_panorama,
    save_search,
    update_article_selection,
)
from src.exporter import (
    export_csv_bytes,
    export_excel_bytes,
    export_markdown,
    render_html_newsletter,
)
from src.i18n import UI_TEXT
from src.ingestion import run_ingestion
from src.models import Anomaly, Article

st.set_page_config(
    page_title="MEDUSA® News — Plateforme Multi-Clients",
    page_icon=str(ASSETS_DIR / "medusa_logo.png") if (ASSETS_DIR / "medusa_logo.png").exists() else "📰",
    layout="wide",
)


def _load_dotenv() -> dict[str, str]:
    env_path = Path(__file__).resolve().parent / ".env"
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


_DOTENV_CACHE = _load_dotenv()


def _get_secret(key: str, default: str = "") -> str:
    if _DOTENV_CACHE.get(key):
        return _DOTENV_CACHE[key]
    if os.environ.get(key):
        return os.environ[key]
    try:
        val = st.secrets.get(key, "")
        return str(val) if val else default
    except Exception:
        return default


def _boolean_match(article: Article, query: str) -> bool:
    q = (query or "").strip()
    if not q:
        return True
    haystack = f"{article.title} {article.ai_summary} {article.full_text} {article.source} {article.author}".lower()

    not_parts = re.split(r"\s+(?:SAUF|NOT)\s+", q, flags=re.IGNORECASE)
    include_expr = not_parts[0]
    for excl in not_parts[1:]:
        term = excl.strip().strip('"').lower()
        if term and term in haystack:
            return False

    or_groups = re.split(r"\s+(?:OU|OR)\s+", include_expr, flags=re.IGNORECASE)
    for group in or_groups:
        and_terms = re.split(r"\s+(?:ET|AND)\s+", group, flags=re.IGNORECASE)
        if all(t.strip().strip('"').lower() in haystack for t in and_terms if t.strip()):
            return True
    return False


def _is_current_month(art: Article) -> bool:
    """Return True if article's publication date (or fetched_at if missing) is in the current month."""
    now = datetime.now()
    raw = (art.published_at or "").strip() or (art.fetched_at or "").strip()
    if not raw:
        return False
    try:
        dt = parsedate_to_datetime(raw)
        return dt.year == now.year and dt.month == now.month
    except Exception:
        ym_iso = now.strftime("%Y-%m")
        month_abbr = now.strftime("%b")
        year_str = now.strftime("%Y")
        return raw.startswith(ym_iso) or (month_abbr in raw and year_str in raw)


# --- Initialize Master Auth DB ---
init_master_db()

# --- Header with Top-Right FR / EN Language Toggle ---
if "ui_lang" not in st.session_state:
    st.session_state["ui_lang"] = "FR"

col_logo, col_title, col_lang = st.columns([1, 6, 1.3])
with col_lang:
    ui_lang = st.radio(
        "UI Language",
        options=["FR", "EN"],
        key="ui_lang",
        horizontal=True,
        label_visibility="collapsed",
    )
t = UI_TEXT[ui_lang]

with col_logo:
    logo_file = ASSETS_DIR / "medusa_logo.png"
    if logo_file.exists():
        st.image(str(logo_file), width=88)
with col_title:
    st.title(t["app_title"])
    st.caption(t["app_subtitle"])

# --- Authentication Gate (master_auth.db) ---
if "auth_user" not in st.session_state:
    st.session_state["auth_user"] = None

if not st.session_state["auth_user"]:
    st.markdown(
        "<style>[data-testid='stSidebar'], [data-testid='stSidebarCollapsedControl'], "
        "[data-testid='stAppDeployButton'] { display: none !important; }</style>",
        unsafe_allow_html=True,
    )
    _, login_col, _ = st.columns([1.2, 1.6, 1.2])
    with login_col:
        with st.form("login_form"):
            st.subheader(t["login_title"])
            in_user = st.text_input(t["login_user"])
            in_pass = st.text_input(t["login_pass"], type="password")
            login_sub = st.form_submit_button(t["login_btn"], type="primary", use_container_width=True)
        if login_sub:
            user_rec = authenticate_user(in_user, in_pass)
            if user_rec:
                st.session_state["auth_user"] = user_rec
                st.session_state["articles"] = []
                st.session_state["anomalies"] = []
                st.session_state["last_logged_nav"] = None
                log_user_activity(
                    user_rec["username"],
                    user_rec["role"],
                    user_rec.get("tenant_id", ""),
                    "login",
                    page_name="Login",
                )
                st.rerun()
            else:
                st.error(t["login_err"])
    st.stop()

st.markdown(
    "<style>[data-testid='stAppDeployButton'] { display: none !important; }</style>",
    unsafe_allow_html=True,
)

auth_user = st.session_state["auth_user"]
current_user = auth_user["username"]
user_role = auth_user["role"]  # 'client_user' or 'global_manager'

# --- Resolve Active Tenant & Isolated Database ---
all_tenants = list_tenants(only_active=True)
if not all_tenants:
    st.error("No active client tenants configured. Contact Super-Admin (/admin).")
    st.stop()

tenant_map = {tn["id"]: tn for tn in all_tenants}

with st.sidebar:
    c_sb_head, c_sb_out = st.columns([3, 1.6])
    with c_sb_head:
        st.header(t["sidebar_header"])
        role_badge = t["role_global"] if user_role == "global_manager" else t["role_client"]
        st.caption(f"{t['logged_in_as']}: **{current_user}** (`{role_badge}`)")
    with c_sb_out:
        if st.button(t["logout_btn"], use_container_width=True):
            st.session_state["auth_user"] = None
            st.session_state["articles"] = []
            st.session_state["anomalies"] = []
            st.rerun()

    if user_role == "global_manager":
        tenant_ids = list(tenant_map.keys())
        if "active_tenant_id" not in st.session_state or st.session_state["active_tenant_id"] not in tenant_ids:
            st.session_state["active_tenant_id"] = tenant_ids[0]
        active_tenant_id = st.selectbox(
            t["workspace_lbl"],
            options=tenant_ids,
            key="active_tenant_id",
            format_func=lambda tid: f"{tenant_map[tid]['name']} ({tid})",
            disabled=bool(st.session_state.get("scan_job", {}).get("running", False)),
        )
    else:
        active_tenant_id = auth_user.get("tenant_id", "")
        if active_tenant_id not in tenant_map:
            st.error("Your assigned client workspace is inactive or missing.")
            st.stop()
        st.info(f"**{t['workspace_lbl']}:** {tenant_map[active_tenant_id]['name']}")

    # Reset in-memory scan when switching tenants
    if st.session_state.get("loaded_tenant_id") != active_tenant_id:
        st.session_state["loaded_tenant_id"] = active_tenant_id
        st.session_state["clients"] = ensure_tenant_profiles(active_tenant_id)
        st.session_state["articles"] = []
        st.session_state["anomalies"] = []
        st.session_state["editorial"] = ""
        st.session_state.pop("selected_client_id", None)

db_cfg = DEFAULT_DB_CONFIG
clients: dict[str, dict] = st.session_state["clients"]

with st.sidebar:
    is_scanning = bool(st.session_state.get("scan_job", {}).get("running", False))
    client_ids = list(clients.keys()) + ["__NEW__"]
    if "pending_client_id" in st.session_state:
        pending_cid = st.session_state.pop("pending_client_id")
        if pending_cid in client_ids:
            st.session_state["selected_client_id"] = pending_cid
    if "selected_client_id" not in st.session_state or st.session_state["selected_client_id"] not in client_ids:
        st.session_state["selected_client_id"] = client_ids[0]

    selected_client_id = st.selectbox(
        t["client_profile"],
        options=client_ids,
        key="selected_client_id",
        format_func=lambda cid: t["add_new_client_opt"] if cid == "__NEW__" else clients[cid]["name"],
        disabled=is_scanning,
    )

    if selected_client_id == "__NEW__":
        with st.form("new_client_form"):
            st.subheader(t["new_client_title"])
            new_name = st.text_input(t["client_name_lbl"], placeholder="e.g., Veille Concurrents")
            new_lang = st.selectbox(t["client_lang_lbl"], options=["fr", "en"])
            new_kws = st.text_input(t["client_kws_lbl"], placeholder="Defaults to Name")
            new_secs = st.text_input(t["client_secs_lbl"], value="Actualités Client, Concurrents, Tendances")
            new_sites = st.text_input(t["client_sites_lbl"], placeholder=t["client_sites_ph"])
            create_sub = st.form_submit_button(t["create_client_btn"], type="primary", use_container_width=True)

        if create_sub:
            if not new_name.strip():
                st.warning("Please enter a Name.")
                st.stop()
            base_slug = re.sub(r"[^a-z0-9]+", "_", new_name.lower()).strip("_") or "custom_watch"
            slug = base_slug
            counter = 2
            while slug in clients:
                slug = f"{base_slug}_{counter}"
                counter += 1

            kw_list = [k.strip() for k in new_kws.split(",") if k.strip()] or [new_name.strip()]
            sec_list = [s.strip() for s in new_secs.split(",") if s.strip()] or ["Actualités"]
            site_list = [s.strip() for s in new_sites.split(",") if s.strip()]

            clients[slug] = {
                "name": new_name.strip(),
                "language": new_lang,
                "schedule": "À la demande",
                "recipients": 10,
                "default_window": "7d",
                "target_volume": {"avg": 15, "max": 20},
                "requires_validation": True,
                "template_style": "cctp_panorama",
                "keywords": kw_list,
                "sections": sec_list,
                "target_websites": site_list,
                "rss_feeds": [],
            }
            save_client_to_db(active_tenant_id, slug, clients[slug], current_user, db_cfg)
            st.session_state["pending_client_id"] = slug
            st.rerun()
        st.stop()

    client_cfg = dict(clients[selected_client_id])

    st.info(
        f"**{t['schedule']}:** {client_cfg.get('schedule', 'N/A')}  \n"
        f"**{t['recipients']}:** {client_cfg.get('recipients', 'N/A')}  \n"
        f"**{t['target_volume']}:** {client_cfg.get('target_volume', {}).get('avg', 'N/A')} {t['avg_short']} / "
        f"{client_cfg.get('target_volume', {}).get('max', 'N/A')} {t['max_short']}"
    )

    def _render_live_list_editor(
        title: str,
        list_field: str,
        active_label: str,
        placeholder: str,
        fallback_item: str | None = None,
    ) -> None:
        with st.expander(title, expanded=False):
            cur_items = list(client_cfg.get(list_field, []))
            ms_k = f"ms_{active_tenant_id}_{list_field}_{selected_client_id}"
            in_k = f"in_{active_tenant_id}_{list_field}_{selected_client_id}"
            p_ms_k = f"pending_{ms_k}"
            p_in_k = f"pending_{in_k}"

            if p_ms_k in st.session_state:
                st.session_state[ms_k] = st.session_state.pop(p_ms_k)
            if p_in_k in st.session_state:
                st.session_state[in_k] = st.session_state.pop(p_in_k)

            kept = st.multiselect(active_label, options=cur_items, default=cur_items, key=ms_k)
            if kept != cur_items:
                final_kept = kept if kept or not fallback_item else [fallback_item]
                clients[selected_client_id][list_field] = final_kept
                client_cfg[list_field] = final_kept
                save_client_to_db(active_tenant_id, selected_client_id, clients[selected_client_id], current_user, db_cfg)

            c_in, c_btn = st.columns([3, 1.3])
            with c_in:
                new_val = st.text_input(
                    title,
                    placeholder=placeholder,
                    label_visibility="collapsed",
                    key=in_k,
                )
            with c_btn:
                if st.button(
                    t["add_kw_btn"],
                    key=f"btn_{active_tenant_id}_{list_field}_{selected_client_id}",
                    use_container_width=True,
                ):
                    cleaned = new_val.strip()
                    if cleaned:
                        updated = list(clients[selected_client_id].get(list_field, []))
                        if cleaned not in updated:
                            updated.append(cleaned)
                            clients[selected_client_id][list_field] = updated
                            save_client_to_db(active_tenant_id, selected_client_id, clients[selected_client_id], current_user, db_cfg)
                        st.session_state[p_ms_k] = updated
                        st.session_state[p_in_k] = ""
                        st.rerun()

    _render_live_list_editor(
        t["manage_keywords"],
        "keywords",
        t["active_keywords"],
        t["add_keyword_ph"],
        fallback_item=client_cfg.get("name", "News"),
    )
    _render_live_list_editor(
        t["manage_sections"],
        "sections",
        t["active_sections"],
        t["add_section_ph"],
        fallback_item="Actualités",
    )
    _render_live_list_editor(
        t["manage_websites"],
        "target_websites",
        t["active_websites"],
        t["add_website_ph"],
        fallback_item=None,
    )

    if len(clients) > 1:
        if st.button(t["delete_client_btn"], use_container_width=True):
            clients.pop(selected_client_id, None)
            delete_client_from_db(active_tenant_id, selected_client_id, db_cfg)
            st.session_state["pending_client_id"] = list(clients.keys())[0]
            st.rerun()

    custom_query = st.text_input(
        t["custom_query"],
        placeholder=t["custom_query_ph"],
        help=t["custom_query_help"],
        disabled=is_scanning,
    )

    st.subheader(t["sources_header"])
    window_options = ["1d", "7d", "30d", "all"]
    default_win = client_cfg.get("default_window", "7d")
    if "saved_time_window" not in st.session_state or st.session_state["saved_time_window"] not in window_options:
        st.session_state["saved_time_window"] = default_win if default_win in window_options else "7d"
    win_idx = window_options.index(st.session_state["saved_time_window"])
    time_window = st.selectbox(
        t["time_window"],
        options=window_options,
        index=win_idx,
        key=f"win_sel_{ui_lang}",
        format_func=lambda w: {
            "1d": t["win_1d"],
            "7d": t["win_7d"],
            "30d": t["win_30d"],
            "all": t["win_all"],
        }[w],
        disabled=is_scanning,
    )
    st.session_state["saved_time_window"] = time_window
    max_per_source = st.slider(t["max_per_source"], 3, 25, 10, disabled=is_scanning)
    run_btn = st.button(
        t["scan_running_btn"] if is_scanning else t["run_btn"],
        type="primary",
        use_container_width=True,
        disabled=is_scanning,
    )

# --- Background AI & Pipeline Settings (Hidden from UI) ---
bg_provider = _get_secret("AI_PROVIDER", "heuristic").lower()
bg_api_key = ""
if bg_provider == "gemini":
    bg_api_key = _get_secret("GEMINI_API_KEY", "")
elif bg_provider == "groq":
    bg_api_key = _get_secret("GROQ_API_KEY", "")
if bg_provider in ("gemini", "groq") and not bg_api_key:
    bg_provider = "heuristic"

try:
    bg_min_rel = float(_get_secret("MIN_RELEVANCE", "0.35"))
except ValueError:
    bg_min_rel = 0.35
try:
    bg_batch_size = max(1, int(_get_secret("AI_BATCH_SIZE", "6")))
except ValueError:
    bg_batch_size = 6
bg_use_gdelt = _get_secret("USE_GDELT", "false").lower() == "true"

# --- Session State Initialization ---
if "articles" not in st.session_state:
    st.session_state["articles"] = []
    st.session_state["anomalies"] = []
    st.session_state["ingest_stats"] = {}
    st.session_state["ai_stats"] = {}
    st.session_state["editorial"] = ""
if "scan_job" not in st.session_state:
    st.session_state["scan_job"] = {"running": False}


def _run_scan_worker(
    job: dict,
    cfg: dict,
    tenant_id: str,
    client_id: str,
    max_items: int,
    use_gdelt: bool,
    window: str,
    provider: str,
    api_key: str,
    min_rel: float,
    batch_sz: int,
    db_config,
) -> None:
    """Execute ingestion, AI analysis, and DB persistence in a background thread."""
    try:
        job["stage"] = 1
        ingest_res = run_ingestion(
            cfg,
            max_per_source=max_items,
            extract_full_text=True,
            use_gdelt=use_gdelt,
            time_window=window,
        )
        job["ingest_stats"] = ingest_res.stats

        job["stage"] = 2
        analyzed, ai_stats = analyze_articles(
            ingest_res.articles,
            cfg,
            provider=provider,
            api_key=api_key,
            min_relevance=min_rel,
            batch_size=batch_sz,
        )
        job["ai_stats"] = ai_stats

        job["stage"] = 3
        editorial = generate_editorial_summary(
            analyzed,
            cfg,
            provider=provider,
            api_key=api_key,
        )

        save_articles(analyzed, tenant_id, client_id, db_config)
        save_anomalies(ingest_res.anomalies, tenant_id, client_id, db_config)

        job["articles"] = analyzed
        job["anomalies"] = ingest_res.anomalies
        job["editorial"] = editorial
        job["done"] = True
    except Exception as exc:
        job["error"] = str(exc)
    finally:
        job["running"] = False


# --- Launch Background Scan (Uninterruptible by UI Clicks) ---
if run_btn and not st.session_state["scan_job"].get("running"):
    scan_cfg = dict(client_cfg)
    if custom_query.strip():
        queries = list(scan_cfg.get("google_news_queries", []))
        queries.insert(0, custom_query.strip())
        scan_cfg["google_news_queries"] = queries

    job_state: dict = {
        "running": True,
        "done": False,
        "stage": 1,
        "error": "",
        "ingest_stats": {},
        "ai_stats": {},
    }
    log_user_activity(
        current_user,
        user_role,
        active_tenant_id,
        "run_scan",
        page_name=NAV_KEYS[st.session_state.get("active_nav_idx", 0)] if "NAV_KEYS" in globals() else "Validation & Tri",
        details=f"profile={selected_client_id}, window={time_window}",
    )
    st.session_state["scan_job"] = job_state
    worker = threading.Thread(
        target=_run_scan_worker,
        args=(
            job_state,
            scan_cfg,
            active_tenant_id,
            selected_client_id,
            max_per_source,
            bg_use_gdelt,
            time_window,
            bg_provider,
            bg_api_key,
            bg_min_rel,
            bg_batch_size,
            db_cfg,
        ),
        daemon=True,
    )
    worker.start()
    st.rerun()


@st.fragment(run_every=1.2)
def _poll_background_scan() -> None:
    """Poll background scan thread with live spinner + progress bar."""
    cur_t = UI_TEXT[st.session_state.get("ui_lang", "FR")]
    job = st.session_state.get("scan_job", {})
    if job.get("running"):
        stage = int(job.get("stage", 1))
        stage_msg = {1: cur_t["step1"], 2: cur_t["step2"], 3: cur_t["step3"]}.get(stage, cur_t["running_status"])
        st.progress(stage / 3.0, text=f"⏳ {cur_t['running_status']} ({stage}/3)")
        with st.spinner(stage_msg):
            st.caption(stage_msg)
    elif job.get("done"):
        st.session_state["articles"] = job.pop("articles", [])
        st.session_state["anomalies"] = job.pop("anomalies", [])
        st.session_state["ingest_stats"] = job.get("ingest_stats", {})
        st.session_state["ai_stats"] = job.get("ai_stats", {})
        st.session_state["editorial"] = job.pop("editorial", "")
        job["done"] = False
        st.success(cur_t["done_status"])
        st.rerun()
    elif job.get("error"):
        err_msg = job.pop("error")
        st.error(f"Scan error: {err_msg}")


_poll_background_scan()

articles: list[Article] = st.session_state["articles"]
anomalies: list[Anomaly] = st.session_state["anomalies"]

# --- Top KPI Row ---
ingest_stats = st.session_state.get("ingest_stats", {})
ai_stats = st.session_state.get("ai_stats", {})
selected_count = sum(1 for a in articles if a.is_selected)

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric(t["kpi_urls"], ingest_stats.get("unique_urls", len(articles)))
k2.metric(t["kpi_dups"], ai_stats.get("duplicates_removed", 0))
k3.metric(t["kpi_selected"], selected_count)
k4.metric(t["kpi_paywalls"], ingest_stats.get("paywalled", 0))
k5.metric(t["kpi_anomalies"], len(anomalies))

# --- Persistent Navigation Bar (Preserves active page across FR/EN toggle & re-renders labels cleanly) ---
NAV_KEYS = ["tab_curation", "tab_newsletter", "tab_archive", "tab_analytics", "tab_anomalies"]
if "active_nav_idx" not in st.session_state:
    st.session_state["active_nav_idx"] = 0

active_nav_idx = st.radio(
    "Navigation",
    options=list(range(len(NAV_KEYS))),
    index=st.session_state["active_nav_idx"],
    key=f"nav_radio_{ui_lang}",
    horizontal=True,
    label_visibility="collapsed",
    format_func=lambda idx: t[NAV_KEYS[idx]],
    disabled=is_scanning,
)
st.session_state["active_nav_idx"] = active_nav_idx
nav_marker = (active_tenant_id, active_nav_idx)
if st.session_state.get("last_logged_nav") != nav_marker:
    st.session_state["last_logged_nav"] = nav_marker
    log_user_activity(
        current_user,
        user_role,
        active_tenant_id,
        "page_view",
        page_name=UI_TEXT["FR"][NAV_KEYS[active_nav_idx]],
    )
st.divider()

if active_nav_idx == 0:
    if not articles:
        st.info(t["empty_prompt"])
    else:
        st.subheader(t["curation_title"])
        f_col1, f_col2, f_col3 = st.columns([2, 1, 1])
        with f_col1:
            bool_query = st.text_input(t["bool_search"], placeholder=t["bool_ph"])
        with f_col2:
            sec_filter = st.multiselect(t["sec_filter"], options=client_cfg.get("sections", []))
        with f_col3:
            only_selected = st.checkbox(t["only_selected"], value=True)

        filtered = [
            a
            for a in articles
            if _boolean_match(a, bool_query)
            and (not sec_filter or a.section in sec_filter)
            and (not only_selected or a.is_selected)
        ]
        st.caption(t["showing_count"].format(shown=len(filtered), total=len(articles)))

        sections_list = client_cfg.get("sections", ["Actualités"])
        for idx, art in enumerate(filtered):
            with st.container(border=True):
                c_left, c_right = st.columns([4, 1])
                with c_left:
                    badges = f"**{art.source}**"
                    if art.published_at:
                        badges += f" • {art.published_at[:16]}"
                    badges += f" • {t['score_lbl']}: `{art.relevance_score}` • {t['tone_lbl']}: `{art.sentiment}`"
                    if art.paywalled:
                        badges += f" • {t['paywall_badge']}"
                    if art.is_polemic:
                        badges += f" • {t['polemic_badge']}"
                    st.markdown(f"#### [{art.title}]({art.url})")
                    st.caption(badges)
                    if art.matched_keywords:
                        st.caption(f"{t['kw_lbl']}: " + ", ".join(f"`{k}`" for k in art.matched_keywords))
                    new_summary = st.text_area(
                        t["summary_lbl"],
                        value=art.ai_summary or art.summary_snippet,
                        key=f"sum_{active_tenant_id}_{art.id}_{idx}",
                        height=85,
                        label_visibility="collapsed",
                    )
                with c_right:
                    new_selected = st.checkbox(
                        t["selected_chk"],
                        value=art.is_selected,
                        key=f"sel_{active_tenant_id}_{art.id}_{idx}",
                    )
                    cur_idx = sections_list.index(art.section) if art.section in sections_list else 0
                    new_section = st.selectbox(
                        t["section_lbl"],
                        options=sections_list,
                        index=cur_idx,
                        key=f"sec_{active_tenant_id}_{art.id}_{idx}",
                    )
                if (
                    new_summary != (art.ai_summary or art.summary_snippet)
                    or new_selected != art.is_selected
                    or new_section != art.section
                ):
                    art.ai_summary = new_summary
                    art.is_selected = new_selected
                    art.section = new_section
                    update_article_selection(active_tenant_id, art.id, art.is_selected, art.section, art.ai_summary, db_cfg)

elif active_nav_idx == 1:
    if not articles:
        st.info(t["empty_prompt"])
    else:
        st.subheader(t["newsletter_title"])
        st.session_state["editorial"] = st.text_area(
            t["editorial_lbl"],
            value=st.session_state["editorial"],
            height=90,
        )

        if st.button(t["save_panorama_btn"], type="primary"):
            save_articles(articles, active_tenant_id, selected_client_id, db_cfg)
            save_panorama(
                active_tenant_id,
                selected_client_id,
                client_cfg.get("name", selected_client_id),
                datetime.now().strftime("%Y-%m-%d"),
                st.session_state["editorial"],
                articles,
                current_user,
                db_cfg,
            )
            log_user_activity(
                current_user,
                user_role,
                active_tenant_id,
                "save_panorama",
                page_name=UI_TEXT["FR"]["tab_newsletter"],
                details=f"profile={selected_client_id}",
            )
            st.success(t["panorama_saved_msg"])

        html_output = render_html_newsletter(articles, client_cfg, editorial=st.session_state["editorial"])
        md_output = export_markdown(articles, client_cfg, editorial=st.session_state["editorial"])
        xlsx_bytes = export_excel_bytes(articles, anomalies)
        csv_bytes = export_csv_bytes(articles)

        date_slug = datetime.now().strftime("%Y%m%d")
        d1, d2, d3, d4 = st.columns(4)
        d1.download_button(
            t["dl_html"],
            data=html_output.encode("utf-8"),
            file_name=f"{active_tenant_id}_{selected_client_id}_{date_slug}.html",
            mime="text/html",
            use_container_width=True,
        )
        d2.download_button(
            t["dl_xlsx"],
            data=xlsx_bytes,
            file_name=f"{active_tenant_id}_{selected_client_id}_{date_slug}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )
        d3.download_button(
            t["dl_md"],
            data=md_output.encode("utf-8"),
            file_name=f"{active_tenant_id}_{selected_client_id}_{date_slug}.md",
            mime="text/markdown",
            use_container_width=True,
        )
        d4.download_button(
            t["dl_csv"],
            data=csv_bytes,
            file_name=f"{active_tenant_id}_{selected_client_id}_{date_slug}.csv",
            mime="text/csv",
            use_container_width=True,
        )

        components.html(html_output, height=780, scrolling=True)

elif active_nav_idx == 2:
    st.subheader(t["archive_title"])
    archived = load_archived_articles(active_tenant_id, db_cfg, limit=500)

    a_c1, a_c2 = st.columns([2.5, 1])
    with a_c1:
        arch_query = st.text_input(t["archive_query_lbl"], placeholder=t["bool_ph"], key="arch_q")
    with a_c2:
        media_opts = sorted({a.media_type for a in archived if a.media_type}) or ["web"]
        arch_media = st.multiselect(t["archive_media_lbl"], options=media_opts)

    s_c1, s_c2 = st.columns([2.5, 1])
    with s_c1:
        save_s_name = st.text_input(t["archive_save_name"], placeholder="e.g., Budget & Collèges")
    with s_c2:
        st.write("")
        if st.button(t["archive_save_btn"], use_container_width=True) and save_s_name.strip() and arch_query.strip():
            save_search(active_tenant_id, save_s_name.strip(), arch_query.strip(), selected_client_id, current_user, db_cfg)
            st.rerun()

    saved_s = load_saved_searches(active_tenant_id, db_cfg)
    if saved_s:
        st.caption(
            f"**{t['saved_searches_lbl']}:** "
            + " | ".join(f"`{s['name']}` (`{s['query']}`)" for s in saved_s[:6])
        )

    arch_filtered = [
        a
        for a in archived
        if _boolean_match(a, arch_query) and (not arch_media or a.media_type in arch_media)
    ]
    if arch_filtered:
        arch_df = pd.DataFrame(
            [
                {
                    "Date": a.published_at[:16],
                    "Section": a.section,
                    "Source": a.source,
                    "Media": a.media_type,
                    "Title": a.title,
                    "Tone": a.sentiment,
                    "URL": a.url,
                }
                for a in arch_filtered
            ]
        )
        st.dataframe(arch_df, use_container_width=True)

    past_pans = load_panoramas(active_tenant_id, db_cfg, limit=20)
    if past_pans:
        st.markdown(f"**{t['past_panoramas_lbl']}**")
        st.dataframe(
            pd.DataFrame(past_pans)[["edition_date", "profile_name", "article_count", "created_by", "created_at"]],
            use_container_width=True,
        )

        pan_labels = {
            i: f"{p['edition_date']} — {p['profile_name']} ({p['article_count']} articles, {p['created_by']})"
            for i, p in enumerate(past_pans)
        }
        sel_pan_idx = st.selectbox(
            t["open_panorama_lbl"],
            options=list(pan_labels.keys()),
            format_func=lambda idx: pan_labels[idx],
        )
        chosen_pan = past_pans[sel_pan_idx]
        raw_ids = chosen_pan.get("article_ids") or "[]"
        try:
            pan_ids = json.loads(raw_ids) if isinstance(raw_ids, str) else list(raw_ids)
        except Exception:
            pan_ids = []

        pan_articles = load_articles_by_ids(active_tenant_id, pan_ids, db_cfg)
        pan_cfg = clients.get(chosen_pan.get("profile_id", ""), client_cfg)
        pan_html = render_html_newsletter(
            pan_articles,
            pan_cfg,
            editorial=chosen_pan.get("editorial", ""),
            edition_date=chosen_pan.get("edition_date", ""),
        )
        pan_xlsx = export_excel_bytes(pan_articles, [])
        pan_md = export_markdown(
            pan_articles,
            pan_cfg,
            editorial=chosen_pan.get("editorial", ""),
            edition_date=chosen_pan.get("edition_date", ""),
        )

        pc1, pc2, pc3, pc4 = st.columns(4)
        pc1.download_button(
            t["dl_html"],
            data=pan_html.encode("utf-8"),
            file_name=f"panorama_{chosen_pan['edition_date']}.html",
            mime="text/html",
            use_container_width=True,
            key="dl_saved_html",
        )
        pc2.download_button(
            t["dl_xlsx"],
            data=pan_xlsx,
            file_name=f"panorama_{chosen_pan['edition_date']}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
            key="dl_saved_xlsx",
        )
        pc3.download_button(
            t["dl_md"],
            data=pan_md.encode("utf-8"),
            file_name=f"panorama_{chosen_pan['edition_date']}.md",
            mime="text/markdown",
            use_container_width=True,
            key="dl_saved_md",
        )
        if pc4.button(t["load_into_curation_btn"], use_container_width=True, key="reopen_pan_btn"):
            st.session_state["articles"] = pan_articles
            st.session_state["editorial"] = chosen_pan.get("editorial", "")
            st.rerun()

        components.html(pan_html, height=650, scrolling=True)

elif active_nav_idx == 3:
    st.subheader(t["analytics_title"])
    if "saved_stats_scope" not in st.session_state:
        st.session_state["saved_stats_scope"] = "month"
    scope_opts = ["month", "db", "scan"]
    stats_scope = st.radio(
        t["stats_scope_lbl"],
        options=scope_opts,
        index=scope_opts.index(st.session_state["saved_stats_scope"]),
        key=f"stats_scope_{ui_lang}",
        horizontal=True,
        format_func=lambda s: {
            "month": t["stats_scope_month"],
            "db": t["stats_scope_db"],
            "scan": t["stats_scope_scan"],
        }[s],
    )
    st.session_state["saved_stats_scope"] = stats_scope
    if stats_scope == "scan":
        stats_source = articles
    else:
        all_db = load_archived_articles(active_tenant_id, db_cfg, limit=2000)
        stats_source = [a for a in all_db if _is_current_month(a)] if stats_scope == "month" else all_db

    if not stats_source:
        st.info(t["empty_prompt"])
    else:
        df = pd.DataFrame([a.to_dict() for a in stats_source])
        saved_pans = load_panoramas(active_tenant_id, db_cfg, limit=200)
        if stats_scope == "month":
            ym_iso = datetime.now().strftime("%Y-%m")
            saved_pans = [p for p in saved_pans if str(p.get("edition_date", "")).startswith(ym_iso)]

        m1, m2, m3 = st.columns(3)
        m1.metric(t["kpi_urls"], len(df))
        m2.metric(t["kpi_selected"], int(df["is_selected"].sum()) if "is_selected" in df else len(df))
        m3.metric(t["past_panoramas_lbl"], len(saved_pans))

        c1, c2 = st.columns(2)
        with c1:
            st.markdown(f"**{t['by_section']}**")
            sec_df = df["section"].value_counts().reset_index()
            sec_df.columns = ["Section", "Count"]
            sec_chart = (
                alt.Chart(sec_df)
                .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
                .encode(
                    x=alt.X("Section:N", sort="-y", title=t["axis_section"], axis=alt.Axis(labelAngle=-25)),
                    y=alt.Y("Count:Q", title=t["axis_count"]),
                    color=alt.Color("Section:N", scale=alt.Scale(scheme="tableau10"), legend=None),
                    tooltip=[
                        alt.Tooltip("Section:N", title=t["axis_section"]),
                        alt.Tooltip("Count:Q", title=t["axis_count"]),
                    ],
                )
                .properties(height=300)
            )
            st.altair_chart(sec_chart, use_container_width=True)
        with c2:
            st.markdown(f"**{t['by_media']}**")
            med_df = df["media_type"].value_counts().reset_index()
            med_df.columns = ["Media", "Count"]
            med_chart = (
                alt.Chart(med_df)
                .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
                .encode(
                    x=alt.X("Media:N", sort="-y", title=t["axis_media"], axis=alt.Axis(labelAngle=0)),
                    y=alt.Y("Count:Q", title=t["axis_count"]),
                    color=alt.Color("Media:N", scale=alt.Scale(scheme="set2"), legend=None),
                    tooltip=[
                        alt.Tooltip("Media:N", title=t["axis_media"]),
                        alt.Tooltip("Count:Q", title=t["axis_count"]),
                    ],
                )
                .properties(height=300)
            )
            st.altair_chart(med_chart, use_container_width=True)

        # --- Row 2: Sentiment Trend Over Time (Full-width Line Graph) ---
        st.markdown(f"**{t['sentiment_trend']}**")
        if "saved_trend_gran" not in st.session_state:
            st.session_state["saved_trend_gran"] = "day"
        trend_gran = st.radio(
            t["trend_granularity"],
            options=["day", "week"],
            index=0 if st.session_state["saved_trend_gran"] == "day" else 1,
            key=f"trend_gran_{ui_lang}",
            horizontal=True,
            format_func=lambda g: t["trend_daily"] if g == "day" else t["trend_weekly"],
        )
        st.session_state["saved_trend_gran"] = trend_gran

        def _parse_art_date(row) -> str:
            for raw in (row.get("published_at"), row.get("fetched_at")):
                s = (raw or "").strip()
                if not s:
                    continue
                try:
                    dt = parsedate_to_datetime(s)
                    return dt.strftime("%Y-%m-%d")
                except Exception:
                    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
                        return s[:10]
            return ""

        trend_df = df.copy()
        trend_df["Tone"] = trend_df["sentiment"].replace({"Critique": "Négatif"})
        trend_df["Day"] = trend_df.apply(_parse_art_date, axis=1)
        trend_df = trend_df[trend_df["Day"] != ""]
        if not trend_df.empty:
            trend_df["dt"] = pd.to_datetime(trend_df["Day"], errors="coerce")
            trend_df = trend_df.dropna(subset=["dt"])
            if trend_gran == "week":
                periods = trend_df["dt"].dt.to_period("W")
                trend_df["PeriodSort"] = periods.apply(lambda r: r.start_time.strftime("%Y-%m-%d"))
                trend_df["Period"] = periods.apply(
                    lambda r: f"{r.start_time.strftime('%b %d')} – {r.end_time.strftime('%b %d')} ({r.end_time.strftime('%Y')})"
                )
            else:
                trend_df["PeriodSort"] = trend_df["dt"].dt.strftime("%Y-%m-%d")
                trend_df["Period"] = trend_df["PeriodSort"]

            period_order = (
                trend_df[["PeriodSort", "Period"]]
                .drop_duplicates()
                .sort_values("PeriodSort")["Period"]
                .tolist()
            )
            all_tones = ["Positif", "Neutre", "Négatif"]
            full_idx = pd.MultiIndex.from_product([period_order, all_tones], names=["Period", "Tone"])
            agg_df = (
                trend_df.groupby(["Period", "Tone"])
                .size()
                .reindex(full_idx, fill_value=0)
                .reset_index(name="Count")
            )
            trend_chart = (
                alt.Chart(agg_df)
                .mark_line(point=alt.OverlayMarkDef(size=70), strokeWidth=3)
                .encode(
                    x=alt.X(
                        "Period:O",
                        sort=period_order,
                        title=t["axis_date"],
                        axis=alt.Axis(labelAngle=0 if trend_gran == "week" else -20, labelLimit=300),
                    ),
                    y=alt.Y("Count:Q", title=t["axis_count"]),
                    color=alt.Color(
                        "Tone:N",
                        title=t["axis_tone"],
                        sort=all_tones,
                        scale=alt.Scale(
                            domain=all_tones,
                            range=["#16A34A", "#EAB308", "#DC2626"],
                        ),
                    ),
                    tooltip=[
                        alt.Tooltip("Period:O", title=t["axis_date"]),
                        alt.Tooltip("Tone:N", title=t["axis_tone"]),
                        alt.Tooltip("Count:Q", title=t["axis_count"]),
                    ],
                )
                .properties(height=320)
            )
            st.altair_chart(trend_chart, use_container_width=True)

        # --- Row 3: Top Media Sources (Full-width Bar Chart) ---
        st.markdown(f"**{t['top_sources']}**")
        src_df = df["source"].value_counts().head(10).reset_index()
        src_df.columns = ["Source", "Count"]
        src_chart = (
            alt.Chart(src_df)
            .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
            .encode(
                y=alt.Y("Source:N", sort="-x", title=t["axis_source"]),
                x=alt.X("Count:Q", title=t["axis_count"]),
                color=alt.Color("Source:N", scale=alt.Scale(scheme="category20"), legend=None),
                tooltip=[
                    alt.Tooltip("Source:N", title=t["axis_source"]),
                    alt.Tooltip("Count:Q", title=t["axis_count"]),
                ],
            )
            .properties(height=320)
        )
        st.altair_chart(src_chart, use_container_width=True)

        stats_xlsx = export_excel_bytes(stats_source, anomalies)
        st.download_button(
            t["dl_stats_xlsx"],
            data=stats_xlsx,
            file_name=f"{active_tenant_id}_monthly_stats_{datetime.now().strftime('%Y%m')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

elif active_nav_idx == 4:
    st.subheader(t["anomalies_title"])
    if not anomalies:
        st.success(t["no_anomalies"])
    else:
        anom_df = pd.DataFrame([an.to_dict() for an in anomalies])
        st.dataframe(anom_df, use_container_width=True)
