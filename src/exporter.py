"""Export newsletters and reports in HTML, Markdown, CSV, and Excel formats."""

from __future__ import annotations

import base64
import html
import io
import re
from datetime import datetime
from typing import Any

import pandas as pd
from jinja2 import Environment, FileSystemLoader

from src.config_loader import ASSETS_DIR, TEMPLATES_DIR
from src.models import Anomaly, Article


def _load_logo_b64() -> str:
    """Return base64-encoded Medusa logo for self-contained HTML exports."""
    logo_path = ASSETS_DIR / "medusa_logo.png"
    if not logo_path.exists():
        return ""
    return base64.b64encode(logo_path.read_bytes()).decode("ascii")


def _highlight_keywords_html(text: str, keywords: list[str]) -> str:
    """Escape HTML and highlight matched keywords in yellow <mark> tags."""
    safe = html.escape(text or "")
    for kw in sorted(set(keywords), key=len, reverse=True):
        if not kw or len(kw) < 3:
            continue
        pattern = re.compile(re.escape(html.escape(kw)), re.IGNORECASE)
        safe = pattern.sub(
            lambda m: f'<mark style="background:#fef08a;padding:0 2px;">{m.group(0)}</mark>',
            safe,
        )
    return safe


def render_html_newsletter(
    articles: list[Article],
    client_cfg: dict[str, Any],
    editorial: str = "",
    edition_date: str | None = None,
) -> str:
    """Render selected articles into an LPNA / CCTP-ready responsive HTML newsletter."""
    env = Environment(loader=FileSystemLoader(str(TEMPLATES_DIR)), autoescape=False)
    template = env.get_template("newsletter.html")

    selected = [a for a in articles if a.is_selected]
    grouped: dict[str, list[dict[str, Any]]] = {}

    for sec in client_cfg.get("sections", []):
        sec_items = [a for a in selected if a.section == sec]
        if sec_items:
            grouped[sec] = []
            for a in sec_items:
                item = a.to_dict()
                item["url"] = _safe_url(a.url)
                item["highlighted_summary"] = _highlight_keywords_html(
                    _safe_summary(a),
                    a.matched_keywords,
                )
                grouped[sec].append(item)

    # Include any articles whose section wasn't in the configured list
    known = set(grouped.keys())
    other_items = [a for a in selected if a.section not in known]
    if other_items:
        grouped["Autres"] = [
            {
                **a.to_dict(),
                "highlighted_summary": _highlight_keywords_html(
                    a.ai_summary or a.summary_snippet or a.title,
                    a.matched_keywords,
                ),
            }
            for a in other_items
        ]

    return template.render(
        client_name=client_cfg.get("name", "Medusa News"),
        lang=client_cfg.get("language", "fr"),
        edition_date=edition_date or datetime.now().strftime("%d/%m/%Y"),
        selected_count=len(selected),
        editorial=editorial,
        grouped_sections=grouped,
        logo_b64=_load_logo_b64(),
    )


def _safe_summary(a: Article) -> str:
    """Return clean summary, stripping any leaked cookie-consent text."""
    text = (a.ai_summary or a.summary_snippet or "").strip()
    lower = text.lower()
    if "deliver and maintain google services" in lower or "before you continue to google" in lower:
        return a.title
    return text


def _safe_url(url: str) -> str:
    """Avoid exporting consent.google.com wrapper URLs if present."""
    if "consent.google." in (url or "").lower() and "continue=" in url:
        from urllib.parse import parse_qs, unquote, urlparse

        qs = parse_qs(urlparse(url).query)
        if qs.get("continue"):
            return unquote(qs["continue"][0])
    return url


def export_markdown(
    articles: list[Article],
    client_cfg: dict[str, Any],
    editorial: str = "",
    edition_date: str | None = None,
) -> str:
    """Export selected articles as a clean Markdown digest."""
    selected = [a for a in articles if a.is_selected]
    date_str = edition_date or datetime.now().strftime("%Y-%m-%d")
    lines = [
        f"# {client_cfg.get('name', 'Medusa News')} — {date_str}",
        "",
        f"> {editorial}" if editorial else "",
        "",
    ]
    for sec in client_cfg.get("sections", []):
        sec_items = [a for a in selected if a.section == sec]
        if not sec_items:
            continue
        lines.append(f"## {sec}")
        lines.append("")
        for a in sec_items:
            kw_str = ", ".join(a.matched_keywords) if a.matched_keywords else "—"
            lines.append(f"### [{a.title}]({_safe_url(a.url)})")
            lines.append(f"- **Source:** {a.source} | **Date:** {a.published_at or 'N/A'} | **Ton:** {a.sentiment} | **Mots-clés:** {kw_str}")
            lines.append(f"- {_safe_summary(a)}")
            lines.append("")
    return "\n".join(lines).strip() + "\n"


def export_excel_bytes(articles: list[Article], anomalies: list[Anomaly]) -> bytes:
    """Export articles and anomalies to a two-sheet Excel workbook (.xlsx)."""
    art_rows = [
        {
            "Sélectionné": a.is_selected,
            "Rubrique": a.section,
            "Titre": a.title,
            "Source": a.source,
            "Média": a.media_type,
            "Portée": a.source_scope,
            "Date publication": a.published_at,
            "Score pertinence": a.relevance_score,
            "Sentiment": a.sentiment,
            "Polémique": a.is_polemic,
            "Paywall": a.paywalled,
            "Mots-clés": ", ".join(a.matched_keywords),
            "Résumé": _safe_summary(a),
            "URL": _safe_url(a.url),
        }
        for a in articles
    ]
    anom_rows = [
        {
            "Horodatage": an.timestamp,
            "Source": an.source_name,
            "Type": an.anomaly_type,
            "Détails": an.details,
            "URL": an.url,
        }
        for an in anomalies
    ]

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        pd.DataFrame(art_rows).to_excel(writer, index=False, sheet_name="Articles")
        pd.DataFrame(anom_rows).to_excel(writer, index=False, sheet_name="Anomalies")
    return buf.getvalue()


def export_csv_bytes(articles: list[Article]) -> bytes:
    """Export articles list as UTF-8 CSV bytes."""
    rows = []
    for a in articles:
        d = a.to_dict()
        d["url"] = _safe_url(d.get("url", ""))
        d["ai_summary"] = _safe_summary(a)
        if "deliver and maintain google services" in (d.get("full_text") or "").lower():
            d["full_text"] = ""
        rows.append(d)
    return pd.DataFrame(rows).to_csv(index=False).encode("utf-8-sig")
