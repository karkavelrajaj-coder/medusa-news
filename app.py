"""MEDUSA® News — Streamlit Press Monitoring & Newsletter Platform."""

from __future__ import annotations

from datetime import datetime
import os
from pathlib import Path
import re

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from src.analyzer import analyze_articles, generate_editorial_summary
from src.config_loader import ASSETS_DIR, load_clients, save_clients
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
    page_title="MEDUSA® News — AureXus",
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


def _get_secret(key: str) -> str:
    """Silently read an API key from .env, environment variables, or Streamlit secrets."""
    if _DOTENV_CACHE.get(key):
        return _DOTENV_CACHE[key]
    if os.environ.get(key):
        return os.environ[key]
    try:
        return str(st.secrets.get(key, ""))
    except Exception:
        return ""


def _boolean_match(article: Article, query: str) -> bool:
    """Support simple English/French Boolean search (AND/ET, OR/OU, NOT/SAUF) on article text."""
    q = (query or "").strip()
    if not q:
        return True
    haystack = f"{article.title} {article.ai_summary} {article.full_text} {article.source}".lower()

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

# --- Authentication Gate (.env / st.secrets) ---
expected_user = _get_secret("APP_USERNAME") or "admin"
expected_pass = _get_secret("APP_PASSWORD") or "medusa2026"

if "authenticated" not in st.session_state:
    st.session_state["authenticated"] = False

if not st.session_state["authenticated"]:
    _, login_col, _ = st.columns([1.2, 1.6, 1.2])
    with login_col:
        with st.form("login_form"):
            st.subheader(t["login_title"])
            in_user = st.text_input(t["login_user"])
            in_pass = st.text_input(t["login_pass"], type="password")
            login_sub = st.form_submit_button(t["login_btn"], type="primary", use_container_width=True)
        if login_sub:
            if in_user == expected_user and in_pass == expected_pass:
                st.session_state["authenticated"] = True
                st.rerun()
            else:
                st.error(t["login_err"])
    st.stop()

# --- Load Client Profiles into Session State ---
if "clients" not in st.session_state:
    loaded = load_clients()
    if not loaded:
        st.error("No client profiles found in config/clients.yaml.")
        st.stop()
    st.session_state["clients"] = loaded

clients: dict[str, dict] = st.session_state["clients"]

# --- Sidebar Controls ---
with st.sidebar:
    c_sb_head, c_sb_out = st.columns([3, 1.5])
    with c_sb_head:
        st.header(t["sidebar_header"])
    with c_sb_out:
        if st.button(t["logout_btn"], use_container_width=True):
            st.session_state["authenticated"] = False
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
            new_name = st.text_input(t["client_name_lbl"], placeholder="e.g., Ville de Lyon")
            new_lang = st.selectbox(t["client_lang_lbl"], options=["fr", "en"])
            new_kws = st.text_input(
                t["client_kws_lbl"],
                placeholder="e.g., Ville de Lyon, Mairie de Lyon (defaults to Client Name)",
            )
            new_secs = st.text_input(
                t["client_secs_lbl"],
                value="Actualités Client, Concurrents, Tendances Secteur",
            )
            new_sites = st.text_input(t["client_sites_lbl"], placeholder=t["client_sites_ph"])
            create_sub = st.form_submit_button(t["create_client_btn"], type="primary", use_container_width=True)

        if create_sub:
            if not new_name.strip():
                st.warning("Please enter a Client Name.")
                st.stop()

            base_slug = re.sub(r"[^a-z0-9]+", "_", new_name.lower()).strip("_") or "custom_client"
            slug = base_slug
            counter = 2
            while slug in clients:
                slug = f"{base_slug}_{counter}"
                counter += 1

            kw_list = [k.strip() for k in new_kws.split(",") if k.strip()] or [new_name.strip()]
            sec_list = [s.strip() for s in new_secs.split(",") if s.strip()] or ["Actualités"]
            site_list = [s.strip() for s in new_sites.split(",") if s.strip()]

            queries = [f'"{k}"' for k in kw_list]
            if site_list:
                site_prefix = " OR ".join(f"site:{s}" for s in site_list)
                kw_or = " OR ".join(f'"{k}"' for k in kw_list)
                queries.insert(0, f"({site_prefix}) ({kw_or})")

            clients[slug] = {
                "name": new_name.strip(),
                "language": new_lang,
                "schedule": "On demand",
                "recipients": 5,
                "default_window": "7d",
                "target_volume": {"avg": 15, "max": 25},
                "requires_validation": True,
                "template_style": "lpna",
                "keywords": kw_list,
                "sections": sec_list,
                "target_websites": site_list,
                "rss_feeds": [],
            }
            save_clients(clients)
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

    if selected_client_id not in ("isere_ad38", "aurexus", "champagne"):
        if st.button(t["delete_client_btn"], use_container_width=True):
            clients.pop(selected_client_id, None)
            save_clients(clients)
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
    extract_full_text = st.checkbox(t["extract_full"], value=True)
    use_gdelt = st.checkbox(t["use_gdelt"], value=False)

    st.subheader(t["ai_header"])
    provider = st.selectbox(
        t["ai_provider"],
        options=["heuristic", "gemini", "groq"],
        format_func=lambda p: {
            "heuristic": t["provider_heuristic"],
            "gemini": t["provider_gemini"],
            "groq": t["provider_groq"],
        }[p],
    )

    api_key = ""
    if provider == "gemini":
        api_key = _get_secret("GEMINI_API_KEY")
    elif provider == "groq":
        api_key = _get_secret("GROQ_API_KEY")

    min_relevance = st.slider(t["min_rel"], 0.0, 1.0, 0.35, 0.05)

    run_btn = st.button(t["run_btn"], type="primary", use_container_width=True)

# --- Session State Initialization ---
if "articles" not in st.session_state:
    st.session_state["articles"] = []
    st.session_state["anomalies"] = []
    st.session_state["ingest_stats"] = {}
    st.session_state["ai_stats"] = {}
    st.session_state["editorial"] = ""
    st.session_state["last_client_id"] = selected_client_id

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
            extract_full_text=extract_full_text,
            use_gdelt=use_gdelt,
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
            provider=provider,
            api_key=api_key,
            min_relevance=min_relevance,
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
            provider=provider,
            api_key=api_key,
        )

        st.session_state["articles"] = analyzed
        st.session_state["anomalies"] = ingest_res.anomalies
        st.session_state["ingest_stats"] = ingest_res.stats
        st.session_state["ai_stats"] = ai_stats
        st.session_state["editorial"] = editorial
        st.session_state["last_client_id"] = selected_client_id
        status.update(label=t["done_status"], state="complete", expanded=False)

articles: list[Article] = st.session_state["articles"]
anomalies: list[Anomaly] = st.session_state["anomalies"]

if not articles:
    st.info(t["empty_prompt"])
    st.stop()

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
tab_curation, tab_newsletter, tab_analytics, tab_anomalies = st.tabs(
    [
        t["tab_curation"],
        t["tab_newsletter"],
        t["tab_analytics"],
        t["tab_anomalies"],
    ]
)

with tab_curation:
    st.subheader(t["curation_title"])
    f_col1, f_col2, f_col3 = st.columns([2, 1, 1])
    with f_col1:
        bool_query = st.text_input(
            t["bool_search"],
            placeholder=t["bool_ph"],
        )
    with f_col2:
        sec_filter = st.multiselect(
            t["sec_filter"],
            options=client_cfg.get("sections", []),
        )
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

    sections_list = client_cfg.get("sections", ["News"])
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
                art.ai_summary = new_summary
            with c_right:
                art.is_selected = st.checkbox(
                    t["selected_chk"],
                    value=art.is_selected,
                    key=f"sel_{art.id}_{idx}",
                )
                cur_idx = sections_list.index(art.section) if art.section in sections_list else 0
                art.section = st.selectbox(
                    t["section_lbl"],
                    options=sections_list,
                    index=cur_idx,
                    key=f"sec_{art.id}_{idx}",
                )

with tab_newsletter:
    st.subheader(t["newsletter_title"])
    st.session_state["editorial"] = st.text_area(
        t["editorial_lbl"],
        value=st.session_state["editorial"],
        height=90,
    )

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
        file_name=f"medusa_news_{selected_client_id}_{date_slug}.html",
        mime="text/html",
        use_container_width=True,
    )
    d2.download_button(
        t["dl_xlsx"],
        data=xlsx_bytes,
        file_name=f"medusa_news_{selected_client_id}_{date_slug}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
    )
    d3.download_button(
        t["dl_md"],
        data=md_output.encode("utf-8"),
        file_name=f"medusa_news_{selected_client_id}_{date_slug}.md",
        mime="text/markdown",
        use_container_width=True,
    )
    d4.download_button(
        t["dl_csv"],
        data=csv_bytes,
        file_name=f"medusa_news_{selected_client_id}_{date_slug}.csv",
        mime="text/csv",
        use_container_width=True,
    )

    components.html(html_output, height=780, scrolling=True)

with tab_analytics:
    st.subheader(t["analytics_title"])
    df = pd.DataFrame([a.to_dict() for a in articles])
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"**{t['by_section']}**")
        st.bar_chart(df["section"].value_counts())
    with c2:
        st.markdown(f"**{t['by_sentiment']}**")
        st.bar_chart(df["sentiment"].value_counts())

    st.markdown(f"**{t['top_sources']}**")
    st.bar_chart(df["source"].value_counts().head(10))

with tab_anomalies:
    st.subheader(t["anomalies_title"])
    if not anomalies:
        st.success(t["no_anomalies"])
    else:
        anom_df = pd.DataFrame([an.to_dict() for an in anomalies])
        st.dataframe(anom_df, use_container_width=True)
