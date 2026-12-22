"""News discovery and article extraction engine for Medusa News."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import hashlib
import html
import re
from typing import Any
from urllib.parse import quote_plus

import feedparser
import requests
import trafilatura
from bs4 import BeautifulSoup

from src.models import Anomaly, Article, IngestionResult

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/128.0.0.0 Safari/537.36"
)

EU_CONSENT_COOKIES = {
    "CONSENT": "YES+cb.20210328-17-p0.fr+FX+999",
    "SOCS": "CAESHAgBEhJnd3NfMjAyNDAxMDEtMF9SQzIaAmZyIAEaBgiA_LyuBg",
}

GOLDMINE_SITES = [
    "ledauphine.com",
    "ici.fr",
    "francebleu.fr",
    "placegrenet.fr",
    "francetvinfo.fr",
    "mesinfos.fr",
    "actu.fr",
    "isere.fr",
    "isere.gouv.fr",
    "grenoble.fr",
    "auvergnerhonealpes.fr",
    "alpes1.com",
    "telegrenoble.net",
    "archimag.com",
    "lemonde.fr",
    "lefigaro.fr",
    "lesechos.fr",
    "bfmtv.com",
    "radiofrance.fr",
    "rtl.fr",
]

PAYWALL_MARKERS = (
    "réservé aux abonnés",
    "article réservé aux abonnés",
    "déjà abonné",
    "abonnez-vous pour lire",
    "cet article est réservé",
    "pour lire la suite",
    "subscribe to read",
    "subscribers only",
)


def _make_article_id(url: str, title: str) -> str:
    """Generate a stable short ID from URL or title."""
    raw = (url or title).strip().encode("utf-8", errors="ignore")
    return hashlib.sha256(raw).hexdigest()[:16]


def _clean_html_snippet(raw_html: str) -> str:
    """Strip HTML tags and normalize whitespace for RSS snippets."""
    if not raw_html:
        return ""
    text = BeautifulSoup(raw_html, "html.parser").get_text(" ", strip=True)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def _detect_paywall(text: str, status_code: int | None = None) -> bool:
    """Return True if HTTP status or page text indicates a paywall/subscription gate."""
    if status_code in (401, 402, 403):
        return True
    lower = (text or "").lower()
    if len(lower) < 1200 and any(marker in lower for marker in PAYWALL_MARKERS):
        return True
    return False


def _is_within_window(published_str: str, time_window: str) -> bool:
    """Return True if article date falls within time_window ('1d', '7d', '30d', 'all')."""
    if time_window == "all" or not published_str:
        return True
    days_map = {"1d": 1, "7d": 7, "30d": 30}
    days = days_map.get(time_window)
    if not days:
        return True
    try:
        dt = parsedate_to_datetime(published_str)
    except Exception:
        try:
            dt = datetime.fromisoformat(published_str.replace("Z", "+00:00"))
        except Exception:
            return True
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    return dt >= cutoff


def fetch_google_news_rss(
    query: str,
    language: str = "fr",
    max_items: int = 12,
    time_window: str = "7d",
) -> tuple[list[Article], list[Anomaly]]:
    """Discover news articles via Google News RSS for a query."""
    articles: list[Article] = []
    anomalies: list[Anomaly] = []

    if language == "fr":
        locale_params = "hl=fr&gl=FR&ceid=FR:fr"
    else:
        locale_params = "hl=en-US&gl=US&ceid=US:en"

    effective_query = query.strip()
    if time_window in ("1d", "7d", "30d") and "when:" not in effective_query.lower():
        effective_query = f"({effective_query}) when:{time_window}"

    rss_url = f"https://news.google.com/rss/search?q={quote_plus(effective_query)}&{locale_params}"
    try:
        resp = requests.get(rss_url, headers={"User-Agent": USER_AGENT}, timeout=12)
        resp.raise_for_status()
        feed = feedparser.parse(resp.content)
    except Exception as exc:
        anomalies.append(
            Anomaly(
                source_name="Google News RSS",
                url=rss_url,
                anomaly_type="feed_error",
                details=f"Query '{query}' failed: {exc}",
            )
        )
        return articles, anomalies

    for entry in feed.entries[:max_items]:
        raw_title = entry.get("title", "").strip()
        source_name = ""
        if hasattr(entry, "source") and isinstance(entry.source, dict):
            source_name = entry.source.get("title", "")
        if not source_name and " - " in raw_title:
            parts = raw_title.rsplit(" - ", 1)
            raw_title, source_name = parts[0].strip(), parts[1].strip()

        link = entry.get("link", "").strip()
        published = entry.get("published", "") or entry.get("updated", "")
        snippet = _clean_html_snippet(entry.get("summary", ""))

        if not link or not raw_title:
            continue

        articles.append(
            Article(
                id=_make_article_id(link, raw_title),
                title=raw_title,
                url=link,
                source=source_name or "Google News",
                published_at=published,
                media_type="web",
                source_scope="nationale" if language == "en" else "régionale",
                summary_snippet=snippet,
            )
        )

    return articles, anomalies


def fetch_rss_feed(
    feed_cfg: dict[str, Any],
    max_items: int = 15,
) -> tuple[list[Article], list[Anomaly]]:
    """Fetch articles from a configured direct RSS/Atom feed."""
    articles: list[Article] = []
    anomalies: list[Anomaly] = []

    name = feed_cfg.get("name", "RSS Feed")
    url = feed_cfg.get("url", "")
    media_type = feed_cfg.get("media_type", "web")
    source_scope = feed_cfg.get("source_scope", "régionale")

    if not url:
        return articles, anomalies

    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=12)
        resp.raise_for_status()
        feed = feedparser.parse(resp.content)
    except Exception as exc:
        anomalies.append(
            Anomaly(
                source_name=name,
                url=url,
                anomaly_type="feed_error",
                details=f"RSS fetch error: {exc}",
            )
        )
        return articles, anomalies

    if not feed.entries:
        anomalies.append(
            Anomaly(
                source_name=name,
                url=url,
                anomaly_type="empty_content",
                details="Feed returned 0 entries.",
            )
        )
        return articles, anomalies

    for entry in feed.entries[:max_items]:
        title = entry.get("title", "").strip()
        link = entry.get("link", "").strip()
        published = entry.get("published", "") or entry.get("updated", "")
        snippet = _clean_html_snippet(entry.get("summary", "") or entry.get("description", ""))
        author = entry.get("author", "")

        image_url = ""
        if "media_content" in entry and entry.media_content:
            image_url = entry.media_content[0].get("url", "")
        elif "media_thumbnail" in entry and entry.media_thumbnail:
            image_url = entry.media_thumbnail[0].get("url", "")

        if not link or not title:
            continue

        articles.append(
            Article(
                id=_make_article_id(link, title),
                title=title,
                url=link,
                source=name,
                published_at=published,
                author=author,
                media_type=media_type,
                source_scope=source_scope,
                summary_snippet=snippet,
                image_url=image_url,
            )
        )

    return articles, anomalies


def fetch_gdelt_articles(
    query: str,
    language: str = "fr",
    max_items: int = 10,
) -> tuple[list[Article], list[Anomaly]]:
    """Query the free GDELT 2.0 Doc API for recent news articles."""
    articles: list[Article] = []
    anomalies: list[Anomaly] = []

    lang_filter = "sourcelang:french" if language == "fr" else "sourcelang:english"
    full_query = f"({query}) {lang_filter}"
    api_url = (
        "https://api.gdeltproject.org/api/v2/doc/doc"
        f"?query={quote_plus(full_query)}&mode=ArtList&format=json"
        f"&maxrecords={max_items}&sort=DateDesc"
    )

    try:
        resp = requests.get(api_url, headers={"User-Agent": USER_AGENT}, timeout=12)
        resp.raise_for_status()
        payload = resp.json()
    except Exception as exc:
        anomalies.append(
            Anomaly(
                source_name="GDELT API",
                url=api_url,
                anomaly_type="feed_error",
                details=f"GDELT query failed: {exc}",
            )
        )
        return articles, anomalies

    for item in payload.get("articles", [])[:max_items]:
        title = (item.get("title") or "").strip()
        link = (item.get("url") or "").strip()
        if not title or not link:
            continue
        articles.append(
            Article(
                id=_make_article_id(link, title),
                title=title,
                url=link,
                source=item.get("domain", "GDELT"),
                published_at=item.get("seendate", ""),
                media_type="web",
                source_scope="nationale" if language == "fr" else "internationale",
                image_url=item.get("socialimage", "") or "",
            )
        )

    return articles, anomalies


CONSENT_MARKERS = (
    "deliver and maintain google services",
    "before you continue to google",
    "avant d'accéder à google",
    "if you choose to “accept all,”",
    'if you choose to "accept all,"',
    "track outages and protect against spam",
)


def _is_consent_page(url: str, text: str) -> bool:
    """Return True if redirected to a Google/EU cookie consent interstitial."""
    if "consent.google." in (url or "").lower():
        return True
    lower = (text or "").lower()
    return any(marker in lower for marker in CONSENT_MARKERS)


def _clean_extracted_text(text: str) -> str:
    """Strip common French broadcast/press boilerplate prefixes from extracted text."""
    if not text:
        return ""
    lines = [ln.strip() for ln in text.splitlines()]
    cleaned = [
        ln
        for ln in lines
        if ln
        and ln.lower()
        not in ("publié le", "diffusé le", "mis à jour le", "publié le mis à jour le", "émission", "les infos d'ici")
    ]
    return "\n".join(cleaned).strip()


def _resolve_google_news_url(url: str) -> str:
    """Decode news.google.com/rss/articles/... to the real target URL (bypasses EU consent)."""
    if "news.google.com/rss/articles/" not in (url or ""):
        return url
    try:
        from googlenewsdecoder import gnewsdecoder

        decoded = gnewsdecoder(url, interval=0)
        if isinstance(decoded, dict) and decoded.get("status") and decoded.get("decoded_url"):
            return str(decoded["decoded_url"])
    except Exception:
        pass
    return url


def extract_article_content(
    article: Article,
    timeout: int = 10,
) -> tuple[Article, Anomaly | None]:
    """Fetch full HTML for an article and extract clean text, metadata, and thumbnail."""
    original_url = _resolve_google_news_url(article.url)
    article.url = original_url
    try:
        resp = requests.get(
            article.url,
            headers={"User-Agent": USER_AGENT},
            cookies=EU_CONSENT_COOKIES,
            allow_redirects=True,
            timeout=timeout,
        )
        final_url = resp.url or article.url

        if _is_consent_page(final_url, resp.text[:2500]):
            return article, Anomaly(
                source_name=article.source,
                url=original_url,
                anomaly_type="consent_gate",
                details="EU cookie consent page intercepted redirect; kept original URL and snippet.",
            )

        article.url = final_url
        article.id = _make_article_id(final_url, article.title)

        if resp.status_code >= 400:
            is_pw = _detect_paywall("", resp.status_code)
            article.paywalled = is_pw
            return article, Anomaly(
                source_name=article.source,
                url=final_url,
                anomaly_type="paywall" if is_pw else "http_error",
                details=f"HTTP {resp.status_code} when fetching article.",
            )

        raw_html = resp.text
    except requests.Timeout:
        return article, Anomaly(
            source_name=article.source,
            url=article.url,
            anomaly_type="timeout",
            details=f"Request timed out after {timeout}s.",
        )
    except Exception as exc:
        return article, Anomaly(
            source_name=article.source,
            url=article.url,
            anomaly_type="http_error",
            details=f"Fetch error: {exc}",
        )

    # 1) Primary extraction with trafilatura
    extracted = trafilatura.bare_extraction(
        raw_html,
        url=article.url,
        include_comments=False,
        include_tables=False,
        favor_precision=True,
    )

    if extracted:
        if isinstance(extracted, dict):
            ext_dict = extracted
        elif hasattr(extracted, "as_dict"):
            ext_dict = extracted.as_dict()
        else:
            ext_dict = {
                "text": getattr(extracted, "text", ""),
                "author": getattr(extracted, "author", ""),
                "date": getattr(extracted, "date", ""),
                "image": getattr(extracted, "image", ""),
            }

        text = _clean_extracted_text(ext_dict.get("text") or "")
        if text and not _is_consent_page(article.url, text):
            article.full_text = text
        if not article.author and ext_dict.get("author"):
            article.author = str(ext_dict["author"])
        if not article.published_at and ext_dict.get("date"):
            article.published_at = str(ext_dict["date"])
        if not article.image_url and ext_dict.get("image"):
            article.image_url = str(ext_dict["image"])

    # 2) Fallback / image enrichment with newspaper4k
    if not article.full_text or not article.image_url:
        try:
            from newspaper import Article as NPArticle

            np_art = NPArticle(article.url)
            np_art.set_html(raw_html)
            np_art.parse()
            if not article.full_text and np_art.text:
                article.full_text = np_art.text.strip()
            if not article.image_url and np_art.top_image:
                article.image_url = np_art.top_image
            if not article.author and np_art.authors:
                article.author = ", ".join(np_art.authors)
        except Exception:
            pass

    # 3) Paywall / empty content check
    if _detect_paywall(article.full_text or raw_html):
        article.paywalled = True
        return article, Anomaly(
            source_name=article.source,
            url=article.url,
            anomaly_type="paywall",
            details="Paywall or subscriber-only gate detected; kept headline/snippet.",
        )

    if not article.full_text and not article.summary_snippet:
        return article, Anomaly(
            source_name=article.source,
            url=article.url,
            anomaly_type="empty_content",
            details="Could not extract article text.",
        )

    return article, None


def _format_kw_query(kw: str) -> str:
    """Format a keyword for Google News search (exact for single/quoted, AND-words for multi-word)."""
    cleaned = kw.strip()
    if cleaned.startswith('"') and cleaned.endswith('"'):
        return cleaned
    if " " in cleaned:
        return f"({cleaned})"
    return f'"{cleaned}"'


def build_dynamic_queries(client_cfg: dict[str, Any]) -> list[str]:
    """Build Google News RSS queries dynamically from keywords and target_websites."""
    explicit = list(client_cfg.get("google_news_queries", []) or [])
    keywords = [k.strip() for k in client_cfg.get("keywords", []) if k.strip()]
    sites = [
        s.strip().removeprefix("https://").removeprefix("http://").strip("/")
        for s in client_cfg.get("target_websites", [])
        if s.strip()
    ]

    queries: list[str] = list(explicit)

    if keywords:
        if sites:
            # Restrict Google News search to the specified target_websites
            top_kws = " OR ".join(_format_kw_query(k) for k in keywords[:6])
            site_batch = 4
            for i in range(0, len(sites), site_batch):
                s_expr = " OR ".join(f"site:{s}" for s in sites[i : i + site_batch])
                combined = f"({s_expr}) ({top_kws})"
                if combined not in queries:
                    queries.append(combined)
        else:
            # No target websites -> search across ALL Google News + all Goldmine presse.xlsx sites
            batch_size = 4
            for i in range(0, len(keywords), batch_size):
                batch = keywords[i : i + batch_size]
                or_expr = " OR ".join(_format_kw_query(k) for k in batch)
                if or_expr not in queries:
                    queries.append(or_expr)

            top_kws = " OR ".join(_format_kw_query(k) for k in keywords[:5])
            site_batch = 5
            for i in range(0, len(GOLDMINE_SITES), site_batch):
                s_expr = " OR ".join(f"site:{s}" for s in GOLDMINE_SITES[i : i + site_batch])
                combined = f"({s_expr}) ({top_kws})"
                if combined not in queries:
                    queries.append(combined)

    if not queries and client_cfg.get("name"):
        queries.append(f'"{client_cfg["name"]}"')

    return queries


def _feed_matches_target_sites(feed_url: str, target_sites: list[str]) -> bool:
    """Return True if target_sites is empty or feed_url belongs to one of target_sites."""
    if not target_sites:
        return True
    lower_url = (feed_url or "").lower()
    return any(site.lower().strip() in lower_url for site in target_sites if site.strip())


def run_ingestion(
    client_cfg: dict[str, Any],
    max_per_source: int = 10,
    extract_full_text: bool = True,
    use_gdelt: bool = False,
    time_window: str = "7d",
) -> IngestionResult:
    """Run full discovery and extraction pipeline for a client configuration."""
    language = client_cfg.get("language", "fr")
    raw_articles: list[Article] = []
    anomalies: list[Anomaly] = []

    queries = build_dynamic_queries(client_cfg)
    target_sites = [
        s.strip().removeprefix("https://").removeprefix("http://").strip("/")
        for s in client_cfg.get("target_websites", [])
        if s.strip()
    ]

    for query in queries:
        found, errs = fetch_google_news_rss(
            query,
            language=language,
            max_items=max_per_source,
            time_window=time_window,
        )
        raw_articles.extend(a for a in found if _is_within_window(a.published_at, time_window))
        anomalies.extend(errs)

    for feed_cfg in client_cfg.get("rss_feeds", []):
        if not _feed_matches_target_sites(feed_cfg.get("url", ""), target_sites):
            continue
        found, errs = fetch_rss_feed(feed_cfg, max_items=max_per_source)
        raw_articles.extend(a for a in found if _is_within_window(a.published_at, time_window))
        anomalies.extend(errs)

    if use_gdelt:
        for query in queries[:1]:
            found, errs = fetch_gdelt_articles(query, language=language, max_items=max_per_source)
            raw_articles.extend(a for a in found if _is_within_window(a.published_at, time_window))
            anomalies.extend(errs)

    # Deduplicate raw URLs before downloading full pages
    seen_urls: set[str] = set()
    unique_articles: list[Article] = []
    for art in raw_articles:
        norm_url = art.url.split("?")[0].rstrip("/")
        if norm_url not in seen_urls:
            seen_urls.add(norm_url)
            unique_articles.append(art)

    processed: list[Article] = []
    if extract_full_text:
        for art in unique_articles:
            updated_art, err = extract_article_content(art)
            if _is_within_window(updated_art.published_at, time_window):
                processed.append(updated_art)
            if err:
                anomalies.append(err)
    else:
        processed = unique_articles

    stats = {
        "raw_discovered": len(raw_articles),
        "unique_urls": len(unique_articles),
        "extracted": len(processed),
        "paywalled": sum(1 for a in processed if a.paywalled),
        "anomalies": len(anomalies),
    }
    return IngestionResult(articles=processed, anomalies=anomalies, stats=stats)
