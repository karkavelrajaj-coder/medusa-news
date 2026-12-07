"""Data models for Medusa News articles, anomalies, and pipeline results."""

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class Article:
    """Represents a single discovered and optionally analyzed news article."""

    id: str
    title: str
    url: str
    source: str
    published_at: str = ""
    fetched_at: str = field(default_factory=utc_now_iso)
    author: str = ""
    media_type: str = "web"  # presse, web, radio, tv
    source_scope: str = "régionale"  # régionale, nationale, internationale
    summary_snippet: str = ""
    full_text: str = ""
    image_url: str = ""
    matched_keywords: list[str] = field(default_factory=list)
    section: str = ""
    relevance_score: float = 0.0
    sentiment: str = "Neutre"  # Positif, Neutre, Critique
    ai_summary: str = ""
    is_selected: bool = True
    is_polemic: bool = False
    cluster_id: str = ""
    paywalled: bool = False

    def to_dict(self) -> dict[str, Any]:
        """Convert article to a plain dictionary."""
        return asdict(self)


@dataclass
class Anomaly:
    """Represents an ingestion, extraction, or source-health anomaly."""

    timestamp: str = field(default_factory=utc_now_iso)
    source_name: str = ""
    url: str = ""
    anomaly_type: str = ""  # paywall, http_error, timeout, feed_error, empty_content
    details: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Convert anomaly to a plain dictionary."""
        return asdict(self)


@dataclass
class IngestionResult:
    """Container for articles, anomalies, and summary stats from an ingestion run."""

    articles: list[Article] = field(default_factory=list)
    anomalies: list[Anomaly] = field(default_factory=list)
    stats: dict[str, Any] = field(default_factory=dict)
