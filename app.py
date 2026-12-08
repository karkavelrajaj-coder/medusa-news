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
from src.config_loader import ASSETS_DIR, load_clients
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


# --- Load Client Profiles ---
clients = load_clients()
if not clients:
    st.error("No client profiles found in config/clients.yaml.")
    st.stop()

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

# --- Sidebar Controls ---
with st.sidebar:
    st.header(t["sidebar_header"])
    client_ids = list(clients.keys())
    selected_client_id = st.selectbox(
        t["client_profile"],
        options=client_ids,
        format_func=lambda cid: clients[cid]["name"],
    )
    client_cfg = dict(clients[selected_client_id])

    st.info(
        f"**{t['schedule']}:** {client_cfg.get('schedule', 'N/A')}  \n"
        f"**{t['recipients']}:** {client_cfg.get('recipients', 'N/A')}  \n"
        f"**{t['target_volume']}:** {client_cfg.get('target_volume', {}).get('avg', 'N/A')} {t['avg_short']} / "
        f"{client_cfg.get('target_volume', {}).get('max', 'N/A')} {t['max_short']}"
    )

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
