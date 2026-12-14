"""Département de l'Isère (AD38) — MEDUSA® Press Panorama & Archive Platform."""

from __future__ import annotations

from datetime import datetime
import os
from pathlib import Path
import re

import altair as alt
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from src.analyzer import analyze_articles, generate_editorial_summary
from src.config_loader import ASSETS_DIR, load_clients, save_clients
from src.db import (
    DBConfig,
    delete_client_from_db,
    init_db,
    load_archived_articles,
    load_clients_from_db,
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
    page_title="AD38 MEDUSA® — Panorama de Presse",
    page_icon=str(ASSETS_DIR / "medusa_logo.png") if (ASSETS_DIR / "medusa_logo.png").exists() else "📰",
    layout="wide",
)


def _load_dotenv() -> dict[str, str]:
    """Read key=value pairs from local .env file without extra dependencies."""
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
    """Silently read configuration from .env, environment variables, or Streamlit secrets."""
    if _DOTENV_CACHE.get(key):
        return _DOTENV_CACHE[key]
    if os.environ.get(key):
        return os.environ[key]
    try:
        val = st.secrets.get(key, "")
        return str(val) if val else default
    except Exception:
        return default


def _load_users() -> dict[str, str]:
    """Load up to 5 admin accounts from AD38_USERS or APP_USERNAME/APP_PASSWORD."""
    raw = _get_secret("AD38_USERS")
    users: dict[str, str] = {}
    if raw:
        for pair in raw.split(","):
            if ":" in pair:
                u, p = pair.split(":", 1)
                if u.strip():
                    users[u.strip()] = p.strip()
    if not users:
        u = _get_secret("APP_USERNAME", "admin1")
        p = _get_secret("APP_PASSWORD", "medusa2026")
        users[u] = p
    return users


def _get_db_config() -> DBConfig:
    return DBConfig(
        backend=_get_secret("DB_BACKEND", "sqlite"),
        sqlite_path=_get_secret("SQLITE_PATH", "data/ad38_medusa.db"),
        supabase_url=_get_secret("SUPABASE_URL", ""),
        supabase_key=_get_secret("SUPABASE_KEY", ""),
    )


def _boolean_match(article: Article, query: str) -> bool:
    """Support English/French Boolean search (AND/ET, OR/OU, NOT/SAUF) on article text."""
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


# --- Initialize DB ---
db_cfg = _get_db_config()
init_db(db_cfg)

# --- Header with Top-Right EN / FR Language Toggle ---
col_logo, col_title, col_lang = st.columns([1, 6, 1.3])
with col_lang:
    ui_lang = st.radio(
        "UI Language",
        options=["EN", "FR"],
        index=0,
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

# --- Authentication Gate (5 Admin Accounts from .env / st.secrets) ---
users_map = _load_users()
if "authenticated_user" not in st.session_state:
    st.session_state["authenticated_user"] = ""

if not st.session_state["authenticated_user"]:
    _, login_col, _ = st.columns([1.2, 1.6, 1.2])
    with login_col:
        with st.form("login_form"):
            st.subheader(t["login_title"])
            in_user = st.text_input(t["login_user"])
            in_pass = st.text_input(t["login_pass"], type="password")
            login_sub = st.form_submit_button(t["login_btn"], type="primary", use_container_width=True)
        if login_sub:
            if in_user in users_map and users_map[in_user] == in_pass:
                st.session_state["authenticated_user"] = in_user
                st.rerun()
            else:
                st.error(t["login_err"])
    st.stop()

current_user = st.session_state["authenticated_user"]

# --- Load Client Profiles into Session State (YAML + DB sync) ---
if "clients" not in st.session_state:
    yaml_clients = load_clients()
    db_clients = load_clients_from_db(db_cfg)
    merged_clients = dict(yaml_clients)
    merged_clients.update(db_clients)
    if not merged_clients:
        st.error("No client profiles found in config/clients.yaml.")
        st.stop()
    for cid, cfg in merged_clients.items():
        if cid not in db_clients:
            save_client_to_db(cid, cfg, current_user, db_cfg)
    st.session_state["clients"] = merged_clients

clients: dict[str, dict] = st.session_state["clients"]

# --- Sidebar Controls (Clean Client-Facing UI: No AI Model or Internal API Controls) ---
with st.sidebar:
    c_sb_head, c_sb_out = st.columns([3, 1.6])
    with c_sb_head:
        st.header(t["sidebar_header"])
        st.caption(f"{t['logged_in_as']}: **{current_user}**")
    with c_sb_out:
        if st.button(t["logout_btn"], use_container_width=True):
            st.session_state["authenticated_user"] = ""
            st.rerun()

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
    )

    if selected_client_id == "__NEW__":
        with st.form("new_client_form"):
            st.subheader(t["new_client_title"])
            new_name = st.text_input(t["client_name_lbl"], placeholder="e.g., Métropole de Lyon")
            new_lang = st.selectbox(t["client_lang_lbl"], options=["fr", "en"])
            new_kws = st.text_input(
                t["client_kws_lbl"],
                placeholder="e.g., Métropole de Lyon (defaults to Name)",
            )
            new_secs = st.text_input(
                t["client_secs_lbl"],
                value="Aménagement, Solidarités, Culture, Politique",
            )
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
            save_clients(clients)
            save_client_to_db(slug, clients[slug], current_user, db_cfg)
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
            ms_k = f"ms_{list_field}_{selected_client_id}"
            in_k = f"in_{list_field}_{selected_client_id}"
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
                save_clients(clients)
                save_client_to_db(selected_client_id, clients[selected_client_id], current_user, db_cfg)

            c_in, c_btn = st.columns([3, 1.3])
            with c_in:
                new_val = st.text_input(
                    title,
                    placeholder=placeholder,
                    label_visibility="collapsed",
                    key=in_k,
                )
            with c_btn:
                if st.button(t["add_kw_btn"], key=f"btn_{list_field}_{selected_client_id}", use_container_width=True):
                    cleaned = new_val.strip()
                    if cleaned:
                        updated = list(clients[selected_client_id].get(list_field, []))
                        if cleaned not in updated:
                            updated.append(cleaned)
                            clients[selected_client_id][list_field] = updated
                            save_clients(clients)
                            save_client_to_db(selected_client_id, clients[selected_client_id], current_user, db_cfg)
                        st.session_state[p_ms_k] = updated
                        st.session_state[p_in_k] = ""
                        st.rerun()

    _render_live_list_editor(
        t["manage_keywords"],
        "keywords",
        t["active_keywords"],
        t["add_keyword_ph"],
        fallback_item=client_cfg.get("name", "Isère"),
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

    if selected_client_id not in ("isere_ad38_daily", "isere_ad38_culture"):
        if st.button(t["delete_client_btn"], use_container_width=True):
            clients.pop(selected_client_id, None)
            save_clients(clients)
            delete_client_from_db(selected_client_id, db_cfg)
            st.session_state["pending_client_id"] = list(clients.keys())[0]
            st.rerun()

    custom_query = st.text_input(
        t["custom_query"],
        placeholder=t["custom_query_ph"],
        help=t["custom_query_help"],
    )

    st.subheader(t["sources_header"])
    window_options = ["1d", "7d", "30d", "all"]
    default_win = client_cfg.get("default_window", "7d")
    win_idx = window_options.index(default_win) if default_win in window_options else 1
    time_window = st.selectbox(
        t["time_window"],
        options=window_options,
        index=win_idx,
        format_func=lambda w: {
            "1d": t["win_1d"],
            "7d": t["win_7d"],
            "30d": t["win_30d"],
            "all": t["win_all"],
        }[w],
    )
    max_per_source = st.slider(t["max_per_source"], 3, 25, 10)

    run_btn = st.button(t["run_btn"], type="primary", use_container_width=True)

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
bg_use_gdelt = _get_secret("USE_GDELT", "false").lower() == "true"

# --- Session State Initialization ---
if "articles" not in st.session_state:
    st.session_state["articles"] = []
    st.session_state["anomalies"] = []
    st.session_state["ingest_stats"] = {}
    st.session_state["ai_stats"] = {}
    st.session_state["editorial"] = ""

# --- Run Pipeline ---
if run_btn:
    if custom_query.strip():
        queries = list(client_cfg.get("google_news_queries", []))
        queries.insert(0, custom_query.strip())
        client_cfg["google_news_queries"] = queries

    with st.status(t["running_status"], expanded=True) as status:
        st.write(t["step1"])
        ingest_res = run_ingestion(
            client_cfg,
            max_per_source=max_per_source,
            extract_full_text=True,
            use_gdelt=bg_use_gdelt,
            time_window=time_window,
        )
        st.write(
            t["step1_done"].format(
                urls=ingest_res.stats.get("unique_urls", 0),
                pw=ingest_res.stats.get("paywalled", 0),
            )
        )

        st.write(t["step2"])
        analyzed, ai_stats = analyze_articles(
            ingest_res.articles,
            client_cfg,
            provider=bg_provider,
            api_key=bg_api_key,
            min_relevance=bg_min_rel,
        )
        st.write(
            t["step2_done"].format(
                dups=ai_stats.get("duplicates_removed", 0),
                sel=ai_stats.get("selected_count", 0),
            )
        )

        st.write(t["step3"])
        editorial = generate_editorial_summary(
            analyzed,
            client_cfg,
            provider=bg_provider,
            api_key=bg_api_key,
        )

        save_articles(analyzed, selected_client_id, db_cfg)
        save_anomalies(ingest_res.anomalies, selected_client_id, db_cfg)

        st.session_state["articles"] = analyzed
        st.session_state["anomalies"] = ingest_res.anomalies
        st.session_state["ingest_stats"] = ingest_res.stats
        st.session_state["ai_stats"] = ai_stats
        st.session_state["editorial"] = editorial
        status.update(label=t["done_status"], state="complete", expanded=False)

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

# --- Main Tabs ---
tab_curation, tab_newsletter, tab_archive, tab_analytics, tab_anomalies = st.tabs(
    [
        t["tab_curation"],
        t["tab_newsletter"],
        t["tab_archive"],
        t["tab_analytics"],
        t["tab_anomalies"],
    ]
)

with tab_curation:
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
                        key=f"sum_{art.id}_{idx}",
                        height=85,
                        label_visibility="collapsed",
                    )
                with c_right:
                    new_selected = st.checkbox(
                        t["selected_chk"],
                        value=art.is_selected,
                        key=f"sel_{art.id}_{idx}",
                    )
                    cur_idx = sections_list.index(art.section) if art.section in sections_list else 0
                    new_section = st.selectbox(
                        t["section_lbl"],
                        options=sections_list,
                        index=cur_idx,
                        key=f"sec_{art.id}_{idx}",
                    )
                if (
                    new_summary != (art.ai_summary or art.summary_snippet)
                    or new_selected != art.is_selected
                    or new_section != art.section
                ):
                    art.ai_summary = new_summary
                    art.is_selected = new_selected
                    art.section = new_section
                    update_article_selection(art.id, art.is_selected, art.section, art.ai_summary, db_cfg)

with tab_newsletter:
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
            save_articles(articles, selected_client_id, db_cfg)
            save_panorama(
                selected_client_id,
                client_cfg.get("name", selected_client_id),
                datetime.now().strftime("%Y-%m-%d"),
                st.session_state["editorial"],
                articles,
                current_user,
                db_cfg,
            )
            st.success(t["panorama_saved_msg"])

        html_output = render_html_newsletter(
            articles,
            client_cfg,
            editorial=st.session_state["editorial"],
        )
        md_output = export_markdown(
            articles,
            client_cfg,
            editorial=st.session_state["editorial"],
        )
        xlsx_bytes = export_excel_bytes(articles, anomalies)
        csv_bytes = export_csv_bytes(articles)

        date_slug = datetime.now().strftime("%Y%m%d")
        d1, d2, d3, d4 = st.columns(4)
        d1.download_button(
            t["dl_html"],
            data=html_output.encode("utf-8"),
            file_name=f"ad38_panorama_{selected_client_id}_{date_slug}.html",
            mime="text/html",
            use_container_width=True,
        )
        d2.download_button(
            t["dl_xlsx"],
            data=xlsx_bytes,
            file_name=f"ad38_panorama_{selected_client_id}_{date_slug}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
        )
        d3.download_button(
            t["dl_md"],
            data=md_output.encode("utf-8"),
            file_name=f"ad38_panorama_{selected_client_id}_{date_slug}.md",
            mime="text/markdown",
            use_container_width=True,
        )
        d4.download_button(
            t["dl_csv"],
            data=csv_bytes,
            file_name=f"ad38_panorama_{selected_client_id}_{date_slug}.csv",
            mime="text/csv",
            use_container_width=True,
        )

        components.html(html_output, height=780, scrolling=True)

with tab_archive:
    st.subheader(t["archive_title"])
    archived = load_archived_articles(db_cfg, limit=500)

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
            save_search(save_s_name.strip(), arch_query.strip(), selected_client_id, current_user, db_cfg)
            st.rerun()

    saved_s = load_saved_searches(db_cfg)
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

    past_pans = load_panoramas(db_cfg, limit=20)
    if past_pans:
        st.markdown(f"**{t['past_panoramas_lbl']}**")
        st.dataframe(pd.DataFrame(past_pans)[["edition_date", "profile_name", "article_count", "created_by", "created_at"]], use_container_width=True)

def _is_current_month(art: Article) -> bool:
    """Return True if article's published_at or fetched_at falls in the current month."""
    now = datetime.now()
    ym_iso = now.strftime("%Y-%m")
    month_abbr = now.strftime("%b")
    year_str = now.strftime("%Y")
    for raw in (art.published_at, art.fetched_at):
        s = raw or ""
        if s.startswith(ym_iso) or (month_abbr in s and year_str in s):
            return True
    return False


with tab_analytics:
    st.subheader(t["analytics_title"])
    stats_scope = st.radio(
        t["stats_scope_lbl"],
        options=["month", "db", "scan"],
        index=0,
        horizontal=True,
        format_func=lambda s: {
            "month": t["stats_scope_month"],
            "db": t["stats_scope_db"],
            "scan": t["stats_scope_scan"],
        }[s],
    )
    if stats_scope == "scan":
        stats_source = articles
    else:
        all_db = load_archived_articles(db_cfg, limit=2000)
        stats_source = [a for a in all_db if _is_current_month(a)] if stats_scope == "month" else all_db

    if not stats_source:
        st.info(t["empty_prompt"])
    else:
        df = pd.DataFrame([a.to_dict() for a in stats_source])
        saved_pans = load_panoramas(db_cfg, limit=200)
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
                    x=alt.X("Section:N", sort="-y", axis=alt.Axis(labelAngle=-25)),
                    y=alt.Y("Count:Q"),
                    color=alt.Color("Section:N", scale=alt.Scale(scheme="tableau10"), legend=None),
                    tooltip=["Section", "Count"],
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
                    x=alt.X("Media:N", sort="-y", axis=alt.Axis(labelAngle=0)),
                    y=alt.Y("Count:Q"),
                    color=alt.Color("Media:N", scale=alt.Scale(scheme="set2"), legend=None),
                    tooltip=["Media", "Count"],
                )
                .properties(height=300)
            )
            st.altair_chart(med_chart, use_container_width=True)

        c3, c4 = st.columns(2)
        with c3:
            st.markdown(f"**{t['by_sentiment']}**")
            sent_df = df["sentiment"].value_counts().reset_index()
            sent_df.columns = ["Tone", "Count"]
            sent_chart = (
                alt.Chart(sent_df)
                .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
                .encode(
                    x=alt.X("Tone:N", sort=["Positif", "Neutre", "Critique"], axis=alt.Axis(labelAngle=0)),
                    y=alt.Y("Count:Q"),
                    color=alt.Color(
                        "Tone:N",
                        scale=alt.Scale(
                            domain=["Positif", "Neutre", "Critique"],
                            range=["#16A34A", "#EAB308", "#DC2626"],
                        ),
                        legend=None,
                    ),
                    tooltip=["Tone", "Count"],
                )
                .properties(height=300)
            )
            st.altair_chart(sent_chart, use_container_width=True)
        with c4:
            st.markdown(f"**{t['top_sources']}**")
            src_df = df["source"].value_counts().head(10).reset_index()
            src_df.columns = ["Source", "Count"]
            src_chart = (
                alt.Chart(src_df)
                .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
                .encode(
                    y=alt.Y("Source:N", sort="-x"),
                    x=alt.X("Count:Q"),
                    color=alt.Color("Source:N", scale=alt.Scale(scheme="category20"), legend=None),
                    tooltip=["Source", "Count"],
                )
                .properties(height=300)
            )
            st.altair_chart(src_chart, use_container_width=True)

        stats_xlsx = export_excel_bytes(stats_source, anomalies)
        st.download_button(
            t["dl_stats_xlsx"],
            data=stats_xlsx,
            file_name=f"ad38_monthly_stats_{datetime.now().strftime('%Y%m')}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

with tab_anomalies:
    st.subheader(t["anomalies_title"])
    if not anomalies:
        st.success(t["no_anomalies"])
    else:
        anom_df = pd.DataFrame([an.to_dict() for an in anomalies])
        st.dataframe(anom_df, use_container_width=True)
